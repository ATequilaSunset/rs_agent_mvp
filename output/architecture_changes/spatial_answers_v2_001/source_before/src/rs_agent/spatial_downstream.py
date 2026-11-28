"""Full-graph preparation and post-inference checks for axis pair questions.

No candidate or reference-role projection happens before the LLM. The initial
answer contract covers parallel/perpendicular judgements about two objects of
one category. Other question families can add their own output/check contracts.
"""
from __future__ import annotations

import copy
import json
import math

from .spatial_graph import SCHEMA_VERSION, number, validate_spatial_graph


def _feedback(code, message, **details):
    item = {"stage": "spatial_evidence", "code": code, "message": message}
    if details:
        item["details"] = details
    return item


def prepare_full_graph(query, graph):
    result = {"status": "invalid_input", "query": query, "TEXT_star": None,
              "bindings": None, "schema_version": SCHEMA_VERSION, "feedback": [],
              "audit": {"projection": "none", "attribute_filtering": "none", "graph_unchanged": False}}
    try:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Question must be a nonempty string")
        validate_spatial_graph(graph)
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        result["feedback"].append(_feedback("invalid_spatial_graph", str(error)))
        return result
    result.update(status="ready", TEXT_star=copy.deepcopy(graph))
    result["audit"].update(graph_unchanged=True, input_node_count=len(graph["E"]),
                           input_edge_count=len(graph["V"]), output_node_count=len(graph["E"]),
                           output_edge_count=len(graph["V"]))
    return result


def _category(name):
    from .graph_io import DIOR_CATEGORY_ZH
    from .categories import canonical_category
    for english, chinese in DIOR_CATEGORY_ZH.items():
        if name == chinese:
            return canonical_category(english)
    return canonical_category(name)


def pair_evidence(query, graph):
    """Post-inference evidence check, not a planner or model-answer substitute."""
    from .agent import question_categories
    lower = query.lower()
    relations = set()
    if "平行" in query or "parallel" in lower:
        relations.add("parallel")
    if "垂直" in query or "perpendicular" in lower:
        relations.add("perpendicular")
    categories = set(question_categories(query))
    # English questions may use the checkpoint's canonical category spelling.
    import re
    for node in graph["E"]:
        name = node["category"]
        if re.search(r"\b" + re.escape(name) + r"s?\b", lower):
            categories.add(_category(name))
    if len(relations) != 1 or len(categories) != 1:
        return {"status": "unsupported_query", "code": "axis_pair_contract_scope",
                "message": "当前新版答案协议支持同一类别的两个对象之间的平行或垂直判断。"}
    relation = next(iter(relations))
    category = next(iter(categories))
    objects = [n for n in graph["E"] if _category(n["category"]) == category]
    if len(objects) != 2:
        return {"status": "needs_evidence", "code": "pair_detection_count",
                "message": "证据不足：当前检测中该类别的对象数量不等于两件，不能确定题目所指的一对对象。",
                "details": {"category": category, "observed_count": len(objects), "required_count": 2}}
    if any(n["attributes"]["axis_status"] == "ambiguous" for n in objects):
        return {"status": "excluded_ambiguous_axis", "code": "ambiguous_long_axis",
                "message": "本题应剔除：参与比较的对象近正方形或长轴不明确。",
                "details": {"object_ids": [n["id"] for n in objects],
                            "min_axis_aspect_ratio": graph["metadata"]["policy"]["min_axis_aspect_ratio"]}}
    if any(n["attributes"]["axis_status"] != "valid" for n in objects):
        return {"status": "needs_evidence", "code": "axis_measurement_missing",
                "message": "证据不足：对象缺少可靠的 OBB 长轴测量。"}
    ids = {n["id"] for n in objects}
    angles = [e for e in graph["V"] if e["relation"] == "axis_angle_difference"
              and {e["source"], e["target"]} == ids]
    if len(angles) != 1:
        return {"status": "needs_evidence", "code": "pair_angle_missing",
                "message": "证据不足：完整图中缺少这两个对象的长轴夹角。"}
    return {"status": "available", "relation": relation, "objects": objects,
            "object_ids": ids, "angle": angles[0]["value"]}


