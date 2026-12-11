#!/usr/bin/env python3
"""20-question task-selected cached detector prediction diagnostic.

Exp9 receives native Spatial_v2 graphs rebuilt from verified frozen observations.
The public subset, source selections, and baseballfield-only SAM3 projection
are explicit diagnostic choices, not recorded planner runs. Native Exp9 prompts,
parameters, graph policy and answer scoring are unchanged. The diagnostic runner
only supplies the verified subset and original scorer's terminal-status adapter.
"""
from __future__ import annotations

import argparse
import copy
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

DIAGNOSTIC_ID = "expanded20_20261208_001"
KIND = "task_tool_selected_expanded_prediction_diagnostic"
DATASET = ROOT / "dataset" / "DIOR_unified_spatial" / DIAGNOSTIC_ID
PARENT = ROOT / "dataset" / "DIOR_unified_spatial" / "benchmark_77" / "versions" / PREDICTED_ID
HBB_IDS = ("12938", "12995", "14431", "14525", "15347", "16236", "17617", "18655",
           "18673", "23241", "20496", "22071", "22570")
PILOT_IDS = ("SR02", "SR08", "SR10", "SR12", "SR15", "SR17", "SR28")
SAMPLE_IDS = tuple("dior-center-" + i for i in HBB_IDS) + tuple("dior-spatial-" + i for i in PILOT_IDS)
TOOL_SELECTION = {
    **{i: ["hbb_detect"] for i in HBB_IDS},
    "03308": ["hbb_detect", "segment_objects"],
    "06967": ["hbb_detect", "obb_detect"],
    "07674": ["hbb_detect", "obb_detect"],
    "12011": ["hbb_detect", "segment_objects"],
    "12129": ["hbb_detect", "segment_objects"],
    "12301": ["obb_detect"],
    "17162": ["obb_detect"],
}
CATEGORY_PROJECTION = {"12011": ["baseballfield"]}
TASK_FAMILIES = {**{i: "hbb" for i in HBB_IDS}, "03308": "sam3", "06967": "sam3",
                 "07674": "obb", "12011": "sam3", "12129": "sam3", "12301": "obb", "17162": "obb"}


def verify_unavailable_manifest(manifest):
    unavailable = manifest.get("requested_unavailable")
    if not isinstance(unavailable, dict) or set(unavailable) != {"06967", "07674"}:
        raise ValueError("Missing explicit SR08/SR10 requested-measurement limitations")
    if (unavailable["06967"].get("tool") != "segment_objects"
            or set(unavailable["06967"].get("required_categories", [])) != {"bridge", "river_corridor"}
            or not unavailable["06967"].get("reason")
            or unavailable["07674"].get("tool") != "obb_detect"
            or not unavailable["07674"].get("required_measurement")
            or not unavailable["07674"].get("reason")):
        raise ValueError("Invalid requested-measurement limitations")
    return unavailable


