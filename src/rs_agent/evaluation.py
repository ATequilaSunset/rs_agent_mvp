"""Pure object-set evaluation for graph-text QA; never invokes an LLM."""

from __future__ import annotations

import copy
import json
import math
from collections import Counter
from typing import Any

import numpy as np
from scipy.optimize import linear_sum_assignment

from .graph_io import DIOR_CATEGORY_ZH


_STATUSES = {"valid", "abstained", "invalid_response", "api_error", "context_error"}


def _category(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Object category must be a nonempty string")
    key = "".join(character for character in value.lower() if character.isalnum())
    return DIOR_CATEGORY_ZH.get(key, value.strip())


def _box(value):
    if not isinstance(value, list) or len(value) != 4 or any(
        isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in value
    ):
        raise ValueError("bbox requires four finite numeric coordinates")
    if value[0] >= value[2] or value[1] >= value[3]:
        raise ValueError("bbox must have positive area")
    return value


def _iou(a, b):
    intersection = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0.0, min(a[3], b[3]) - max(a[1], b[1])
    )
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - intersection
    return intersection / union


def _matches(predicted, gold, threshold):
    """Maximize matched object count first, then the sum of eligible IoUs."""
    if not predicted or not gold:
        return []
    ious = np.zeros((len(predicted), len(gold)), dtype=float)
    eligible = np.zeros_like(ious, dtype=bool)
    for pred_index, prediction in enumerate(predicted):
        for gold_index, target in enumerate(gold):
            if _category(prediction["category"]) == _category(target["category"]):
                overlap = _iou(prediction["bbox"], target["bbox"])
                ious[pred_index, gold_index] = overlap
                eligible[pred_index, gold_index] = overlap >= threshold
    # Losing one match cannot be offset by any possible total-IoU improvement.
    bonus = min(len(predicted), len(gold)) + 1
    scores = np.where(eligible, bonus + ious, 0.0)
    pred_indices, gold_indices = linear_sum_assignment(-scores)
    return [
        {"pred_index": int(p), "gold_index": int(g), "iou": float(ious[p, g])}
        for p, g in zip(pred_indices, gold_indices)
        if eligible[p, g]
    ]


def _index(rows, key, label):
    indexed = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get(key), str) or not row[key]:
            raise ValueError(f"{label} requires nonempty string {key}")
        if row[key] in indexed:
            raise ValueError(f"Duplicate {label} ID: {row[key]}")
        indexed[row[key]] = row
    return indexed


def _graph(row):
    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) != 2 or messages[1].get("role") != "user":
        raise ValueError(f"{row['id']}: expected the original two-message graph")
    payload = json.loads(messages[1]["content"])
    nodes = payload["TEXT"]["E"]
    if not isinstance(payload.get("query"), str) or not isinstance(nodes, list):
        raise ValueError(f"{row['id']}: invalid graph query/nodes")
    _index(nodes, "id", "node")
    for node in nodes:
        _category(node.get("category"))
        _box(node.get("bbox"))
    return payload["query"], nodes


def _accepted_objects(prediction, graph_nodes):
    identifiers = prediction.get("target_ids")
    if not isinstance(identifiers, list) or any(not isinstance(x, str) or not x for x in identifiers):
        raise ValueError("A valid response requires a list of string target_ids")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate target_ids are invalid; they are not silently deduplicated")
    graph_index = {node["id"]: node for node in graph_nodes}
    if any(identifier not in graph_index for identifier in identifiers):
        raise ValueError("target_ids includes an ID absent from this sample's graph")
    supplied = prediction.get("extracted_objects")
    if not isinstance(supplied, list):
        raise ValueError("A valid response requires extracted_objects")
    supplied_index = _index(supplied, "id", "extracted object")
    if set(supplied_index) != set(identifiers):
        raise ValueError("extracted_objects and target_ids do not identify the same objects")
    accepted = []
    for identifier in identifiers:
        source = graph_index[identifier]
        extracted = supplied_index[identifier]
        if extracted.get("category") != source["category"] or extracted.get("bbox") != source["bbox"]:
            raise ValueError("extracted object category/bbox differs from its graph node")
        accepted.append({key: copy.deepcopy(source[key]) for key in ("id", "category", "bbox")})
    return accepted


def _metrics(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": precision, "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0}


