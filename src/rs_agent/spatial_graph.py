"""Extensible OBB graph; geometry is measured, relation judgements are left to LLMs.

Image coordinates have x rightwards and y downwards. Axes are undirected,
modulo 180 degrees; a pair's axis angle is always in [0, 90]. No parallel or
perpendicular labels are emitted by this producer.
"""
from __future__ import annotations

import copy
import itertools
import json
import math

from .geometry import build_edges, fuse_observations

SCHEMA_VERSION = "spatial_v2"
DEFAULT_POLICY = {"min_axis_aspect_ratio": 1.5, "parallel_tolerance_deg": 10.0,
                  "perpendicular_tolerance_deg": 10.0}
SYSTEM_TEMPLATE = "根据原始问题和完整 spatial_v2 场景图推理；不得编造对象或测量值。"


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def policy_values(policy=None):
    result = {**DEFAULT_POLICY, **(policy or {})}
    if set(result) != set(DEFAULT_POLICY):
        raise ValueError("Unknown spatial policy key")
    if not number(result["min_axis_aspect_ratio"]) or result["min_axis_aspect_ratio"] <= 1:
        raise ValueError("min_axis_aspect_ratio must be finite and greater than 1")
    for name in ("parallel_tolerance_deg", "perpendicular_tolerance_deg"):
        if not number(result[name]) or not 0 <= result[name] < 45:
            raise ValueError(name + " must be in [0,45)")
    return result


def axis_difference(a, b):
    if not number(a) or not number(b):
        raise ValueError("Axis angles must be finite numbers")
    delta = abs(a - b) % 180
    return min(delta, 180 - delta)


def axis_attributes(detection, min_aspect_ratio=1.5):
    """Recompute axes from original corners, retaining uncertain measurements."""
    quad = detection.get("obb_corners")
    if quad is None:
        return {"axis_status": "missing", "axis_reason": "obb_corners_missing"}
    if (not isinstance(quad, list) or len(quad) != 4
            or any(not isinstance(p, list) or len(p) != 2 or not all(number(v) for v in p) for p in quad)):
        raise ValueError("obb_corners must contain four finite 2D points")
    vectors = [(quad[(i + 1) % 4][0] - p[0], quad[(i + 1) % 4][1] - p[1]) for i, p in enumerate(quad)]
    lengths = [math.hypot(*v) for v in vectors]
    cross = [vectors[i][0] * vectors[(i + 1) % 4][1] - vectors[i][1] * vectors[(i + 1) % 4][0] for i in range(4)]
    if min(lengths) <= 0 or not (all(v > 0 for v in cross) or all(v < 0 for v in cross)):
        raise ValueError("OBB corners must be ordered and form a nondegenerate convex quadrilateral")
    major = max(range(4), key=lambda i: lengths[i])
    angle = math.degrees(math.atan2(vectors[major][1], vectors[major][0])) % 180
    supplied = detection.get("axis_orientation_deg")
    if supplied is not None and (not number(supplied) or axis_difference(supplied, angle) > 1e-4):
        raise ValueError("Supplied axis angle disagrees with OBB corners")
    ratio = max(lengths) / min(lengths)
    flag = detection.get("axis_orientation_ambiguous", False)
    if type(flag) is not bool:
        raise ValueError("axis_orientation_ambiguous must be boolean")
    ambiguous = ratio < min_aspect_ratio or flag
    return {"obb_corners": copy.deepcopy(quad), "axis_orientation_deg": angle,
            "axis_length_px": max(lengths), "minor_axis_length_px": min(lengths),
            "axis_aspect_ratio": ratio, "axis_status": "ambiguous" if ambiguous else "valid",
            "axis_reason": "near_square_or_tool_flagged" if ambiguous else None,
            "tool_axis_ambiguous": flag}


def obb_nodes(observations):
    """Use the latest successful OBB observation only; do not merge tool types."""
    latest = [o for o in observations if o.get("tool") == "obb_detect" and o.get("status") == "ok"]
    return fuse_observations(latest[-1:])


def build_spatial_graph(nodes, *, policy=None, measurement_source="obb_detect"):
    policy = policy_values(policy)
    if not isinstance(measurement_source, str) or not measurement_source:
        raise ValueError("measurement_source must be a nonempty string")
    entities = []
    for node in nodes:
        measurements = node.get("measurements", [])
        if len(measurements) != 1 or measurements[0].get("tool") != measurement_source:
            raise ValueError("spatial_v2 currently requires one unmixed OBB measurement per object")
        detection = measurements[0]["detection"]
        if node["bbox"] != detection["bbox"] or node["category"] != detection["category"]:
            raise ValueError("Object geometry/category disagrees with its OBB measurement")
        box = copy.deepcopy(node["bbox"])
        attrs = axis_attributes(detection, policy["min_axis_aspect_ratio"])
        attrs["confidence"] = detection["confidence"]
        entities.append({"id": node["id"], "category": node["category"], "bbox": box,
                         "center": [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2],
                         "attributes": attrs,
                         "provenance": {"tool": measurement_source, "source_id": detection["source_id"]}})
    edges = []
    for edge in build_edges(nodes):
        item = {"source": edge[0], "relation": edge[1], "target": edge[2]}
        if len(edge) == 4:
            item.update(value=edge[3], unit="pixel")
        edges.append(item)
    valid = sorted((n for n in entities if n["attributes"]["axis_status"] == "valid"), key=lambda n: n["id"])
    for a, b in itertools.combinations(valid, 2):
        edges.append({"source": a["id"], "relation": "axis_angle_difference", "target": b["id"],
                      "value": axis_difference(a["attributes"]["axis_orientation_deg"], b["attributes"]["axis_orientation_deg"]),
                      "unit": "degree", "symmetric": True})
    graph = {"schema_version": SCHEMA_VERSION, "E": entities, "V": edges,
             "metadata": {"measurement_source": measurement_source, "scope": "all_detected_objects",
                          "axis_convention": "image x-right y-down; undirected modulo 180 degrees",
                          "direction_convention": "subject center strictly outside reference bbox boundary",
                          "distance_convention": "original-image pixels; dist_box_px is center-to-box",
                          "policy": policy, "upstream_coverage": "unknown"}}
    validate_spatial_graph(graph)
    return graph


