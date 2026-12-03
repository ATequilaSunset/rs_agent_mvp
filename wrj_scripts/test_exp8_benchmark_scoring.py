"""Offline scoring tests on temporary, synthetic labels (no real inference)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wrj_scripts import exp8_benchmark_scoring as score


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


class Exp8CombinedScoringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.center = self.root / "dataset/DIOR_center_relative_50"
        self.pilot = self.root / "dataset/DIOR_spatial_reasoning_pilot"
        self.queries = [
            {"sample_id": "dior-center-12345", "task_id": "dior-center-12345", "image_id": "12345",
             "query": "找到车辆。", "answer_kind": "bboxes", "source_dataset": "center50"},
            {"sample_id": "dior-spatial-SR01", "task_id": "SR01", "image_id": "12345",
             "query": "车辆有几个？", "answer_kind": "count", "source_dataset": "pilot27"},
            {"sample_id": "dior-spatial-SR02", "task_id": "SR02", "image_id": "12345",
             "query": "面积是多少？", "answer_kind": "area_px2", "source_dataset": "pilot27"},
            {"sample_id": "dior-spatial-SR03", "task_id": "SR03", "image_id": "12345",
             "query": "从近到远输出车辆。", "answer_kind": "ordered_bboxes", "source_dataset": "pilot27"},
        ]
        self.graphs = {"12345": {"TEXT": {"E": [
            {"id": "different1", "category": "car", "bbox": [0, 0, 10, 10]},
            {"id": "different2", "category": "vehicle", "bbox": [20, 20, 30, 30]},
            {"id": "wrong-category", "category": "ship", "bbox": [0, 0, 10, 10]},
        ]}}}
        write_rows(self.center / "inputs.jsonl", [{"sample_id": self.queries[0]["sample_id"],
                                                    "question": self.queries[0]["query"], "task_type": "relative_position"}])
        write_rows(self.center / "ground_truth.jsonl", [{"sample_id": self.queries[0]["sample_id"], "image_id": "12345",
            "question": self.queries[0]["query"], "task_type": "relative_position", "answer": {"objects": [
                {"id": "old1", "category": "车辆", "bbox": [0, 0, 10, 10]},
                {"id": "old2", "category": "vehicle", "bbox": [20, 20, 30, 30]},
            ]}}])
        public = [{"task_id": q["task_id"], "question": q["query"], "answer_kind": q["answer_kind"]} for q in self.queries[1:]]
        write_rows(self.pilot / "questions_modified.jsonl", public)
        write_rows(self.pilot / "private_plan.jsonl", public)
        write_rows(self.pilot / "ground_truth_draft.jsonl", [
            {"task_id": "SR01", "sample_id": "dior-spatial-SR01", "image_id": "12345",
             "status": "computed_draft_pending_review", "answer": {"count": 2}},
            {"task_id": "SR02", "sample_id": "dior-spatial-SR02", "image_id": "12345", "status": "pending"},
            {"task_id": "SR03", "sample_id": "dior-spatial-SR03", "image_id": "12345",
             "status": "computed_draft_pending_review", "answer": {"bboxes": [[0, 0, 10, 10], [20, 20, 30, 30]]}},
        ])
        predictions = [["different2", "different1"], 2, 13, ["different2", "different1"]]
        self.results = {"A_full": [{"sample_id": q["sample_id"], "status": "completed", "answer": p}
                                  for q, p in zip(self.queries, predictions)]}
        self.options = {"bbox_iou_threshold": .5, "distance_absolute_tolerance_px": 1.0}

    def tearDown(self):
        self.tmp.cleanup()

    def evaluate(self):
        return score.score_benchmark_after_all(self.queries, self.graphs, self.results, self.options, root=self.root)

    def test_mixed_denominator_and_unordered_center(self):
        result = self.evaluate()
        self.assertTrue(result["gold_read_after_all_selected_conditions"])
        self.assertEqual(set(result["source_sha256"]), {"center50_public", "center50_gold", "pilot27_public", "pilot27_draft", "pilot27_revision"})
        group = result["groups"]["A_full"]
        self.assertEqual((group["eligible_scored_samples"], group["correct"], group["unscored"]), (3, 2, 1))
        self.assertEqual(group["eligible_draft_samples"], 2)
        self.assertEqual(group["by_source"]["center50"]["accuracy"], 1.0)
        self.assertEqual(group["by_source"]["pilot27"]["accuracy"], .5)
        self.assertEqual(group["rows"][0]["source_dataset"], "center50")
        self.assertEqual(group["rows"][0]["predicted_objects"][0]["id"], "different2")
        self.assertTrue(group["rows"][0]["correct"])
        self.assertFalse(group["rows"][3]["correct"])
        self.assertIsNone(group["rows"][2]["correct"])

    def test_category_and_id_integrity(self):
        self.results["A_full"][0]["answer"] = ["wrong-category", "different2"]
        self.assertFalse(self.evaluate()["groups"]["A_full"]["rows"][0]["correct"])
        for answer in (["different1", "different1"], ["old1", "old2"], "different1"):
            self.results["A_full"][0]["answer"] = answer
            row = self.evaluate()["groups"]["A_full"]["rows"][0]
            self.assertFalse(row["correct"])
            self.assertEqual(row["prediction_error"], "invalid_predicted_id_list")

    def test_terminal_gate_before_io(self):
        incomplete = {"A_full": self.results["A_full"][:-1]}
        with patch.object(score, "read_rows", side_effect=AssertionError("must not read labels")):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                score.score_benchmark_after_all(self.queries, self.graphs, incomplete, self.options, root=self.root)
            self.results["A_full"][0]["status"] = None
            with self.assertRaisesRegex(ValueError, "nonterminal"):
                self.evaluate()
            self.results["A_full"][0]["status"] = "completed"
            self.results["A_full"][0]["actual_completion_attempts"] = [{"status": "request_started"}]
            with self.assertRaisesRegex(ValueError, "unfinished request"):
                self.evaluate()

    def test_failures_remain_in_denominator_and_revision_not(self):
        self.results["A_full"][0].update(status="api_error", answer=None)
        row = self.evaluate()["groups"]["A_full"]["rows"][0]
        self.assertFalse(row["correct"])
        self.queries[0]["query"] = "版本已更新。"
        self.queries[1]["query"] = "版本也更新。"
        group = self.evaluate()["groups"]["A_full"]
        self.assertEqual(group["eligible_scored_samples"], 1)
        self.assertEqual(group["rows"][0]["score_status"], "unscored_revision_mismatch")
        self.assertEqual(group["rows"][1]["score_status"], "unscored_revision_mismatch")

    def test_typed_numeric_equality(self):
        self.results["A_full"][1]["answer"] = 2.0
        self.assertFalse(self.evaluate()["groups"]["A_full"]["rows"][1]["correct"])

    def test_non_greedy_matching(self):
        pred = [{"category": "car", "bbox": [0, 0, 15, 10]}, {"category": "vehicle", "bbox": [0, 0, 10, 10]}]
        gold = [{"category": "车辆", "bbox": [0, 0, 10, 10]}, {"category": "vehicle", "bbox": [5, 0, 15, 10]}]
        self.assertTrue(score.match_center_objects(pred, gold, .5))
        pred[0]["category"] = "ship"
        self.assertFalse(score.match_center_objects(pred, gold, .5))


if __name__ == "__main__":
    unittest.main()
