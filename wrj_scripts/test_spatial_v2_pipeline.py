"""Native graph contract and routing regressions; no real model or GT calls."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from landmark_pipeline import read_record, project_incident_edges
from landmark_roles_pipeline import prepare_plan, projected_role_answer_messages, run_roles_pipeline
from rs_agent.spatial_graph import build_spatial_graph, make_spatial_record, spatial_nodes, validate_spatial_graph

SINGLE = "找到最上方篮球场右侧的所有车辆。"
MULTI = "找到最上方篮球场右侧且最下方网球场左侧的所有车辆。"


def fixture(question=SINGLE, masks_dir=None):
    data = [
        ("basketballcourt", [2, 1, 12, 9]),
        ("tenniscourt", [41, 22, 49, 39]),
        ("vehicle", [20, 12, 24, 16]),
        ("vehicle", [30, 16, 35, 20]),
        ("ship", [13, 25, 25, 29]),
    ]
    tool = "hbb_detect" if masks_dir is None else "segment_objects"
    detections = []
    for i, (category, bbox) in enumerate(data):
        d = {"source_id": f"{tool}:{i}", "category": category, "bbox": bbox, "confidence": .9}
        if masks_dir is not None:
            mask = np.zeros((50, 50), dtype=np.uint8)
            x1, y1, x2, y2 = bbox
            mask[y1:y2, x1:x2] = 1
            p = Path(masks_dir) / f"{i}.npz"
            np.savez_compressed(p, mask=mask)
            d.update(mask_path=str(p), mask_area_px=int(mask.sum()))
        detections.append(d)
    size = {"width": 50, "height": 50}
    obs = {"tool": tool, "status": "ok", "detections": detections, "image_size": size}
    graph = build_spatial_graph(spatial_nodes([obs]), image_size=size, measurement_sources=[tool])
    return make_spatial_record("native-fixture", question, graph)


def response(content, finish="stop"):
    return {"id": "mock", "choices": [{"finish_reason": finish,
              "message": {"content": json.dumps(content, ensure_ascii=False)}}]}


def body(messages):
    return json.loads(messages[1]["content"])


def node(graph, category):
    return next(n for n in graph["E"] if n["category"] == category)


def edge(graph, a, b, relation):
    return next(e for e in graph["V"] if e["relation"] == relation and
                (e["source"] == a and e["target"] == b or
                 e.get("symmetric") is True and e["source"] == b and e["target"] == a))


class NativeSpatialTests(unittest.TestCase):
    def test_reader_is_same_graph_and_rejects_old_protocol(self):
        record = fixture()
        actual = body(record["messages"])
        self.assertEqual(read_record(record), actual)
        for change in ("legacy", "list_edge", "missing_metadata"):
            changed = copy.deepcopy(actual)
            graph = changed["TEXT"]
            if change == "legacy":
                graph.pop("schema_version")
            elif change == "list_edge":
                graph["V"][0] = ["o001", "left", "o002"]
            else:
                graph.pop("metadata")
            bad = copy.deepcopy(record)
            bad["messages"][1]["content"] = json.dumps(changed)
            with self.subTest(change=change), self.assertRaises(ValueError):
                read_record(bad)

    def test_single_landmark_full_attributes_and_native_answer(self):
        record = fixture()
        original = read_record(record)["TEXT"]
        ref = node(original, "basketballcourt")["id"]
        target = node(original, "vehicle")["id"]
        stages = []
        def complete(messages, budget, stage):
            stages.append(stage)
            graph = body(messages)["TEXT"]
            self.assertEqual(graph["schema_version"], "spatial_v2")
            self.assertEqual(graph["E"], original["E"])
            self.assertEqual(graph["metadata"], original["metadata"])
            validate_spatial_graph(graph)
            if stage == "landmark":
                self.assertEqual(graph["V"], [])
                return response({"status": "found", "landmark_ids": [ref]})
            self.assertLess(len(graph["V"]), len(original["V"]))
            self.assertTrue(all(e in original["V"] for e in graph["V"]))
            return response({"answer_type": "objects", "answer": [target],
                 "reference_ids": [ref], "evidence": [{"kind": "edge", **edge(graph,target,ref,"right")}],
                 "reason": "图中车辆位于参照右侧。"})
        result = run_roles_pipeline(record, complete, max_edges=0)
        self.assertEqual(stages, ["landmark", "answer"])
        self.assertEqual(result["route"], "single_landmark")
        self.assertEqual(result["status"], "answered", result)
        self.assertEqual(result["target_ids"], [target])
        self.assertEqual(result["answer"]["answer_schema_version"], "spatial_answers_v2")

    def test_multi_landmark_preserves_pairs_and_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = fixture(MULTI, tmp)
            graph = read_record(record)["TEXT"]
            refs = [node(graph, c)["id"] for c in ("basketballcourt", "tenniscourt")]
            target = node(graph, "vehicle")["id"]
            plan = prepare_plan(record, max_edges=0)
            self.assertEqual(plan["route"], "multi_landmark")
            self.assertEqual(body(plan["messages"])["TEXT"]["V"], [])
            bindings = dict(zip(("L1", "L2"), refs))
            messages, star, audit = projected_role_answer_messages(record, bindings, plan)
            self.assertEqual(star["E"], graph["E"])
            self.assertEqual(star["metadata"], graph["metadata"])
            self.assertEqual(star["schema_version"], graph["schema_version"])
            self.assertEqual(body(messages)["TEXT"], star)
            validate_spatial_graph(star)
            self.assertLess(audit["selected_edges"], audit["original_edges"])
            self.assertIn(edge(graph, refs[0], target, "intersection_area_px2"), star["V"])
            self.assertIn(edge(graph, refs[0], target, "mask_iou"), star["V"])
            self.assertIn(edge(graph, refs[0], refs[1], "dist_center_px"), star["V"])
            def complete(messages, budget, stage):
                if stage == "landmark":
                    return response({"status": "found", "landmarks": bindings})
                return response({"answer_type": "objects", "answer": [target],
                    "reference_ids": refs, "evidence": [
                        {"kind": "edge", **edge(star,target,refs[0],"right")},
                        {"kind": "edge", **edge(star,target,refs[1],"left")}],
                    "reason": "图中车辆满足两个中心方位。"})
            result = run_roles_pipeline(record, complete, max_edges=0)
            self.assertEqual(result["status"], "answered", result)
            self.assertEqual(result["TEXT_star"], star)

    def test_non_positional_direct_route_keeps_all_mask_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = fixture("这两辆车的掩码重叠率是多少？", tmp)
            graph = read_record(record)["TEXT"]
            a,b = [n["id"] for n in graph["E"] if n["category"]=="vehicle"]
            plan = prepare_plan(record, max_edges=0)
            self.assertEqual(plan["route"], "direct")
            self.assertEqual(body(plan["messages"])["TEXT"], graph)
            iou = edge(graph,a,b,"mask_iou")
            intersection = edge(graph,a,b,"intersection_area_px2")
            evidence = [{"kind": "edge", **e} for e in (iou,intersection)]
            evidence += [{"kind": "node", "object_id": n["id"],"attribute":"attributes.area_px2",
                          "value":n["attributes"]["area_px2"]} for n in graph["E"] if n["id"] in (a,b)]
            def complete(messages, budget, stage):
                self.assertEqual(stage, "answer")
                self.assertEqual(body(messages)["TEXT"], graph)
                return response({"answer_type":"number","answer":iou["value"],"unit":"fraction",
                    "calculation":{"operation":"iou","operand_ids":[a,b]},
                    "evidence":evidence,"reason":"交集为零。"})
            result = run_roles_pipeline(record, complete, max_edges=0)
            self.assertEqual(result["status"], "answered", result)
            self.assertEqual(result["answer"]["value"], 0)
            self.assertIsNone(result["target_ids"])

    def test_reject_legacy_answer_and_fabricated_evidence(self):
        record=fixture()
        graph=read_record(record)["TEXT"]
        target=node(graph,"vehicle")["id"]
        output = run_roles_pipeline(record,lambda *_: response({"target_ids":[target]}))
        self.assertEqual(output["status"],"invalid_response")
        output = run_roles_pipeline(record,lambda *_: response({
            "answer_type":"objects","answer":[target],"reason":"测试",
            "evidence":[{"kind":"node","object_id":target,"attribute":"category","value":"ship"}]}))
        self.assertEqual(output["status"],"answer_conflict")
        self.assertIsNone(output["target_ids"])

    def test_no_unsafe_truncation_when_context_overflows(self):
        record = fixture("图中所有车辆中面积最大的是哪辆？")
        result = run_roles_pipeline(record, lambda *_: self.fail("overflow must not call model"),
                  token_counter=lambda _:1000,max_model_len=100,answer_max_tokens=20)
        self.assertEqual(result["status"], "context_overflow")
        self.assertEqual(result["steps"], [])

    def test_projection_is_valid_and_does_not_modify_source(self):
        record=fixture()
        graph=read_record(record)["TEXT"]
        saved=copy.deepcopy(graph)
        star=project_incident_edges(graph,node(graph,"basketballcourt")["id"])
        self.assertEqual(graph,saved)
        self.assertEqual(star["E"],saved["E"])
        self.assertEqual(star["metadata"],saved["metadata"])
        validate_spatial_graph(star)


if __name__ == "__main__":
    unittest.main()
