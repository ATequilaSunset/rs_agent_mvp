"""JSON constraints for existing upstream decisions and VLM detections.

This describes an acquisition payload, not a graph or an answer protocol.
Geometry, provenance and completeness still use the existing validators.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json


def planner_decision_schema(context):
    """Constrain action syntax; evidence and tool validators remain authoritative."""
    from .extraction import APPEARANCE, EXTERNAL_TOOLS, REQUIRED_ATTRIBUTES

    text = {"type": "string", "minLength": 1}
    names = {"type": "array", "items": text, "minItems": 1}
    requirements = {"type": "array", "minItems": 1, "items": {
        "type": "object", "properties": {
            "category": text,
            "attributes": {"type": "array", "minItems": 1,
                           "items": {"type": "string", "enum": sorted(REQUIRED_ATTRIBUTES)}}},
        "required": ["category", "attributes"], "additionalProperties": False}}
    if context["budget"]["read_only"]:
        requirements = {"const": context["requirements"]}

    def branch(action, extra):
        properties = {"requirements": requirements, "action": {"const": action}, **extra,
                      "evidence_sufficient": {"type": "boolean"} if action == "finish" else {"const": False},
                      "reason": text}
        return {"type": "object", "properties": {**properties, "missing_evidence": {}},
                "required": list(properties), "additionalProperties": False}

    branches = [branch("finish", {})]
    if not context["budget"]["read_only"]:
        for name, capability in context["tools"].items():
            if name not in EXTERNAL_TOOLS:
                continue
            argument_types = {
                "categories": names,
                "conf": {"type": "number", "minimum": 0, "maximum": 1},
                "max_det": {"type": "integer", "minimum": 1,
                            "maximum": 300 if capability.get("backend") in {"lae_dino", "openrsd"} else 1000},
                "imgsz": {"type": "integer", "minimum": 32, "maximum": 2048}}
            allowed = capability.get("allowed_arguments", [])
            if set(allowed) - set(argument_types):
                raise ValueError("Missing generation schema for tool arguments: " + name)
            # Cached OBB uses categories; full-vocabulary HBB exposes no category argument.
            if capability.get("backend") == "openrsd":
                argument_types["categories"] = {"type": "array", "minItems": 1,
                    "items": {"type": "string", "enum": capability["supported_categories"]}}
            arguments = {"type": "object", "properties": {k: argument_types[k] for k in allowed},
                         "required": capability.get("required_arguments", []), "additionalProperties": False}
            branches.append(branch("call_tool", {"name": {"const": name}, "arguments": arguments}))
        objects = context["extraction_results"]["objects"]
        refinement = context["self_perception"].get("vehicle_refinement", {})
        coarse_ids = {c["object_id"] for c in refinement.get("candidates", [])}
        attribute_ids = [o["id"] for o in objects if o["id"] not in coarse_ids]
        for mode in ("detect", "attributes", "refine_vehicle"):
            if mode == "attributes" and not attribute_ids:
                continue
            if mode == "refine_vehicle" and not refinement.get("pending_ids"):
                continue
            properties = {"mode": {"const": mode}}
            if mode == "detect":
                properties["categories"] = names
            elif mode == "refine_vehicle":
                properties.update(object_ids={"const": refinement["pending_ids"]},
                                  attributes={"const": refinement["attributes"]})
            else:
                properties.update(object_ids={"type": "array", "minItems": 1,
                    "items": {"type": "string", "enum": attribute_ids}}, attributes={"type": "array", "minItems": 1,
                    "items": {"type": "string", "enum": sorted(APPEARANCE)}})
            properties["fallback_reason"] = text
            arguments = {"type": "object", "properties": properties,
                         "required": list(properties), "additionalProperties": False}
            branches.append(branch("perceive", {"arguments": arguments}))
    # A false finish remains expressible: constraints must not fabricate sufficiency.
    return {"anyOf": branches}


def vehicle_refinement_schema(attributes):
    from .spatial_graph import SHAPE_VALUES
    values = {name: ({"enum": sorted(SHAPE_VALUES) + [None]} if name == "shape" else
                     {"anyOf": [{"type": "string", "minLength": 1, "maxLength": 160},
                                {"type": "null"}]}) for name in attributes}
    return {"type": "object", "properties": {
        "vehicle_type": {"type": "string", "enum": ["car", "truck", "bus", "other", "unknown"]},
        "attributes": {"type": "object", "properties": values, "required": list(values), "additionalProperties": False},
        "visual_evidence": {"type": "string", "minLength": 1}},
        "required": ["vehicle_type", "attributes", "visual_evidence"], "additionalProperties": False}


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

    def processor(self, schema, *, purpose):
        from xgrammar.contrib.hf import LogitsProcessor

        encoded = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        key = hashlib.sha256(encoded.encode()).hexdigest()
        if key not in self.compiled:
            self.compiled[key] = self.compiler.compile_json_schema(
                schema, any_whitespace=False, separators=(",", ":"), strict_mode=True)
        return LogitsProcessor(self.compiled[key]), {**self.audit, "schema_sha256": key, "purpose": purpose,
            "strict_mode": True, "semantic_validation": ("existing action/tool/evidence validators" if purpose == "decision"
                else "existing checked_bbox/category/provenance validators; no numeric repair"),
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