def load_expanded_dataset(version):
    if version != DIAGNOSTIC_ID:
        raise ValueError("Only the fixed expanded20 diagnostic is permitted")
    baseline = verify_baseline()
    manifest_path = DATASET / "manifest.json"
    manifest = exp9.read(manifest_path)
    expected_fields = {
        "status": "diagnostic_frozen", "version_id": DIAGNOSTIC_ID, "input_kind": KIND,
        "graph_schema": "spatial_v2", "graph_count": 20, "query_count": 20, "image_count": 20,
        "measurement_sources": ["hbb_detect", "obb_detect", "segment_objects"],
        "source_tool_selection": TOOL_SELECTION, "source_segmentation_category_projection": CATEGORY_PROJECTION,
        "task_families": TASK_FAMILIES,
        "planner_executed": False, "detector_executed": False,
        "model_inference_performed": False, "gold_read": False,
    }
    for field, expected in expected_fields.items():
        if manifest.get(field) != expected:
            raise ValueError("Invalid expanded diagnostic manifest field: " + field)
    unavailable = verify_unavailable_manifest(manifest)
    for file, field in (("graphs.jsonl", "graphs_sha256"), ("queries.jsonl", "queries_sha256"),
                        ("images.jsonl", "images_sha256"), ("observation_audit.json", "observation_audit_sha256")):
        if sha256(DATASET / file) != manifest.get(field):
            raise ValueError("Expanded diagnostic dataset hash mismatch: " + file)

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
        raise ValueError("Expanded diagnostic manifest names a different raw source")
    code_hashes = source_hashes()
    if (collection.get("status") != "collected" or collection.get("gold_read") is not False
            or collection.get("image_errors") or collection.get("config_and_code_sha256") != code_hashes
            or parent_manifest.get("config_and_code_sha256") != code_hashes
            or manifest.get("config_and_code_sha256") != code_hashes):
        raise ValueError("Source collection or graph producer changed")
    for key in ("spatial_policy", "fusion_iou_threshold"):
        if manifest.get(key) != collection.get(key) or collection.get(key) != parent_manifest.get(key):
            raise ValueError("Expanded diagnostic policy differs from frozen collection: " + key)
    if sha256(PARENT / "capabilities.json") != collection.get("capabilities_sha256"):
        raise ValueError("Frozen capability snapshot changed")
    capabilities = exp9.read(PARENT / "capabilities.json")

    queries = list(index(read_rows(DATASET / "queries.jsonl"), "sample_id").values())
    graphs = index(read_rows(DATASET / "graphs.jsonl"), "image_id")
    images = index(read_rows(DATASET / "images.jsonl"), "image_id")
    original_images = index(read_rows(PARENT / "images.jsonl"), "image_id")
    collected_images = index(collection["observations"], "image_id")
    if (tuple(q["sample_id"] for q in queries) != SAMPLE_IDS
            or queries != [q for q in original_queries if q["sample_id"] in SAMPLE_IDS]
            or any(q.get("source_dataset") != ("center50" if i < len(HBB_IDS) else "pilot27")
                   for i, q in enumerate(queries))):
        raise ValueError("Expanded diagnostic public queries differ from the frozen 20-question subset")
    expected_image_ids = {q["image_id"] for q in queries}
    if (len(expected_image_ids) != 20 or len(graphs) != 20 or set(graphs) != expected_image_ids
            or set(images) != expected_image_ids or set(TOOL_SELECTION) != expected_image_ids):
        raise ValueError("Expanded diagnostic coverage mismatch")
    if any(q["requires_masks"] != (TASK_FAMILIES[q["image_id"]] == "sam3") for q in queries):
        raise ValueError("Task family differs from declared mask requirements")

    expected_observations, expected_artifacts = {}, {}
    omitted_observations, omitted_artifacts = {}, {}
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
        def read_verified(tool, *, selected=True):
            relative = f"observations/{image_id}/{tool}.json"
            file = PARENT / relative
            observations_audit = expected_observations if selected else omitted_observations
            artifacts_audit = expected_artifacts if selected else omitted_artifacts
            observations_audit[relative] = item["files_sha256"][relative]
            if sha256(file) != observations_audit[relative]:
                raise ValueError("Raw observation hash mismatch: " + relative)
            artifact_prefix = f"observations/{image_id}/artifacts/{tool}/"
            artifacts = {name: digest for name, digest in item["files_sha256"].items()
                         if name.startswith(artifact_prefix)}
            for name, digest in artifacts.items():
                artifacts_audit[name] = digest
                if sha256(PARENT / name) != digest:
                    raise ValueError("Raw artifact hash mismatch: " + name)
            raw = exp9.read(file)
            verify_observation(image, tool, raw, capabilities[tool], hbb=hbb)
            for d in raw["detections"]:
                if d.get("mask_path"):
                    mask = Path(d["mask_path"]).resolve(strict=True)
                    rel = str(mask.relative_to(PARENT.resolve()))
                    if rel not in artifacts:
                        raise ValueError("Observation uses an untracked mask artifact: " + rel)
            return raw
        for tool in tools:
            observation = read_verified(tool)
            if tool == "hbb_detect":
                hbb = observation
            if image_id == "07674" and tool == "obb_detect" and observation["detections"]:
                raise ValueError("SR10 expected no OBB detections in the frozen observation")
            if tool == "segment_objects" and image_id in CATEGORY_PROJECTION:
                projected = copy.deepcopy(observation)
                categories = set(CATEGORY_PROJECTION[image_id])
                projected["detections"] = [d for d in observation["detections"] if d["category"] in categories]
                if not projected["detections"]:
                    raise ValueError("Unexpected empty projected SAM3 category: " + image_id)
                observations.append(projected)
            else:
                observations.append(observation)
        if image_id == "06967":
            # The cached Segment observation is from dam-only HBB guidance. It
            # has no bridge/river mask relevant to SR08. Verify the raw data
            # without treating the excluded observation as a selected source.
            omitted_sam3 = read_verified("segment_objects", selected=False)
            required = {"bridge", "river_corridor"}
            if (required & {d["category"] for d in hbb["detections"]}
                    or required & {d["category"] for d in omitted_sam3["detections"]}):
                raise ValueError("SR08 missing relevant SAM3 premise changed")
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
        "kind": KIND, "version_id": version, "manifest_sha256": sha256(manifest_path), "path": str(DATASET),
        "baseline_run_id": BASELINE_ID,
        "baseline_config_sha256": sha256(BASELINE_DIR / "config.json"),
        "baseline_code_hashes_verified": True, "baseline_parameters_verified": True,
        "diagnostic_runner_sha256": sha256(Path(__file__)),
        "public_queries_identical_to_frozen_subset": True,
        "source_tool_selection": TOOL_SELECTION,
        "source_segmentation_category_projection": CATEGORY_PROJECTION,
        "task_families": TASK_FAMILIES, "requested_unavailable": unavailable,
        "source_frozen_manifest_sha256": predicted_source["manifest_sha256"],
        "source_collection_manifest_sha256": sha256(parent_collection_path),
        "source_observations_sha256": expected_observations,
        "source_artifact_count_verified": len(expected_artifacts),
        "excluded_observations_sha256_verified": omitted_observations,
        "excluded_artifacts_sha256_verified": omitted_artifacts,
        "native_rebuild_matches_saved_graphs": True,
        "geometry_is_detector_prediction_not_gt": True, "planner_executed": False,
        "detector_executed_in_this_diagnostic": False,
        "question_specific_answers_used_in_input": False,
        "terminal_vocabulary_additions": sorted(EXTRA_TERMINAL),
    }


