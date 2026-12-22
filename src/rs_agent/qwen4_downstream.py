"""Text-only spatial reasoning with a local, optionally borrowed Qwen4 instance."""
from __future__ import annotations

from contextlib import contextmanager
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = ROOT / "configs/react_extraction_ngram_sharded.yaml"
MODEL = "Qwen4-35B-A3B"
MODEL_PATH = "/data/Qwen4-35B-A3B"
PREFILL_CHUNK = 4096


def load_text_tokenizer(path, profile=DEFAULT_PROFILE):
    # The checkpoint imports xgrammar even for CPU-only budget checks. Reuse
    # the same local dependency path and HF cache as the multimodal processor.
    from .cli import load_config
    from .upstream_cli import configure_environment

    config = load_config(profile)
    if Path(config["upstream"]["backend"]["model_path"]).resolve() != Path(path).resolve():
        raise ValueError("Tokenizer path differs from the local Qwen4 profile")
    configure_environment(config)
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(str(path), local_files_only=True, trust_remote_code=True)


def text_ids(tokenizer, messages, thinking):
    """Use the checkpoint's token-level template for both budgeting and inference."""
    if any(not isinstance(message["content"], str) for message in messages):
        raise ValueError("Downstream Qwen4 accepts text messages only")
    return tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True, return_dict=False,
        enable_thinking=thinking, reasoning_effort="high" if thinking else "off",
    )


def split_completion(tokenizer, ids, thinking, eos):
    # The native template already supplied <think>, and also </think> when off.
    # Never search the decoded text: literal markup is ordinary user/model text.
    stopped = bool(ids) and ids[-1] in eos
    body = ids[:-1] if stopped else ids
    reason = None
    if thinking:
        close, = tokenizer.tokenize_segment("</think>", allow_special=True)
        if close not in body:
            return None, tokenizer.decode(body), "invalid" if stopped else "length"
        boundary = body.index(close)
        reason = tokenizer.decode(body[:boundary])
        body = body[boundary + 1:]
    return tokenizer.decode(body), reason, "stop" if stopped else "length"


class Qwen4TextClient:
    """A callable downstream client. The owner of backend controls its lifetime."""

    def __init__(self, backend, max_model_len):
        self.backend = backend
        self.tokenizer = backend.processor.tokenizer
        self.max_model_len = max_model_len
        self._grammar_compiler = None

    def _grammar_processor(self, schema, eos):
        import xgrammar as xgr

        if self._grammar_compiler is None:
            # Qwen4 exports the raw token bytes. The generic HF vocabulary
            # conversion would interpret its byte-escaped surface forms twice.
            info, stops = self.tokenizer.init_xgrammar()
            if set(stops) != set(eos):
                raise ValueError("Qwen4 grammar stop tokens disagree with generation config")
            self._grammar_compiler = xgr.GrammarCompiler(info)
        grammar = self._grammar_compiler.compile_json_schema(
            schema, any_whitespace=False, separators=(",", ":"))
        # The compiler caches grammars. A matcher must be fresh per request.
        return xgr.contrib.hf.LogitsProcessor(grammar)

    def __call__(self, request):
        if request["model"] != MODEL:
            raise ValueError(f"Expected the local {MODEL} model")
        extra = request["extra_body"]
        thinking = extra["chat_template_kwargs"]["enable_thinking"]
        prompt = text_ids(self.tokenizer, request["messages"], thinking)
        budget = request["max_tokens"]
        if len(prompt) + budget > self.max_model_len:
            raise ValueError("Full Qwen4 prompt and output budget exceed downstream context")

        torch = self.backend.torch
        model = self.backend.model
        generation = copy.deepcopy(model.generation_config)
        generation.max_new_tokens = budget
        # Bound the indexer's temporary score matrix without dropping graph edges.
        if len(prompt) > PREFILL_CHUNK:
            generation.prefill_chunk_size = PREFILL_CHUNK
        generation.do_sample = request["temperature"] > 0
        generation.temperature = request["temperature"] if generation.do_sample else 1.0
        generation.top_p = request["top_p"] if generation.do_sample else 1.0
        generation.top_k = extra["top_k"] if generation.do_sample else 0
        generation.min_p = extra["min_p"] if generation.do_sample else None
        eos = generation.eos_token_id
        eos = [eos] if isinstance(eos, int) else eos
        options, audit = {}, {}
        if "answer_schema" in extra:
            if thinking or "planning_schema" in extra:
                raise ValueError("Answer grammar requires a non-thinking answer request")
            # Answer order is mandatory. Never silently switch to prompt-only generation.
            options["logits_processor"] = [self._grammar_processor(extra["answer_schema"], eos)]
            audit["answer_decoder"] = "xgrammar"
        elif not thinking and "planning_schema" in extra:
            try:
                options["logits_processor"] = [self._grammar_processor(extra["planning_schema"], eos)]
                audit["planning_decoder"] = "xgrammar"
            except (ImportError, AttributeError, ValueError, RuntimeError, OSError) as exc:
                # Only setup may fall back. Never regenerate a failed response.
                audit.update(planning_decoder="prompt_only", grammar_error=str(exc))
        # No image, prior conversation or KV cache crosses the graph boundary.
        devices = range(torch.cuda.device_count()) if model.device.type == "cuda" else []
        with torch.inference_mode(), torch.random.fork_rng(devices=devices):
            torch.manual_seed(request["seed"])
            tokens = torch.tensor([prompt], dtype=torch.long, device=model.device)
            generated = model.generate(input_ids=tokens, attention_mask=torch.ones_like(tokens),
                                       generation_config=generation, logits_to_keep=1, **options)
            ids = generated[0, len(prompt):].tolist()
        content, reasoning, finish = split_completion(self.tokenizer, ids, thinking, eos)
        return {
            **audit,
            "model": MODEL,
            "choices": [{"finish_reason": finish, "message": {
                "role": "assistant", "content": content, "reasoning_content": reasoning}}],
            "usage": {"prompt_tokens": len(prompt), "completion_tokens": len(ids),
                      "total_tokens": len(prompt) + len(ids)},
            "prefill_chunk_size": getattr(generation, "prefill_chunk_size", None),
            "output_token_ids": ids,
        }


@contextmanager
def local_backend(config, runtime_dir):
    from .upstream_cli import configure_environment
    from .vlm_backend import Qwen4Backend

    configure_environment(config)
    with Qwen4Backend(config["upstream"]["backend"], runtime_dir) as backend:
        yield backend


@contextmanager
def standalone_client(profile, runtime_dir, max_model_len, tokenizer_path):
    """One backend per standalone run, shared across all records and roles."""
    from .cli import load_config

    config = load_config(profile)
    if Path(config["upstream"]["backend"]["model_path"]).resolve() != Path(tokenizer_path).resolve():
        raise ValueError("Downstream tokenizer must match the Qwen4 checkpoint in the profile")
    with local_backend(config, runtime_dir) as backend:
        yield Qwen4TextClient(backend, max_model_len)