def evaluate_predictions(
    graph_rows: list[dict], predictions: list[dict], gold_rows: list[dict], iou_threshold=0.5
) -> tuple[list[dict], dict]:
    """Evaluate all supplied graph/gold samples, retaining abstentions/errors.

    Gold and graph ID sets must agree. Missing predictions become failed cases,
    while duplicates or unexpected IDs raise instead of shrinking the denominator.
    Only a valid, graph-grounded response can earn a true positive. Other states
    have TP=0, FN=all GT objects, and FP=len(target_ids) when it is a list.
    """
    if isinstance(iou_threshold, bool) or not isinstance(iou_threshold, (int, float)) or not math.isfinite(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold must be finite and in (0,1]")
    graphs = _index(graph_rows, "id", "graph")
    gold = _index(gold_rows, "sample_id", "gold")
    predicted = _index(predictions, "sample_id", "prediction")
    if not graphs or set(graphs) != set(gold):
        raise ValueError("Graph and gold IDs must be identical and nonempty")
    if set(predicted) - set(graphs):
        raise ValueError(f"Unexpected prediction IDs: {sorted(set(predicted) - set(graphs))}")

    results = []
    statuses = Counter()
    coverage_tp = covered_samples = zero_coverage = 0
    for sample_id, graph_row in graphs.items():
        question, nodes = _graph(graph_row)
        gold_row = gold[sample_id]
        if question != gold_row.get("question"):
            raise ValueError(f"{sample_id}: graph query differs from the unmodified gold question")
        answer = gold_row.get("answer")
        if not isinstance(answer, dict) or not isinstance(answer.get("objects"), list):
            raise ValueError(f"{sample_id}: gold answer requires objects")
        targets = answer["objects"]
        if type(answer.get("count")) is not int or answer["count"] != len(targets):
            raise ValueError(f"{sample_id}: gold answer.count disagrees with objects")
        for target in targets:
            _category(target.get("category"))
            _box(target.get("bbox"))

        prediction = predicted.get(sample_id, {"sample_id": sample_id, "status": "invalid_response",
                                               "target_ids": None, "extracted_objects": [],
                                               "error": "missing_prediction"})
        status = prediction.get("status")
        error = prediction.get("error")
        if not isinstance(status, str) or status not in _STATUSES:
            status, error = "invalid_response", "Unknown or missing prediction status"
        target_ids = prediction.get("target_ids")
        objects = copy.deepcopy(prediction.get("extracted_objects", []))
        if not isinstance(objects, list):
            objects = []
        if status == "valid":
            try:
                objects = _accepted_objects(prediction, nodes)
            except (KeyError, TypeError, ValueError) as exception:
                status, error = "invalid_response", str(exception)
        elif status == "abstained" and target_ids is not None:
            status, error = "invalid_response", "An abstention must use target_ids=null"
        matches = _matches(objects, targets, iou_threshold) if status == "valid" else []
        tp = len(matches)
        fp = len(objects) - tp if status == "valid" else len(target_ids) if isinstance(target_ids, list) else 0
        fn = len(targets) - tp
        metrics = _metrics(tp, fp, fn)
        answer_correct = status == "valid" and tp == len(objects) == len(targets)
        count_correct = status == "valid" and len(objects) == answer["count"]
        coverage_matches = _matches(nodes, targets, iou_threshold)
        available = len(coverage_matches)
        coverage_tp += available
        covered_samples += available == len(targets)
        zero_coverage += available == 0
        statuses[status] += 1
        if status != "valid":
            reason = status + (": " + str(error) if error else "")
        elif answer_correct:
            reason = "answer_set_matched"
        elif not objects:
            reason = "valid_empty_answer"
        else:
            reason = "unmatched_predictions_or_gold_targets"
        results.append({
            "sample_id": sample_id, "question": question, "status": status,
            "pred_target_ids": copy.deepcopy(target_ids), "predicted_objects": objects,
            "predicted_count": len(objects) if status == "valid" else None,
            "gold_count": answer["count"],
            "gold_answer": copy.deepcopy(answer), "matches": matches,
            "tp": tp, "fp": fp, "fn": fn, **metrics,
            "answer_set_correct": answer_correct, "count_correct": count_correct,
            "graph_answer_coverage": {
                "matched_gold_objects": available, "gold_objects": len(targets),
                "recall": available / len(targets) if targets else 0.0,
                "all_gold_answer_nodes_available": available == len(targets),
                "matches": [{"graph_index": match["pred_index"], "gold_index": match["gold_index"],
                             "iou": match["iou"]} for match in coverage_matches],
                "scope": "answer_node_availability_only_not_solvability",
            },
            "reason": reason,
        })

    n_samples = len(results)
    totals = {key: sum(row[key] for row in results) for key in ("tp", "fp", "fn")}
    total_gt = sum(len(row["gold_answer"]["objects"]) for row in results)
    exact_count = sum(row["answer_set_correct"] for row in results)
    correct_counts = sum(row["count_correct"] for row in results)
    summary = {
        "sample_count": n_samples, "iou_threshold": iou_threshold,
        "matching": "same_category_maximum_cardinality_then_total_iou_continuous_coordinates",
        "valid_count": statuses["valid"], "null_count": statuses["abstained"],
        "empty_count": sum(row["status"] == "valid" and row["pred_target_ids"] == [] for row in results),
        "invalid_count": sum(statuses[state] for state in ("invalid_response", "api_error", "context_error")),
        "status_counts": {state: statuses[state] for state in sorted(_STATUSES)},
        "exact_set_correct_count": exact_count, "exact_set_accuracy": exact_count / n_samples,
        "count_correct_count": correct_counts, "count_accuracy": correct_counts / n_samples,
        "total_gold_objects": total_gt, "total_predicted_objects": totals["tp"] + totals["fp"],
        "micro": {**totals, **_metrics(**totals)},
        "macro": {key: sum(row[key] for row in results) / n_samples for key in ("precision", "recall", "f1")},
        "graph_answer_coverage": {
            "matched_gold_objects": coverage_tp, "total_gold_objects": total_gt,
            "answer_node_recall_upper_bound": coverage_tp / total_gt if total_gt else 0.0,
            "fully_covered_samples": covered_samples,
            "exact_set_accuracy_upper_bound": covered_samples / n_samples,
            "zero_answer_coverage_samples": zero_coverage,
            "scope": "answer_node_availability_only_not_solvability",
        },
        "scoring": {"all_samples_retained": True, "answer_order_ignored": True,
                    "zero_prediction_precision": 0.0,
                    "only_valid_responses_can_receive_true_positives": True},
    }
    return results, summary
