"""Small synthetic checks for grounding center-direction citations on spatial_v2."""
import copy
import json
import unittest

from test_spatial_answers import decode, response
from test_spatial_pipeline import detection, graph


class DirectionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.graph = graph([detection(i, 0) for i in range(3)])
        self.query = "找到最左侧那座桥梁右侧最近的一座桥梁。"
        self.claim = dict(kind="edge", source="o001", relation="right", target="o002")

    def test_reversed_citation_preserves_original_ids_and_uses_visible_measurements(self):
        raw = response(["o002"], [self.claim], ["o001"])
        before = copy.deepcopy((raw, self.graph))
        answer = decode(raw, self.graph, self.query)
        self.assertEqual(answer["status"], "answered")
        self.assertEqual(answer["raw_answer"], json.loads(raw["choices"][0]["message"]["content"]))
        self.assertEqual(answer["target_ids"], answer["raw_target_ids"])
        self.assertEqual(answer["direction_evidence_audit"]["changes"][0]["original"], self.claim)
        self.assertEqual([e["relation"] for e in answer["evidence"]], ["right", "dist_center_px"])
        for item in answer["evidence"]:
            self.assertIn({k:v for k,v in item.items() if k != "kind"}, self.graph["V"])
        self.assertEqual((raw, self.graph), before)

    def test_wrong_rank_incomplete_set_or_ambiguous_reference_stay_rejected(self):
        for query, chosen, ref in [
                (self.query, "o003", "o001"),
                ("标出最左侧桥梁右侧的所有桥梁。", "o002", "o001"),
                ("标出那座桥梁右侧最近的一座桥梁。", "o002", "o001"),
                ("找到最左侧桥梁左侧最近的一座桥梁。", "o002", "o001"),
                ("找到最左侧桥梁右侧与它平行的桥梁。", "o002", "o001"),
                (self.query, "o002", "o003")]:
            with self.subTest(query=query, chosen=chosen, ref=ref):
                raw = response([chosen], [dict(self.claim, target=chosen)], [ref])
                answer = decode(raw, self.graph, query)
                self.assertEqual(answer["status"], "needs_evidence")
                self.assertIsNone(answer["target_ids"])
                self.assertNotIn("direction_evidence_audit", answer)

    def test_missing_edge_or_distance_must_not_be_reconstructed(self):
        for relation in ("right", "left", "dist_center_px"):
            with self.subTest(relation=relation):
                data = copy.deepcopy(self.graph)
                data["V"] = [e for e in data["V"] if e["relation"] != relation]
                raw = response(["o002"], [self.claim], ["o001"])
                self.assertEqual(decode(raw, data, self.query)["status"], "needs_evidence")

    def test_other_conflicts_cannot_be_hidden_by_a_direction_error(self):
        wrong = dict(kind="edge", source="o002", target="o001", relation="dist_center_px", unit="pixel", value=99)
        raw = response(["o002"], [self.claim, wrong], ["o001"])
        self.assertEqual(decode(raw, self.graph, self.query)["status"], "answer_conflict")
        for evidence in ([dict(self.claim, value=8)], [dict(self.claim, target="o003")],
                         [self.claim, dict(self.claim, relation="unknown")]):
            answer = decode(response(["o002"], evidence, ["o001"]), self.graph, self.query)
            self.assertEqual(answer["status"], "needs_evidence")
            self.assertIsNone(answer["target_ids"])

    def test_valid_and_truncated_outputs_bypass_grounding(self):
        correct = dict(self.claim, source="o002", target="o001")
        normal = decode(response(["o002"], [correct], ["o001"]), self.graph, self.query)
        self.assertEqual(normal["evidence"], [correct])
        self.assertNotIn("direction_evidence_audit", normal)
        short = response(["o002"], [self.claim], ["o001"], finish="length")
        self.assertEqual(decode(short, self.graph, self.query)["status"], "invalid_response")
