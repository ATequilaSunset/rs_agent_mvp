"""JSON constraints for existing upstream decisions and VLM detections.

This describes an acquisition payload, not a graph or an answer protocol.
Geometry, provenance and completeness still use the existing validators.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re


def planner_decision_policy(context):
    """Use executor state, never the model's reason, to expose legal finishes."""
    read_only = context["budget"]["read_only"]
    return {
        "requirements_status": "declared" if context["requirements"] else "uninitialized",
        "requirements_rule": "preserve_unchanged" if read_only else "declare_nonempty_or_extend_existing",
        "acquisition_allowed": not read_only,
        "successful_finish_allowed": bool(context["requirements"]) and not context["missing_evidence"],
        "failed_finish_allowed": read_only,
        "budget_authority": "Use budget.used/remaining/read_only exactly; reason cannot change the budget"}


def _nonempty_array(item):
    # XGrammar 0.1.18 ignores minItems. Its prefixItems grammar emits the first
    # item unconditionally. Keep minItems as well for standard schema validators.
    return {"type": "array", "minItems": 1, "prefixItems": [item], "items": item}


def _close_array_tail_lookaheads(grammar):
    """Preserve the closing bracket after a prefix-array's repeated items.

    XGrammar 0.1.18 infers an item follower consisting only of a nullable
    repetition rule. Include its actual closing bracket explicitly, as already
    done for the first prefix item. Leave all other rule bodies/assertions alone.
    This modifies a compiler representation, never a model response.
    """
    lines = grammar.splitlines()
    rules = {line.split(' ::= ', 1)[0]: line for line in lines}
    pattern = re.compile(r'^(\w+_items ::= .*) \(=\((\w+)\)\)$')
    output, fixed = [], 0
    for line in lines:
        match = pattern.fullmatch(line)
        if match and rules.get(match[2], '').endswith(' (=("]"))'):
            line = match[1] + ' (=(' + match[2] + ' "]"))'
            fixed += 1
        output.append(line)
    return '\n'.join(output), fixed


