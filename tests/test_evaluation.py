"""Object-set metric semantics, using protocol fixtures without model calls."""

import json
import unittest

from rs_agent.evaluation import evaluate_predictions


def fixture(nodes, targets, identifiers=None, status="valid", sample_id="test-1"):
    graph = {"id": sample_id, "messages": [
        {"role": "system", "content": "test fixture"},
        {"role": "user", "content": json.dumps({"query": "找到目标。", "TEXT": {"E": nodes, "V": []}})},
    ]}
    gold = {"sample_id": sample_id, "question": "找到目标。",
            "answer": {"text": "test fixture", "count": len(targets), "objects": targets}}
    objects = [{key: node[key] for key in ("id", "category", "bbox")}
               for identifier in identifiers or [] for node in nodes if node["id"] == identifier]
    prediction = {"sample_id": sample_id, "status": status,
                  "target_ids": identifiers, "extracted_objects": objects}
    return graph, prediction, gold


class EvaluationTests(unittest.TestCase):
    def evaluate(self, data):
        graph, prediction, gold = data
        return evaluate_predictions([graph], [prediction], [gold])

    def test_maximum_matching_avoids_greedy_trap(self):
        nodes = [
            {"id": "o1", "category": "车", "bbox": [2.5, 0, 12.5, 10]},
            {"id": "o2", "category": "车", "bbox": [1, 0, 11, 10]},
        ]
        gold = [{"category": "vehicle", "bbox": [2, 0, 12, 10]},
                {"category": "vehicle", "bbox": [5.5, 0, 15.5, 10]}]
        rows, summary = self.evaluate(fixture(nodes, gold, ["o1", "o2"]))
        self.assertEqual(rows[0]["tp"], 2)
        self.assertEqual({(m["pred_index"], m["gold_index"]) for m in rows[0]["matches"]}, {(0, 1), (1, 0)})
        self.assertEqual(summary["exact_set_accuracy"], 1.0)

    def test_answer_order_is_irrelevant_and_inputs_are_not_mutated(self):
        nodes = [{"id": "o1", "category": "飞机", "bbox": [0, 0, 10, 10]},
                 {"id": "o2", "category": "飞机", "bbox": [20, 0, 30, 10]}]
        targets = [{"category": "airplane", "bbox": node["bbox"]} for node in nodes]
        data = fixture(nodes, targets, ["o2", "o1"])
        before = json.dumps(data, ensure_ascii=False)
        rows, _ = self.evaluate(data)
        self.assertTrue(rows[0]["answer_set_correct"])
        self.assertEqual(before, json.dumps(data, ensure_ascii=False))

    def test_class_and_inclusive_iou_threshold(self):
        target = [{"category": "vehicle", "bbox": [0, 0, 10, 10]}]
        for category, box, tp in (("飞机", [0, 0, 10, 10], 0),
                                  ("车", [0, 0, 20, 10], 1),
                                  ("车", [0, 0, 20.1, 10], 0)):
            with self.subTest(category=category, box=box):
                rows, _ = self.evaluate(fixture([{"id": "o1", "category": category, "bbox": box}], target, ["o1"]))
                self.assertEqual(rows[0]["tp"], tp)

    def test_null_empty_and_errors_remain_in_denominator(self):
        graphs, predictions, gold = [], [], []
        target = [{"category": "vehicle", "bbox": [0, 0, 10, 10]}]
        for index, (status, identifiers) in enumerate((("abstained", None), ("valid", []),
                                                     ("invalid_response", ["bad", "bad"]),
                                                     ("api_error", None), ("context_error", None))):
            g, p, t = fixture([], target, identifiers, status, f"sample-{index}")
            graphs.append(g); predictions.append(p); gold.append(t)
        rows, summary = evaluate_predictions(graphs, predictions, gold)
        self.assertEqual(summary["sample_count"], 5)
        self.assertEqual((summary["null_count"], summary["empty_count"], summary["invalid_count"]), (1, 1, 3))
        self.assertEqual(summary["micro"]["tp"], 0)
        self.assertEqual(summary["micro"]["fp"], 2)
        self.assertEqual(summary["micro"]["fn"], 5)
        self.assertTrue(all(not row["answer_set_correct"] and not row["count_correct"] for row in rows))
        self.assertEqual(summary["macro"]["precision"], 0.0)

    def test_invalid_graph_ids_and_tampered_objects_cannot_score(self):
        nodes = [{"id": "o1", "category": "车", "bbox": [0, 0, 10, 10]}]
        target = [{"category": "vehicle", "bbox": nodes[0]["bbox"]}]
        for identifiers in (["o1", "missing"], ["o1", "o1"]):
            rows, _ = self.evaluate(fixture(nodes, target, identifiers))
            self.assertEqual((rows[0]["status"], rows[0]["tp"], rows[0]["fp"], rows[0]["fn"]),
                             ("invalid_response", 0, 2, 1))
        data = fixture(nodes, target, ["o1"])
        data[1]["extracted_objects"][0]["category"] = "飞机"
        rows, _ = self.evaluate(data)
        self.assertEqual(rows[0]["tp"], 0)

    def test_missing_prediction_is_retained_and_coverage_is_separate(self):
        nodes = [{"id": "o1", "category": "车", "bbox": [0, 0, 10, 10]}]
        target = [{"category": "vehicle", "bbox": nodes[0]["bbox"]}]
        graph, _, gold = fixture(nodes, target, ["o1"])
        rows, summary = evaluate_predictions([graph], [], [gold])
        self.assertEqual(summary["sample_count"], 1)
        self.assertEqual(summary["exact_set_accuracy"], 0.0)
        self.assertEqual(rows[0]["fn"], 1)
        self.assertEqual(summary["graph_answer_coverage"]["exact_set_accuracy_upper_bound"], 1.0)


if __name__ == "__main__":
    unittest.main()
