"""Summarize disjoint task-related graph errors and downstream-only QA errors."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output/qa/dior39_qwen3_001"


def main():
    runpy.run_path(str(ROOT / "scripts/audit_graph_solvability.py"), run_name="__main__")
    comparisons = [json.loads(line) for line in (OUTPUT / "comparisons.jsonl").read_text().splitlines() if line.strip()]
    audit = json.loads((OUTPUT / "graph_solvability_audit.json").read_text())
    covered = {row["sample_id"]: row for row in audit["rows"]}
    rows = []
    for comparison in comparisons:
        sample_id = comparison["sample_id"]
        answer_present = comparison["graph_answer_coverage"]["all_gold_answer_nodes_available"]
        evidence = covered[sample_id] if answer_present else None
        solvable = bool(evidence and evidence["graph_solvable"])
        upstream_error = not solvable
        downstream_only_error = solvable and not comparison["answer_set_correct"]
        rows.append({
            "sample_id": sample_id, "question": comparison["question"],
            "question_to_graph_error": upstream_error,
            "graph_to_answer_only_error": downstream_only_error,
            "graph_solvable_under_question_rules": solvable,
            "final_answer_correct": comparison["answer_set_correct"],
            "reason": evidence["reason"] if evidence else "gold_answer_nodes_missing_or_below_iou_threshold",
            "answer_nodes_matched": comparison["graph_answer_coverage"]["matched_gold_objects"],
            "gold_answer_count": comparison["gold_count"],
            "selected_reference_id": evidence.get("selected_reference", {}).get("id") if evidence else None,
            "selected_reference_iou": evidence.get("selected_reference_iou") if evidence else None,
            "rule_target_ids": evidence.get("rule_ids") if evidence else None,
            "llm_target_ids": comparison["pred_target_ids"],
        })
    def selected(condition):
        return [row["sample_id"] for row in rows if condition(row)]
    upstream = selected(lambda row: row["question_to_graph_error"])
    downstream = selected(lambda row: row["graph_to_answer_only_error"])
    clean_correct = selected(lambda row: row["graph_solvable_under_question_rules"] and row["final_answer_correct"])
    coincidental_correct = selected(lambda row: row["question_to_graph_error"] and row["final_answer_correct"])
    upstream_final_wrong = selected(lambda row: row["question_to_graph_error"] and not row["final_answer_correct"])
    final_wrong = selected(lambda row: not row["final_answer_correct"])
    assert len(upstream) + len(downstream) + len(clean_correct) == len(rows) == 39
    assert len(upstream_final_wrong) + len(downstream) == len(final_wrong)
    assert not set(upstream) & set(downstream)
    summary = {
        "sample_count": len(rows),
        "definition": "Task-related graph sufficiency: all gold answer nodes, graph-selected reference matching gold, and graph-only geometry/ranking replay yields the gold set at same-category IoU>=0.5.",
        "method": "Offline rule replay; does not call or repair the LLM. Gold selection_rule specifies the question semantics; gold landmark bbox is never used to select a graph reference or calculate graph distances.",
        "scope": "Question-related solvability, not correctness of every object in the full scene; operational error attribution under the stated geometric rules.",
        "iou_threshold": 0.5,
        "question_to_graph_errors": len(upstream),
        "graph_to_answer_only_errors": len(downstream),
        "graph_solvable_samples": len(downstream) + len(clean_correct),
        "graph_solvable_and_final_correct": len(clean_correct),
        "graph_error_but_final_correct": len(coincidental_correct),
        "final_wrong_total": len(final_wrong),
        "final_wrong_with_upstream_error": len(upstream_final_wrong),
        "final_wrong_downstream_only": len(downstream),
        "upstream_reason_counts": dict(Counter(row["reason"] for row in rows if row["question_to_graph_error"])),
        "ids": {"question_to_graph_error": upstream, "graph_to_answer_only_error": downstream,
                "graph_solvable_and_final_correct": clean_correct, "graph_error_but_final_correct": coincidental_correct,
                "final_wrong_with_upstream_error": upstream_final_wrong},
        "input_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in [ROOT / "output/runs/dior39_001/graph.jsonl", OUTPUT / "comparisons.jsonl",
                                      ROOT / "dataset/DIOR_650/ground_truth.jsonl"]},
    }
    (OUTPUT / "error_attribution_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (OUTPUT / "error_attribution.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    with (OUTPUT / "error_attribution.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            serialized = dict(row)
            for name in ["rule_target_ids", "llm_target_ids"]:
                serialized[name] = json.dumps(row[name], ensure_ascii=False)
            writer.writerow(serialized)
    print(json.dumps({key: value for key, value in summary.items() if key not in {"ids", "input_sha256"}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