def planner_decision_schema(context):
    """Constrain action syntax; evidence and tool validators remain authoritative."""
    from .extraction import EXTERNAL_TOOLS, REQUIRED_ATTRIBUTES, appearance_attributes

    text = {"type": "string", "minLength": 1}
    names = _nonempty_array(text)
    requirements = _nonempty_array({
        "type": "object", "properties": {
            "category": text,
            "attributes": _nonempty_array({"type": "string", "enum": sorted(REQUIRED_ATTRIBUTES)})},
        "required": ["category", "attributes"], "additionalProperties": False})
    if context["budget"]["read_only"]:
        requirements = {"const": context["requirements"]}

    def branch(action, extra, *, sufficient=False, requirement_schema=None):
        properties = {"requirements": requirements if requirement_schema is None else requirement_schema,
                      "action": {"const": action}, **extra,
                      "evidence_sufficient": {"type": "boolean"} if sufficient is None else {"const": sufficient},
                      "reason": text}
        return {"type": "object", "properties": {**properties, "missing_evidence": {}},
                "required": list(properties), "additionalProperties": False}

    policy = planner_decision_policy(context)
    branches = []
    if policy["failed_finish_allowed"]:
        # Even with complete declared evidence the model may report a coverage
        # concern. A read-only failure must never be forced into success.
        branches.append(branch("finish", {}, sufficient=None if policy["successful_finish_allowed"] else False))
    elif policy["successful_finish_allowed"]:
        # Additional requirements need acquisition, not a finish that rewrites
        # the requirements on which this completeness assessment was based.
        branches.append(branch("finish", {}, sufficient=True,
                               requirement_schema={"const": context["requirements"]}))
    if policy["acquisition_allowed"]:
        if context.get("zoom_allowed"):
            def zoom_branch(properties):
                return branch("call_tool", {"name": {"const": "zoom_in"}, "arguments": {
                    "type": "object", "properties": properties, "additionalProperties": False,
                    "required": [k for k in properties if k != "padding_ratio"]}})
            coord = {"type": "integer", "minimum": 0, "maximum": 1000}
            branches.append(zoom_branch({"mode": {"const": "region"}, "roi": {
                "type": "array", "prefixItems": [coord]*4, "items": False}}))
            ids = [obj["id"] for obj in context["extraction_results"]["objects"]]
            if ids:
                branches.append(zoom_branch({"mode": {"const": "object"},
                    "object_id": {"type": "string", "enum": ids}, "padding_ratio": {"type": "number"}}))
        for name, capability in context["tools"].items():
            if name == "segment_objects" and context.get("zoom_view"):
                continue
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
                argument_types["categories"] = _nonempty_array(
                    {"type": "string", "enum": capability["supported_categories"]})
            arguments = {"type": "object", "properties": {k: argument_types[k] for k in allowed},
                         "required": capability.get("required_arguments", []), "additionalProperties": False}
            branches.append(branch("call_tool", {"name": {"const": name}, "arguments": arguments}))
        detection = {"mode": {"const": "detect"}, "categories": names, "fallback_reason": text}
        branches.append(branch("perceive", {"arguments": {"type": "object", "properties": detection,
            "required": list(detection), "additionalProperties": False}}))
        # The grammar is compiled before the model can extend requirements.
        # Offer eligible attributes on existing target IDs here. check_perception
        # binds them to the updated requirements of this same decision.
        requested = {r["category"] for r in context["requirements"]}
        provided = {attr for name, tool in context["tools"].items() if name in EXTERNAL_TOOLS
                    for attr in tool.get("provided_attributes", [])}
        groups = {}
        for obj in context["extraction_results"]["objects"]:
            if obj["category"] not in requested:
                continue
            eligible = appearance_attributes(obj["category"]) - provided
            missing = tuple(sorted(a for a in eligible
                                   if obj["attribute_status"].get(a) not in {"available", "conflict"}))
            if missing:
                groups.setdefault(missing, []).append(obj["id"])
        for attributes, identifiers in sorted(groups.items()):
            properties = {"mode": {"const": "attributes"},
                "object_ids": _nonempty_array({"type": "string", "enum": identifiers}),
                "attributes": _nonempty_array({"type": "string", "enum": list(attributes)}),
                "fallback_reason": text}
            branches.append(branch("perceive", {"arguments": {"type": "object", "properties": properties,
                "required": list(properties), "additionalProperties": False}}))
    return {"anyOf": branches}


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
        self.compilation_audits = {}
        self.audit = {"engine": "xgrammar", "version": importlib.metadata.version("xgrammar"),
                      "tokenizer_hook": "init_xgrammar", "vocab_size": info.vocab_size,
                      "stop_token_ids": list(stop_ids), "model_eos_token_ids": eos_ids}

    def processor(self, schema, *, purpose):
        import xgrammar as xgr
        from xgrammar.contrib.hf import LogitsProcessor

        encoded = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        schema_hash = hashlib.sha256(encoded.encode()).hexdigest()
        key = (purpose, schema_hash)
        if key not in self.compiled:
            if purpose == "decision" and self.audit["version"] == "0.1.18":
                # Retain the schema grammar and fix only the prefix-array
                # nullable-tail follower that caused the real q0002 regression.
                grammar = xgr.Grammar.from_json_schema(
                    schema, any_whitespace=False, separators=(",", ":"), strict_mode=True)
                body, count = _close_array_tail_lookaheads(str(grammar))
                corrected = xgr.Grammar.from_ebnf(body)
                normalized = str(corrected)
                self.compiled[key] = self.compiler.compile_grammar(corrected)
                self.compilation_audits[key] = {
                    "lookahead_optimization": "array_closing_bracket_preserved_xgrammar_0.1.18",
                    "array_tail_lookaheads_corrected": count,
                    "compiled_grammar_sha256": hashlib.sha256(normalized.encode()).hexdigest()}
            else:
                self.compiled[key] = self.compiler.compile_json_schema(
                    schema, any_whitespace=False, separators=(",", ":"), strict_mode=True)
                self.compilation_audits[key] = {"lookahead_optimization": "library_default"}
        return LogitsProcessor(self.compiled[key]), {**self.audit, **self.compilation_audits[key],
            "schema_sha256": schema_hash, "purpose": purpose,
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
