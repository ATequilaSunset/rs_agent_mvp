#!/usr/bin/env python3
"""Four-sample annotated HBB diagnostic using the unchanged Exp9 runner.

This is not a predicted-data benchmark. Only the dataset-loading boundary and
the scorer's terminal-status vocabulary are adapted, within this process. All
inference planning, prompt construction, request execution, output validation,
and B/C sharing run through original Exp9 code. Annotation-derived full scene
graphs contain no question-specific answer labels. The common benchmark answer
labels are used by the original scorer after all selected cases terminate.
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

from rs_agent.spatial_graph import validate_spatial_graph
from wrj_scripts import run_exp9_spatial as exp9
from wrj_scripts import exp8_benchmark_scoring as scoring
from wrj_scripts.exp8_runtime import read_rows, sha256
from wrj_scripts.run_exp8_unified import index, load_frozen_dataset

GT_ID = "gt_hbb_smoke4_20261208_001"
GT_DIR = ROOT / "dataset" / "DIOR_unified_spatial" / GT_ID
PREDICTED_ID = "fixed_20261208_001"
BASELINE_ID = "smoke4_20261208_001"
BASELINE_DIR = exp9.RESULTS / BASELINE_ID
SAMPLE_IDS = tuple("dior-center-" + i for i in ("11896", "12011", "12091", "12129"))
CONDITIONS = ["A_full", "B_landmark", "C_optimized"]
# These are explicit terminal outputs of existing Exp9, not successful answers.
# They count as incorrect in the original scoring denominator.
EXTRA_TERMINAL = {
    "locator_preparation_failed",
    "landmark_ambiguous",
    "landmark_no_landmark",
    "landmark_insufficient_evidence",
    "landmark_invalid_response",
    "landmark_invalid_binding",
    "landmark_unsupported_rule",
    "landmark_invalid_graph",
}


def verify_baseline():
    baseline = exp9.read(BASELINE_DIR / "config.json")
    if baseline["source"]["version_id"] != PREDICTED_ID:
        raise ValueError("Prior smoke comparison source differs")
    if baseline["conditions"] != CONDITIONS or not baseline["shared_locator"]:
        raise ValueError("Prior smoke comparison conditions or shared locator differs")
    if list(exp9.CONDITIONS) != CONDITIONS:
        raise ValueError("Exp9 condition order changed")
    for file, expected in baseline["code_hashes"].items():
        if sha256(ROOT / file) != expected:
            raise ValueError("Exp9 code/config changed since prior smoke: " + file)
    common = exp9.read(exp9.EXP / "model_config.json")
    experiment = exp9.read(exp9.EXP / "experiment.json")
    options = {
        **experiment["inference_options"],
        "max_model_len": common["max_model_len"],
        "answer_max_tokens": common["answer_max_tokens"],
    }
    if common != baseline["common"] or experiment != baseline["experiment"] or options != baseline["options"]:
        raise ValueError("Exp9 parameters differ from prior smoke")
    return baseline


def load_gt_dataset(version):
    if version != GT_ID:
        raise ValueError("Only the fixed four-image GT diagnostic is permitted")
    baseline = verify_baseline()
    manifest_path = GT_DIR / "manifest.json"
    manifest = exp9.read(manifest_path)
    expected_fields = {
        "status": "diagnostic_frozen",
        "input_kind": "gt_hbb_annotation_diagnostic",
        "graph_schema": "spatial_v2",
        "graph_count": 4,
        "query_count": 4,
        "image_count": 4,
    }
    for field, expected in expected_fields.items():
        if manifest.get(field) != expected:
            raise ValueError("Invalid GT diagnostic manifest field: " + field)
    for file in ("graphs.jsonl", "queries.jsonl", "images.jsonl"):
        if sha256(GT_DIR / file) != manifest.get(file.replace(".jsonl", "_sha256")):
            raise ValueError("GT diagnostic dataset hash mismatch: " + file)
    queries = list(index(read_rows(GT_DIR / "queries.jsonl"), "sample_id").values())
    graphs = index(read_rows(GT_DIR / "graphs.jsonl"), "image_id")
    images = index(read_rows(GT_DIR / "images.jsonl"), "image_id")
    original_queries, _, predicted_source = load_frozen_dataset(PREDICTED_ID)
    if predicted_source["manifest_sha256"] != baseline["source"]["manifest_sha256"]:
        raise ValueError("Prior predicted dataset manifest changed")
    if tuple(q["sample_id"] for q in queries) != SAMPLE_IDS or queries != original_queries[:4]:
        raise ValueError("GT diagnostic public queries differ from the prior smoke questions")
    if len(graphs) != 4 or set(graphs) != {q["image_id"] for q in queries} or set(images) != set(graphs):
        raise ValueError("GT diagnostic dataset coverage mismatch")
    for image_id, row in graphs.items():
        graph = row["TEXT"]
        size = images[image_id].get("image_size", {})
        validate_spatial_graph(graph, width=size.get("width"), height=size.get("height"))
        if graph["metadata"].get("measurement_sources") != ["hbb_detect"]:
            raise ValueError("GT-HBB diagnostic must contain only annotation-backed HBB geometry")
        if any(
            set(n.get("attributes", {})) & {"obb_corners", "axis_orientation_deg", "mask_path", "mask_sha256", "area_px2"}
            for n in graph["E"]
        ):
            raise ValueError("GT-HBB diagnostic cannot claim OBB or mask measurements")
    return queries, graphs, {
        "kind": "gt_hbb_annotation_diagnostic",
        "version_id": version,
        "manifest_sha256": sha256(manifest_path),
        "path": str(GT_DIR),
        "baseline_run_id": BASELINE_ID,
        "baseline_config_sha256": sha256(BASELINE_DIR / "config.json"),
        "baseline_code_hashes_verified": True,
        "baseline_parameters_verified": True,
        "diagnostic_runner_sha256": sha256(Path(__file__)),
        "public_queries_identical_to_baseline": True,
        "geometry_is_gt_annotation_not_detector_output": True,
        "question_specific_answers_used_in_input": False,
        "terminal_vocabulary_additions": sorted(EXTRA_TERMINAL),
    }


def score_diagnostic(queries, graphs, results, experiment):
    # Extend only the scorer's set of known final Exp9 statuses. Preserve
    # observations and answers (including nulls), and the original metrics.
    previous_terminal = scoring.TERMINAL
    scoring.TERMINAL = previous_terminal | EXTRA_TERMINAL
    checked = copy.deepcopy(results)
    try:
        # Shared failed locator calls are terminal only if the actual source
        # call is a finished API error for the identical request. The native
        # scorer labels that terminal request api_error; normalize in this
        # private scoring copy after verifying it, never in saved artifacts.
        for condition, rows in checked.items():
            for result in rows:
                for attempt in result.get("actual_completion_attempts", []):
                    if attempt.get("status") != "reused_api_error":
                        continue
                    source_path = Path(attempt["reused_from"])
                    source = exp9.read(source_path / "attempt.json")
                    if (
                        attempt.get("actual_api_call") is not False
                        or attempt.get("stage") != "landmark"
                        or not attempt.get("finished_at_utc")
                        or source.get("actual_api_call") is not True
                        or source.get("status") != "api_error"
                        or source.get("stage") != "landmark"
                        or not source.get("finished_at_utc")
                        or source.get("request_sha256") != attempt.get("request_sha256")
                        or source.get("request_sha256") != attempt.get("source_request_sha256")
                    ):
                        raise ValueError("Refuse scoring unverified shared API error")
                    attempt["status"] = "api_error"
        evaluation = scoring.score_benchmark_after_all(queries, graphs, checked, experiment)
    finally:
        scoring.TERMINAL = previous_terminal
    evaluation["input_diagnostic"] = {
        "kind": "gt_hbb_annotation_diagnostic",
        "baseline_run_id": BASELINE_ID,
        "graph_geometry_is_ground_truth_hbb_not_detector_prediction": True,
        "all_answer_labels_read_only_after_inference": True,
        "scoring_rules_unchanged": True,
        "known_terminal_status_additions": sorted(EXTRA_TERMINAL),
        "note": "This is a four-sample downstream-only test, not a unified predicted-graph end-to-end result.",
    }
    return evaluation


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default=GT_ID)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if not re.fullmatch(r"gt_hbb_smoke4_[A-Za-z0-9_.-]+", args.run_id):
        p.error("Use gt_hbb_smoke4_... run IDs to keep GT diagnostic artifacts isolated")
    if (exp9.RESULTS / args.run_id).exists():
        p.error("Run folder exists; choose a new run ID")
    # Inject only the validated, explicitly labelled diagnostic loader and
    # terminal scorer adapter into the original runner's local module symbols.
    # No source file modifications or persistent patching of Exp9 are needed.
    old_loader, old_score = exp9.load_frozen_dataset, exp9.score_benchmark_after_all
    exp9.load_frozen_dataset = load_gt_dataset
    exp9.score_benchmark_after_all = score_diagnostic
    try:
        cmd = ["--version-id", GT_ID, "--run-id", args.run_id]
        if args.dry_run:
            cmd.append("--dry-run")
        return exp9.main(cmd)
    finally:
        exp9.load_frozen_dataset = old_loader
        exp9.score_benchmark_after_all = old_score


if __name__ == "__main__":
    sys.exit(main())
