"""Offline ID-based scoring and plots for a completed center50 A/B/C run.

This module never calls a model.  ``analyze`` verifies all 150 terminal attempt
records and frozen requests before opening the dataset's ground-truth body.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import sys
import textwrap
from collections import Counter
from urllib.parse import quote

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "results/exp_downstream/kb_center50_001"
TERMINAL = {"completed", "api_error", "context_error", "interrupted_unknown"}
CONDITIONS = ("A_baseline", "B_workflow", "C_retrieved_kb")
FONT_PATH = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               allow_nan=False) + "\n", encoding="utf-8")


def _jsonl(path, records):
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False,
                                           allow_nan=False) + "\n"
                                  for r in records), encoding="utf-8")


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class _DuplicateKey(ValueError):
    pass


def _parse_content(content, nodes):
    result = {
        "parse_status": "invalid_response", "raw_target_ids": None,
        "json_syntax_valid": False, "json_shape_valid": False,
        "output_contract_valid": False, "id_integrity_valid": None,
        "duplicate_json_keys": False, "duplicate_ids": [], "unknown_ids": [],
        "parse_error": None,
    }
    if not isinstance(content, str):
        result["parse_error"] = "Final content is absent or is not a string"
        return result

    def unique_fields(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise _DuplicateKey("Duplicate JSON key: " + key)
            obj[key] = value
        return obj

    def invalid_constant(value):
        raise ValueError("Non-JSON numeric constant: " + value)

    def finite(value):
        if isinstance(value, float):
            return math.isfinite(value)
        if isinstance(value, list):
            return all(finite(v) for v in value)
        if isinstance(value, dict):
            return all(finite(v) for v in value.values())
        return True

    try:
        obj = json.loads(content, object_pairs_hook=unique_fields,
                         parse_constant=invalid_constant)
        if not finite(obj):
            raise ValueError("Non-finite numeric value")
    except _DuplicateKey as error:
        result.update(json_syntax_valid=True, duplicate_json_keys=True,
                      parse_error=str(error))
        return result
    except (ValueError, TypeError, RecursionError, OverflowError) as error:
        result["parse_error"] = str(error)
        return result
    result["json_syntax_valid"] = True
    if not isinstance(obj, dict) or set(obj) != {"target_ids"}:
        result["raw_target_ids"] = obj.get("target_ids") if isinstance(obj, dict) else None
        result["parse_error"] = "Expected exactly the target_ids field"
        return result
    ids = obj["target_ids"]
    result["raw_target_ids"] = ids
    if ids is None:
        result.update(parse_status="abstained", json_shape_valid=True,
                      output_contract_valid=True)
        return result
    if not isinstance(ids, list) or any(not isinstance(value, str) for value in ids):
        result["parse_error"] = "target_ids must be null or a list of strings"
        return result
    result["json_shape_valid"] = True
    by_id = {node["id"] for node in nodes}
    duplicate = sorted(value for value, count in Counter(ids).items() if count > 1)
    unknown = sorted(set(ids) - by_id)
    result.update(duplicate_ids=duplicate, unknown_ids=unknown,
                  id_integrity_valid=not (duplicate or unknown))
    if duplicate or unknown:
        result["parse_error"] = "Duplicate or nonexistent graph node IDs"
        return result
    result.update(parse_status="valid", output_contract_valid=True)
    return result


def score_parse(content, nodes, gold_ids, *, finish_reason="stop",
                attempt_status="completed", fence_normalized=False):
    """Score one actual final-content string using exact graph IDs.

    ``target_ids`` contains only a usable prediction.  Unusable IDs remain in
    ``raw_target_ids`` for diagnosis, never for scoring or the valid plot layer.
    Fence normalization removes one sole outer Markdown fence, with no other
    extraction, ID repair, deduplication, or reordering.
    """
    if not isinstance(gold_ids, list) or any(not isinstance(v, str) for v in gold_ids):
        raise ValueError("gold_ids must be the offline ordered list of IDs")
    if len(set(gold_ids)) != len(gold_ids):
        raise ValueError("Duplicate gold ID")
    parsed = _parse_content(content, nodes)
    normalization = "raw final content"
    applied = False
    if fence_normalized and parsed["parse_status"] == "invalid_response" and isinstance(content, str):
        fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", content, re.DOTALL)
        if fence and "```" not in fence.group(1):
            parsed = _parse_content(fence.group(1), nodes)
            normalization = "sole outer Markdown fence removed; no other repairs"
            applied = True
    response_available = attempt_status == "completed"
    if not response_available:
        for key in ("json_syntax_valid", "json_shape_valid", "output_contract_valid",
                    "id_integrity_valid"):
            parsed[key] = None
        status = attempt_status
    elif finish_reason != "stop":
        status = "invalid_response"
    else:
        status = parsed["parse_status"]
    valid = response_available and finish_reason == "stop" and parsed["parse_status"] == "valid"
    ids = list(parsed["raw_target_ids"]) if valid else None
    predicted, expected = set(ids or []), set(gold_ids)
    tp, fp, fn = len(predicted & expected), len(predicted - expected), len(expected - predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
    return {
        **parsed, "status": status, "attempt_status": attempt_status,
        "finish_reason": finish_reason, "finish_valid": response_available and finish_reason == "stop",
        "prediction_valid": valid, "target_ids": ids,
        "normalization_applied": applied, "normalization_method": normalization,
        "abstained": response_available and parsed["parse_status"] == "abstained",
        "empty_selection": response_available and parsed["parse_status"] == "valid" and parsed["raw_target_ids"] == [],
        "output_limit": response_available and finish_reason == "length",
        "set_correct": valid and predicted == expected,
        "ordered_correct": valid and ids == gold_ids,
        "count_correct": valid and len(ids) == len(gold_ids),
        "predicted_count": len(predicted), "gold_count": len(gold_ids),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "missing_gold_ids": sorted(expected - predicted),
        "extra_prediction_ids": sorted(predicted - expected),
    }


def _load_terminal_run(output):
    """Gate all access to offline gold on the entire run being terminal."""
    freeze = _read(output / "plan_freeze.json")
    if (_sha(output / "plan.json") != freeze["plan_sha256"]
            or _sha(output / "frozen_requests.json") != freeze["requests_index_sha256"]):
        raise ValueError("Experiment plan or frozen-request index changed")
    plan = _read(output / "plan.json")
    frozen_requests = _read(output / "frozen_requests.json")
    samples = plan["samples"]
    conditions = [name for name, _ in plan["conditions"]]
    if len(samples) != 50 or conditions != list(CONDITIONS) or plan["planned_conditions"] != 150:
        raise ValueError("Expected the frozen 50-sample, three-condition, 150-case plan")
    if len({sample["sample_id"] for sample in samples}) != 50:
        raise ValueError("Duplicate sample IDs in plan")
    dataset = Path(plan["dataset_root"])
    if not dataset.is_absolute():
        dataset = ROOT / dataset
    if _sha(dataset / "manifest.json") != plan["dataset_manifest_sha256"]:
        raise ValueError("Dataset manifest differs from the frozen experiment plan")
    terminal, records = {}, {}
    for sample in samples:
        sid = sample["sample_id"]
        folder = output / "samples" / sid
        record = _read(folder / "input_record.json")
        records[sid] = record
        if record["id"] != sid or [m["role"] for m in record["messages"]] != ["system", "user"]:
            raise ValueError("Invalid original input record: " + sid)
        payload = json.loads(record["messages"][1]["content"])
        if set(payload) != {"query", "TEXT"} or payload["query"] != sample["query"]:
            raise ValueError("Plan query and actual source record disagree: " + sid)
        if {case["condition"] for case in sample["cases"]} != set(CONDITIONS) or len(sample["cases"]) != 3:
            raise ValueError("Missing or duplicate planned condition: " + sid)
        for info in sample["cases"]:
            name = info["condition"]
            case = folder / name
            path = case / "request_attempt.json"
            if not path.is_file():
                raise RuntimeError("Run is not terminal; missing attempt: " + str(path))
            attempt = _read(path)
            if attempt.get("status") not in TERMINAL:
                raise RuntimeError("Run is not terminal: " + str(path))
            request_path = case / "request.json"
            relative = str(Path(sid) / name / "request.json")
            if (_sha(request_path) != info["request_sha256"]
                    or frozen_requests.get(relative) != info["request_sha256"]):
                raise ValueError("Frozen request hash mismatch: " + str(request_path))
            request = _read(request_path)
            if {k: v for k, v in request.items() if k != "messages"} != plan["generation"]:
                raise ValueError("Generation settings differ from plan: " + str(request_path))
            messages = request["messages"]
            if (len(messages) != 2 or messages[0].get("role") != "system"
                    or messages[1] != record["messages"][1]):
                raise ValueError("Original user message was changed: " + str(request_path))
            if name == "A_baseline" and messages != record["messages"]:
                raise ValueError("A differs from the original input record")
            if not messages[0]["content"].startswith(record["messages"][0]["content"]):
                raise ValueError("Original system protocol was changed")
            if attempt["status"] == "completed":
                for filename in ("response.json", "generation.json"):
                    if not (case / filename).is_file():
                        raise ValueError("Completed case lacks " + str(case / filename))
            terminal[(sid, name)] = attempt
    if len(terminal) != 150:
        raise ValueError("Expected exactly 150 terminal attempts")
    if len(frozen_requests) != 150:
        raise ValueError("Frozen-request index does not contain150 cases")
    frozen_dataset = _read(output / "dataset_frozen_hashes.json")
    # Hash bytes only here.  Label bodies are decoded exclusively by analyze,
    # after every case is terminal and these offline files match the freeze.
    for filename in ("ground_truth.jsonl", "tasks.jsonl"):
        if _sha(dataset / filename) != frozen_dataset.get(filename):
            raise ValueError("Offline label/task bytes changed: " + filename)
    return plan, dataset, records, terminal


def _response_data(case, attempt):
    if attempt["status"] != "completed":
        generation = _read(case / "generation.json") if (case / "generation.json").is_file() else {}
        usage = generation.get("usage") or {}
        return {"content": None, "thinking": "", "finish_reason": None,
                "usage": usage if isinstance(usage, dict) else {},
                "elapsed_seconds": generation.get("elapsed_seconds"), "response_error": None}
    response = _read(case / "response.json")
    generation = _read(case / "generation.json")
    choices = (response.get("choices") or []) if isinstance(response, dict) else []
    error = None
    if not choices or not isinstance(choices[0], dict):
        content, thinking, finish = None, "", None
        error = "Completed response has no usable first choice"
    else:
        message = choices[0].get("message") or {}
        if not isinstance(message, dict):
            message = {}
            error = "First choice message is not an object"
        content = message.get("content")
        thinking = message.get("reasoning_content") or ""
        finish = choices[0].get("finish_reason")
        if not isinstance(thinking, str):
            thinking = ""
        if content is not None and not isinstance(content, str):
            error = "Final content is not a string"
    for filename, text in (("llm_final_answer.txt", content), ("llm_thinking.txt", thinking)):
        path = case / filename
        if isinstance(text, str) and not path.exists():
            path.write_text(text, encoding="utf-8")
    usage = generation.get("usage") or (response.get("usage") if isinstance(response, dict) else None) or {}
    if not isinstance(usage, dict):
        usage = {}
        error = error or "Response usage is not an object"
    return {"content": content, "thinking": thinking, "finish_reason": finish,
            "usage": usage,
            "elapsed_seconds": generation.get("elapsed_seconds"), "response_error": error}


def _failure_tags(score, task):
    tags = []
    if score["attempt_status"] != "completed":
        return [score["attempt_status"]]
    if score["output_limit"]:
        tags.append("output_limit")
    elif not score["finish_valid"]:
        tags.append("nonstop_finish")
    if score["json_syntax_valid"] is False:
        tags.append("invalid_JSON_syntax")
    elif not score["output_contract_valid"]:
        tags.append("invalid_output_contract")
    if score["duplicate_json_keys"]:
        tags.append("duplicate_JSON_keys")
    if score["id_integrity_valid"] is False:
        tags.append("duplicate_or_unknown_IDs")
    if score["abstained"]:
        tags.append("null_abstention")
    if score["empty_selection"]:
        tags.append("empty_selection")
    if score["prediction_valid"]:
        selected = set(score["target_ids"])
        if not score["count_correct"]:
            tags.append("wrong_target_count")
        outside = selected - set(task["eligible_ids"])
        if outside:
            tags.append("selected_outside_requested_category_or_direction")
        if not score["set_correct"] and not outside:
            tags.append("wrong_selection_among_eligible_nodes")
        if score["set_correct"] and not score["ordered_correct"] and task["task_type"] == "directional_distance_top_k":
            tags.append("order_only_error")
    return tags


def _metrics(results, key):
    scores = [r[key] for r in results]
    n = len(scores)
    total = {name: sum(s[name] for s in scores) for name in ("tp", "fp", "fn")}
    tp, fp, fn = total["tp"], total["fp"], total["fn"]
    distance = [r[key] for r in results if r["task_type"] == "directional_distance_top_k"]
    position = [r[key] for r in results if r["task_type"] == "relative_position"]
    correct = sum(s["set_correct"] for s in scores)
    return {
        "denominator": n, "exact_set_correct_count": correct,
        "exact_set_accuracy": correct / n if n else None,
        "count_correct_count": sum(s["count_correct"] for s in scores),
        "count_accuracy": sum(s["count_correct"] for s in scores) / n if n else None,
        "micro": {**total, "precision": tp / (tp + fp) if tp + fp else 0.0,
                  "recall": tp / (tp + fn) if tp + fn else 0.0,
                  "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0},
        "macro": {name: sum(s[name] for s in scores) / n if n else None
                  for name in ("precision", "recall", "f1")},
        "distance_order_denominator": len(distance),
        "distance_exact_order_correct_count": sum(s["ordered_correct"] for s in distance),
        "distance_exact_order_accuracy": sum(s["ordered_correct"] for s in distance) / len(distance) if distance else None,
        "distance_set_correct_count": sum(s["set_correct"] for s in distance),
        "pure_position_denominator": len(position),
        "pure_position_set_correct_count": sum(s["set_correct"] for s in position),
        "pure_position_canonical_order_correct_count": sum(s["ordered_correct"] for s in position),
        "status_counts": dict(Counter(s["status"] for s in scores)),
        "valid_prediction_count": sum(s["prediction_valid"] for s in scores),
        "strict_JSON_syntax_valid_count": sum(s["json_syntax_valid"] is True for s in scores),
        "output_contract_valid_count": sum(s["output_contract_valid"] is True for s in scores),
        "output_contract_valid_rate_all_cases": sum(s["output_contract_valid"] is True for s in scores) / n if n else None,
        "format_unavailable_count": sum(s["json_syntax_valid"] is None for s in scores),
        "null_count": sum(s["abstained"] for s in scores),
        "empty_selection_count": sum(s["empty_selection"] for s in scores),
        "output_limit_count": sum(s["output_limit"] for s in scores),
        "failure_tag_counts": dict(Counter(tag for r in results for tag in r[key + "_failure_tags"])),
    }


def _costs(results):
    def available(field):
        return [r[field] for r in results if isinstance(r.get(field), (int, float))]
    elapsed, output, observed_input = available("elapsed_seconds"), available("output_tokens"), available("observed_input_tokens")
    return {
        "planned_input_tokens": sum(r["input_tokens"] for r in results),
        "planned_added_prompt_tokens": sum(r["added_prompt_tokens"] for r in results),
        "mean_planned_input_tokens": sum(r["input_tokens"] for r in results) / len(results) if results else None,
        "observed_prompt_tokens": sum(observed_input), "prompt_usage_available_count": len(observed_input),
        "observed_completion_tokens": sum(output), "completion_usage_available_count": len(output),
        "observed_generation_seconds": sum(elapsed), "elapsed_available_count": len(elapsed),
        "mean_elapsed_seconds_available": sum(elapsed) / len(elapsed) if elapsed else None,
        "reasoning_present_count": sum(r["reasoning_present"] for r in results),
        "attempt_status_counts": dict(Counter(r["attempt_status"] for r in results)),
    }


def _paired(samples, source, target, key, exclude_control=False):
    categories = {"both_correct": [], "source_only_correct": [],
                  "target_only_correct": [], "both_wrong": []}
    added_input, matched_elapsed = [], []
    for sample in samples:
        if exclude_control and sample["image_id"] == "12995":
            continue
        by = {r["condition"]: r for r in sample["results"]}
        a, b = by[source], by[target]
        av, bv = a[key]["set_correct"], b[key]["set_correct"]
        category = "both_correct" if av and bv else "source_only_correct" if av else "target_only_correct" if bv else "both_wrong"
        categories[category].append(sample["sample_id"])
        added_input.append(b["input_tokens"] - a["input_tokens"])
        if a["elapsed_seconds"] is not None and b["elapsed_seconds"] is not None:
            matched_elapsed.append(b["elapsed_seconds"] - a["elapsed_seconds"])
    return {
        "source": source, "target": target, "denominator": sum(map(len, categories.values())),
        "counts": {k: len(v) for k, v in categories.items()}, **categories,
        "net_correct_change": len(categories["target_only_correct"]) - len(categories["source_only_correct"]),
        "mean_added_input_tokens": sum(added_input) / len(added_input) if added_input else None,
        "paired_elapsed_available_count": len(matched_elapsed),
        "mean_paired_elapsed_change_seconds": sum(matched_elapsed) / len(matched_elapsed) if matched_elapsed else None,
    }


def _write_tables(output, summary):
    columns = ["sample_id", "image_id", "query", "cohort", "gold_ids"]
    fields = ("ids", "set_correct", "normalized_set_correct", "ordered_correct", "status",
              "finish_reason", "input_tokens", "output_tokens", "elapsed_seconds")
    columns += [letter + "_" + key for letter in "ABC" for key in fields]
    columns += ["C_minus_A_exact", "C_minus_B_exact"]
    with (output / "comparisons.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for sample in summary["samples"]:
            row = {"sample_id": sample["sample_id"], "image_id": sample["image_id"],
                   "query": sample["query"], "cohort": sample["cohort"],
                   "gold_ids": json.dumps(sample["expected_ids"], ensure_ascii=False)}
            by = {r["condition"][0]: r for r in sample["results"]}
            for letter, result in by.items():
                values = {"ids": json.dumps(result["strict"]["target_ids"], ensure_ascii=False),
                          "set_correct": result["strict"]["set_correct"],
                          "normalized_set_correct": result["secondary"]["set_correct"],
                          "ordered_correct": result["strict"]["ordered_correct"],
                          "status": result["strict"]["status"],
                          **{key: result[key] for key in ("finish_reason", "input_tokens", "output_tokens", "elapsed_seconds")}}
                row.update({letter + "_" + key: value for key, value in values.items()})
            row["C_minus_A_exact"] = int(by["C"]["strict"]["set_correct"]) - int(by["A"]["strict"]["set_correct"])
            row["C_minus_B_exact"] = int(by["C"]["strict"]["set_correct"]) - int(by["B"]["strict"]["set_correct"])
            writer.writerow(row)


def _visualize(output, summary, records, golds):
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/dior-center50-experiment-matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from matplotlib.colors import ListedColormap
    from PIL import Image, ImageDraw, ImageFont

    font = FontProperties(fname=str(FONT_PATH)) if FONT_PATH.is_file() else None
    if font:
        plt.rcParams["font.family"] = font.get_name()
    plt.rcParams["axes.unicode_minus"] = False
    comparisons = []
    for sample in summary["samples"]:
        sid = sample["sample_id"]
        graph = json.loads(records[sid]["messages"][1]["content"])["TEXT"]
        by_id = {node["id"]: node for node in graph["E"]}
        gold = golds[sid]
        with Image.open(sample["image_path"]) as source:
            picture = source.convert("RGB")
        fig, axes = plt.subplots(1, 3, figsize=(18, 7.2), dpi=150)
        for ax, result in zip(axes, sample["results"]):
            ax.imshow(picture)
            for node in graph["E"]:
                x1, y1, x2, y2 = node["bbox"]
                ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1,
                                       fill=False, edgecolor="#94a3b8", linewidth=.5))
            for obj in gold["answer"]["objects"]:
                x1, y1, x2, y2 = obj["bbox"]
                ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1,
                                       fill=False, edgecolor="#16a34a", linestyle="--", linewidth=2))
            reference = by_id[sample["reference_id"]]
            x1, y1, x2, y2 = reference["bbox"]
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1,
                                   fill=False, edgecolor="#eab308", linewidth=1.5))
            cx, cy = reference.get("center", [(x1 + x2) / 2, (y1 + y2) / 2])
            ax.scatter([cx], [cy], marker="+", color="#eab308", s=35)
            score = result["strict"]
            # Incomplete or invalid outputs never enter this valid selection layer.
            if score["prediction_valid"]:
                for rank, node_id in enumerate(score["target_ids"], 1):
                    node = by_id[node_id]
                    x1, y1, x2, y2 = node["bbox"]
                    color = "#2563eb" if node_id in sample["expected_ids"] else "#dc2626"
                    ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1,
                                           fill=False, edgecolor=color, linewidth=1.7))
                    ax.text(x1, max(0, y1 - 3), f"{rank}:{node_id}", fontsize=7,
                            color="white", bbox={"facecolor": color, "pad": 1, "edgecolor": "none"})
            label = "集合正确" if score["set_correct"] else "集合错误" if score["prediction_valid"] else score["status"]
            title = f"{result['condition'][0]} | {label} | TP {score['tp']}/{score['gold_count']} FP {score['fp']}\n"
            title += ", ".join(score["target_ids"]) if score["target_ids"] is not None else "无有效预测ID"
            if result["secondary"]["normalization_applied"]:
                title += "\n辅助剥围栏集合: " + ("正确" if result["secondary"]["set_correct"] else "错误/无效")
            ax.set_title(title, fontsize=10, fontproperties=font)
            ax.set(xlim=(0, picture.width), ylim=(picture.height, 0), xlabel="x (px)", ylabel="y (px)")
        title = f"{sample['image_id']} | " + "\n".join(textwrap.wrap(sample["query"], width=48))
        fig.suptitle(title, fontproperties=font, fontsize=13)
        handles = [Line2D([0], [0], color="#16a34a", linestyle="--", label="GT"),
                   Line2D([0], [0], color="#2563eb", label="Strict valid selected ID"),
                   Line2D([0], [0], color="#dc2626", label="Selected extra ID"),
                   Line2D([0], [0], color="#eab308", label="Reference (offline overlay)")]
        fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False)
        fig.subplots_adjust(left=.035, right=.99, top=.82, bottom=.10, wspace=.13)
        path = output / "samples" / sid / "comparison.png"
        fig.savefig(path, facecolor="white", dpi=150)
        fig.savefig(path.with_suffix(".svg"), facecolor="white")
        plt.close(fig)
        comparisons.append((sample["image_id"], path))

    colors = ["#fca5a5", "#86efac", "#fed7aa", "#cbd5e1", "#ddd6fe", "#9ca3af"]
    for key, filename, label in (("strict", "result_matrix.png", "Strict primary"),
                                 ("secondary", "result_matrix_fence_normalized.png", "Sole-fence normalized auxiliary")):
        values, texts = [], []
        for sample in summary["samples"]:
            row, rowtext = [], []
            for result in sample["results"]:
                score = result[key]
                value = 1 if score["set_correct"] else 0 if score["prediction_valid"] else 4 if score["output_limit"] else 3 if score["status"] == "abstained" else 5 if result["attempt_status"] != "completed" else 2
                row.append(value)
                cell = f"{score['tp']}/{score['gold_count']} FP{score['fp']}" if score["prediction_valid"] else "length" if score["output_limit"] else score["status"]
                if score["set_correct"] and not score["ordered_correct"] and sample["task_type"] == "directional_distance_top_k":
                    cell += " order-X"
                rowtext.append(cell)
            values.append(row)
            texts.append(rowtext)
        fig, ax = plt.subplots(figsize=(10, max(12, len(values) * .32 + 2)), dpi=170)
        ax.imshow(values, cmap=ListedColormap(colors), vmin=0, vmax=5, aspect="auto")
        ax.set_xticks(range(3), ["A baseline", "B workflow", "C retrieved KB"])
        ax.set_yticks(range(len(values)), [s["image_id"] + (" [control]" if s["image_id"] == "12995" else "") for s in summary["samples"]])
        for i, row in enumerate(texts):
            for j, text in enumerate(row):
                ax.text(j, i, text, ha="center", va="center", fontsize=7)
        ax.set_title(label + " | all 50 retained; green = exact ID set", fontsize=11)
        fig.tight_layout()
        fig.savefig(output / filename, facecolor="white", dpi=170)
        plt.close(fig)

    pages = []
    draw_font = ImageFont.truetype(str(FONT_PATH), 23) if FONT_PATH.is_file() else ImageFont.load_default()
    for page, offset in enumerate(range(0, len(comparisons), 10), 1):
        items = comparisons[offset:offset + 10]
        cell_w, cell_h, head = 1100, 470, 55
        sheet = Image.new("RGB", (cell_w * 2, head + cell_h * math.ceil(len(items) / 2)), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text((15, 12), f"A/B/C strict predictions | samples {offset + 1}-{offset + len(items)}", font=draw_font, fill="#17212b")
        for index, (image_id, path) in enumerate(items):
            x, y = (index % 2) * cell_w, head + (index // 2) * cell_h
            with Image.open(path) as source:
                thumbnail = source.convert("RGB")
                thumbnail.thumbnail((cell_w - 12, cell_h - 32))
                sheet.paste(thumbnail, (x + 6, y + 30))
            draw.text((x + 12, y + 3), image_id, font=draw_font, fill="#17212b")
        path = output / f"overview_{page:02d}.jpg"
        sheet.save(path, quality=92)
        pages.append(path.name)
    return pages


def _count_label(metrics):
    return f"{metrics['exact_set_correct_count']}/{metrics['denominator']}"


def _write_reports(output, summary, pages):
    condition_rows = []
    for name, data in summary["conditions"].items():
        strict, secondary, costs = data["strict"], data["secondary"], data["costs"]
        condition_rows.append(f"| {name[0]} | {_count_label(strict['all_50'])} | {_count_label(strict['new_49'])} | {_count_label(strict['control_12995'])} | {_count_label(secondary['all_50'])} | {strict['all_50']['distance_exact_order_correct_count']}/40 | {costs['planned_input_tokens']} | {costs['observed_completion_tokens']} | {costs['observed_generation_seconds']:.2f} |")
    table = ["| 条件 | 严格集合/50 | 新图/49 | 12995控制/1 | 辅助剥围栏集合/50 | 距离题顺序/40 | 计划输入tokens | 已观测输出tokens | 已观测生成秒 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|", *condition_rows]
    lines = ["# center50：A/B/C 实际实验", "", f"冻结知识库：`{summary['kb_version']}`；150 个条件均已终态。", "",
             "主指标为严格有效、正常结束响应的目标 ID 集合完全正确率；每组固定保留50题。", "", *table, "",
             "`null`、空集合、非法/重复/不存在ID、API失败、上下文失败、中断及输出上限均保留在分母中。非stop响应不获得目标分，图中不绘制其残留ID为有效预测。围栏剥离只作独立辅助统计，不修复其他格式或ID。", "",
             "输出tokens包含服务报告的生成总量；可用耗时及usage数量见summary.json，缺失usage不被当作零次消耗。", "",
             "## 逐题得失", ""]
    for label, pair in summary["pairwise_strict"].items():
        counts = pair["counts"]
        lines += [f"- {label}：新增答对{counts['target_only_correct']}题、退化{counts['source_only_correct']}题，净变化{pair['net_correct_change']:+d}题。",
                  "  新增：" + ("、".join(pair["target_only_correct"]) or "无") + "；退化：" + ("、".join(pair["source_only_correct"]) or "无") + "。"]
    lines += ["", "## 失败类型", ""]
    for name, data in summary["conditions"].items():
        counts = data["strict"]["all_50"]["failure_tag_counts"]
        lines.append(f"- {name[0]}：" + ("；".join(f"{k}={v}" for k, v in counts.items()) or "未记录失败") + "。")
    lines += ["", "## 解释范围", "", "A/B/C为同一批query和正确标注TEXT、固定seed42的单次生成对照。49张新图与已见12995控制分开列出，不能据一个控制样本或单seed推断稳定成功率。",
              "B追加固定流程，C追加检索规则；提示内容与长度共同变化。A/C及B/C差值描述本次完整干预的表现，不能单独识别检索操作的因果贡献。思考文本长度或耗时不能证明内部推理机制。",
              "程序按query和E选定参照并构建候选到参照的V，参照身份由输入关系结构间接暴露；本轮不独立测量无此结构提示的参照发现能力。原始图片和全部E均保留。", "",
              "## 产物", "", "- [逐题图文入口](index.html)", "- [50题严格结果矩阵](result_matrix.png)", "- [剥唯一外层围栏辅助矩阵](result_matrix_fence_normalized.png)",
              "- [逐题A/B/C及配对得失CSV](comparisons.csv)", "- [完整统计](summary.json)",
              "- 分页总览：" + "、".join(f"[{index + 1}]({name})" for index, name in enumerate(pages)), "",
              "每题samples/<sample_id>/comparison.png及.svg；条件目录保存实际响应、思考/最终原文、严格和辅助预测、scoring.json。API等无完整响应条件只链接实际终态记录，不制造模型输出。", ""]
    (output / "analysis.md").write_text("\n".join(lines), encoding="utf-8")
    readme = ["# center50 A/B/C 实验结果", "", *table, "",
              "[图文入口](index.html) · [结果分析](analysis.md) · [逐题CSV](comparisons.csv) · [汇总JSON](summary.json)", "",
              "严格集合为主，围栏归一化为辅助；50题/49新图/12995控制均分列，所有终态失败保留。", "",
              "源数据：`" + summary["dataset_root"] + "`；知识库：`" + summary["kb_version"] + "`。", "",
              "离线重算与重绘：`python scripts/analyze_center50_experiment.py --output-dir " + str(output) + "`。该命令不调用模型，且仅在150条attempt全部终态后读取gold。", ""]
    (output / "README.md").write_text("\n".join(readme), encoding="utf-8")

    def link(path, label):
        return f'<a href="{quote(str(path), safe="/.")}">{html.escape(label)}</a>'

    cards = []
    for sample in summary["samples"]:
        sid = sample["sample_id"]
        details = []
        for result in sample["results"]:
            rel = Path("samples") / sid / result["condition"]
            score = result["strict"]
            links = [link(rel / "request_attempt.json", "请求终态"), link(rel / "request.json", "请求")]
            for filename, label in (("response.json", "完整响应"), ("llm_thinking.txt", "实际思考原文"), ("llm_final_answer.txt", "最终原文"), ("scoring.json", "评分")):
                if (output / rel / filename).is_file():
                    links.append(link(rel / filename, label))
            details.append("<li><b>" + html.escape(result["condition"][0]) + "</b> " +
                           html.escape(f"{score['status']} | 集合={score['set_correct']} | TP={score['tp']}/{score['gold_count']} FP={score['fp']} | finish={result['finish_reason']} | IDs={score['target_ids']}") +
                           "<br>" + " · ".join(links) + "</li>")
        rel = Path("samples") / sid / "comparison.png"
        cards.append(f'<article data-id="{html.escape(sid)}"><h2>{html.escape(sample["image_id"])}' +
                     ("（已见控制）" if sample["image_id"] == "12995" else "") + "</h2><p>" + html.escape(sample["query"]) +
                     f'</p><a href="{quote(str(rel))}"><img loading="lazy" src="{quote(str(rel))}" alt="A/B/C真实框选与GT"></a><p>' +
                     link(rel.with_suffix(".svg"), "SVG") + "</p><ul>" + "".join(details) + "</ul></article>")
    table_html = "<table><tr><th>条件</th><th>严格集合/50</th><th>新图/49</th><th>控制/1</th><th>辅助集合/50</th></tr>"
    for name, data in summary["conditions"].items():
        table_html += "<tr><td>" + name[0] + "</td>" + "".join("<td>" + _count_label(value) + "</td>" for value in (data["strict"]["all_50"], data["strict"]["new_49"], data["strict"]["control_12995"], data["secondary"]["all_50"])) + "</tr>"
    table_html += "</table>"
    page = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>center50 A/B/C</title><style>body{font-family:system-ui,sans-serif;margin:24px;background:#f8fafc;color:#17212b}article{background:white;padding:18px;margin:20px 0;border:1px solid #cbd5e1}img{width:100%;height:auto}table{border-collapse:collapse}td,th{padding:9px;border:1px solid #94a3b8}li{margin:12px 0}a{color:#1d4ed8}input{padding:10px;min-width:280px}</style><h1>center50：A/B/C实际结果</h1><p>主图仅显示严格有效且正常结束的选择；绿色虚线GT、蓝色有效命中、红色额外ID、黄色离线参照。所有失败保留；思考链接为实际外部模型返回。</p>'
    page += table_html + '<p>' + link("analysis.md", "分析") + " · " + link("comparisons.csv", "CSV") + " · " + link("result_matrix.png", "严格矩阵") + " · " + link("result_matrix_fence_normalized.png", "辅助矩阵") + "</p>"
    page += '<p>分页总览：' + " · ".join(link(name, str(i + 1)) for i, name in enumerate(pages)) + '</p><input id="search" placeholder="按图号、问题搜索"><main>' + "".join(cards)
    page += '</main><script>document.querySelector("#search").oninput=e=>{const q=e.target.value.toLowerCase();for(const el of document.querySelectorAll("article"))el.hidden=!el.textContent.toLowerCase().includes(q)}</script></html>'
    (output / "index.html").write_text(page, encoding="utf-8")


def analyze(output_dir=DEFAULT_OUTPUT):
    output = Path(output_dir).resolve()
    plan, dataset, records, terminal = _load_terminal_run(output)
    # No gold/task-label body is opened until the full terminal gate above passes.
    golds = {r["sample_id"]: r for r in map(json.loads, (dataset / "ground_truth.jsonl").read_text(encoding="utf-8").splitlines()) if r}
    tasks = {r["sample_id"]: r for r in map(json.loads, (dataset / "tasks.jsonl").read_text(encoding="utf-8").splitlines()) if r}
    wanted = {s["sample_id"] for s in plan["samples"]}
    if not wanted <= set(golds) or not wanted <= set(tasks):
        raise ValueError("Offline gold/task records do not cover the frozen run")
    labels = dict(plan["conditions"])
    samples, all_results = [], {name: [] for name in CONDITIONS}
    for sample in plan["samples"]:
        sid = sample["sample_id"]
        payload = json.loads(records[sid]["messages"][1]["content"])
        nodes, gold, task = payload["TEXT"]["E"], golds[sid], tasks[sid]
        if gold["question"] != sample["query"] or task["question"] != sample["query"]:
            raise ValueError("Offline gold question differs from frozen query: " + sid)
        expected = gold["answer"]["target_ids"]
        if not expected or not set(expected) <= {n["id"] for n in nodes}:
            raise ValueError("Invalid or unavailable center50 gold IDs: " + sid)
        results = []
        case_info = {info["condition"]: info for info in sample["cases"]}
        for name in CONDITIONS:
            info = case_info[name]
            case = output / "samples" / sid / name
            attempt = terminal[(sid, name)]
            data = _response_data(case, attempt)
            kwargs = {"finish_reason": data["finish_reason"], "attempt_status": attempt["status"]}
            strict = score_parse(data["content"], nodes, expected, **kwargs)
            secondary = score_parse(data["content"], nodes, expected, fence_normalized=True, **kwargs)
            result = {"sample_id": sid, "image_id": sample["image_id"], "condition": name,
                      "label": labels[name], "task_type": sample["task_type"],
                      "attempt_status": attempt["status"], "attempt_error": attempt.get("error"),
                      "strict": strict, "secondary": secondary,
                      "strict_failure_tags": _failure_tags(strict, task),
                      "secondary_failure_tags": _failure_tags(secondary, task),
                      "finish_reason": data["finish_reason"], "response_error": data["response_error"],
                      "input_tokens": info["input_tokens"], "added_prompt_tokens": info["added_prompt_tokens"],
                      "observed_input_tokens": data["usage"].get("prompt_tokens"),
                      "output_tokens": data["usage"].get("completion_tokens"),
                      "elapsed_seconds": data["elapsed_seconds"],
                      "reasoning_present": bool(data["thinking"].strip()),
                      "reasoning_characters": len(data["thinking"]),
                      "prompt_token_count_matches_preflight": data["usage"].get("prompt_tokens") == info["input_tokens"] if data["usage"].get("prompt_tokens") is not None else None}
            for key, filename in (("strict", "prediction_strict.json"), ("secondary", "prediction_fence_normalized.json")):
                prediction = {"sample_id": sid, "condition": name, **result[key]}
                for field in ("missing_gold_ids", "gold_count", "set_correct", "ordered_correct", "count_correct", "tp", "fp", "fn", "precision", "recall", "f1"):
                    prediction.pop(field, None)
                _save(case / filename, prediction)
            _save(case / "scoring.json", {"sample_id": sid, "condition": name,
                                          "offline_expected_ids": expected, "strict": strict,
                                          "sole_fence_normalized_auxiliary": secondary})
            _save(case / "summary.json", result)
            results.append(result)
            all_results[name].append(result)
        samples.append({"sample_id": sid, "image_id": sample["image_id"], "query": sample["query"],
                        "task_type": sample["task_type"], "image_path": sample["image_path"],
                        "cohort": "seen_control_12995" if sample["image_id"] == "12995" else "new_49",
                        "nodes": len(nodes), "edges": len(payload["TEXT"]["V"]),
                        "reference_id": gold["reference"]["id"], "expected_ids": expected,
                        "results": results})
    if sum(s["image_id"] == "12995" for s in samples) != 1:
        raise ValueError("Expected one 12995 control and49 new samples")
    aggregate = {}
    for name in CONDITIONS:
        rs = all_results[name]
        groups = {"all_50": rs, "new_49": [r for r in rs if r["image_id"] != "12995"],
                  "control_12995": [r for r in rs if r["image_id"] == "12995"]}
        aggregate[name] = {"label": labels[name], "strict": {k: _metrics(v, "strict") for k, v in groups.items()},
                           "secondary": {k: _metrics(v, "secondary") for k, v in groups.items()},
                           "costs": _costs(rs)}
        _save(output / (name + "_aggregate.json"), aggregate[name])
        for key in ("strict", "secondary"):
            _jsonl(output / (name + "_predictions_" + key + ".jsonl"),
                   [{"sample_id": r["sample_id"], "condition": name, **r[key]} for r in rs])
        _jsonl(output / (name + "_scoring.jsonl"), rs)
    pairwise = lambda key, exclude=False: {label: _paired(samples, source, "C_retrieved_kb", key, exclude)
                                         for label, source in (("A_to_C", "A_baseline"), ("B_to_C", "B_workflow"))}
    summary = {"schema_version": 1, "sample_count": 50, "condition_count": 150,
               "dataset_root": str(dataset), "dataset_manifest_sha256": plan["dataset_manifest_sha256"],
               "kb_root": plan["kb_root"], "kb_version": plan["kb_version"],
               "generation": plan["generation"], "all_attempts_terminal_before_gold_read": True,
               "strict_primary_scoring": "valid final JSON IDs + stop; exact ID set; invalid/nonstop/null get zero targets; no IoU",
               "auxiliary_scoring": "one sole outer Markdown fence removed uniformly, no other repairs",
               "metric_conventions": {"failures_retained_in_denominators": True,
                                      "invalid_or_null_prediction_effective_IDs": [],
                                      "zero_prediction_precision": 0.0,
                                      "distance_order_denominator": 40,
                                      "pure_position_set_denominator": 10},
               "conditions": aggregate, "pairwise_strict": pairwise("strict"),
               "pairwise_strict_new49": pairwise("strict", True),
               "pairwise_fence_normalized_auxiliary": pairwise("secondary"),
               "samples": samples, "model_called_by_analysis": False}
    _save(output / "summary.json", summary)
    _write_tables(output, summary)
    pages = _visualize(output, summary, records, golds)
    summary["overview_pages"] = pages
    _save(output / "summary.json", summary)
    _write_reports(output, summary, pages)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    summary = analyze(args.output_dir)
    print(json.dumps({"output": str(args.output_dir.resolve()), "sample_count": 50,
                      "condition_count": 150,
                      "strict_correct": {name: data["strict"]["all_50"]["exact_set_correct_count"]
                                         for name, data in summary["conditions"].items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
