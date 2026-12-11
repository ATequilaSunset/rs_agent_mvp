#!/usr/bin/env python3
"""Six-query OBB/SAM3 diagnostic on exact cached task-selected observations.

Unlike the full frozen three-source graph, this diagnostic uses OBB only for
SR14/SR24 and HBB+SAM3 for SR01/SR20/SR29/SR30. Those are explicit diagnostic
selections, not recorded planner decisions. This runner processes the selected
native Spatial_v2 inputs with exactly the original Exp9 runner, prompts and
parameters. Only its validated dataset-loading edge and terminal-status
scoring vocabulary are adapted inside this process. No detector or planner
runs here, no answer labels are read in preflight or model inputs.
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
    BASELINE_DIR, BASELINE_ID, EXTRA_TERMINAL, PREDICTED_ID,
    score_diagnostic as score_gt_adapter, verify_baseline,
)

DIAGNOSTIC_ID = "obb_sam3_smoke6_20261208_001"
KIND = "task_tool_selected_prediction_diagnostic"
DATASET = ROOT / "dataset" / "DIOR_unified_spatial" / DIAGNOSTIC_ID
PARENT = ROOT / "dataset" / "DIOR_unified_spatial" / "benchmark_77" / "versions" / PREDICTED_ID
TASK_IDS = ("SR01", "SR14", "SR20", "SR24", "SR29", "SR30")
SAMPLE_IDS = tuple("dior-spatial-" + tid for tid in TASK_IDS)
TOOL_SELECTION = {
    "03308": ["hbb_detect", "segment_objects"],
    "12091": ["obb_detect"],
    "12996": ["hbb_detect", "segment_objects"],
    "13930": ["obb_detect"],
    "18404": ["hbb_detect", "segment_objects"],
}


def load_modality_dataset(version):
    if version != DIAGNOSTIC_ID:
        raise ValueError("Only the fixed six-query OBB/SAM3 diagnostic is permitted")
    baseline = verify_baseline()
    manifest_path = DATASET / "manifest.json"
    manifest = exp9.read(manifest_path)
    expected_fields = {
        "status": "diagnostic_frozen",
        "version_id": DIAGNOSTIC_ID,
        "input_kind": KIND,
        "graph_schema": "spatial_v2",
        "graph_count": 5,
        "query_count": 6,
        "image_count": 5,
        "measurement_sources": ["hbb_detect", "obb_detect", "segment_objects"],
        "source_tool_selection": TOOL_SELECTION,
        "planner_executed": False,
        "detector_executed": False,
        "model_inference_performed": False,
        "gold_read": False,
    }
    for field, expected in expected_fields.items():
        if manifest.get(field) != expected:
            raise ValueError("Invalid modality diagnostic manifest field: " + field)
    for file, field in (("graphs.jsonl", "graphs_sha256"), ("queries.jsonl", "queries_sha256"),
                        ("images.jsonl", "images_sha256"), ("observation_audit.json", "observation_audit_sha256")):
        if sha256(DATASET / file) != manifest.get(field):
            raise ValueError("Modality diagnostic dataset hash mismatch: " + file)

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
        raise ValueError("Modality diagnostic manifest names a different raw source")
    code_hashes = source_hashes()
    if (collection.get("status") != "collected" or collection.get("gold_read") is not False
            or collection.get("image_errors") or collection.get("config_and_code_sha256") != code_hashes
            or parent_manifest.get("config_and_code_sha256") != code_hashes
            or manifest.get("config_and_code_sha256") != code_hashes):
        raise ValueError("Source collection or graph producer changed")
    for key in ("spatial_policy", "fusion_iou_threshold"):
        if manifest.get(key) != collection.get(key) or collection.get(key) != parent_manifest.get(key):
            raise ValueError("Modality diagnostic policy differs from frozen collection: " + key)
    if sha256(PARENT / "capabilities.json") != collection.get("capabilities_sha256"):
        raise ValueError("Frozen capability snapshot changed")
    capabilities = exp9.read(PARENT / "capabilities.json")

    queries = list(index(read_rows(DATASET / "queries.jsonl"), "sample_id").values())
    graphs = index(read_rows(DATASET / "graphs.jsonl"), "image_id")
    images = index(read_rows(DATASET / "images.jsonl"), "image_id")
    original_images = index(read_rows(PARENT / "images.jsonl"), "image_id")
    collected_images = index(collection["observations"], "image_id")
    if (tuple(q["task_id"] for q in queries) != TASK_IDS
            or tuple(q["sample_id"] for q in queries) != SAMPLE_IDS
            or queries != [q for q in original_queries if q["sample_id"] in SAMPLE_IDS]
            or any(q.get("source_dataset") != "pilot27" for q in queries)):
        raise ValueError("Modality diagnostic public queries differ from the frozen six-question Pilot27 subset")
    expected_image_ids = {q["image_id"] for q in queries}
    if (len(graphs) != 5 or set(graphs) != expected_image_ids or set(images) != expected_image_ids
            or set(TOOL_SELECTION) != expected_image_ids):
        raise ValueError("Modality diagnostic coverage mismatch")
    if any(q["requires_masks"] != ("segment_objects" in TOOL_SELECTION[q["image_id"]]) for q in queries):
        raise ValueError("Tool selection differs from the declared mask requirement")

    expected_observations, expected_artifacts = {}, {}
    for image_id, row in graphs.items():
        image = images[image_id]
        if image != original_images[image_id] or sha256(ROOT / image["image_path"]) != image["image_sha256"]:
            raise ValueError("Source image differs from frozen snapshot: " + image_id)
        item = collected_images[image_id]
        tools = TOOL_SELECTION[image_id]
        if item["image_sha256"] != image["image_sha256"] or not set(tools) <= set(item["tools"]):
            raise ValueError("No matching observations in frozen collection: " + image_id)
        observations = []
        hbb = None
        for tool in tools:
            relative = f"observations/{image_id}/{tool}.json"
            file = PARENT / relative
            expected_observations[relative] = item["files_sha256"][relative]
            if sha256(file) != expected_observations[relative]:
                raise ValueError("Raw observation hash mismatch: " + relative)
            artifact_prefix = f"observations/{image_id}/artifacts/{tool}/"
            artifacts = {name: digest for name, digest in item["files_sha256"].items()
                         if name.startswith(artifact_prefix)}
            for name, digest in artifacts.items():
                expected_artifacts[name] = digest
                if sha256(PARENT / name) != digest:
                    raise ValueError("Raw artifact hash mismatch: " + name)
            observation = exp9.read(file)
            verify_observation(image, tool, observation, capabilities[tool], hbb=hbb)
            if tool == "hbb_detect":
                hbb = observation
            for d in observation["detections"]:
                if d.get("mask_path"):
                    mask = Path(d["mask_path"]).resolve(strict=True)
                    rel = str(mask.relative_to(PARENT.resolve()))
                    if rel not in artifacts:
                        raise ValueError("Observation uses an untracked mask artifact: " + rel)
            observations.append(observation)
        graph = row["TEXT"]
        size = image["image_size"]
        validate_spatial_graph(graph, width=size["width"], height=size["height"])
        if graph["metadata"].get("measurement_sources") != tools:
            raise ValueError("Graph tool provenance differs from task selection: " + image_id)
        rebuilt = build_spatial_graph(
            spatial_nodes(observations, collection["fusion_iou_threshold"]),
            policy=collection["spatial_policy"], measurement_sources=tools,
            image_size=size, iou_threshold=collection["fusion_iou_threshold"],
        )
        if rebuilt != graph:
            raise ValueError("Graph differs from native rebuild of exact frozen observations: " + image_id)
    if manifest.get("source_observations_sha256") != expected_observations:
        raise ValueError("Raw observation manifest coverage mismatch")
    if manifest.get("source_artifacts_sha256") != expected_artifacts:
        raise ValueError("Raw artifact manifest coverage mismatch")
    return queries, graphs, {
        "kind": KIND,
        "version_id": version,
        "manifest_sha256": sha256(manifest_path),
        "path": str(DATASET),
        "baseline_run_id": BASELINE_ID,
        "baseline_config_sha256": sha256(BASELINE_DIR / "config.json"),
        "baseline_code_hashes_verified": True,
        "baseline_parameters_verified": True,
        "diagnostic_runner_sha256": sha256(Path(__file__)),
        "public_queries_identical_to_frozen_pilot_subset": True,
        "source_tool_selection": TOOL_SELECTION,
        "source_frozen_manifest_sha256": predicted_source["manifest_sha256"],
        "source_collection_manifest_sha256": sha256(parent_collection_path),
        "source_observations_sha256": expected_observations,
        "source_artifact_count_verified": len(expected_artifacts),
        "native_rebuild_matches_saved_graphs": True,
        "geometry_is_detector_prediction_not_gt": True,
        "planner_executed": False,
        "detector_executed_in_this_diagnostic": False,
        "question_specific_answers_used_in_input": False,
        "terminal_vocabulary_additions": sorted(EXTRA_TERMINAL),
    }


def score_diagnostic(queries, graphs, results, experiment):
    # The GT adapter only adds terminal statuses in this process; it passes its
    # input graphs/queries to the original scorer. No GT inputs are substituted.
    evaluation = score_gt_adapter(queries, graphs, results, experiment)
    evaluation["input_diagnostic"] = {
        "kind": KIND,
        "baseline_run_id": BASELINE_ID,
        "graph_geometry_is_detector_prediction_not_ground_truth": True,
        "all_answer_labels_read_only_after_inference": True,
        "scoring_rules_unchanged": True,
        "known_terminal_status_additions": sorted(EXTRA_TERMINAL),
        "note": ("Six selected Pilot27 questions using frozen OBB-only or HBB+SAM3 observations; "
                 "no live planner or detector. Only matching-revision eligible draft answers are scored, "
                 "and missing or stale drafts remain unscored."),
    }
    return evaluation


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default=DIAGNOSTIC_ID)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if not re.fullmatch(r"obb_sam3_smoke6_[A-Za-z0-9_.-]+", args.run_id):
        p.error("Use obb_sam3_smoke6_... run IDs to keep diagnostic artifacts isolated")
    if (exp9.RESULTS / args.run_id).exists():
        p.error("Run folder exists; choose a new run ID")
    old_loader, old_score = exp9.load_frozen_dataset, exp9.score_benchmark_after_all
    exp9.load_frozen_dataset = load_modality_dataset
    exp9.score_benchmark_after_all = score_diagnostic
    try:
        cmd = ["--version-id", DIAGNOSTIC_ID, "--run-id", args.run_id]
        if args.dry_run:
            cmd.append("--dry-run")
        return exp9.main(cmd)
    finally:
        exp9.load_frozen_dataset = old_loader
        exp9.score_benchmark_after_all = old_score


if __name__ == "__main__":
    sys.exit(main())