def decode_spatial_response(response, prepared):
    from .downstream import _response_dict, _unique_fields, _reject_constant, _finite_json
    answer = {"status": "invalid_response", "target_ids": None, "raw_target_ids": None,
              "relation": None, "value": None, "object_ids": None, "angle_difference_deg": None,
              "objects": [], "reason": None, "raw_answer": None, "finish_reason": None,
              "strict_json_valid": False, "evidence_consistency": None, "checks": {}, "feedback": [],
              "observation_coverage_certified": False, "upstream_coverage": "unknown"}
    if prepared.get("status") != "ready":
        answer.update(status=prepared.get("status", "invalid_input"), feedback=copy.deepcopy(prepared.get("feedback", [])))
        return answer
    try:
        raw = _response_dict(response)
        choice = raw["choices"][0]
        answer["finish_reason"] = choice.get("finish_reason")
        parsed = json.loads(choice["message"].get("content"), object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
        answer["raw_answer"] = copy.deepcopy(parsed) if _finite_json(parsed) else None
        required = {"relation", "value", "object_ids", "angle_difference_deg", "reason"}
        if not isinstance(parsed, dict) or set(parsed) != required or not _finite_json(parsed):
            raise ValueError("Expected exactly relation/value/object_ids/angle_difference_deg/reason")
        if parsed["relation"] not in {"parallel", "perpendicular"}:
            raise ValueError("Unknown relation judgement")
        if parsed["value"] is not None and type(parsed["value"]) is not bool:
            raise ValueError("value must be boolean or null")
        if not isinstance(parsed["reason"], str) or not parsed["reason"].strip():
            raise ValueError("reason must be a nonempty string")
        ids = parsed["object_ids"]
        if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids) or len(ids) != len(set(ids)):
            raise ValueError("object_ids must be a list of unique strings")
        known = {n["id"] for n in prepared["TEXT_star"]["E"]}
        if not set(ids) <= known:
            raise ValueError("object_ids must exist in the current full graph")
        angle = parsed["angle_difference_deg"]
        if angle is not None and (not number(angle) or not 0 <= angle <= 90):
            raise ValueError("angle_difference_deg must be null or a finite angle in [0,90]")
        if parsed["value"] is not None and (len(ids) != 2 or angle is None):
            raise ValueError("A boolean judgement requires two objects and their angle")
        answer["strict_json_valid"] = True
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, RecursionError) as error:
        answer["feedback"].append(_feedback("invalid_final_JSON", "模型输出未通过新版答案协议校验。", error=str(error)))
        return answer
    if answer["finish_reason"] != "stop":
        answer["feedback"].append(_feedback("incomplete_generation", "模型生成未正常结束，保留原始响应供检查。"))
        return answer
    graph = prepared["TEXT_star"]
    evidence = pair_evidence(prepared["query"], graph)
    if evidence["status"] != "available":
        answer.update(status=evidence["status"], evidence_consistency="insufficient")
        answer["feedback"].append(_feedback(evidence["code"], evidence["message"], **evidence.get("details", {})))
        return answer
    if parsed["value"] is None:
        answer.update(status="abstained", reason=parsed["reason"])
        answer["feedback"].append(_feedback("model_abstained", "模型返回 null，未作判断。"))
        return answer
    policy = graph["metadata"]["policy"]
    expected = (evidence["angle"] <= policy["parallel_tolerance_deg"] if evidence["relation"] == "parallel"
                else 90 - evidence["angle"] <= policy["perpendicular_tolerance_deg"])
    checks = {"relation_matches_question": parsed["relation"] == evidence["relation"],
              "objects_match_evidence": set(ids) == evidence["object_ids"],
              "angle_matches_evidence": math.isclose(angle, evidence["angle"], abs_tol=0.05, rel_tol=0),
              "judgement_matches_policy": parsed["value"] is expected}
    answer["checks"] = checks
    if not all(checks.values()):
        answer.update(status="answer_conflict", evidence_consistency="conflicting")
        answer["feedback"].append(_feedback("axis_answer_conflict", "模型答案与图中证据或题目不一致；未替换或修正模型答案。", checks=checks))
        return answer
    by_id = {n["id"]: n for n in graph["E"]}
    answer.update(status="answered", evidence_consistency="consistent", relation=parsed["relation"],
                  value=parsed["value"], object_ids=copy.deepcopy(ids), angle_difference_deg=angle,
                  objects=[copy.deepcopy(by_id[i]) for i in ids], reason=parsed["reason"])
    return answer