def make_spatial_record(sample_id, question, graph, system_template=SYSTEM_TEMPLATE):
    return {"id": sample_id, "messages": [
        {"role": "system", "content": system_template},
        {"role": "user", "content": json.dumps({"query": question, "TEXT": graph}, ensure_ascii=False,
                                                 allow_nan=False, separators=(",", ":"))}]}


def validate_spatial_graph(graph, width=None, height=None):
    """Validate known measurements and preserve extension attributes/relations.

    Missing relationships remain missing evidence. Provenance completeness of
    produced graphs is separately checked against saved observations.
    """
    # Reject non-JSON/nonfinite values anywhere, including future extensions.
    json.dumps(graph, ensure_ascii=False, allow_nan=False)
    if not isinstance(graph, dict) or graph.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Expected spatial_v2 graph")
    if not isinstance(graph.get("E"), list) or not isinstance(graph.get("V"), list):
        raise ValueError("E and V must be lists")
    metadata = graph.get("metadata")
    if not isinstance(metadata, dict) or not isinstance(metadata.get("policy"), dict):
        raise ValueError("Spatial graph requires metadata.policy")
    policy = policy_values(metadata["policy"])
    by_id = {}
    for node in graph["E"]:
        if not isinstance(node, dict):
            raise ValueError("Entity must be an object")
        identifier, category, box = node.get("id"), node.get("category"), node.get("bbox")
        if not isinstance(identifier, str) or not identifier or identifier in by_id:
            raise ValueError("Entity IDs must be unique nonempty strings")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Entity requires a category")
        if not isinstance(box, list) or len(box) != 4 or not all(number(v) for v in box):
            raise ValueError("bbox requires four finite numbers")
        if not (0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
            raise ValueError("Invalid bbox extent")
        if width is not None and (box[2] > width or box[3] > height):
            raise ValueError("bbox lies outside the image")
        center = node.get("center")
        if (not isinstance(center, list) or len(center) != 2 or not all(number(v) for v in center)
                or any(not math.isclose(v, e, abs_tol=1e-6) for v, e in zip(center, [(box[0] + box[2])/2, (box[1] + box[3])/2]))):
            raise ValueError("center disagrees with bbox midpoint")
        attrs = node.get("attributes")
        if not isinstance(attrs, dict):
            raise ValueError("Entity requires extensible attributes")
        derived = axis_attributes({**attrs, "axis_orientation_ambiguous": attrs.get("tool_axis_ambiguous", False)}, policy["min_axis_aspect_ratio"])
        for key, expected in derived.items():
            value = attrs.get(key)
            if number(expected):
                if not number(value) or not math.isclose(value, expected, abs_tol=1e-5, rel_tol=1e-8):
                    raise ValueError("Axis attribute disagrees with OBB: " + key)
            elif value != expected:
                raise ValueError("Axis attribute disagrees with OBB: " + key)
        by_id[identifier] = node
    geometry = {(e[0], e[1], e[2]): e for e in build_edges(graph["E"])}
    seen = set()
    for edge in graph["V"]:
        if not isinstance(edge, dict):
            raise ValueError("Relations must be objects")
        source, relation, target = edge.get("source"), edge.get("relation"), edge.get("target")
        if not all(isinstance(v, str) and v for v in (source, relation, target)):
            raise ValueError("Relation requires string source/relation/target")
        if source not in by_id or target not in by_id or source == target:
            raise ValueError("Relation endpoints must exist and differ")
        key = (source, relation, target)
        if relation == "axis_angle_difference":
            key = (*sorted((source, target)), relation)
        if key in seen:
            raise ValueError("Duplicate relation")
        seen.add(key)
        if relation in {"parallel", "perpendicular", "same_heading", "different_heading"}:
            raise ValueError("OBB graph must not contain inferred relation judgements")
        if relation == "axis_angle_difference":
            a, b = by_id[source]["attributes"], by_id[target]["attributes"]
            if a["axis_status"] != "valid" or b["axis_status"] != "valid":
                raise ValueError("Angle relation requires two reliable axes")
            expected = axis_difference(a["axis_orientation_deg"], b["axis_orientation_deg"])
            if (edge.get("unit") != "degree" or edge.get("symmetric") is not True
                    or not number(edge.get("value")) or not math.isclose(edge["value"], expected, abs_tol=1e-5)):
                raise ValueError("Angle relation contradicts object axes")
        elif relation in {"left", "right", "above", "below", "dist_center_px", "dist_box_px"}:
            expected = geometry.get((source, relation, target))
            if expected is None:
                raise ValueError("Direction relation contradicts bbox geometry")
            if len(expected) == 4 and (edge.get("unit") != "pixel" or not number(edge.get("value"))
                                       or not math.isclose(edge["value"], expected[3], abs_tol=1e-5)):
                raise ValueError("Distance relation contradicts bbox geometry")

