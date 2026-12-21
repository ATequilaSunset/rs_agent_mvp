"""Bind native answer claims to the question without supplying missing answers."""
from ..spatial_operators import OperatorEvidenceError, OperatorFacts, verify_bound_selection
from .locator import validate_binding

UNITS = {"area_px2": "pixel^2", "area_difference_px2": "pixel^2", "distance_px": "pixel", "distance_m": "meter"}


def _has_edge(evidence, a, relation, b, symmetric=False):
    return any(e.get("relation") == relation and
               ((e["source"], e["target"]) == (a, b) or symmetric and (e["source"], e["target"]) == (b, a))
               for e in evidence)


def _verify_witnesses(task, bindings, selection, evidence):
    for group, checks in zip(task.get("target_groups") or [task], selection["groups"]):
        for oid in checks["selected"]:
            for c in group.get("constraints", []):
                ref = bindings[c["role_id"]]
                if "dist_center_px" in c["relations"] and not _has_edge(evidence, oid, "dist_center_px", ref, True):
                    raise OperatorEvidenceError("Missing center distance citation for selected candidate and reference")
                if c.get("predicate") == "center_in_mask" and not _has_edge(evidence, oid, "center_in_mask", ref):
                    raise OperatorEvidenceError("Missing directed membership citation")
                if c.get("predicate") in {"parallel", "perpendicular"} and not _has_edge(evidence, oid, "axis_angle_difference", ref, True):
                    raise OperatorEvidenceError("Missing angle citation for selected pair")
                if (c.get("predicate") or "").startswith("mask_") and not _has_edge(evidence, oid, "intersection_area_px2", ref, True):
                    raise OperatorEvidenceError("Missing mask intersection citation")


def check_task(answer, prepared):
    task = prepared["task"]
    kind = task["answer_kind"]
    graph = prepared["TEXT_star"]
    facts = OperatorFacts(graph)
    expected = "number" if kind in UNITS else "boolean" if kind == "boolean" else "objects"
    if answer["answer_type"] != expected or (kind in UNITS and answer["unit"] != UNITS[kind]):
        raise ValueError("Answer type or unit does not match the question")
    operands = (answer.get("calculation") or {}).get("operand_ids", [])
    evidence = answer["evidence"]
    if task.get("candidate_pair_required"):
        ids = facts.candidates(task["target_category"])
        for flag in task.get("required_flags", []):
            if any(type(facts.attr(i, flag)) is not bool for i in ids):
                raise OperatorEvidenceError("Ambiguous visual attribute")
            ids = [i for i in ids if facts.attr(i, flag)]
        if len(ids) != 2:
            raise OperatorEvidenceError("Visual description does not identify exactly two objects")
        if set(ids) != set(operands):
            raise ValueError("Distance operands do not match the described pair")
        return {"pair_verified": True}
    roles = [r["role_id"] for r in task["roles"]]
    refs = answer["reference_ids"]
    bindings = prepared.get("bindings") or {}
    if roles:
        if not bindings:
            claimed = refs or (operands if kind in {"area_difference_px2", "area_px2"} else [])
            if len(claimed) != len(roles):
                raise OperatorEvidenceError("Provide each landmark in role order")
            status, bindings, audit = validate_binding(
                {"status": "found", "landmarks": dict(zip(roles, claimed))}, graph, task)
            if status in {"ambiguous", "insufficient_evidence"}:
                raise OperatorEvidenceError(audit["reason"])
            if status != "found":
                raise ValueError(audit["reason"])
        if refs and refs != [bindings[r] for r in roles]:
            raise ValueError("Answer references disagree with verified landmarks")
    audit = {"bindings": bindings}
    intent = task.get("semantic_intent") or {}
    if kind in {"area_px2", "area_difference_px2"}:
        a = bindings[intent.get("subject_role", "L1")]
        b = bindings[intent.get("reference_role", "L2")]
        subtract = kind == "area_difference_px2"
        if (answer["calculation"]["operation"] != ("subtract" if subtract else "intersection")
                or (operands != [a, b] if subtract else set(operands) != {a, b})):
            raise ValueError("Area operands or operation disagree with the question")
        return audit
    if kind == "boolean":
        a, b = bindings[intent["subject_role"]], bindings[intent["reference_role"]]
        relation = intent["relation"]
        edge = {"parallel": "axis_angle_difference", "mask_partial_overlap": "intersection_area_px2"}.get(relation, relation)
        if answer["relation"] != relation or not _has_edge(evidence, a, edge, b, edge != "bridge_spans_corridor"):
            raise ValueError("Boolean claim is about a different relation or pair")
        return audit
    selected = answer["answer"]
    if kind == "distance_px":
        ref = bindings[intent["reference_role"]]
        if ref not in operands:
            raise ValueError("Missing distance reference")
        selected = [i for i in operands if i != ref]
    if task.get("target_category") or task.get("target_groups"):
        selection = verify_bound_selection(graph, task, bindings, selected)
        if selection is None:
            raise OperatorEvidenceError("Cannot verify candidate coverage for this plan")
        _verify_witnesses(task, bindings, selection, evidence)
        audit["selection"] = selection
    if kind == "direction":
        if len(selected) != 1 or (intent.get("subject_role") and selected[0] != bindings[intent["subject_role"]]):
            raise ValueError("Wrong direction subject")
        x, y = facts.center(selected[0])
        rx, ry = facts.center(bindings[intent["reference_role"]])
        audit["direction"] = "_".join(d for d, present in (
            ("left", x < rx), ("right", x > rx), ("above", y < ry), ("below", y > ry)) if present)
    if kind == "count":
        audit["count"] = len(selected)
    return audit
