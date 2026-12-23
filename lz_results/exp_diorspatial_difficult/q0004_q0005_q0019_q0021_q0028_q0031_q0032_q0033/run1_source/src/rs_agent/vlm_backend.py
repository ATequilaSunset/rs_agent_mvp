"""Local Qwen4 reference backend, shared by planning and visual acquisition.

CUDA imports and model allocation occur only on construction. No experiment
directory is imported, and no installed model/library source is edited.
"""
from __future__ import annotations

import copy
import gc
import importlib.metadata
import itertools
import json
import os
from pathlib import Path
import re
import time
import traceback
from unittest.mock import patch

from .trace import save_json, sha256


def _unique(pairs):
    result = {}
    for k, value in pairs:
        if k in result:
            raise ValueError("Duplicate JSON key: " + k)
        result[k] = value
    return result


def parse_object(text):
    stripped = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n([\s\S]*?)\n```", stripped, flags=re.I)
    def reject(value):
        raise ValueError("Nonfinite JSON constant: " + value)
    value = json.loads(fence.group(1) if fence else stripped, object_pairs_hook=_unique, parse_constant=reject)
    if not isinstance(value, dict):
        raise ValueError("Expected one complete JSON object")
    # Reject overflow such as 1e999 as well as literal NaN/Infinity.
    json.dumps(value, allow_nan=False)
    return value


def planner_image_preview(image, purpose, longest_edge=None):
    """Resize decision previews only; preserve original-image tool coordinates."""
    if longest_edge is not None and (type(longest_edge) is not int or not 32 <= longest_edge <= 8192):
        raise ValueError("decision_image_longest_edge must be an integer in [32,8192] or null")
    original_size = list(image.size)
    applied = purpose == "decision" and longest_edge is not None and max(image.size) > longest_edge
    if applied:
        from PIL import Image
        image = image.copy()
        image.thumbnail((longest_edge, longest_edge), Image.Resampling.LANCZOS)
    return image, {"original_image_size": original_size, "presented_image_size": list(image.size),
                   "decision_image_longest_edge": longest_edge, "resize_applied": applied,
                   "resize_method": "PIL.thumbnail/LANCZOS" if applied else None}


def qwen4_placement(config, torch, model_class, *, ngram_gpu_count=1):
    from accelerate import init_empty_weights
    with init_empty_weights():
        skeleton = model_class(config)
    params = list(skeleton.named_parameters())
    grams = [n.removesuffix(".weight") for n, _ in params if n.endswith("ngram_embedding.weight")]
    visible = torch.cuda.device_count()
    if (len(grams) != 1 or type(ngram_gpu_count) is not int or not 1 <= ngram_gpu_count <= 4
            or visible not in range(2, 9) or (visible != 2 and visible-ngram_gpu_count < 2)
            or (visible == 2 and ngram_gpu_count != 1)):
        raise ValueError("Qwen4 needs one n-gram table, 2..8 GPUs, and at least two backbone GPUs; ngram_gpu_count is 1..4")
    ngram = grams[0]
    count = config.text_config.num_hidden_layers
    sizes = [sum(p.numel()*2 for n, p in params if n.startswith(f"model.language_model.layers.{i}.")
                 and not n.startswith(ngram + ".")) for i in range(count)]
    first = sum(p.numel()*2 for n, p in params if n.startswith(("model.visual.", "model.language_model.embed_tokens.")))
    last = sum(p.numel()*2 for n, p in params if n.startswith(("lm_head.", "model.language_model.hyper_connection_mixer.")))
    devices = visible-ngram_gpu_count if visible > 2 else 2
    def costs(cuts):
        bounds = (0, *cuts, count)
        values = [sum(sizes[bounds[i]:bounds[i+1]]) for i in range(devices)]
        values[0] += first
        values[-1] += last
        return values
    cuts = min(itertools.combinations(range(1, count), devices-1), key=lambda cuts: max(costs(cuts)))
    last_device = f"cuda:{devices-1}"
    mapping = {"model.visual": "cuda:0", "model.language_model.embed_tokens": "cuda:0",
               "model.language_model.rotary_emb": "cuda:0", "lm_head": last_device,
               "model.language_model.hyper_connection_mixer": last_device}
    mapping.update({f"model.language_model.layers.{i}": f"cuda:{sum(i >= cut for cut in cuts)}" for i in range(count)})
    split_ngram = ngram_gpu_count > 1
    mapping[ngram] = "cpu" if visible == 2 or split_ngram else f"cuda:{devices}"
    weights = costs(cuts)
    ngram_weight = next(p for n, p in params if n == ngram + ".weight")
    ngram_bytes = ngram_weight.numel()*2
    shard_devices = [f"cuda:{i}" for i in range(devices, visible)] if split_ngram else []
    if split_ngram:
        from .ngram_sharding import row_ranges
        weights.extend((stop-start)*ngram_weight.shape[1]*2 for start, stop in row_ranges(ngram_weight.shape[0], ngram_gpu_count))
        # Native checkpoint conversion concatenates the stored shards on CPU.
        # Reserve for the staging table and conversion buffers before loading.
        available = next(int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))
        if available < 2*ngram_bytes + 4*2**30:
            raise RuntimeError("Insufficient host memory for CPU staging of the sharded n-gram table")
    elif visible > 2:
        weights.append(ngram_bytes)
    for i, weight in enumerate(weights):
        free, _ = torch.cuda.mem_get_info(i)
        reserve = (2**30 if split_ngram else 256*2**20) if i >= devices else 3*2**30
        if free < weight + reserve:
            raise RuntimeError(f"GPU {i} lacks memory for its weights and activation headroom "
                               f"(free={free/2**30:.2f} GiB, required={(weight+reserve)/2**30:.2f} GiB)")
    del skeleton, params
    return mapping, {"split_layers": list(cuts), "weight_gib": [x/2**30 for x in weights],
        "ngram_device": "row_sharded" if split_ngram else mapping[ngram], "ngram_module": ngram,
        "ngram_shard_devices": shard_devices, "ngram_weight_gib": ngram_bytes/2**30,
        "ngram_staging_device": mapping[ngram], "backbone_gpu_count": devices}


class _AfterThinking:
    """Start a fresh JSON matcher only after Qwen4's native closing token."""
    def __init__(self, constraint, close_id, prompt_length):
        self.constraint = constraint
        self.close_id = close_id
        self.prompt_length = prompt_length
        self.started = False

    def __call__(self, input_ids, scores):
        if not self.started:
            if input_ids.shape[0] != 1:
                raise ValueError("Planner thinking requires a single request")
            if input_ids.shape[1] <= self.prompt_length or input_ids[0, -1].item() != self.close_id:
                return scores
            self.started = True
        return self.constraint(input_ids, scores)


class Qwen4Backend:
    audit_files_required = True

    def __init__(self, config, runtime_dir):
        self.config = config
        if type(config.get("planner_thinking", False)) is not bool:
            raise ValueError("planner_thinking must be a boolean")
        limit = config.get("decision_image_longest_edge")
        if limit is not None and (type(limit) is not int or not 32 <= limit <= 8192):
            raise ValueError("decision_image_longest_edge must be an integer in [32,8192] or null")
        self.runtime_dir = Path(runtime_dir)
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.usage = {"backend_generation_requests": 0, "input_tokens": 0, "output_tokens": 0,
                      "backend_elapsed_seconds": 0.0}
        root = Path(__file__).resolve().parents[2]
        os.environ.setdefault("HF_HOME", str(root / ".cache/upstream-hf"))
        os.environ.setdefault("HF_MODULES_CACHE", str(root / ".cache/upstream-hf/modules"))
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        import torch
        from transformers import AutoConfig, AutoProcessor, Qwen4MoeForConditionalGeneration
        self.torch = torch
        self.model = None
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable")
        torch.set_num_threads(config.get("cpu_threads", 8))
        torch.manual_seed(config.get("seed", 42))
        model_path = Path(config["model_path"]).resolve(strict=True)
        self.processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True, local_files_only=True)
        self._schema_decoder = None
        cfg = AutoConfig.from_pretrained(model_path, trust_remote_code=True, local_files_only=True)
        mapping, planned = qwen4_placement(cfg, torch, Qwen4MoeForConditionalGeneration,
                                         ngram_gpu_count=config.get("ngram_gpu_count", 1))
        runtime = {"model_path": str(model_path), "config_sha256": sha256(model_path/"config.json"),
                   "backend": "transformers_reference", "physical_gpus": os.environ.get("CUDA_VISIBLE_DEVICES"),
                   "planned_placement": planned, "dtype": "bfloat16", "attention": "sdpa", "use_kernels": False,
                   "packages": {n: importlib.metadata.version(n) for n in
                                ["torch", "transformers", "accelerate", "tokenizers", "huggingface-hub"]}}
        save_json(self.runtime_dir / "runtime.json", runtime)
        started = time.monotonic()
        print("QWEN4_LOAD_START", flush=True)
        # Standard recursive dispatch moves the independently placed large
        # n-gram table onto its parent GPU. Load weights in their target locations
        # and use input-only hooks instead; model math/weights stay unchanged.
        with patch("transformers.modeling_utils.accelerate_dispatch", lambda *a, **kw: None):
            self.model, info = Qwen4MoeForConditionalGeneration.from_pretrained(
                model_path, config=cfg, dtype=torch.bfloat16, attn_implementation="sdpa",
                device_map=mapping, use_kernels=False, local_files_only=True, output_loading_info=True)
        info = json.loads(json.dumps(info, default=lambda v: sorted(v) if isinstance(v, set) else str(v)))
        save_json(self.runtime_dir / "loading_info.json", info)
        if any(info.get(k) for k in ("missing_keys", "mismatched_keys", "error_msgs", "unexpected_keys")):
            raise RuntimeError("Incomplete checkpoint load; inspect loading_info.json")
        if planned["ngram_shard_devices"]:
            from .ngram_sharding import shard_loaded_embedding
            print("QWEN4_NGRAM_SHARD_START", flush=True)
            shards = shard_loaded_embedding(self.model, planned["ngram_module"], planned["ngram_shard_devices"])
            mapping.pop(planned["ngram_module"])
            mapping.update({part["module"]: part["device"] for part in shards})
            runtime["ngram_shards"] = shards
            gc.collect()
            print("QWEN4_NGRAM_SHARD_READY", flush=True)
        from accelerate.utils import send_to_device
        def input_hook(device):
            def move(module, args, kwargs):
                retained = {k: v for k, v in kwargs.items() if k in ("cache", "past_key_values")}
                moved = send_to_device({k: v for k, v in kwargs.items() if k not in retained}, device)
                return send_to_device(args, device), {**moved, **retained}
            return move
        for i, block in enumerate(self.model.model.language_model.layers):
            block.register_forward_pre_hook(input_hook(mapping[f"model.language_model.layers.{i}"]), with_kwargs=True)
        for name in ("lm_head", "model.language_model.hyper_connection_mixer"):
            self.model.get_submodule(name).register_forward_pre_hook(input_hook(mapping[name]), with_kwargs=True)
        for name, parameter in self.model.named_parameters():
            key = max((k for k in mapping if name == k or name.startswith(k + ".")), key=len)
            if str(parameter.device) != mapping[key]:
                raise RuntimeError("Incorrect parameter placement: " + name)
        self.model.hf_device_map = mapping
        self.model.eval()
        runtime.update(device_map=mapping, load_seconds=time.monotonic()-started,
                       dispatch="load-time parameter placement plus input-only decoder hooks")
        save_json(self.runtime_dir / "runtime.json", runtime)
        print("QWEN4_READY", flush=True)

    def generate(self, system, prompt, image_path, output_dir, *, purpose, max_tokens, output_schema=None,
                 zoom_view=None):
        from PIL import Image
        from transformers.generation.streamers import BaseStreamer
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=False)
        with Image.open(image_path) as im:
            image = im.convert("RGB")
        image, preprocessing = planner_image_preview(image, purpose, self.config.get("decision_image_longest_edge"))
        if preprocessing["resize_applied"]:
            preview_path = output / "planner_preview.png"
            image.save(preview_path)
            preprocessing.update(preview_file=str(preview_path), preview_sha256=sha256(preview_path))
        content = [{"type": "image", "image": image}]
        if zoom_view:
            if purpose != "decision" or sha256(zoom_view["path"]) != zoom_view["sha256"]:
                raise ValueError("Invalid secondary planner image")
            with Image.open(zoom_view["path"]) as zoom:
                content.append({"type": "image", "image": zoom.convert("RGB")})
        content.append({"type": "text", "text": prompt})
        messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        thinking = purpose == "decision" and self.config.get("planner_thinking", False)
        effort = "high" if thinking else "off"
        if thinking:
            close_id, = self.processor.tokenizer.tokenize_segment("</think>", allow_special=True)
        inputs = self.processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt", enable_thinking=thinking, reasoning_effort=effort)
        tokens = inputs["input_ids"].shape[1]
        request_audit = {"system_prompt": system, "user_prompt": prompt,
            "purpose": purpose, "image_path": str(image_path), "image_sha256": sha256(image_path),
            "image_size": list(image.size), "image_preprocessing": preprocessing,
            "input_token_ids": inputs["input_ids"].tolist(),
            "tensor_shapes": {k: list(v.shape) for k, v in inputs.items() if hasattr(v, "shape")},
            "enable_thinking": thinking, "reasoning_effort": effort,
            "do_sample": False, "max_new_tokens": max_tokens}
        if zoom_view:
            request_audit["zoom_view"] = zoom_view
        if output_schema is not None:
            if purpose not in {"decision", "perceive_detection", "perceive_vehicle_refinement"}:
                raise ValueError("Upstream schema constraints require a planning, detection or bound refinement purpose")
            request_audit["output_schema"] = output_schema
        save_json(output / "request.json", request_audit)
        if tokens + max_tokens > self.config.get("max_context_tokens", 16384):
            raise ValueError("Full multimodal context exceeds budget; candidates were not truncated")
        generation = copy.deepcopy(self.model.generation_config)
        generation.do_sample = False
        generation.temperature, generation.top_p, generation.top_k = 1., 1., 0
        generation.max_new_tokens = max_tokens
        started = time.monotonic()
        self.usage["backend_generation_requests"] += 1
        self.usage["input_tokens"] += tokens
        class Progress(BaseStreamer):
            def __init__(self):
                self.first, self.ids = True, []
            def put(self, value):
                if self.first:
                    self.first = False
                    return
                self.ids.extend(value.cpu().reshape(-1).tolist())
                if len(self.ids) % 16 == 0:
                    self.end()
            def end(self):
                save_json(output / "progress.json", {"generated_tokens": len(self.ids),
                    "elapsed_seconds": time.monotonic()-started, "output_token_ids": self.ids})
        streamer = Progress()
        print(f"QWEN4_GENERATE {purpose} input_tokens={tokens}", flush=True)
        try:
            constraint = None
            generation_args = {}
            if output_schema is not None:
                from .structured_generation import JsonSchemaDecoder
                if self._schema_decoder is None:
                    self._schema_decoder = JsonSchemaDecoder(self.processor.tokenizer,
                        self.model.get_output_embeddings().weight.shape[0], generation.eos_token_id)
                constraint, constraint_audit = self._schema_decoder.processor(output_schema, purpose=purpose)
                save_json(output / "structured_output.json", constraint_audit)
                generation_args["logits_processor"] = [
                    _AfterThinking(constraint, close_id, tokens) if thinking else constraint]
            with self.torch.inference_mode():
                generated = self.model.generate(**inputs.to("cuda:0"), generation_config=generation,
                                                streamer=streamer, **generation_args)
            ids = generated[0, tokens:].cpu().tolist()
            raw = self.processor.tokenizer.decode(ids, skip_special_tokens=False)
            answer_ids = ids
            metadata = {}
            if thinking:
                if close_id not in ids:
                    raise ValueError("Planner did not terminate thinking before the generation limit or EOS")
                boundary = ids.index(close_id)
                metadata = {"thinking_tokens": boundary, "thinking_closed": True}
                answer_ids = ids[boundary + 1:]
            clean = self.processor.tokenizer.decode(answer_ids, skip_special_tokens=True)
            eos = generation.eos_token_id
            eos = [eos] if isinstance(eos, int) else eos
            complete = bool(ids and ids[-1] in eos)
            save_json(output / "response.json", {"raw_response": raw, "content": clean,
                "output_token_ids": ids, "complete": complete, **metadata, "elapsed_seconds": time.monotonic()-started})
            if not complete:
                raise ValueError("Model response was truncated or did not stop normally")
            if constraint is not None:
                constraint_audit["grammar_terminated"] = self._schema_decoder.finish(constraint, ids[-1])
                save_json(output / "structured_output.json", constraint_audit)
            return parse_object(clean)
        except Exception as error:
            save_json(output / "error.json", {"error": repr(error), "traceback": traceback.format_exc(),
                                              "partial_token_ids": streamer.ids})
            raise
        finally:
            self.usage["output_tokens"] += len(streamer.ids)
            self.usage["backend_elapsed_seconds"] += time.monotonic()-started
            self.torch.cuda.empty_cache()

    def close(self):
        self.model = None
        gc.collect()
        self.torch.cuda.empty_cache()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
