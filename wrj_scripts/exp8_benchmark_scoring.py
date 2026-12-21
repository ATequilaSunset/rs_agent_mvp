"""Post-inference scoring for Exp8's two distinct benchmark sources.

Center50's reference objects are annotated HBBs, not IDs from a predicted
Spatial_v2 graph. Pilot27 retains its draft answer and revision policy. Gold
files are opened only *after* every selected condition is terminal and aligned
with the frozen public queries. This module is never used to build prompts.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.categories import canonical_category as perception_category
from rs_agent.query_graph import canonical_category as query_category

if __package__:
    from .exp8_runtime import read_rows, sha256
else:
    from exp8_runtime import read_rows, sha256

SOURCES = ("center50", "pilot27")
TERMINAL = {
    "completed", "completed_null", "context_overflow", "unsupported_query",
    "invalid_landmark_response", "deferred_ambiguous", "deferred_no_landmark",
    "projection_error", "api_error", "invalid_answer_response", "pipeline_error", "needs_evidence",
}


def _index(rows, field):
    result = {}
    for row in rows:
        identifier = row.get(field)
        if not isinstance(identifier, str) or not identifier or identifier in result:
            raise ValueError(f"Invalid or duplicate {field}: {identifier!r}")
        result[identifier] = row
    return result


def _source(query):
    source = query.get("source_dataset")
    if source is None:
        # Pilot-only Exp8 metadata prepared before benchmark_77 had no key.
        sid = query.get("sample_id", "")
        if sid.startswith("dior-spatial-"):
            source = "pilot27"
        elif sid.startswith("dior-center-"):
            source = "center50"
    if source not in SOURCES:
        raise ValueError(f"Unknown benchmark source {source!r}")
    return source


def _assert_terminal(queries, results):
    """Reject incomplete or misaligned results before opening any gold files."""
    _index(queries, "sample_id")
    if not queries or not isinstance(results, dict) or not results:
        raise ValueError("Scoring requires queries and at least one completed condition")
    for condition, rows in results.items():
        if not isinstance(rows, list) or len(rows) != len(queries):
            raise ValueError(f"Refuse scoring incomplete condition {condition}")
        for query, result in zip(queries, rows):
            if (query["sample_id"] != result.get("sample_id")
                    or result.get("image_id", query["image_id"]) != query["image_id"]
                    or result.get("condition", condition) != condition
                    or result.get("answer_kind", query["answer_kind"]) != query["answer_kind"]):
                raise ValueError(f"Result identity/order differs from frozen input: {condition}")
            if result.get("status") not in TERMINAL:
                raise ValueError(f"Refuse scoring nonterminal sample {query['sample_id']}")
            if any(a.get("status") not in {"completed", "api_error"}
                   for a in result.get("actual_completion_attempts", [])):
                raise ValueError(f"Refuse scoring unfinished request {query['sample_id']}")


def _finite(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def _bbox(box):
    return (isinstance(box, list) and len(box) == 4 and all(_finite(v) for v in box)
            and box[2] > box[0] and box[3] > box[1])


def iou(a, b):
    if not _bbox(a) or not _bbox(b):
        return 0.0
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - intersection
    return intersection / union if union > 0 else 0.0


def _category(label):
    if not isinstance(label, str) or not label.strip():
        return None
    raw = query_category(label) or perception_category(label)
    return None if raw is None or raw.startswith("unmapped:") else raw


def _perfect_match(edges, n):
    """Maximum cardinality bipartite matching, not a greedy overlap choice."""
    matched = {}

    def visit(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or visit(matched[j], seen):
                matched[j] = i
                return True
        return False

    return all(visit(i, set()) for i in range(n))


def match_boxes(pred, gold, *, ordered, threshold):
    if not isinstance(pred, list) or not isinstance(gold, list) or len(pred) != len(gold):
        return False
    if not all(_bbox(b) for b in pred + gold):
        return False
    if ordered:
        return all(iou(a, b) >= threshold for a, b in zip(pred, gold))
    edges = [[j for j, b in enumerate(gold) if iou(a, b) >= threshold] for a in pred]
    return _perfect_match(edges, len(pred))


def match_center_objects(pred, gold, threshold):
    """Unordered complete category+IoU match of predicted objects to annotations."""
    if not isinstance(pred, list) or not isinstance(gold, list) or len(pred) != len(gold):
        return False
    if not all(isinstance(o, dict) and _bbox(o.get("bbox")) and _category(o.get("category"))
               for o in pred + gold):
        return False
    edges = [[j for j, b in enumerate(gold)
              if _category(a["category"]) == _category(b["category"])
              and iou(a["bbox"], b["bbox"]) >= threshold] for a in pred]
    return _perfect_match(edges, len(pred))


def _prediction_objects(query, ids, graphs):
    """Return real full-graph objects or None for invalid model ID lists."""
    if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids) or len(ids) != len(set(ids)):
        return None
    by_id = _index(graphs[query["image_id"]]["TEXT"]["E"], "id")
    if any(i not in by_id for i in ids):
        return None
    return [{k: by_id[i].get(k) for k in ("id", "category", "bbox")} for i in ids]


def _base_row(query, result, condition, separate):
    row = {
        "sample_id": query["sample_id"], "image_id": query["image_id"],
        "source_dataset": _source(query), "condition": condition,
        "answer_kind": query["answer_kind"], "status": result["status"],
        "prediction": result.get("answer") if result["status"] == "completed" else None,
        "correct": None,
    }
    if separate:
        valid = result.get("answer_status") == "valid"
        passed = result["status"] == "completed"
        if valid and (result["status"] not in {"completed", "invalid_answer_response", "needs_evidence"}
                      or result.get("answer_prediction") is None
                      or result.get("evidence_status") != ("passed" if passed else "failed")):
            raise ValueError("Inconsistent answer and evidence audit")
        if passed and (not valid or result["answer_prediction"] != result["answer"]):
            raise ValueError("Verified answer differs from the reported value")
        row.update(prediction=result["answer_prediction"] if valid else None,
                   answer_status=result.get("answer_status", "not_attempted"),
                   evidence_status=result.get("evidence_status", "not_evaluated"),
                   evidence_passed=passed if valid else None,
                   validation_error=result.get("error") if valid and not passed else None)
    return row


def _center_row(query, row, graphs, public, gold, threshold):
    sid, iid = query["sample_id"], query["image_id"]
    g, p = gold.get(sid), public.get(sid)
    if g is None:
        row["score_status"] = "unscored_no_center_reference"
        return row
    if (p is None or sid != f"dior-center-{iid}" or g.get("image_id") != iid
            or p.get("question") != query["query"] or g.get("question") != query["query"]
            or query["answer_kind"] != "bboxes" or p.get("task_type") != g.get("task_type")):
        row["score_status"] = "unscored_revision_mismatch"
        return row
    expected = g.get("answer", {}).get("objects")
    if not isinstance(expected, list) or not all(isinstance(o, dict) and _bbox(o.get("bbox")) and _category(o.get("category")) for o in expected):
        row["score_status"] = "unscored_invalid_center_reference"
        return row
    row.update(score_status="center50_scored", gold_objects=expected, correct=False)
    if row["prediction"] is not None:
        pred = _prediction_objects(query, row["prediction"], graphs)
        if pred is not None:
            row["predicted_objects"] = pred
            row["predicted_bboxes"] = [o["bbox"] for o in pred]
            row["correct"] = match_center_objects(pred, expected, threshold)
        else:
            row["prediction_error"] = "invalid_predicted_id_list"
    return row


def _pilot_row(query, row, graphs, public, draft, revision, threshold, distance_tolerance):
    tid = query["task_id"]
    d, p, rev = draft.get(tid), public.get(tid), revision.get(tid)
    row["score_status"] = "unscored_no_reviewed_draft"
    if not d or d.get("status") != "computed_draft_pending_review":
        return row
    if (not p or not rev or p["question"] != query["query"] or rev["question"] != query["query"]
            or p["answer_kind"] != query["answer_kind"] or rev["answer_kind"] != query["answer_kind"]
            or d["sample_id"] != query["sample_id"] or d["image_id"] != query["image_id"]):
        row["score_status"] = "unscored_revision_mismatch"
        return row
    kind, expected, pred = query["answer_kind"], d["answer"], row["prediction"]
    row.update(score_status="draft_scored_pending_human_review", draft_answer=expected, correct=False)
    if pred is None:
        return row
    if kind in ("bboxes", "ordered_bboxes"):
        objects = _prediction_objects(query, pred, graphs)
        if objects is not None:
            boxes = [o["bbox"] for o in objects]
            row["predicted_bboxes"] = boxes
            row["correct"] = match_boxes(boxes, expected["bboxes"], ordered=kind == "ordered_bboxes", threshold=threshold)
        else:
            row["prediction_error"] = "invalid_predicted_id_list"
    elif kind == "distance_px":
        row["correct"] = (_finite(pred) and _finite(expected[kind])
                          and math.isclose(pred, expected[kind], rel_tol=0, abs_tol=distance_tolerance))
    else:
        actual = expected["value" if kind == "boolean" else kind]
        row["correct"] = type(pred) is type(actual) and pred == actual
    return row


def _metrics(rows, separate=False):
    eligible = [r for r in rows if r["correct"] is not None]
    correct = sum(r["correct"] is True for r in eligible)
    metrics = {"samples": len(rows), "eligible_scored_samples": len(eligible),
               "correct": correct, "unscored": len(rows) - len(eligible),
               "accuracy": correct / len(eligible) if eligible else None}
    if separate:
        evaluated = [r for r in rows if r["evidence_passed"] is not None]
        passed = sum(r["evidence_passed"] for r in evaluated)
        joint = sum(r["joint_correct"] for r in eligible)
        metrics.update(answer_correct=correct, answer_accuracy=metrics["accuracy"],
                       evidence_evaluated=len(evaluated), evidence_passed=passed,
                       evidence_pass_rate=passed / len(evaluated) if evaluated else None,
                       joint_correct=joint, joint_accuracy=joint / len(eligible) if eligible else None)
    return metrics


def score_benchmark_after_all(queries, graphs, results, experiment, *, root=ROOT):
    """Evaluate the combined benchmark only after all selected runs terminate.

    The Center50 score includes all matching-revision labeled rows even for
    failures and abstentions. The Pilot27 score uses only matching-revision
    computed drafts (pending human review); no-answer drafts are unscored.
    """
    _assert_terminal(queries, results)
    threshold = experiment["bbox_iou_threshold"]
    tolerance = experiment["distance_absolute_tolerance_px"]
    if not _finite(threshold) or not 0 < threshold <= 1 or not _finite(tolerance) or tolerance < 0:
        raise ValueError("Invalid predeclared evaluation thresholds")
    root = Path(root)
    source_set = {_source(q) for q in queries}
    center, pilot = root / "dataset/DIOR_center_relative_50", root / "dataset/DIOR_spatial_reasoning_pilot"
    paths, public_center, center_gold, public_pilot, pilot_draft, pilot_revision = {}, {}, {}, {}, {}, {}
    if "center50" in source_set:
        paths.update(center50_public=center / "inputs.jsonl", center50_gold=center / "ground_truth.jsonl")
        public_center = _index(read_rows(paths["center50_public"]), "sample_id")
        center_gold = _index(read_rows(paths["center50_gold"]), "sample_id")
    if "pilot27" in source_set:
        paths.update(pilot27_public=pilot / "questions_modified.jsonl", pilot27_draft=pilot / "ground_truth_draft.jsonl",
                     pilot27_revision=pilot / "private_plan.jsonl")
        public_pilot = _index(read_rows(paths["pilot27_public"]), "task_id")
        pilot_draft = _index(read_rows(paths["pilot27_draft"]), "task_id")
        pilot_revision = _index(read_rows(paths["pilot27_revision"]), "task_id")
    separate = experiment.get("separate_answer_evidence", False)
    groups = {}
    for condition, results_rows in results.items():
        rows = []
        for query, result in zip(queries, results_rows):
            row = _base_row(query, result, condition, separate)
            if row["source_dataset"] == "center50":
                row = _center_row(query, row, graphs, public_center, center_gold, threshold)
            else:
                row = _pilot_row(query, row, graphs, public_pilot, pilot_draft, pilot_revision, threshold, tolerance)
            if separate:
                row["answer_correct"] = row["correct"]
                row["joint_correct"] = (None if row["correct"] is None
                                        else row["correct"] and row["evidence_passed"] is True)
            rows.append(row)
        breakdown = {s: _metrics([r for r in rows if r["source_dataset"] == s], separate) for s in SOURCES}
        groups[condition] = {**_metrics(rows, separate), "eligible_draft_samples": breakdown["pilot27"]["eligible_scored_samples"],
                             "by_source": breakdown, "rows": rows}
    return {
        "status": "mixed_reference_and_draft_scores",
        "gold_read_after_all_selected_conditions": True,
        "source_sha256": {k: sha256(path) for k, path in paths.items()},
        "draft_sha256": sha256(paths["pilot27_draft"]) if "pilot27_draft" in paths else None,
        "combined_denominator": "matching-revision Center50 annotations plus matching-revision Pilot27 drafts pending human review; not all questions are necessarily scoreable",
        "rules": {
            "center50": "complete unordered one-to-one matching by canonical category and bbox IoU; historical ground-truth IDs cannot equal predicted graph IDs",
            "pilot27": "computed_draft_pending_review and matching public/private revision; bbox complete IoU matching or ordered pairs; exact typed answers except distance tolerance",
            "bbox_iou_threshold": threshold, "distance_absolute_tolerance_px": tolerance,
            "failures": "missing or invalid answers count as incorrect for eligible labels; missing or stale labels unscored",
            **({"accuracy": "answer alone, including typed predictions with failed evidence",
                "evidence_pass_rate": "strict protocol and evidence passes among valid non-null predictions, independent of gold",
                "joint_accuracy": "correct answer and strict validation pass among eligible labels"} if separate else {}),
            "geometry": "predicted fused bbox may differ from annotated HBB; score is end-to-end on fixed predicted graph, not historical ground-truth-ID accuracy",
        },
        "groups": groups,
    }
