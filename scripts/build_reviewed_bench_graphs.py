#!/usr/bin/env python3
"""Export reviewed HBB/OBB/PNG annotations as fresh spatial_v2 graph inputs.

The approved HBB objects define the instance universe; supplemental approved
regions are added as mask-only entities. No question answer or answer-specific
witness is included. The frozen prediction graphs are never rewritten.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rs_agent.categories import canonical_category
from rs_agent.geometry import _iou
from rs_agent.spatial_graph import GRAPH_REVISION, build_spatial_graph, validate_spatial_graph
from rs_agent.trace import save_json, save_jsonl, sha256


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def asset(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Missing or external annotation asset: {relative}")
    return path


def obb_matches(hbbs, obbs, size):
    """Associate only unambiguous best same-class envelope overlaps."""
    oriented = []
    for obj in obbs:
        points = np.asarray(obj["obb_corners"], dtype=float)
        box = [float(max(0, points[:, 0].min())), float(max(0, points[:, 1].min())),
               float(min(size["width"], points[:, 0].max())), float(min(size["height"], points[:, 1].max()))]
        oriented.append({**obj, "bbox": box})
    best = {}
    for obj in hbbs:
        ranked = sorted(((float(_iou(obj["bbox"], o["bbox"])), o["native_obb_id"], o)
                         for o in oriented if o["category"] == obj["category"]), reverse=True)
        if ranked and ranked[0][0] >= .5 and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]):
            best[obj["id"]] = ranked[0][2]
    claims = Counter(o["native_obb_id"] for o in best.values())
    return {i: o for i, o in best.items() if claims[o["native_obb_id"]] == 1}


def measurement(tool, identifier, category, box, **attrs):
    return {"tool": tool, "detection": {"source_id": identifier, "category": category, "bbox": box,
                                        "confidence": 1.0, **attrs}}


def graph_for_image(root, output, image, records):
    iid, size = image["image_id"], image["image_size"]
    image_path = asset(root, image["image_path"])
    if sha256(image_path) != image["image_sha256"]:
        raise ValueError(f"Image checksum mismatch: {iid}")
    hbb_path = asset(root, image["hbb_objects_path"])
    obb_path = asset(root, image["native_obb_objects_path"])
    hbbs, obbs = read(hbb_path), read(obb_path)
    matches = obb_matches(hbbs, obbs, size)
    masks = {r["object_id"]: r for r in records}
    if len(masks) != len(records) or not {o["id"] for o in hbbs} <= masks.keys():
        raise ValueError(f"Missing or duplicate approved instance mask: {iid}")
    by_id = {o["id"]: o for o in hbbs}
    folder = output / "masks" / iid
    folder.mkdir(parents=True, exist_ok=True)
    nodes, mask_sources = [], {}
    for oid, record in sorted(masks.items()):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", oid):
            raise ValueError(f"Invalid annotation object ID: {oid}")
        category = canonical_category(record["category"])
        if category.startswith("unmapped:"):
            raise ValueError(f"Unknown annotation category: {record['category']}")
        path = asset(root, record["path"])
        if sha256(path) != record["sha256"]:
            raise ValueError(f"Mask checksum mismatch: {iid}/{oid}")
        with Image.open(path) as png:
            pixels = np.asarray(png.convert("L"))
        if pixels.shape != (size["height"], size["width"]) or not np.isin(pixels, [0, 255]).all():
            raise ValueError(f"Invalid approved binary mask: {iid}/{oid}")
        mask = pixels != 0
        area = int(mask.sum())
        if area <= 0 or area != record["area_px2"]:
            raise ValueError(f"Approved mask area mismatch: {iid}/{oid}")
        y, x = np.nonzero(mask)
        box = [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]
        npz = folder / (oid + ".npz")
        np.savez_compressed(npz, mask=mask)
        measurements = []
        if oid in by_id:
            hbb = by_id[oid]
            if canonical_category(hbb["category"]) != category:
                raise ValueError(f"HBB/mask category mismatch: {iid}/{oid}")
            measurements.append(measurement("hbb_detect", oid, category, hbb["bbox"]))
        if oid in matches:
            obb = matches[oid]
            measurements.append(measurement("obb_detect", obb["native_obb_id"], category, obb["bbox"],
                                            obb_corners=obb["obb_corners"]))
        measurements.append(measurement("segment_objects", oid, category, box, mask_path=str(npz), mask_area_px=area))
        nodes.append({"id": oid, "category": category, "bbox": box, "measurements": measurements})
        mask_sources[oid] = {"path": str(path), "sha256": record["sha256"]}
    graph = build_spatial_graph(nodes, image_size=size)
    associated = {o["native_obb_id"] for o in matches.values()}
    graph["metadata"].update(input_kind="reviewed_annotation_diagnostic", scope="all_approved_hbb_instances_and_regions",
                             upstream_coverage="complete_approved_annotations_not_certified_scene_truth",
                             confidence_semantics="1.0 annotation adapter sentinel, not detector probability",
                             annotation_sources={"hbb": {"path": str(hbb_path), "sha256": sha256(hbb_path)},
                                                 "obb": {"path": str(obb_path), "sha256": sha256(obb_path)},
                                                 "masks": mask_sources},
                             image_sha256=image["image_sha256"],
                             obb_association="unique best same-category envelope IoU >= 0.5; no duplicate OBB assignments; envelope clipped to image",
                             unassociated_native_obb_ids=[o["native_obb_id"] for o in obbs if o["native_obb_id"] not in associated],
                             detector_executed=False)
    validate_spatial_graph(graph, size["width"], size["height"])
    save_json(output / "graphs" / (iid + ".json"), graph)
    return graph


def write_manifest(root, output, graphs, queries):
    measurements = Counter(m["tool"] for g in graphs.values() for n in g["E"] for m in n["provenance"]["measurements"])
    relations = Counter(e["relation"] for g in graphs.values() for e in g["V"])
    save_json(output / "manifest.json", {"schema_version": "spatial_v2", "graph_revision": GRAPH_REVISION,
              "source_bench": str(root), "source_inputs_sha256": sha256(root / "inputs.jsonl"),
              "approved_masks_sha256": sha256(root / "masks/approved_manifest.json"),
              "inputs_sha256": sha256(output / "inputs.jsonl"), "image_count": len(graphs),
              "question_count": len(queries), "measurement_counts": dict(measurements),
              "relation_counts": dict(relations), "unassociated_native_obb_ids": {
                  iid: g["metadata"]["unassociated_native_obb_ids"] for iid, g in graphs.items()
                  if g["metadata"]["unassociated_native_obb_ids"]},
              "graphs": {iid: sha256(output / "graphs" / (iid + ".json")) for iid in graphs},
              "detector_executed": False, "model_inference_performed": False})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sample-id", action="append", help="Public sample ID; repeat to select several. Default: all active questions.")
    args = parser.parse_args()
    root, output = args.bench_root.resolve(), args.output_dir.resolve()
    public = {q["sample_id"]: q for q in rows(root / "inputs.jsonl")}
    queries = [{k: q[k] for k in ("sample_id", "image_id", "source_dataset", "answer_kind", "query")}
               for q in rows(root / "questions.jsonl") if q["sample_id"] in public and
               (args.sample_id is None or q["sample_id"] in args.sample_id)]
    if not queries or (args.sample_id and set(args.sample_id) != {q["sample_id"] for q in queries}):
        raise ValueError("No matching active public question(s)")
    images = {r["image_id"]: r for r in rows(root / "images.jsonl")}
    approved = read(root / "masks/approved_manifest.json")["records"]
    wanted_images = {q["image_id"] for q in queries}
    output.mkdir(parents=True, exist_ok=False)
    graphs = {}
    for iid in sorted(wanted_images):
        records = [r for r in approved if r["image_id"] == iid and r.get("review_status") == "approved" and r.get("usable_as_gt") is True]
        graphs[iid] = graph_for_image(root, output, images[iid], records)
    for q in queries:
        if q["query"] != public[q["sample_id"]]["question"]:
            raise ValueError(f"Public question text mismatch: {q['sample_id']}")
    save_jsonl(output / "inputs.jsonl", [{**q, "TEXT": graphs[q["image_id"]]} for q in queries])
    write_manifest(root, output, graphs, queries)
    print(f"Exported {len(queries)} public questions and {len(graphs)} reviewed annotation graphs to {output}")


if __name__ == "__main__":
    main()
