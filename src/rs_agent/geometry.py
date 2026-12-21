"""Deterministic object association and image-coordinate geometry.

This module consumes model observations only. It never reads annotations or asks
an LLM to supply measurements.
"""

from __future__ import annotations

import copy
import json
import math
from collections import defaultdict


_TOOL_ALIASES = {
    "hbb": "hbb_detect", "hbb_detect": "hbb_detect",
    "obb": "obb_detect", "obb_detect": "obb_detect",
    "segment": "segment_objects", "seg": "segment_objects",
    "segment_objects": "segment_objects",
    "vlm_perception": "vlm_perception",
}
_PRIORITY = {"vlm_perception": -1, "hbb_detect": 0, "obb_detect": 1, "segment_objects": 2}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _bbox(value):
    if not isinstance(value, (list, tuple)) or len(value) != 4 or not all(_number(x) for x in value):
        raise ValueError("bbox must contain four finite numeric coordinates")
    box = list(value)
    if box[0] >= box[2] or box[1] >= box[3]:
        raise ValueError("bbox must have positive width and height")
    return box


def _center(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def _iou(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - intersection
    return intersection / union


def _detection_key(detection):
    box = detection["bbox"]
    return (
        detection["category"], *_center(box), *box,
        -detection["confidence"] if detection["confidence"] is not None else 0, str(detection["source_id"]),
        json.dumps(detection, sort_keys=True, ensure_ascii=False, allow_nan=False),
    )


def fuse_observations(observations: list[dict], iou_threshold=0.5, *, prefer_latest_geometry=False) -> list[dict]:
    """Associate equal canonical categories across tools, one object per tool.

    Tools are processed in HBB, OBB, segmentation order. Each new tool's matches
    are assigned by descending IoU, with deterministic ties. A cluster's box is
    uses the first (legacy HBB-first) measurement by default. The spatial_v2
    caller requests the latest, more specific geometry (mask > OBB > HBB).
    Matches never average coordinates.
    ``measurements`` retains ``{tool, detection}`` with an unmodified deep copy of
    every source detection. Separate detections from one tool are never fused.
    """
    if not _number(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold must be in (0, 1]")
    grouped = defaultdict(list)
    for observation in observations:
        if not isinstance(observation, dict) or not isinstance(observation.get("tool"), str):
            raise ValueError("observation requires a tool name")
        original_tool = observation["tool"]
        tool = _TOOL_ALIASES.get(original_tool.strip().lower(), original_tool.strip().lower())
        if not tool or not isinstance(observation.get("detections", []), list):
            raise ValueError("invalid tool name or detections")
        for original in observation.get("detections", []):
            if not isinstance(original, dict):
                raise ValueError("detection must be an object")
            detection = copy.deepcopy(original)
            if not isinstance(detection.get("category"), str) or not detection["category"].strip():
                raise ValueError("detection requires a canonical category")
            if not isinstance(detection.get("source_id"), str) or not detection["source_id"]:
                raise ValueError("detection requires a source_id")
            _bbox(detection.get("bbox"))
            if not ((tool == "vlm_perception" and detection.get("confidence") is None)
                    or (tool != "vlm_perception" and _number(detection.get("confidence")) and 0 <= detection["confidence"] <= 1)):
                raise ValueError("detection confidence must be in [0, 1]")
            grouped[tool].append((detection, original_tool))

    clusters = []
    for tool in sorted(grouped, key=lambda name: (_PRIORITY.get(name, 3), name)):
        detections = sorted(grouped[tool], key=lambda item: (_detection_key(item[0]), item[1]))
        candidates = []
        for detection_index, (detection, _) in enumerate(detections):
            for cluster_index, cluster in enumerate(clusters):
                if tool in cluster["tools"] or detection["category"] != cluster["category"]:
                    continue
                overlap = _iou(detection["bbox"], cluster["bbox"])
                if overlap >= iou_threshold:
                    candidates.append((-overlap, detection_index, cluster_index))
        matched_detections, matched_clusters = set(), set()
        for _, detection_index, cluster_index in sorted(candidates):
            if detection_index in matched_detections or cluster_index in matched_clusters:
                continue
            detection, original_tool = detections[detection_index]
            cluster = clusters[cluster_index]
            cluster["measurements"].append({"tool": original_tool, "detection": detection})
            cluster["tools"].add(tool)
            if prefer_latest_geometry:
                cluster["bbox"] = list(detection["bbox"])
            matched_detections.add(detection_index)
            matched_clusters.add(cluster_index)
        for detection_index, (detection, original_tool) in enumerate(detections):
            if detection_index not in matched_detections:
                clusters.append({
                    "category": detection["category"], "bbox": list(detection["bbox"]),
                    "tools": {tool},
                    "measurements": [{"tool": original_tool, "detection": detection}],
                })
    clusters.sort(key=lambda node: (
        node["category"], *_center(node["bbox"]), *node["bbox"],
        json.dumps(node["measurements"], sort_keys=True, ensure_ascii=False, allow_nan=False),
    ))
    return [
        {"id": f"o{index:03d}", "category": node["category"],
         "bbox": node["bbox"], "measurements": node["measurements"]}
        for index, node in enumerate(clusters, start=1)
    ]


def build_edges(nodes: list[dict], *, direction_mode="box", use_node_centers=False, historical_box_distance=False) -> list[list]:
    """Compute all ordered-pair directional and distance facts; no semantics.

    Legacy direction compares the subject center to the reference boundary;
    center mode compares both centers. Only historical graph reconstruction
    requests the former center-to-box measurements.
    No inside, heading, or implicit inverse-direction facts are manufactured.
    """
    if direction_mode not in {"box", "center"}:
        raise ValueError("Unknown direction geometry")
    boxes, centers = {}, {}
    for node in nodes:
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id or node_id in boxes:
            raise ValueError("nodes require unique nonempty string IDs")
        boxes[node_id] = _bbox(node.get("bbox"))
        center = node.get("center") if use_node_centers else _center(boxes[node_id])
        if not isinstance(center, (list, tuple)) or len(center) != 2 or not all(_number(v) for v in center):
            raise ValueError("nodes require finite center coordinates")
        centers[node_id] = center
    edges = []
    for subject in sorted(boxes):
        cx, cy = centers[subject]
        for reference in sorted(boxes):
            if subject == reference:
                continue
            box = boxes[reference]
            rx, ry = centers[reference]
            left, top, right, bottom = (rx, ry, rx, ry) if direction_mode == "center" else box
            for relation, applies in (
                ("left", cx < left), ("right", cx > right),
                ("above", cy < top), ("below", cy > bottom),
            ):
                if applies:
                    edges.append([subject, relation, reference])
            edges.append([subject, "dist_center_px", reference, round(math.hypot(cx - rx, cy - ry), 6)])
            if historical_box_distance:
                dx = max(box[0] - cx, 0, cx - box[2])
                dy = max(box[1] - cy, 0, cy - box[3])
                edges.append([subject, "dist_box_px", reference, round(math.hypot(dx, dy), 6)])
    return edges
