"""JSON constraints for the existing upstream VLM detection response.

This describes an acquisition payload, not a graph or an answer protocol.
Geometry, provenance and completeness still use the existing validators.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json


def detection_response_schema(categories):
    if (not isinstance(categories, list) or not categories
            or any(not isinstance(c, str) or not c for c in categories)
            or len(set(categories)) != len(categories)):
        raise ValueError("Detection output schema requires unique requested categories")
    return {
        "type": "object",
        "properties": {
            "detections": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "bbox_1000": {"type": "array", "items": {"type": "number"},
                                  "minItems": 4, "maxItems": 4},
                    "category": {"type": "string", "enum": list(categories)}},
                "required": ["bbox_1000", "category"], "additionalProperties": False}},
            "visual_evidence": {"type": "string", "minLength": 1}},
        "required": ["detections", "visual_evidence"], "additionalProperties": False}


class JsonSchemaDecoder:
    """Cache grammars; create a fresh matcher for every actual generation."""
    def __init__(self, tokenizer, model_vocab_size, eos_token_ids):
        import xgrammar as xgr

        # This checkpoint's custom tokenizer provides raw tiktoken bytes.
        # Generic HF vocabulary conversion would misinterpret byte escapes.
        if not callable(getattr(tokenizer, "init_xgrammar", None)):
            raise ValueError("Qwen4 structured generation needs tokenizer.init_xgrammar")
        info, stop_ids = tokenizer.init_xgrammar()
        if info.vocab_size != model_vocab_size:
            raise ValueError("Qwen4 model and grammar vocabulary sizes disagree")
        eos_ids = [eos_token_ids] if isinstance(eos_token_ids, int) else list(eos_token_ids)
        if not set(stop_ids) <= set(eos_ids):
            raise ValueError("Grammar stop tokens must be model generation EOS tokens")
        self.compiler = xgr.GrammarCompiler(info, max_threads=4)
        self.compiled = {}
        self.audit = {"engine": "xgrammar", "version": importlib.metadata.version("xgrammar"),
                      "tokenizer_hook": "init_xgrammar", "vocab_size": info.vocab_size,
                      "stop_token_ids": list(stop_ids), "model_eos_token_ids": eos_ids}

    def processor(self, schema):
        from xgrammar.contrib.hf import LogitsProcessor

        encoded = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        key = hashlib.sha256(encoded.encode()).hexdigest()
        if key not in self.compiled:
            self.compiled[key] = self.compiler.compile_json_schema(
                schema, any_whitespace=False, separators=(",", ":"), strict_mode=True)
        return LogitsProcessor(self.compiled[key]), {**self.audit, "schema_sha256": key,
            "strict_mode": True, "coordinate_validation": "existing checked_bbox; no numeric repair",
            "post_generation_repair": False}

    @staticmethod
    def finish(processor, eos_id):
        # HF does not call a logits processor again after sampling the last EOS.
        # Complete that one transition in the current matcher for the audit.
        if not processor.matchers:
            raise RuntimeError("Structured decoding did not initialize its matcher")
        for matcher in processor.matchers:
            if not matcher.is_terminated() and not matcher.accept_token(eos_id):
                raise RuntimeError("Generated EOS did not complete the JSON grammar")
        if not all(m.is_terminated() for m in processor.matchers):
            raise RuntimeError("Structured generation stopped before completing the JSON grammar")
        return True
