"""Frozen q0345 visual diagnostics, using the unmodified local Qwen4 checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from unittest.mock import patch

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "3,6")
os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
os.environ.setdefault("HF_HOME", str(ROOT / ".cache/hf-exp7"))
os.environ.setdefault("HF_MODULES_CACHE", str(ROOT / ".cache/hf-exp7/modules"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", "8")
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.path.insert(0, str(EXP / "runtime/python_deps"))

import torch
from PIL import Image
from transformers import AutoConfig, AutoProcessor, Qwen4MoeForConditionalGeneration
from transformers.generation.streamers import BaseStreamer
from accelerate import init_empty_weights
from accelerate.utils import send_to_device


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               default=lambda item: sorted(item) if isinstance(item, set) else str(item)) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def placement(config):
    # Keep vision atomic. Balance decoder blocks without counting the large
    # CPU-resident n-gram lookup table against GPU memory.
    with init_empty_weights():
        skeleton = Qwen4MoeForConditionalGeneration(config)
    params = list(skeleton.named_parameters())
    ngram = [name.removesuffix(".weight") for name, _ in params if name.endswith("ngram_embedding.weight")]
    assert len(ngram) == 1
    ngram = ngram[0]
    count = config.text_config.num_hidden_layers
    sizes = [sum(p.numel() * 2 for name, p in params
                 if name.startswith(f"model.language_model.layers.{i}.") and not name.startswith(ngram + "."))
             for i in range(count)]
    overhead0 = sum(p.numel() * 2 for name, p in params
                    if name.startswith(("model.visual.", "model.language_model.embed_tokens.")))
    overhead1 = sum(p.numel() * 2 for name, p in params
                    if name.startswith(("lm_head.", "model.language_model.hyper_connection_mixer.")))
    num_gpus = torch.cuda.device_count()
    assert num_gpus in (2, 4)
    backbone_gpus = num_gpus - 1 if num_gpus == 4 else num_gpus
    def costs(cuts):
        boundaries = (0, *cuts, count)
        values = [sum(sizes[boundaries[i]:boundaries[i+1]]) for i in range(backbone_gpus)]
        values[0] += overhead0
        values[-1] += overhead1
        return values
    cuts = min(itertools.combinations(range(1, count), backbone_gpus-1), key=lambda cuts: max(costs(cuts)))
    last_device = f"cuda:{backbone_gpus-1}"
    result = {"model.visual": "cuda:0", "model.language_model.embed_tokens": "cuda:0",
              "model.language_model.rotary_emb": "cuda:0",
              "model.language_model.hyper_connection_mixer": last_device, "lm_head": last_device}
    result.update({f"model.language_model.layers.{i}": f"cuda:{sum(i >= cut for cut in cuts)}" for i in range(count)})
    result[ngram] = "cuda:3" if num_gpus == 4 else "cpu"
    ngram_gib = sum(p.numel() * 2 for name, p in params if name.startswith(ngram + ".")) / 2**30
    del skeleton, params
    return result, ngram, dict(split_layers=cuts, backbone_gpu_weight_gib=[x / 2**30 for x in costs(cuts)],
                              ngram_gib=ngram_gib, ngram_device=result[ngram])


class Progress(BaseStreamer):
    def __init__(self, output, case):
        self.output, self.case = output, case
        self.ids, self.prompt_seen = [], False
        self.start = time.monotonic()

    def put(self, value):
        if not self.prompt_seen:
            self.prompt_seen = True
            return
        self.ids.extend(value.cpu().reshape(-1).tolist())
        if len(self.ids) % 10 == 0:
            self.flush()

    def flush(self):
        record = dict(case=self.case, generated_tokens=len(self.ids),
                      elapsed_seconds=round(time.monotonic() - self.start, 2),
                      output_token_ids=self.ids)
        save(self.output / "progress.json", record)
        print(json.dumps({k: v for k, v in record.items() if k != "output_token_ids"}), flush=True)

    def end(self):
        self.flush()


DIRECT_PROMPT = (
    "Detect the plane with blue fuselage. Return one JSON object with keys "
    '"bbox_1000", "fuselage_color", and "visual_evidence". '
    "bbox_1000 must be [left, top, right, bottom] in coordinates normalized to "
    "0..1000 relative to the entire image, enclosing the whole selected airplane. "
    "Identify the color of the fuselage/body, distinguishing it from the wings, "
    "tail, shadows, and ground markings. If you cannot identify a matching airplane, "
    "set bbox_1000 to null. Do not invent an object."
)
CROP_PROMPT = (
    "Inspect the airplane nearest the center of this image. What is the color of "
    "its fuselage/body? Distinguish the fuselage from the wings, tail, shadows, "
    "and ground markings. Return one JSON object with keys "
    '"fuselage_color", "is_blue_fuselage", "confidence", and "visual_evidence". '
    "is_blue_fuselage must be true, false, or null if the body color is unclear. "
    'confidence must be "high", "medium", or "low". '
    "Describe only visible evidence; do not assume every airplane has the same color."
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="run_001")
    args = parser.parse_args()
    output = EXP / "vlm" / args.run_id
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, output / "runner.py")
    model_path = Path("/data/Qwen4-35B-A3B")
    manifest = json.loads((EXP / "inputs/manifest.json").read_text())
    cases = [("full_image", "inputs/original.jpg", DIRECT_PROMPT),
             ("gt_crop_diagnostic", manifest["gt_diagnostic"]["file"], CROP_PROMPT)]
    cases += [(x["object_id"], x["file"], CROP_PROMPT) for x in manifest["candidate_crops"]]
    protected = {str(p.relative_to(EXP)): sha(p) for p in
                 [EXP / "inputs/manifest.json", EXP / "hbb/graph.json", EXP / "hbb/observation.json"]}
    protected.update({p: sha(EXP / p) for _, p, _ in cases})
    runtime = dict(python=sys.executable, python_version=sys.version,
                   packages={n: importlib.metadata.version(n) for n in
                             ["torch", "torchvision", "transformers", "accelerate", "tokenizers", "huggingface-hub"]},
                   physical_gpus=os.environ["CUDA_VISIBLE_DEVICES"],
                   model_path=str(model_path), config_sha256=sha(model_path / "config.json"),
                   protected_input_sha256=protected,
                   backend="Transformers reference; no production Planner/graph/downstream changes",
                   attention="sdpa", use_kernels=False, dtype="bfloat16", generation=dict(do_sample=False, max_new_tokens=384),
                   thinking=False, crop_question_identical_for_gt_and_hbb=True)
    save(output / "runtime.json", runtime)
    torch.set_num_threads(8)
    torch.manual_seed(42)
    processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True, local_files_only=True)
    print("PROCESSOR_READY", type(processor).__name__, flush=True)
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=True, local_files_only=True)
    device_map, ngram_module, allocation = placement(config)
    runtime["planned_placement"] = allocation
    start = time.monotonic()
    print("MODEL_LOAD_START", flush=True)
    # Loading honors the parameter device map. Standard Accelerate dispatch
    # recursively moves the CPU n-gram embedding onto its parent's GPU while
    # attaching hooks, before the CPU child hook can take effect. Skip that
    # dispatch in this isolated process and attach input-only block hooks below.
    with patch("transformers.modeling_utils.accelerate_dispatch", lambda *a, **k: None):
        model, loading_info = Qwen4MoeForConditionalGeneration.from_pretrained(
            model_path, config=config, dtype=torch.bfloat16, attn_implementation="sdpa",
            device_map=device_map,
            local_files_only=True, output_loading_info=True, use_kernels=False,
        )
    model.hf_device_map = device_map
    def input_hook(device):
        def move(module, args, kwargs):
            # Cache entries are already created on their own layer's device.
            retained = {k: v for k, v in kwargs.items() if k in ("cache", "past_key_values")}
            moved = send_to_device({k: v for k, v in kwargs.items() if k not in retained}, device)
            return send_to_device(args, device), {**moved, **retained}
        return move
    for i, block in enumerate(model.model.language_model.layers):
        block.register_forward_pre_hook(input_hook(device_map[f"model.language_model.layers.{i}"]), with_kwargs=True)
    model.lm_head.register_forward_pre_hook(input_hook(device_map["lm_head"]), with_kwargs=True)
    model.model.language_model.hyper_connection_mixer.register_forward_pre_hook(
        input_hook(device_map["model.language_model.hyper_connection_mixer"]), with_kwargs=True)
    placements = []
    for name, parameter in model.named_parameters():
        key = max((key for key in device_map if name == key or name.startswith(key + ".")), key=len)
        if str(parameter.device) != device_map[key]:
            placements.append(dict(parameter=name, actual=str(parameter.device), expected=device_map[key]))
    if placements:
        save(output / "placement_errors.json", placements)
        raise RuntimeError("Parameters do not match explicit placement")
    embedding = model.get_submodule(ngram_module)
    assert str(embedding.weight.device) == device_map[ngram_module]
    runtime["dispatch"] = "Load-time parameter placement plus input-only decoder block hooks; automatic Accelerate dispatch skipped"
    runtime["ngram_placement"] = dict(module=ngram_module, device=str(embedding.weight.device),
                                     accelerator_weight_swap=False)
    model.eval()
    save(output / "loading_info.json", loading_info)
    runtime.update(load_seconds=round(time.monotonic() - start, 2),
                   device_map={k: str(v) for k, v in model.hf_device_map.items()})
    save(output / "runtime.json", runtime)
    if loading_info.get("missing_keys") or loading_info.get("mismatched_keys") or loading_info.get("error_msgs"):
        raise RuntimeError("Checkpoint load is incomplete; inspect loading_info.json")
    print("MODEL_READY", runtime["load_seconds"], json.dumps(runtime["device_map"]), flush=True)
    records = []
    for case, relative_path, prompt in cases:
        target = output / case
        target.mkdir()
        image = Image.open(EXP / relative_path).convert("RGB")
        messages = [{"role": "user", "content": [{"type": "image", "image": image},
                                                     {"type": "text", "text": prompt}]}]
        inputs = processor.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_dict=True,
            return_tensors="pt", enable_thinking=False, reasoning_effort="off",
        )
        request = dict(case=case, image_file=relative_path, image_sha256=sha(EXP / relative_path),
                       image_size=list(image.size), user_prompt=prompt,
                       rendered_prompt=processor.apply_chat_template(messages, tokenize=False,
                           add_generation_prompt=True, enable_thinking=False, reasoning_effort="off"),
                       input_token_ids=inputs["input_ids"].tolist(),
                       tensor_shapes={k: list(v.shape) for k, v in inputs.items() if hasattr(v, "shape")},
                       image_grid_thw=inputs["image_grid_thw"].tolist())
        save(target / "request.json", request)
        inputs = inputs.to("cuda:0")
        generation = model.generation_config.clone() if hasattr(model.generation_config, "clone") else None
        if generation is None:
            import copy
            generation = copy.deepcopy(model.generation_config)
        generation.do_sample = False
        generation.temperature, generation.top_p, generation.top_k = 1.0, 1.0, 0
        generation.max_new_tokens = 384
        streamer = Progress(target, case)
        print("INFERENCE_START", case, inputs["input_ids"].shape[1], flush=True)
        try:
            with torch.inference_mode():
                generated = model.generate(**inputs, generation_config=generation, streamer=streamer)
            ids = generated[0, inputs["input_ids"].shape[1]:].cpu().tolist()
            raw = processor.tokenizer.decode(ids, skip_special_tokens=False)
            clean = processor.tokenizer.decode(ids, skip_special_tokens=True)
            (target / "raw_response.txt").write_text(raw)
            record = dict(case=case, raw_response=raw, response_without_special_tokens=clean,
                          output_token_ids=ids, elapsed_seconds=round(time.monotonic() - streamer.start, 2),
                          output_tokens=len(ids), truncated=len(ids) >= generation.max_new_tokens,
                          input_image_sha256=request["image_sha256"], status="completed")
            save(target / "response.json", record)
            print("INFERENCE_COMPLETE", case, clean, flush=True)
        except Exception as error:
            streamer.flush()
            record = dict(case=case, status="error", error=repr(error), traceback=traceback.format_exc(),
                          partial_token_ids=streamer.ids)
            save(target / "error.json", record)
            print("INFERENCE_ERROR", case, record["traceback"], flush=True)
        records.append(record)
        save(output / "responses.json", records)
        del inputs
        torch.cuda.empty_cache()
    changed = [p for p, digest in protected.items() if sha(EXP / p) != digest]
    save(output / "input_integrity.json", dict(passed=not changed, changed=changed))
    print("RUN_FINISHED", len(records), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
