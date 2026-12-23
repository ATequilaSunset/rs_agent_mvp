"""Crop-bound vehicle subtype evidence within the existing extraction protocol."""
from __future__ import annotations

import json
from pathlib import Path

from .spatial_graph import TOOL_ORDER

VEHICLE_TYPES = frozenset({"car", "truck", "bus"})
REFINEMENT_LABELS = VEHICLE_TYPES | {"other", "unknown", None}
KNOWN_REFINEMENTS = VEHICLE_TYPES | {"other"}
REAL_GEOMETRY = frozenset({"hbb_detect", "obb_detect", "segment_objects"})


def candidate_binding(obj):
    sources = [m for m in obj["measurements"] if m["tool"] in REAL_GEOMETRY]
    if obj["category"] != "vehicle" or not sources:
        raise ValueError("Vehicle refinement requires an actual detector-bound vehicle candidate")
    primary = max(sources, key=lambda m: TOOL_ORDER[m["tool"]])
    if primary["bbox"] != obj["bbox"]:
        raise ValueError("Refinement crop must match the current measured candidate bbox")
    return {"object_id": obj["id"], "observation_id": primary["observation_id"],
            "raw_source_id": primary["raw_source_id"], "bbox": obj["bbox"]}


def refinement_context(state, appearance):
    requested = {r["category"]: set(r["attributes"]) for r in state.requirements}
    needed = VEHICLE_TYPES & set(requested)
    attrs = sorted(set().union(*(requested[c] & appearance for c in needed | ({"vehicle"} & set(requested)))))
    records = {}
    for oid, ref in state.observations.items():
        if ref["source"] != "vlm_perception":
            continue
        body = json.loads(Path(ref["path"]).read_text())
        if body.get("kind") == "vehicle_refinement":
            records.setdefault(body["parent_binding"]["object_id"], []).append((oid, body))
    candidates = []
    if needed:
        for obj in state.objects:
            if obj["category"] != "vehicle" or not any(m["tool"] in REAL_GEOMETRY for m in obj["measurements"]):
                continue
            claims = records.get(obj["id"], [])
            labels = {b["vehicle_type"] for _, b in claims if b["vehicle_type"] in KNOWN_REFINEMENTS}
            chosen = next(((oid, b) for oid, b in reversed(claims) if b["vehicle_type"] in KNOWN_REFINEMENTS),
                          claims[-1] if claims else (None, None))
            oid, body = chosen
            children = [o for o in state.objects if any(m["observation_id"] == oid for m in o["measurements"])] if oid else []
            status = "conflict" if len(labels) > 1 else "unknown" if not labels else "available"
            if status == "available" and body["vehicle_type"] in VEHICLE_TYPES and not children:
                status = "unknown"
            pending = status != "available" or any(
                obj["attribute_status"].get(a) != "available" for a in requested.get("vehicle", set()) & appearance) or any(
                o["category"] in needed and any(o["attribute_status"].get(a) != "available"
                                               for a in requested[o["category"]] & appearance)
                for o in children)
            candidates.append({"object_id": obj["id"], "status": status, "pending": pending,
                               "vehicle_type": body["vehicle_type"] if body else None,
                               "fine_object_ids": [o["id"] for o in children], "observation_id": oid})
    return {"required_types": sorted(needed), "attributes": attrs, "candidates": candidates,
            "pending_ids": [c["object_id"] for c in candidates if c["pending"]],
            "allowed_types": sorted(VEHICLE_TYPES) + ["other", "unknown"]}


def validate_refinement_body(body, decoded, raw):
    """Prove the classification and unchanged box against its real parent."""
    if (set(decoded) != {"vehicle_type", "attributes", "visual_evidence"}
            or decoded["vehicle_type"] not in REFINEMENT_LABELS
            or body["vehicle_type"] != decoded["vehicle_type"]
            or body["refinement_attributes"] != decoded["attributes"]
            or body["visual_evidence"] != decoded["visual_evidence"]):
        raise ValueError("Vehicle refinement differs from the original VLM response")
    binding = body["parent_binding"]
    parent = raw.get(binding["observation_id"], {})
    matches = [d for d in parent.get("detections", []) if d["source_id"] == binding["raw_source_id"]]
    if (parent.get("tool") not in REAL_GEOMETRY or len(matches) != 1
            or matches[0]["category"] != "vehicle" or matches[0]["bbox"] != binding["bbox"]
            or body["bound_bbox"] != binding["bbox"]):
        raise ValueError("Refinement has no matching real vehicle measurement")
    expected = ([] if body["vehicle_type"] not in VEHICLE_TYPES else [
        {"source_id": "refined:0", "category": body["vehicle_type"],
         "bbox": binding["bbox"], "confidence": None}])
    if body["detections"] != expected:
        raise ValueError("Refinement cannot move boxes or fabricate detector scores/axes")
