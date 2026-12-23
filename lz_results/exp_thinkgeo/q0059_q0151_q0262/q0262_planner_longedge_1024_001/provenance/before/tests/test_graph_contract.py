import copy
import json
import tempfile
import unittest
from pathlib import Path

from rs_agent.geometry import build_edges
from rs_agent.graph_io import load_system_template, make_record, validate_record


class GraphContractTests(unittest.TestCase):
    def setUp(self):
        self.template = "system 原文\n保留末尾换行\n"
        self.nodes = [
            {"id": "o001", "category": "vehicle", "bbox": [0, 0, 10, 10], "measurements": [{"tool": "hbb_detect"}]},
            {"id": "o002", "category": "unknown_class", "bbox": [30, 30, 40, 40]},
        ]
        self.record = make_record("dior-00001-distance_top_k", "车右下方有哪些对象？", self.nodes, build_edges(self.nodes), self.template)

    def change_payload(self, mutation):
        record = copy.deepcopy(self.record)
        payload = json.loads(record["messages"][1]["content"])
        mutation(payload)
        record["messages"][1]["content"] = json.dumps(payload, ensure_ascii=False)
        return record

    def test_round_trip_exact_shape_and_no_measurement_leak(self):
        original = copy.deepcopy(self.nodes)
        restored = json.loads(json.dumps(self.record, ensure_ascii=False))
        validate_record(restored, 800, 787, self.template)
        self.assertEqual(set(restored), {"id", "messages"})
        self.assertIsInstance(restored["messages"][1]["content"], str)
        payload = json.loads(restored["messages"][1]["content"])
        self.assertEqual(set(payload), {"query", "TEXT"})
        self.assertEqual(set(payload["TEXT"]), {"E", "V"})
        self.assertEqual(payload["TEXT"]["E"][0]["category"], "车")
        self.assertEqual(payload["TEXT"]["E"][1]["category"], "unknown_class")
        self.assertTrue(all(set(n) == {"id", "category", "bbox"} for n in payload["TEXT"]["E"]))
        self.assertEqual(self.nodes, original)
        self.assertEqual(restored["messages"][0]["content"], self.template)

    def test_empty_graph_and_non_square_bounds(self):
        validate_record(make_record("empty", "问题", [], [], self.template), 800, 787)
        edge_node = [{"id": "o001", "category": "ship", "bbox": [790, 780, 800, 787]}]
        validate_record(make_record("edge", "问题", edge_node, [], self.template), 800, 787)
        with self.assertRaises(ValueError):
            validate_record(make_record("edge", "问题", edge_node, [], self.template), 800, 786)

    def test_rejects_extra_fields_bad_boxes_and_duplicate_ids(self):
        mutations = [
            lambda p: p.update(answer="leaked answer"),
            lambda p: p["TEXT"]["E"][0].update(confidence=0.9),
            lambda p: p["TEXT"]["E"][0].update(bbox=[0, 0, float("nan"), 10]),
            lambda p: p["TEXT"]["E"][0].update(bbox=[False, 0, 10, 10]),
            lambda p: p["TEXT"]["E"][0].update(bbox=[0, 0, 0, 10]),
            lambda p: p["TEXT"]["E"][0].update(bbox=[-1, 0, 10, 10]),
            lambda p: p["TEXT"]["E"][1].update(id="o001"),
        ]
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                validate_record(self.change_payload(mutation), 800, 787)

    def test_rejects_bad_edges_including_wrong_geometry(self):
        invalid_edges = [
            ["o001", "left", "missing"], ["o001", "left", "o001"],
            ["o001", "near", "o002"], ["o001", "right", "o002"],
            ["o001", "dist_center_px", "o002", -1],
            ["o001", "dist_box_px", "o002", float("inf")],
            ["o001", "dist_box_px", "o002", True],
            ["o001", "dist_center_px", "o002", 1],
            ["o001", "dist_box_px", "o002"], ["o001", "left", "o002", 1],
        ]
        for edge in invalid_edges:
            record = self.change_payload(lambda p: p["TEXT"].update(V=[edge]))
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                validate_record(record, 800, 787)
        record = self.change_payload(lambda p: p["TEXT"]["V"].append(p["TEXT"]["V"][0]))
        with self.assertRaises(ValueError):
            validate_record(record, 800, 787)

    def test_rejects_message_contract_or_system_change(self):
        record = copy.deepcopy(self.record)
        record["messages"][1]["content"] = {"query": "问题", "TEXT": {"E": [], "V": []}}
        with self.assertRaises(ValueError):
            validate_record(record, 800, 787)
        with self.assertRaises(ValueError):
            validate_record(self.record, 800, 787, "changed system")
        record = copy.deepcopy(self.record)
        record["messages"].append({"role": "assistant", "content": "answer"})
        with self.assertRaises(ValueError):
            validate_record(record, 800, 787)
        record = copy.deepcopy(self.record)
        record["messages"][1]["content"] = '{"query":"a","query":"b","TEXT":{"E":[],"V":[]}}'
        with self.assertRaises(ValueError):
            validate_record(record, 800, 787)

    def test_reference_system_is_unchanged_and_all_rows_must_agree(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.jsonl"
            path.write_text(json.dumps(self.record, ensure_ascii=False) + "\n", encoding="utf-8")
            self.assertEqual(load_system_template(path), self.template)
            changed = copy.deepcopy(self.record)
            changed["messages"][0]["content"] += "changed"
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(changed, ensure_ascii=False) + "\n")
            with self.assertRaises(ValueError):
                load_system_template(path)
        reference = Path(__file__).resolve().parents[1] / "output" / "full.jsonl"
        template = load_system_template(reference)
        exported = make_record("compatibility", "问题", self.nodes, build_edges(self.nodes), template)
        validate_record(exported, 800, 787, template)


if __name__ == "__main__":
    unittest.main()
