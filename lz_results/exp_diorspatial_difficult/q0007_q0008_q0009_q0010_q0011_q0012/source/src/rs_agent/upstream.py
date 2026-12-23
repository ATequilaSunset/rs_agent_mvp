"""Three acquisition opportunities plus one read-only evidence check.

This module returns object facts, not a spatial graph or a question answer.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import time

from .extraction import APPEARANCE, EXTERNAL_TOOLS, ExtractionState, category_name, normalize_requirements, validate_extractions
from .spatial_graph import SHAPE_VALUES
from .semantic_categories import coarse_tool_category, vehicle_category_policy
from .trace import save_json, sha256
from .task_evidence import question_evidence_policy, validate_task_requirements
from .structured_generation import planner_decision_policy


class DecisionValidationError(ValueError):
    """A rejected decision with a stable diagnostic code, not a graph field."""
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _error_code(error, stage):
    if isinstance(error, DecisionValidationError):
        return error.code
    if isinstance(error, json.JSONDecodeError):
        return "invalid_json"
    message = str(error).lower()
    if "out of memory" in message:
        return "cuda_oom"
    if "context exceeds budget" in message:
        return "context_overflow"
    if "response was truncated or did not stop normally" in message:
        return "generation_truncated"
    return stage + "_failed"


def build_context(sample, state, capabilities, used, history):
    keys = {"backend", "task", "supported_categories", "open_vocabulary", "vocabulary_mode", "parameters",
            "required_arguments", "allowed_arguments", "parameter_constraints", "fixed_parameters",
            "provided_attributes", "requires_tools", "box_prompt_binding", "coverage_note",
            "category_semantics", "coarse_category_adapters", "query_category_adapters"}
    context = {"request": {k: sample[k] for k in ("sample_id", "question")},
            "category_policy": vehicle_category_policy(),
            "requirements": copy.deepcopy(state.requirements), "extraction_results": state.context(),
            "task_evidence_policy": copy.deepcopy(state.task_policy),
            "missing_evidence": state.missing(), "tools": {name: {k: copy.deepcopy(v) for k, v in cap.items() if k in keys}
                                                            for name, cap in capabilities.items()},
            "budget": {"used": used, "remaining": max(0, 3-used), "read_only": used >= 3},
            "self_perception": {"modes": ["attributes", "detect"], "mode_capabilities": {
                "detect": {"input": "whole original image; no existing object IDs or crops required",
                           "provided_attributes": ["category", "bbox", "center"],
                           "center_source": "executor computes center from the observed bbox",
                           "categories": "declared required or question-policy optional categories; not limited to tool vocabularies",
                           "tool_priority": "Outside HBB vocabulary: direct detect allowed. HBB-supported categories: valid HBB attempt required first",
                           "scope": "all visible candidates of missing categories; no answer filters or measured masks/axes"},
                "attributes": {"input": "existing object IDs; executor-bound crops",
                               "provided_attributes": sorted(APPEARANCE),
                               "shape_values": sorted(SHAPE_VALUES), "unknown_value": None,
                               "scope": "only question-required missing intrinsic appearance attributes"}}},
            "history": copy.deepcopy(history),
            "contract": "Object facts only; preserve all candidates; no final answer or pairwise relations"}
    context["decision_policy"] = planner_decision_policy(context)
    return context


def check_decision(decision, state, *, read_only=False):
    if not isinstance(decision, dict):
        raise ValueError("Decision must be an object")
    required = {"requirements", "action", "reason", "evidence_sufficient"}
    allowed = required | {"name", "arguments", "missing_evidence"}
    if not required <= set(decision) or set(decision) - allowed:
        raise ValueError("Decision needs requirements/action/reason/evidence_sufficient; no answer fields")
    if type(decision["evidence_sufficient"]) is not bool or not isinstance(decision["reason"], str) or not decision["reason"].strip():
        raise ValueError("Decision needs a boolean evidence assessment and short reason")
    if decision["action"] == "finish" and not decision["evidence_sufficient"]:
        if "arguments" in decision or "name" in decision:
            raise ValueError("finish cannot supply tool arguments or new facts")
        if not read_only:
            raise DecisionValidationError("premature_finish",
                "Evidence incomplete: continue acquisition before the budget is exhausted")
        if not isinstance(decision["requirements"], list):
            raise ValueError("Failure termination still requires an unchanged requirements list")
        incoming = normalize_requirements(decision["requirements"]) if decision["requirements"] else []
        if incoming != state.requirements:
            raise ValueError("Read-only failure cannot modify requirements")
        validate_extractions(state.export(), policy=state.policy)
        return "finish_failed"
    if decision["requirements"] == []:
        raise DecisionValidationError("empty_requirements", "requirements must be a nonempty list")
    incoming = normalize_requirements(decision["requirements"])
    validate_task_requirements(incoming, state.task_policy)
    if read_only:
        if incoming != state.requirements:
            raise ValueError("Read-only check cannot modify requirements")
    else:
        state.set_requirements(incoming)
    action = decision["action"]
    if action not in {"call_tool", "perceive", "finish"}:
        raise ValueError("Unknown action")
    if action == "finish":
        if not decision["evidence_sufficient"] or decision.get("arguments") or decision.get("name"):
            raise ValueError("finish must only declare evidence sufficiency, not supply new facts")
        missing = state.missing()
        if missing:
            raise ValueError("finish rejected: " + str(missing))
        validate_extractions(state.export(), policy=state.policy)
    elif read_only:
        raise ValueError("Fourth acquisition action is forbidden")
    elif decision["evidence_sufficient"]:
        raise ValueError("Acquisition action cannot declare evidence complete")
    return action


def check_perception(arguments, state, capabilities):
    if not isinstance(arguments, dict):
        raise ValueError("perceive needs arguments")
    reason = arguments.get("fallback_reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("perceive needs fallback_reason")
    mode = arguments.get("mode")
    requested = {r["category"]: set(r["attributes"]) for r in state.requirements}
    if mode == "attributes":
        if set(arguments) != {"mode", "object_ids", "attributes", "fallback_reason"}:
            raise ValueError("Attribute perception accepts bound IDs and appearance names only")
        ids, attrs = arguments["object_ids"], arguments["attributes"]
        if (not isinstance(ids, list) or not ids or any(not isinstance(x, str) for x in ids)
                or len(set(ids)) != len(ids) or not isinstance(attrs, list) or not attrs
                or any(not isinstance(x, str) for x in attrs) or not set(attrs) <= APPEARANCE
                or len(set(attrs)) != len(attrs)):
            raise ValueError("Invalid appearance batch")
        for identifier in ids:
            obj = state.object(identifier)
            if not set(attrs) <= requested.get(obj["category"], set()):
                raise ValueError("Perception must address declared evidence requirements")
        for name, cap in capabilities.items():
            if name in EXTERNAL_TOOLS and set(attrs) & set(cap.get("provided_attributes", [])):
                raise ValueError("A tool provides this attribute; use the tool first")
    elif mode == "detect":
        if set(arguments) != {"mode", "categories", "fallback_reason"}:
            raise ValueError("Detection perception accepts categories only, not answer filters")
        from .lae_dino import hbb_parameters
        cats = [category_name(c) for c in hbb_parameters({"categories": arguments["categories"]})["categories"]]
        if not set(cats) <= set(requested) | set(state.task_policy.get("optional_categories", [])):
            raise ValueError("Undeclared detection category")
        hbb = capabilities.get("hbb_detect", {})
        for category in cats:
            if not state.zoom_view and any(o["category"] == category for o in state.objects):
                raise ValueError("Detection fallback is for missing categories; use attribute mode for existing objects")
            supported = (hbb.get("open_vocabulary") or category in hbb.get("supported_categories", [])
                         or hbb.get("query_category_adapters", {}).get(category) in hbb.get("supported_categories", []))
            tried = any(s["tool"] == "hbb_detect" and s["status"] in {"no_detections", "coarse_candidates"}
                        for s in state.searches.get(category, []))
            if supported and not tried:
                raise ValueError("HBB supports this category; a valid HBB attempt must precede VLM fallback")
    else:
        raise ValueError("perceive mode must be attributes or detect")


def run_upstream(sample, planner, registry, output_dir, *, policy=None, iou_threshold=.5, step_timeout_seconds=300):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    image = Path(sample["image"]).resolve(strict=True)
    from PIL import Image
    with Image.open(image) as im:
        size = {"width": im.width, "height": im.height}
    if sample.get("image_size", size) != size:
        raise ValueError("Sample size disagrees with image")
    state = ExtractionState({"path": str(image), "sha256": sha256(image), **size}, policy=policy, iou_threshold=iou_threshold)
    state.task_policy = question_evidence_policy(sample["question"])
    state.zoom_enabled = getattr(planner, "zoom_enabled", False)
    zoom_limit = 2 if state.zoom_enabled else 0
    if hasattr(planner, "start_sample"):
        planner.start_sample()
    capabilities = registry.capabilities()
    capabilities = copy.deepcopy(capabilities)
    if state.zoom_enabled:
        capabilities["zoom_in"] = {"task": "crop original image, auto resize",
            "allowed_arguments": ["mode","roi","object_id","padding_ratio"],
            "parameter_constraints": {"region": "roi [left,top,right,bottom] in original image 0..1000",
                                      "object": "object_id and optional padding_ratio per side in [0,2]"}}
    supplied = {"hbb_detect": ["category", "bbox", "center"],
                "obb_detect": ["category", "bbox", "center", "axis_orientation_deg", "axis_length_px"],
                "segment_objects": ["category", "bbox", "center", "mask", "area_px2"]}
    for name, cap in capabilities.items():
        cap.setdefault("provided_attributes", supplied.get(name, []))
    history, decisions, used = [], [], 0
    counters = {"acquisition_slots_used": 0, "action_attempts": 0, "actions_executed": 0,
                "main_decision_requests": 0, "vision_generation_requests": 0, "external_tool_calls": 0,
                "processed_images": 0, "input_tokens": 0, "output_tokens": 0}
    status, failure = "failed", None
    started = time.monotonic()
    save_json(output / "request.json", {**sample, "image": state.image})
    save_json(output / "category_policy.json", vehicle_category_policy())
    save_json(output / "tool_capabilities.json", capabilities)
    from .agent import time_limit
    if state.zoom_enabled:
        counters["zoom_slots_used"] = 0
    for index in range(4 + zoom_limit):
        read_only = used >= 3
        folder = output / f"round_{index+1:02d}"
        folder.mkdir()
        context = build_context(sample, state, capabilities, used, history)
        if state.zoom_enabled:
            remaining = zoom_limit - counters["zoom_slots_used"]
            context["budget"]["zoom_remaining"] = remaining
            context["zoom_allowed"] = remaining > 0 and not read_only and not (
                history and history[-1].get("zoom_slot_consumed"))
            if not context["zoom_allowed"]:
                context["tools"].pop("zoom_in")
            if state.zoom_view:
                context["zoom_view"] = state.zoom_view
                context["tools"].pop("segment_objects", None)
                context["self_perception"]["mode_capabilities"]["detect"]["input"] = "current zoom crop"
        save_json(folder / "context.json", context)
        entry = {"round": index+1, "read_only": read_only}
        stage = "decision_generation"
        try:
            if sha256(image) != state.image["sha256"]:
                raise RuntimeError("Image changed during execution")
            counters["main_decision_requests"] += 1
            counters["processed_images"] += 1 + int(bool(state.zoom_view))
            with time_limit(step_timeout_seconds):
                decision = planner.decide(context, folder / "decision")
            entry["decision"] = copy.deepcopy(decision)
            stage = "decision_validation"
            action = check_decision(decision, state, read_only=read_only)
            entry["normalized_requirements"] = copy.deepcopy(state.requirements)
            if action in {"finish", "finish_failed"}:
                status = "completed" if action == "finish" else "failed"
                if action == "finish":
                    entry["finish_accepted"] = True
                else:
                    failure = "budget_exhausted_with_incomplete_evidence"
                    entry["failed_finish_accepted"] = True
                    entry["termination_reason"] = failure
                decisions.append(entry)
                save_json(folder / "audit.json", entry)
                break
            zoom = action == "call_tool" and decision.get("name") == "zoom_in"
            if zoom:
                if not context.get("zoom_allowed"):
                    raise ValueError("ZoomIn unavailable or consecutive")
                counters["zoom_slots_used"] += 1
                entry["zoom_slot_consumed"] = True
            else:
                used += 1
                counters["action_attempts"] += 1
                entry["slot_consumed"] = True
            arguments = decision.get("arguments")
            with time_limit(step_timeout_seconds):
                if zoom:
                    from .zoom import zoom_in
                    stage = "zoom_in"
                    view = zoom_in(state, arguments, folder)
                    state.zoom_view = view
                    entry["view"] = view
                elif action == "call_tool":
                    stage = "tool_execution"
                    name = decision.get("name")
                    if name not in EXTERNAL_TOOLS or name not in capabilities or not isinstance(arguments, dict):
                        raise ValueError("Unknown tool or invalid arguments")
                    if state.zoom_view and name == "segment_objects":
                        raise ValueError("SAM3 requires original image HBB guidance")
                    source = state.zoom_view or state.image
                    observation, categories = _call_tool(name, arguments, Path(source["path"]), registry, state, folder, counters)
                    if state.zoom_view:
                        from .zoom import bind_local
                        bound = bind_local(observation, source, state.image, folder / "raw_tool_observation.json")
                    else:
                        bound = copy.deepcopy(observation)
                    bound.update(image_sha256=state.image["sha256"], image_size=size)
                    save_json(folder / "observation.json", bound)
                    state.ingest_detections(f"obs_{index+1:02d}", bound, folder / "observation.json", categories)
                else:
                    stage = "perception_validation"
                    check_perception(arguments, state, capabilities)
                    stage = "perception_execution"
                    counters["actions_executed"] += 1
                    entry["perception_results"] = planner.perceive(state, arguments, folder / "perception", counters)
            if sha256(image) != state.image["sha256"]:
                raise RuntimeError("Image changed during execution")
            entry["execution"] = "observed"
        except Exception as error:
            entry["error"] = f"{type(error).__name__}: {error}"
            entry["error_code"] = _error_code(error, stage)
            entry["error_stage"] = stage
            failure = entry["error"]
            if not read_only and not entry.get("slot_consumed") and not entry.get("zoom_slot_consumed"):
                used += 1
                entry["slot_consumed"] = True
            if isinstance(error, (MemoryError, RuntimeError)) and not isinstance(error, ValueError):
                # Real backend/runtime failures are not absence evidence.
                entry["fatal"] = True
        decisions.append(entry)
        history.append({k: copy.deepcopy(v) for k, v in entry.items() if k != "decision"} |
                       {"action": {k: copy.deepcopy(v) for k, v in entry.get("decision", {}).items()
                                   if k in {"action", "name", "arguments", "reason"}},
                        "audit_file": str(folder / "audit.json")})
        counters["acquisition_slots_used"] = used
        save_json(folder / "audit.json", entry)
        save_json(output / "extraction_results.partial.json", state.export())
        save_json(output / "trace.json", {"rounds": decisions, "counters": counters})
        print(f"UPSTREAM_ROUND {sample['sample_id']} {index+1} {entry.get('execution', entry.get('error'))}", flush=True)
        if read_only or entry.get("fatal"):
            break
    counters["acquisition_slots_used"] = used
    # Actual generation costs are recorded by the shared backend, not guessed from slots.
    if hasattr(planner, "usage"):
        counters.update(planner.usage())
    if status == "completed":
        validate_extractions(state.export(), policy=state.policy)
        save_json(output / "extraction_results.json", state.export())
    else:
        save_json(output / "extraction_results.partial.json", state.export())
    result = {"sample_id": sample["sample_id"], "status": status, "requirements": state.requirements,
              "category_policy": vehicle_category_policy(),
              "missing_evidence": state.missing(), "failure": None if status == "completed" else failure or "budget_exhausted",
              "counters": counters, "elapsed_seconds": round(time.monotonic()-started, 3),
              "objects": len(state.objects), "coverage": "unknown", "downstream_called": False}
    save_json(output / "trace.json", {"rounds": decisions, "counters": counters})
    save_json(output / "requirements.json", state.requirements)
    save_json(output / "status.json", result)
    return result, state.export()


def _call_tool(name, arguments, image, registry, state, folder, counters):
    from .lae_dino import hbb_parameters, resolve_hbb_query
    from .sam3_backend import resolve_planner_sam3_arguments
    required = {r["category"] for r in state.requirements}
    searchable = required | set(state.task_policy.get("optional_categories", []))
    if name == "hbb_detect":
        arguments = hbb_parameters(arguments)
        categories = arguments.get("categories", [])
        if not {category_name(c) for c in categories} <= searchable:
            raise ValueError("HBB categories must belong to declared requirements or question-policy optional categories")
    elif name == "segment_objects":
        if set(arguments) != {"categories"} or not isinstance(arguments["categories"], list):
            raise ValueError("SAM3 accepts only categories, never model-supplied boxes")
        latest = [x for x in state.observations.values() if x["source"] == "hbb_detect"]
        if not latest:
            raise ValueError("SAM3 requires an actual successful HBB observation")
        import json
        guidance = json.loads(Path(latest[-1]["path"]).read_text())
        resolved = resolve_planner_sam3_arguments(arguments, [guidance])
        categories = resolved["categories"]
        if not {category_name(c) for c in categories} <= searchable:
            raise ValueError("Undeclared SAM3 category")
        mask_categories = {r["category"] for r in state.requirements if set(r["attributes"]) & {"mask", "area_px2"}}
        if not {category_name(c) for c in categories} <= mask_categories:
            raise ValueError("SAM3 is reserved for categories with actual mask or area evidence requirements")
        # Registry validates and binds the same original HBB guidance again.
        arguments = {"categories": categories}
        save_json(folder / "resolved_arguments.json", resolved)
    elif name == "obb_detect" and registry.capabilities()[name].get("backend") == "openrsd":
        from .openrsd import obb_parameters
        arguments = obb_parameters(arguments, registry.capabilities()[name]["supported_categories"])
        categories = arguments["categories"]
        allowed = required | {coarse_tool_category(c) for c in required}
        if not set(categories) <= allowed:
            raise ValueError("OpenRSD OBB categories must match declared requirements or an explicit coarse parent")
        adapted = {c: sorted(r for r in required if r != c and coarse_tool_category(r) == c)
                   for c in categories if c not in required}
        if adapted:
            save_json(folder / "category_resolution.json", {"requested_tool_categories": categories,
                "coarse_for_requirements": adapted, "observed_categories_retained": categories,
                "satisfies_subtype_requirements": False,
                "note": "Coarse source labels remain unchanged; no cross-label association or subtype inference"})
    else:
        categories = sorted((required | {coarse_tool_category(c) for c in required}) &
                            set(registry.capabilities()[name]["supported_categories"]))
        if not categories:
            raise ValueError("OBB tool cannot observe the requested categories")
    counters["external_tool_calls"] += 1
    counters["actions_executed"] += 1
    counters["processed_images"] += 1
    observation = registry.call(name, str(image), arguments, folder / "tool")
    save_json(folder / "raw_tool_observation.json", observation)
    if observation.get("status") != "ok":
        raise ValueError("Tool did not return a successful observation")
    source = state.zoom_view or state.image
    if observation.get("image_size") != {k: source[k] for k in ("width", "height")}:
        raise ValueError("Tool returned a different image size")
    if observation.get("image_sha256", source["sha256"]) != source["sha256"] or sha256(image) != source["sha256"]:
        raise ValueError("Tool returned a different image hash")
    if observation.get("image") and Path(observation["image"]).resolve() != image:
        raise ValueError("Tool returned a different image path")
    if name == "hbb_detect":
        resolution = resolve_hbb_query(arguments, registry.capabilities()[name]["fixed_parameters"]["categories"])
        if (observation.get("parameters") != resolution["resolved_parameters"]
                or observation.get("requested_parameters") != resolution["requested_parameters"]
                or observation.get("query_category_mapping") != resolution["query_category_mapping"]):
            raise ValueError("HBB query adaptation differs from the actual requested categories")
        categories = resolution["resolved_parameters"]["categories"]
        save_json(folder / "category_resolution.json", {**resolution,
            "observed_categories_retained": categories,
            "category_policy": vehicle_category_policy(),
            "note": "Fixed full vocabulary; car/truck/bus requirements normalize to vehicle; retain all real detections"})
    if name == "obb_detect":
        # Preserve every real candidate; legacy YOLO can also return unrequested classes.
        categories = sorted({d["category"] for d in observation["detections"]} | set(categories))
    return observation, categories
