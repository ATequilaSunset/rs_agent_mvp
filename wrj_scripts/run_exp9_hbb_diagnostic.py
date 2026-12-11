#!/usr/bin/env python3
"""Four-sample HBB-only prediction diagnostic with the unchanged Exp9 runner.

The graphs reuse already collected HBB observations from the frozen three-tool
benchmark, with no planner, detector, or gold input. Only the validated dataset
loader and known terminal scoring vocabulary are adapted within this process.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from wrj_scripts import run_exp9_spatial as exp9
from wrj_scripts.exp8_runtime import read_rows, sha256
from wrj_scripts.prepare_exp8_unified import source_hashes, verify_observation
from wrj_scripts.run_exp8_unified import index, load_frozen_dataset
from wrj_scripts.run_exp9_gt_diagnostic import (
    BASELINE_DIR, BASELINE_ID, EXTRA_TERMINAL, PREDICTED_ID, SAMPLE_IDS,
    score_diagnostic as score_gt_adapter, verify_baseline,
)

HBB_ID = "hbb_only_smoke4_20261208_001"
HBB_DIR = ROOT / "dataset" / "DIOR_unified_spatial" / HBB_ID
PARENT = ROOT / "dataset" / "DIOR_unified_spatial" / "benchmark_77" / "versions" / PREDICTED_ID


def load_hbb_dataset(version):
    if version != HBB_ID:
        raise ValueError("Only the fixed four-image HBB prediction diagnostic is permitted")
    baseline = verify_baseline()
    manifest_path = HBB_DIR / "manifest.json"
    manifest = exp9.read(manifest_path)
    expected_fields = {
        "status": "diagnostic_frozen",
        "version_id": HBB_ID,
        "input_kind": "hbb_only_prediction_diagnostic",
        "graph_schema": "spatial_v2",
        "graph_count": 4,
        "query_count": 4,
        "image_count": 4,
        "measurement_sources": ["hbb_detect"],
        "planner_executed": False,
        "detector_executed": False,
        "gold_read": False,
    }
    for field, expected in expected_fields.items():
        if manifest.get(field) != expected:
            raise ValueError("Invalid HBB diagnostic manifest field: " + field)
    for file, field in (("graphs.jsonl", "graphs_sha256"), ("queries.jsonl", "queries_sha256"),
                        ("images.jsonl", "images_sha256"), ("observation_audit.json", "observation_audit_sha256")):
        if sha256(HBB_DIR / file) != manifest.get(field):
            raise ValueError("HBB diagnostic dataset hash mismatch: " + file)
    original_queries, _, predicted_source = load_frozen_dataset(PREDICTED_ID)
    parent_manifest_path = PARENT / "manifest.json"
    parent_collection_path = PARENT / "collection_manifest.json"
    parent_manifest = exp9.read(parent_manifest_path)
    collection = exp9.read(parent_collection_path)
    if (predicted_source["manifest_sha256"] != baseline["source"]["manifest_sha256"]
            or predicted_source["manifest_sha256"] != manifest.get("source_frozen_manifest_sha256")
            or sha256(parent_collection_path) != manifest.get("source_collection_manifest_sha256")):
        raise ValueError("Original frozen prediction source changed")
    if (Path(manifest["source_frozen_manifest_path"]).resolve() != parent_manifest_path.resolve()
            or Path(manifest["source_collection_manifest_path"]).resolve() != parent_collection_path.resolve()):
        raise ValueError("HBB diagnostic manifest names a different raw source")
    if (collection.get("status") != "collected" or collection.get("gold_read") is not False
            or collection.get("image_errors") or collection.get("config_and_code_sha256") != source_hashes()
            or parent_manifest.get("config_and_code_sha256") != source_hashes()):
        raise ValueError("Source collection or graph producer changed")
    for key in ("spatial_policy", "fusion_iou_threshold"):
        if manifest.get(key) != collection.get(key) or collection.get(key) != parent_manifest.get(key):
            raise ValueError("HBB diagnostic policy differs from frozen collection: " + key)
    if sha256(PARENT / "capabilities.json") != collection.get("capabilities_sha256"):
        raise ValueError("Frozen capability snapshot changed")
    capabilities = exp9.read(PARENT / "capabilities.json")
    queries = list(index(read_rows(HBB_DIR / "queries.jsonl"), "sample_id").values())
    graphs = index(read_rows(HBB_DIR / "graphs.jsonl"), "image_id")
    images = index(read_rows(HBB_DIR / "images.jsonl"), "image_id")
    original_images = index(read_rows(PARENT / "images.jsonl"), "image_id")
    collected_images = index(collection["observations"], "image_id")
    if tuple(q["sample_id"] for q in queries) != SAMPLE_IDS or queries != original_queries[:4]:
        raise ValueError("HBB diagnostic public queries differ from prior smoke")
    expected_image_ids = {q["image_id"] for q in queries}
    if len(graphs) != 4 or set(graphs) != expected_image_ids or set(images) != expected_image_ids:
        raise ValueError("HBB diagnostic coverage mismatch")
    expected_observations, expected_artifacts = {}, {}
    for image_id, row in graphs.items():
        image = images[image_id]
        if image != original_images[image_id] or sha256(ROOT / image["image_path"]) != image["image_sha256"]:
            raise ValueError("Source image differs from frozen snapshot: " + image_id)
        item = collected_images[image_id]
        if item["image_sha256"] != image["image_sha256"] or "hbb_detect" not in item["tools"]:
            raise ValueError("No matching HBB observation in frozen collection: " + image_id)
        relative = f"observations/{image_id}/hbb_detect.json"
        file = PARENT / relative
        expected_observations[relative] = item["files_sha256"][relative]
        if sha256(file) != expected_observations[relative]:
            raise ValueError("Raw HBB observation hash mismatch: " + relative)
        artifact_prefix = f"observations/{image_id}/artifacts/hbb_detect/"
        for name, digest in item["files_sha256"].items():
            if name.startswith(artifact_prefix):
                expected_artifacts[name] = digest
                if sha256(PARENT / name) != digest:
                    raise ValueError("Raw HBB artifact hash mismatch: " + name)
        observation = exp9.read(file)
        verify_observation(image, "hbb_detect", observation, capabilities["hbb_detect"])
        graph = row["TEXT"]
        size = image["image_size"]
        validate_spatial_graph(graph, width=size["width"], height=size["height"])
        rebuilt = build_spatial_graph(
            spatial_nodes([observation], collection["fusion_iou_threshold"]),
            policy=collection["spatial_policy"], measurement_sources=["hbb_detect"],
            image_size=size, iou_threshold=collection["fusion_iou_threshold"],
        )
        if rebuilt != graph:
            raise ValueError("Graph differs from native rebuild of exact frozen HBB observation: " + image_id)
    if manifest.get("source_hbb_observations_sha256") != expected_observations:
        raise ValueError("Raw HBB observation manifest coverage mismatch")
    if manifest.get("source_hbb_artifacts_sha256") != expected_artifacts:
        raise ValueError("Raw HBB artifact manifest coverage mismatch")
    return queries, graphs, {
        "kind": "hbb_only_prediction_diagnostic",
        "version_id": version,
        "manifest_sha256": sha256(manifest_path),
        "path": str(HBB_DIR),
        "baseline_run_id": BASELINE_ID,
        "baseline_config_sha256": sha256(BASELINE_DIR / "config.json"),
        "baseline_code_hashes_verified": True,
        "baseline_parameters_verified": True,
        "diagnostic_runner_sha256": sha256(Path(__file__)),
        "public_queries_identical_to_baseline": True,
        "source_frozen_manifest_sha256": predicted_source["manifest_sha256"],
        "source_collection_manifest_sha256": sha256(parent_collection_path),
        "source_hbb_observations_sha256": expected_observations,
        "native_rebuild_matches_saved_graphs": True,
        "geometry_is_hbb_detector_prediction_not_gt": True,
        "planner_executed": False,
        "detector_executed_in_this_diagnostic": False,
        "question_specific_answers_used_in_input": False,
        "terminal_vocabulary_additions": sorted(EXTRA_TERMINAL),
    }


def score_diagnostic(queries, graphs, results, experiment):
    # Reuse the exact tested process-local terminal vocabulary and shared-error
    # handling. The GT adapter does not use GT graphs internally: it passes its
    # argument graphs to the native scorer; replace only its diagnostic label.
    evaluation = score_gt_adapter(queries, graphs, results, experiment)
    evaluation["input_diagnostic"] = {
        "kind": "hbb_only_prediction_diagnostic",
        "baseline_run_id": BASELINE_ID,
        "graph_geometry_is_hbb_detector_prediction_not_ground_truth": True,
        "all_answer_labels_read_only_after_inference": True,
        "scoring_rules_unchanged": True,
        "known_terminal_status_additions": sorted(EXTRA_TERMINAL),
        "note": "This is a four-sample prediction diagnostic reusing frozen HBB observations; no live planner or detector was executed.",
    }
    return evaluation


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default=HBB_ID)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if not re.fullmatch(r"hbb_only_smoke4_[A-Za-z0-9_.-]+", args.run_id):
        p.error("Use hbb_only_smoke4_... run IDs to keep diagnostic artifacts isolated")
    if (exp9.RESULTS / args.run_id).exists():
        p.error("Run folder exists; choose a new run ID")
    old_loader, old_score = exp9.load_frozen_dataset, exp9.score_benchmark_after_all
    exp9.load_frozen_dataset = load_hbb_dataset
    exp9.score_benchmark_after_all = score_diagnostic
    try:
        cmd = ["--version-id", HBB_ID, "--run-id", args.run_id]
        if args.dry_run:
            cmd.append("--dry-run")
        return exp9.main(cmd)
    finally:
        exp9.load_frozen_dataset = old_loader
        exp9.score_benchmark_after_all = old_score


if __name__ == "__main__":
    sys.exit(main())
