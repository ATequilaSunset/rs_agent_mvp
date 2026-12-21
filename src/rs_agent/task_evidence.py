"""Upstream evidence requirements derived from explicit question intent.

These guards neither choose a tool action nor answer the question. They keep
measurement requirements and optional searches separate from positive evidence.
"""
from __future__ import annotations

import re

OCCUPANCY_VALUES = frozenset({"occupied", "unoccupied"})


def is_occupancy_host(category):
    name = re.sub(r"[\s_-]+", "", category.casefold())
    return any(word in name for word in ("court", "pool", "pitch", "playground", "sportsfield", "stadium"))


def question_evidence_policy(question, *, partitioned_geometry=True):
    text = question.casefold()
    length = bool(re.search(r"\b(lengths?|longest|shortest|longer|shorter|wingspan)\b|长度|最长|最短|翼展", text))
    host = bool(re.search(r"\b(courts?|pools?|pitches|pitch|playgrounds?|stadiums?)\b|球场|泳池|游泳池", text))
    use = bool(re.search(r"\b(occupied|occupancy|unoccupied|in use|being used|anyone|anybody|empty)\b|有人|占用|使用中", text))
    # A question asking for a person count still needs person evidence.
    count_people = bool(re.search(r"\b(how many|number of|count)\b.{0,50}\b(people|persons?|players?|swimmers?)\b|多少人|人数", text))
    occupancy = host and use and not count_people
    result = {"object_length_measurement": length, "host_occupancy": occupancy,
            "optional_categories": ["person"] if occupancy else [],
            "occupancy_values": sorted(OCCUPANCY_VALUES) if occupancy else [],
            "contract": ("Length requires OBB-derived axis_length_px; host occupancy requires a visible_condition "
                         "for every host candidate. Optional person search is not a positive-detection requirement; "
                         "empty person detections do not establish unoccupied.")}
    if not partitioned_geometry:
        return result

    from .query_graph import QueryGraphError, parse_query
    from .spatial_operators import operator_for_query

    # Only apply hard modality requirements to explicit, recognized semantics.
    # Free-form questions still use the planner's stated evidence requirements.
    result["object_length_measurement"] = bool(re.search(
        r"\b(lengths?|wingspan|(?:longest|longer|shorter|shortest)(?!\s+(?:center(?:-to-center)?\s+)?(?:distance|gap)))\b|长度|翼展|(?<!距离)(?<!间距)(?:最长|最短)(?!的?(?:中心(?:点)?(?:间)?距离|距离|间距))", text))
    spec = operator_for_query(question)
    operation = spec.get("operation") if spec else None
    required_masks = []
    if operation in {"area_extreme", "extrema_distance"}:
        required_masks = [spec["cat"]]
    elif operation == "region_count":
        required_masks = [spec["region"]] + ([spec["cat"]] if spec["membership"] == "surface_coverage" else [])
    if required_masks:
        result["mask_evidence_required_categories"] = required_masks
    elif operation in {"dense_group", "class_count", "horizontal_count", "position_category", "berth_count", "berth_rank"}:
        result["mask_evidence_forbidden"] = True
    elif re.search(r"面积|平方像素|覆盖率|占用率|交叠|重叠|包含|完整位于|完全位于|不相交|相交|横跨|\b(?:mask\s+area|area\s+(?:of|difference|comparison|in\s+pixels)|(?:largest|smallest|greater|less)\s+area|square\s+pixels?|iou|overlap|intersection|inside|contains|coverage)\b", text):
        result["mask_evidence_required"] = True
    else:
        try:
            parse_query(question)
        except QueryGraphError:
            pass
        else:
            result["mask_evidence_forbidden"] = True
    return result


def validate_task_requirements(requirements, policy):
    mask_categories = {req["category"] for req in requirements if set(req["attributes"]) & {"mask", "area_px2"}}
    if policy.get("mask_evidence_forbidden") and mask_categories:
        raise ValueError("This position, center-distance, axis or non-mask counting task uses HBB/OBB and does not require masks")
    if not set(policy.get("mask_evidence_required_categories", [])) <= mask_categories:
        raise ValueError("The area or mask-region task requires real masks for the specified candidate categories")
    if policy.get("mask_evidence_required") and not mask_categories:
        raise ValueError("An explicitly requested mask/area calculation requires actual mask evidence")
    if policy.get("object_length_measurement") and not any(
            "axis_length_px" in req["attributes"] for req in requirements):
        raise ValueError("Object length requires axis_length_px from actual OBB; HBB extents cannot complete length evidence")
    if policy.get("host_occupancy"):
        if any(req["category"] == "person" for req in requirements):
            raise ValueError("Host occupancy uses per-host visible_condition; person is optional and must not be a required category")
        hosts = [req for req in requirements if is_occupancy_host(req["category"])]
        if not hosts or any("visible_condition" not in req["attributes"] for req in hosts):
            raise ValueError("Host occupancy requires bbox and visible_condition for every requested court/pool host category")
