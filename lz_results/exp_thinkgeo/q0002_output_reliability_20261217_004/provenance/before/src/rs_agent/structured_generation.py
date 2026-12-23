"""JSON constraints for existing upstream decisions and VLM detections.

This describes an acquisition payload, not a graph or an answer protocol.
Geometry, provenance and completeness still use the existing validators.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json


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


def _without_lookahead_annotations(grammar):
    """Keep schema rule bodies, bypass 0.1.18's recursive-array lookahead path.

    These automatically derived annotations optimize token matching; the full
    JSON structure, enums, bounds and required fields remain in the rule bodies.
    This operates on the compiler's grammar, never on a model response.
    """
    output, removed, i = [], 0, 0
    quote = None
    while i < len(grammar):
        ch = grammar[i]
        if quote:
            output.append(ch)
            if ch == "\\" and i + 1 < len(grammar):
                i += 1
                output.append(grammar[i])
            elif ch == quote:
                quote = None
        elif ch in {'"', '['}:
            quote = ']' if ch == '[' else '"'
            output.append(ch)
        elif grammar.startswith("(=", i):
            depth, i = 1, i + 2
            inner_quote = None
            while i < len(grammar) and depth:
                ch = grammar[i]
                if inner_quote:
                    if ch == "\\":
                        i += 1
                    elif ch == inner_quote:
                        inner_quote = None
                elif ch in {'"', '['}:
                    inner_quote = ']' if ch == '[' else '"'
                elif ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                i += 1
            if depth:
                raise ValueError("Unterminated compiler lookahead annotation")
            removed += 1
            continue
        else:
            output.append(ch)
        i += 1
    return ''.join(output), removed


def planner_decision_schema(context):
    """Constrain action syntax; evidence and tool validators remain authoritative."""
    from .extraction import APPEARANCE, EXTERNAL_TOOLS, REQUIRED_ATTRIBUTES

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
                argument_types["categories"] = _nonempty_array(
                    {"type": "string", "enum": capability["supported_categories"]})
            arguments = {"type": "object", "properties": {k: argument_types[k] for k in allowed},
                         "required": capability.get("required_arguments", []), "additionalProperties": False}
            branches.append(branch("call_tool", {"name": {"const": name}, "arguments": arguments}))
        detection = {"mode": {"const": "detect"}, "categories": names, "fallback_reason": text}
        branches.append(branch("perceive", {"arguments": {"type": "object", "properties": detection,
            "required": list(detection), "additionalProperties": False}}))
        # Only expose missing appearance fields declared for these actual objects.
        # A missing axis cannot make an unrelated color action available.
        requested = {r["category"]: set(r["attributes"]) for r in context["requirements"]}
        groups = {}
        for obj in context["extraction_results"]["objects"]:
            missing = tuple(sorted(a for a in requested.get(obj["category"], set()) & APPEARANCE
                                   if obj["attribute_status"].get(a) != "available"))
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
                # The real q0002 regression looped inside prefixItems + items
                # arrays. Compile the same schema bodies without the library's
                # derived lookahead assertions; retain normal Python validators.
                grammar = xgr.Grammar.from_json_schema(
                    schema, any_whitespace=False, separators=(",", ":"), strict_mode=True)
                body, count = _without_lookahead_annotations(str(grammar))
                # FromEBNF infers annotations again when none are supplied.
                # Explicit epsilon assertions are always true and suppress that
                # inference without relaxing any JSON/schema rule body.
                explicit = '\n'.join(line + ' (=(""))' for line in body.splitlines())
                neutral = xgr.Grammar.from_ebnf(explicit)
                normalized = str(neutral)
                rules = normalized.splitlines()
                if not rules or any(not line.endswith(' (=())') for line in rules):
                    raise RuntimeError("Decision grammar unexpectedly restored inferred lookahead assertions")
                self.compiled[key] = self.compiler.compile_grammar(neutral)
                self.compilation_audits[key] = {
                    "lookahead_optimization": "explicit_empty_for_decisions_xgrammar_0.1.18",
                    "lookahead_annotations_removed": count, "explicit_empty_lookahead_rules": len(rules),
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
