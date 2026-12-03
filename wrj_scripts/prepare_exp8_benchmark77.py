#!/usr/bin/env python3
"""Prepare the corrected Exp8 benchmark: Center50 + current Pilot27.

The previous Pilot-only preparation is not overwritten. One image-level graph
is shared by every question referencing that image. Reuse the fixed three-tool
collector/fusion from prepare_exp8_unified without reading any target labels,
GT graphs, annotations, or the private question plan.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

try:
    from . import prepare_exp8_unified as base
except ImportError:
    import prepare_exp8_unified as base

ROOT = base.ROOT
CENTER = ROOT / "dataset/DIOR_center_relative_50"
PILOT = base.PILOT
DATASET = base.DATASET / "benchmark_77"
SOURCE_FILES = (
    CENTER / "inputs.jsonl",
    PILOT / "questions_modified.jsonl",
    PILOT / "inputs.jsonl",
)
EXPECTED_SHARED = {"12011", "12091", "12129", "12301", "12996", "13775", "13930", "14762", "17162"}


def center_public_inputs(center=CENTER):
    """Only the original public question/image fields, not its TEXT pointer."""
    from PIL import Image

    center = Path(center).resolve()
    source = base.read_rows(center / "inputs.jsonl")
    if len(source) != 50:
        raise ValueError("Expected 50 original Center50 public inputs")
    queries, images, seen = [], [], set()
    for row in source:
        sid = row["sample_id"]
        match = re.fullmatch(r"dior-center-(\d{5})", sid)
        if not match or sid in seen:
            raise ValueError(f"Invalid/duplicate Center50 sample ID: {sid}")
        iid = match.group(1)
        seen.add(sid)
        expected = (center / "samples" / sid / "original.jpg").resolve(strict=True)
        path = (center / row["image"]).resolve(strict=True)
        if path != expected or not path.is_relative_to(center):
            raise ValueError(f"Invalid Center50 image linkage: {sid}")
        with Image.open(path) as img:
            w, h = img.size
        size = {"width": w, "height": h}
        if min(w, h) <= 0 or size != row["image_size"]:
            raise ValueError(f"Invalid Center50 image size: {sid}")
        query = row["question"]
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Empty Center50 question: {sid}")
        if row["task_type"] not in {"relative_position", "directional_distance_top_k"}:
            raise ValueError(f"Unexpected Center50 task type: {sid}")
        # Original Center50 scoring was unordered exact ID sets, not an
        # ordering test. On detected graphs map chosen IDs to observed boxes
        # and match the reference objects offline, never match IDs across graphs.
        queries.append({"sample_id": sid, "task_id": sid, "image_id": iid,
                        "source_dataset": "center50", "query": query,
                        "answer_kind": "bboxes", "requires_masks": False,
                        "task_type": row["task_type"]})
        images.append({"image_id": iid, "image_path": base.relative_to(path, ROOT),
                       "image_sha256": base.sha256(path), "image_size": size})
    return queries, images


def merge_image_rows(center_images, pilot_images):
    """Deduplicate only identical image IDs with the same byte hash and size."""
    by_id = {}
    for source, rows in (("center50", center_images), ("pilot27", pilot_images)):
        seen = set()
        for row in rows:
            iid = row["image_id"]
            if iid in seen:
                raise ValueError(f"Duplicate image in {source}: {iid}")
            seen.add(iid)
            if iid not in by_id:
                by_id[iid] = {**row, "source_datasets": [source],
                              "source_image_paths": {source: row["image_path"]}}
                continue
            prev = by_id[iid]
            if (prev["image_sha256"], prev["image_size"]) != (row["image_sha256"], row["image_size"]):
                raise ValueError(f"Same image ID with differing bytes or dimensions: {iid}")
            # Keep Center50 path as deterministic representative; both paths
            # are recorded to make the verified cross-dataset linkage explicit.
            prev["source_datasets"].append(source)
            prev["source_image_paths"][source] = row["image_path"]
    # Never silently collapse distinct IDs, even if bytes happen to match.
    return [by_id[i] for i in sorted(by_id)]


def public_inputs():
    center_queries, center_images = center_public_inputs()
    pilot_queries, pilot_images = base.public_inputs()
    pilot_queries = [{**q, "source_dataset": "pilot27"} for q in pilot_queries]
    queries = center_queries + pilot_queries
    images = merge_image_rows(center_images, pilot_images)
    counts = Counter(q["source_dataset"] for q in queries)
    shared = {i["image_id"] for i in images if len(i["source_datasets"]) == 2}
    if counts != {"center50": 50, "pilot27": 27} or len(images) != 55 or shared != EXPECTED_SHARED:
        raise ValueError("Combined benchmark coverage changed; review a new preparation")
    if len({q["sample_id"] for q in queries}) != 77 or {q["image_id"] for q in queries} != {i["image_id"] for i in images}:
        raise ValueError("Combined public sample/image linkage mismatch")
    return queries, images


def public_source_hashes():
    return {base.relative_to(p, ROOT): base.sha256(p) for p in SOURCE_FILES}


def prepare(dataset=DATASET):
    dataset = Path(dataset)
    queries, images = public_inputs()
    base.immutable_write(dataset / "queries.jsonl", base.jsonl_text(queries))
    base.immutable_write(dataset / "images.jsonl", base.jsonl_text(images))
    plan = {
        "protocol": "exp8_unified_image_graph_v1",
        "benchmark": "center50_plus_revised_pilot27",
        "status": "prepared_no_inference",
        "query_count": len(queries),
        "image_count": len(images),
        "source_query_counts": {"center50": 50, "pilot27": 27},
        "source_image_counts": {"center50": 50, "pilot27": 14},
        "shared_image_count": len(EXPECTED_SHARED),
        "shared_image_ids": sorted(EXPECTED_SHARED),
        "tool_order": list(base.TOOLS),
        "fixed_arguments": base.FIXED_ARGUMENTS,
        "segmentation_policy": "all categories observed by fixed HBB, all matching HBB boxes, no query access; empty HBB is unavailable guidance",
        "config": base.relative_to(base.CONFIG, ROOT),
        "config_and_code_sha256": base.source_hashes(),
        "benchmark_preparer_sha256": base.sha256(Path(__file__)),
        "public_input_sha256": public_source_hashes(),
        "queries_sha256": base.sha256(dataset / "queries.jsonl"),
        "images_sha256": base.sha256(dataset / "images.jsonl"),
        "gold_read": False,
        "upstream_inference_performed": False,
        "note": "77 public questions share 55 unique byte-verified images. No GT E/V or answers loaded. Formal Graph only under versions/<id>/manifest.json status=frozen."
    }
    base.immutable_write(dataset / "plan.json", base.json_text(plan))
    return plan


def verify_latest_preparation(dataset=DATASET):
    plan = base.read_json(Path(dataset) / "plan.json")
    if (plan.get("benchmark") != "center50_plus_revised_pilot27"
            or plan.get("query_count") != 77 or plan.get("image_count") != 55
            or plan.get("public_input_sha256") != public_source_hashes()
            or plan.get("benchmark_preparer_sha256") != base.sha256(Path(__file__))):
        raise ValueError("Public questions or benchmark preparer changed; prepare and review a new version before collecting")
    base.verify_public(Path(dataset), plan)
    # Validate both source image copies for shared image IDs, not only the
    # representative path used by the actual tools.
    for image in base.read_rows(Path(dataset) / "images.jsonl"):
        for path in image["source_image_paths"].values():
            if base.sha256((ROOT / path).resolve(strict=True)) != image["image_sha256"]:
                raise ValueError(f"Shared source image bytes changed: {image['image_id']}")
    return plan


def collect(dataset, version_id, device):
    verify_latest_preparation(dataset)
    return base.collect(dataset, version_id, device)


def build(dataset, version_id):
    # Fusion uses the already-frozen collection snapshots, not current public
    # source revisions. Verify this is the combined benchmark before invoking
    # the native build path; the producer verifies all collected files.
    version = base.version_path(dataset, version_id)
    plan = base.read_json(version / "plan.json")
    if plan.get("benchmark") != "center50_plus_revised_pilot27" or plan.get("query_count") != 77 or plan.get("image_count") != 55:
        raise ValueError("Not the complete benchmark77 collection plan")
    return base.build(dataset, version_id)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--version-id")
    parser.add_argument("--device", help="Explicit logical CUDA device, collection only")
    args = parser.parse_args(argv)
    if not any((args.prepare, args.inventory, args.collect, args.build)):
        parser.error("Choose an explicit operation")
    if (args.collect or args.build) and args.version_id is None:
        parser.error("--collect/--build require --version-id")
    if args.collect != (args.device is not None):
        parser.error("--device is required only for --collect")
    if args.prepare:
        print(json.dumps(prepare(), ensure_ascii=False, indent=2))
    if args.inventory:
        report = base.inventory(DATASET)
        print(json.dumps({k: v for k, v in report.items() if k != "images"}, ensure_ascii=False, indent=2))
    if args.collect:
        print(json.dumps(collect(DATASET, args.version_id, args.device), ensure_ascii=False, indent=2))
    if args.build:
        print(json.dumps(build(DATASET, args.version_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