def score_diagnostic(queries, graphs, results, experiment):
    evaluation = score_gt_adapter(queries, graphs, results, experiment)
    evaluation["input_diagnostic"] = {
        "kind": KIND, "baseline_run_id": BASELINE_ID,
        "graph_geometry_is_detector_prediction_not_ground_truth": True,
        "all_answer_labels_read_only_after_inference": True,
        "scoring_rules_unchanged": True,
        "known_terminal_status_additions": sorted(EXTRA_TERMINAL),
        "note": ("Twenty unique images and public queries, 13 Center50 and 7 Pilot27, "
                 "with task-selected observations including explicit missing measurements, no live planner or detector. "
                 "Only matching-revision eligible answers are scored, and missing or stale drafts remain unscored."),
    }
    return evaluation


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default=DIAGNOSTIC_ID)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if not re.fullmatch(r"expanded20_[A-Za-z0-9_.-]+", args.run_id):
        p.error("Use expanded20_... run IDs to keep diagnostic artifacts isolated")
    if (exp9.RESULTS / args.run_id).exists():
        p.error("Run folder exists; choose a new run ID")
    old_loader, old_score = exp9.load_frozen_dataset, exp9.score_benchmark_after_all
    exp9.load_frozen_dataset = load_expanded_dataset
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
