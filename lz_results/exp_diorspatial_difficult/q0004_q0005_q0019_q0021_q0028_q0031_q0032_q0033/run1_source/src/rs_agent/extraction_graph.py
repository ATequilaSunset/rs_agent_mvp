"""Deterministic transition: object evidence -> the existing spatial_v2 graph."""
from __future__ import annotations

import copy

from .extraction import APPEARANCE, PART_COLOR_FIELDS, validate_extractions
from .semantic_categories import vehicle_category_policy
from .spatial_graph import GRAPH_REVISION, TOOL_ORDER, build_spatial_graph, validate_spatial_graph


def extractions_to_graph(results, *, policy=None, iou_threshold=.5, graph_revision=GRAPH_REVISION):
    validate_extractions(results, policy=policy)
    if any(status == "conflict" for obj in results["objects"] for status in obj["attribute_status"].values()):
        raise ValueError("Unresolved extraction conflicts cannot enter the graph")
    nodes = []
    for obj in results["objects"]:
        measurements = []
        for m in obj["measurements"]:
            detection = copy.deepcopy(m["detection"])
            detection["source_id"] = m["source_id"]
            measurements.append({"tool": m["tool"], "detection": detection})
        nodes.append({"id": obj["id"], "category": obj["category"], "bbox": copy.deepcopy(obj["bbox"]),
                      "measurements": measurements})
    sources = sorted({m["tool"] for o in results["objects"] for m in o["measurements"]}, key=TOOL_ORDER.__getitem__)
    size = {k: results["image"][k] for k in ("width", "height")}
    graph = build_spatial_graph(nodes, policy=policy, measurement_sources=sources,
                                image_size=size, iou_threshold=iou_threshold, graph_revision=graph_revision)
    by_id = {obj["id"]: obj for obj in results["objects"]}
    for entity in graph["E"]:
        obj = by_id[entity["id"]]
        for key, value in obj["attributes"].items():
            if key not in APPEARANCE or obj["attribute_status"].get(key) != "available":
                continue
            if key in PART_COLOR_FIELDS:
                part = key.removeprefix("part_colors.")
                entity["attributes"].setdefault("part_colors", {})[part] = value
            else:
                entity["attributes"][key] = copy.deepcopy(value)
        entity["provenance"]["attribute_sources"] = copy.deepcopy(obj["attribute_sources"])
    graph["metadata"]["extraction_observations"] = copy.deepcopy(results["observations"])
    graph["metadata"]["image_sha256"] = results["image"]["sha256"]
    graph["metadata"]["category_normalization"] = vehicle_category_policy()
    if "vlm_perception" in sources and graph_revision != GRAPH_REVISION:
        graph["metadata"]["bbox_priority"] = "segment_mask_extent > obb_envelope > hbb > vlm_bbox"
    validate_spatial_graph(graph, size["width"], size["height"])
    return graph
