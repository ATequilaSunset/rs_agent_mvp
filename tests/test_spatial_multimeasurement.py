"""Regression tests for HBB-only, fused spatial nodes, and mask-set topology.

Fixtures emulate tool outputs and Planner actions; they do not certify model accuracy.
"""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from rs_agent.agent import run_sample
from rs_agent.data import load_inputs
from rs_agent.downstream import decode_response, prepare_query_graph
from rs_agent.spatial_graph import (
    CENTER_DIRECTION, LEGACY_DIRECTION, SYSTEM_TEMPLATE, build_spatial_graph, rebuild_historical_spatial_graph, spatial_nodes,
    spatial_observations, validate_spatial_graph,
)
from rs_agent.trace import save_json, save_jsonl
from rs_agent.validation import validate_run
from scripts.run_spatial_end_to_end import public_sample
from hbb_fixtures import synthetic_hbb

SIZE = {"width": 50, "height": 40}


def detection(sid, category, box, **kwargs):
    return {"source_id": sid, "category": category, "bbox": list(box), "confidence": .9, **kwargs}


def obs(tool, detections, **kwargs):
    return {"tool": tool, "status": "ok", "detections": detections, "image_size": SIZE,
            "model_path": "synthetic-test-only", "model_sha256": "0" * 64, **kwargs}


def obb(sid, category, box):
    x1, y1, x2, y2 = box
    return detection(sid, category, box, obb_corners=[[x1, y1], [x2, y1], [x2, y2], [x1, y2]])


def rect(box):
    m = np.zeros((SIZE["height"], SIZE["width"]), dtype=np.uint8)
    x1, y1, x2, y2 = box
    m[y1:y2, x1:x2] = 1
    return m


def segment(folder, sid, category, mask):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (sid + ".npz")
    np.savez_compressed(path, mask=mask)
    y, x = np.nonzero(mask)
    return detection(sid, category, [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1],
                     mask_path=str(path), mask_area_px=int(mask.sum()))


def graph(observations, threshold=.5):
    selected = spatial_observations(observations)
    return build_spatial_graph(spatial_nodes(selected, threshold),
                               measurement_sources=[x["tool"] for x in selected],
                               image_size=SIZE, iou_threshold=threshold)


def node_by_source(g, sid):
    return next(n for n in g["E"] if any(m["source_id"] == sid for m in n["provenance"]["measurements"]))


def find_edge(g, a, relation, b):
    return next((e for e in g["V"] if e["relation"] == relation and
                 ((e["source"], e["target"]) == (a, b) or
                  (e.get("symmetric") and (e["target"], e["source"]) == (a, b)))), None)


def edge_evidence(g, a, relation, b):
    e = find_edge(g, a, relation, b)
    assert e is not None
    return {"kind": "edge", **e, "source": a, "target": b}


def decode(g, parsed):
    return decode_response(
        {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(parsed)}}]},
        prepare_query_graph("合成测试问题", g),
    )


class HBBAndFusionTests(unittest.TestCase):
    def test_hbb_only_uses_center_half_planes_even_with_overlapping_boxes(self):
        hbb = obs("hbb_detect", [detection("a", "ship", [0, 0, 20, 20]),
                                 detection("b", "ship", [12, 8, 18, 14])])
        g = graph([hbb])
        a, b = (node_by_source(g, s)["id"] for s in ("a", "b"))
        self.assertEqual(g["metadata"]["measurement_source"], "hbb_detect")
        self.assertEqual(g["metadata"]["direction_convention"], CENTER_DIRECTION)
        self.assertIsNotNone(find_edge(g, b, "right", a))
        self.assertIsNotNone(find_edge(g, b, "below", a))
        self.assertEqual(find_edge(g, b, "dist_box_px", a)["value"], 0)
        self.assertGreater(find_edge(g, b, "dist_center_px", a)["value"], 0)
        self.assertTrue(all(n["attributes"]["axis_status"] == "missing" and
                            "area_px2" not in n["attributes"] for n in g["E"]))
        result = decode(g, {"answer_type": "objects", "answer": [b], "reference_ids": [a],
                            "evidence": [edge_evidence(g, b, "right", a)], "reason": "中心在右侧"})
        self.assertEqual(result["status"], "answered")

    def test_public_center50_inputs_strip_prepared_text_and_task_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            Image.new("RGB", (50, 40)).save(root / "original.jpg")
            row = {"sample_id": "center", "image": "original.jpg", "image_size": SIZE,
                   "question": "找到右侧的船。", "TEXT": "must-not-be-read.json", "task_type": "relative_position"}
            save_jsonl(root / "inputs.jsonl", [row])
            with self.assertRaises(ValueError):
                load_inputs(root)
            loaded = load_inputs(root, allow_prepared_fields=True)
            self.assertEqual(set(loaded[0]), {"sample_id", "image", "image_size", "question"})
            record, path = public_sample(root / "inputs.jsonl", "center")
            self.assertEqual(set(record), {"sample_id", "image_size", "question"})
            self.assertEqual(path, root / "original.jpg")

    def test_old_spatial_v2_graph_keeps_its_original_box_direction_semantics(self):
        rotated = obs("obb_detect", [obb("a", "ship", [0, 0, 20, 10]),
                                     obb("b", "ship", [8, 2, 18, 8])])
        new = graph([rotated])
        old = rebuild_historical_spatial_graph(spatial_nodes([rotated]))
        a, b = [node_by_source(new, s)["id"] for s in ("a", "b")]
        self.assertIsNotNone(find_edge(new, b, "right", a))
        self.assertIsNone(find_edge(old, b, "right", a))
        self.assertEqual(old["metadata"]["direction_convention"], LEGACY_DIRECTION)
        self.assertEqual(prepare_query_graph("旧图回放", old)["status"], "ready")

    def test_planner_can_finish_after_only_hbb(self):
        with tempfile.TemporaryDirectory() as tmp:
            actions = iter([{"action": "call_tool", "name": "hbb_detect", "arguments": {"categories": ["ship", "vehicle"]}},
                            {"action": "finish", "scope": {"categories": ["ship"]}}])
            calls = []

            class Planner:
                def next_action(self, messages):
                    action = next(actions)
                    return {"messages": copy.deepcopy(messages)}, {"id": "synthetic-planner",
                            "choices": [{"message": {"content": json.dumps(action)}}]}, action, None

            class Registry:
                def call(self, name, image, arguments, folder):
                    calls.append(name)
                    return synthetic_hbb([detection("h1", "ship", [1, 1, 10, 10]),
                                      detection("h2", "ship", [7, 7, 15, 15]),
                                      detection("h3", "vehicle", [20, 20, 25, 25])], arguments, folder, SIZE)

            sample = {"sample_id": "hbb-only", "question": "找到左侧船的右下方的船。",
                      "image": "unused.jpg", "image_size": SIZE}
            caps = {tool: {"supported_categories": ["ship", "vehicle"]}
                    for tool in ["hbb_detect", "obb_detect", "segment_objects"]}
            record, status, measured = run_sample(sample, Planner(), Registry(), caps,
                {"graph_mode": "spatial_v2", "max_tool_calls": 3, "stop_on_error": True},
                tmp, SYSTEM_TEMPLATE, "synthetic test")
            self.assertEqual(status["execution_status"], "completed", status)
            self.assertEqual(calls, ["hbb_detect"])
            self.assertEqual(status["n_nodes"], 3)  # no scope filtering
            g = json.loads(record["messages"][1]["content"])["TEXT"]
            self.assertEqual(g["metadata"]["measurement_sources"], ["hbb_detect"])
            self.assertEqual(len(measured["nodes"]), 3)

    def test_latest_per_tool_matches_different_boxes_and_keeps_unmatched(self):
        with tempfile.TemporaryDirectory() as tmp:
            hbb = obs("hbb_detect", [detection("h1", "ship", [2, 2, 14, 7]),
                                     detection("h2", "vehicle", [30, 30, 34, 34])])
            first_hbb = obs("hbb_detect", [detection("stale", "ship", [0, 0, 2, 2])])
            rotated = obs("obb_detect", [obb("o1", "ship", [3, 2, 14, 7]),
                                          obb("o2", "ship", [22, 10, 26, 27])])
            seg = obs("segment_objects", [segment(tmp, "s1", "ship", rect([3, 3, 14, 7])),
                                          segment(tmp, "s2", "vehicle", rect([35, 5, 40, 10]))])
            all_obs = [first_hbb, hbb, seg, rotated, {"tool": "obb_detect", "status": "error"}]
            before = copy.deepcopy(all_obs)
            g = graph(all_obs)
            self.assertEqual(all_obs, before)
            self.assertEqual(len(g["E"]), 4)
            self.assertEqual(g["metadata"]["measurement_sources"], ["hbb_detect", "obb_detect", "segment_objects"])
            matched = node_by_source(g, "s1")
            self.assertEqual(matched, node_by_source(g, "h1"))
            self.assertEqual(matched, node_by_source(g, "o1"))
            self.assertEqual(matched["bbox"], [3, 3, 14, 7])
            self.assertEqual(matched["attributes"]["area_px2"], 44)
            self.assertEqual(matched["attributes"]["axis_orientation_deg"], 0)
            self.assertEqual(len(matched["provenance"]["measurements"]), 3)
            unseg = node_by_source(g, "o2")
            self.assertNotIn("area_px2", unseg["attributes"])
            self.assertEqual(unseg["attributes"]["axis_orientation_deg"], 90)
            self.assertEqual(find_edge(g, matched["id"], "axis_angle_difference", unseg["id"])["value"], 90)
            self.assertEqual(node_by_source(g, "s2")["attributes"]["axis_status"], "missing")
            self.assertNotIn("area_px2", node_by_source(g, "h2")["attributes"])
            self.assertEqual(graph([first_hbb, hbb, rotated, seg]), g)
            # No association below the threshold; neither missing attribute is fabricated.
            strict = graph(all_obs, .99)
            self.assertGreater(len(strict["E"]), 4)
            self.assertEqual(len(node_by_source(strict, "s1")["provenance"]["measurements"]), 1)

    def test_executor_and_validator_preserve_all_three_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public = root / "public"
            public.mkdir()
            Image.new("RGB", (50, 40)).save(public / "original.jpg")
            row = {"sample_id": "joint", "image": "original.jpg", "image_size": SIZE,
                   "question": "车辆左侧面积最大的船与另一艘船的长轴是否垂直？"}
            save_jsonl(public / "inputs.jsonl", [row])
            sample = {**row, "image": str(public / "original.jpg")}
            actions = iter([{"action": "call_tool", "name": "hbb_detect", "arguments": {"categories": ["ship", "vehicle"]}},
                            {"action": "call_tool", "name": "segment_objects", "arguments": {
                                "categories": ["ship"], "box_prompts": [
                                    {"category": "ship", "bbox": [2, 2, 14, 7],
                                     "source_tool": "hbb_detect", "source_id": "h1"}]}},
                            {"action": "call_tool", "name": "obb_detect", "arguments": {}},
                            {"action": "finish", "scope": {"categories": ["ship", "vehicle"]}}])

            class Planner:
                def next_action(self, messages):
                    action = next(actions)
                    return {"messages": copy.deepcopy(messages)}, {"id": "synthetic-planner",
                            "choices": [{"message": {"content": json.dumps(action)}}]}, action, None

            class Registry:
                def call(self, name, image, arguments, folder):
                    if name == "hbb_detect":
                        return synthetic_hbb([detection("h1", "ship", [2.00123, 2, 14, 7]),
                                          detection("h2", "ship", [22, 10, 26, 27]),
                                          detection("h3", "vehicle", [35, 5, 40, 10])], arguments, folder, SIZE)
                    if name == "obb_detect":
                        return obs(name, [obb("o1", "ship", [3, 2, 14, 7]), obb("o2", "ship", [22, 10, 26, 27])])
                    return obs(name, [segment(folder, "s1", "ship", rect([3, 3, 14, 7])),
                                      segment(folder, "s2", "ship", rect([22, 10, 26, 27]))],
                               backend="sam3", parameters=arguments)

            config = {"graph_mode": "spatial_v2", "max_tool_calls": 3, "stop_on_error": True,
                      "split": "all", "limit": 1, "input_ids": ["joint"], "fusion_iou_threshold": .5,
                      "segmentation": {"backend": "sam3", "requires_hbb": True}}
            caps = {"hbb_detect": {"supported_categories": ["ship", "vehicle"]},
                    "obb_detect": {"supported_categories": ["ship"]},
                    "segment_objects": {"backend": "sam3", "supported_categories": ["ship"]}}
            output = root / "run"
            output.mkdir()
            record, status, measured = run_sample(sample, Planner(), Registry(), caps, config, output,
                                                    SYSTEM_TEMPLATE, "synthetic test")
            self.assertEqual(status["execution_status"], "completed", status)
            self.assertEqual(status["tool_calls"], ["hbb_detect", "segment_objects", "obb_detect"])
            g = json.loads(record["messages"][1]["content"])["TEXT"]
            self.assertEqual(len(g["E"]), 3)
            a, b = (node_by_source(g, s)["id"] for s in ("s1", "s2"))
            self.assertIsNotNone(find_edge(g, a, "area_less_than", b))
            self.assertEqual(find_edge(g, a, "axis_angle_difference", b)["value"], 90)
            self.assertEqual(len(node_by_source(g, "s2")["provenance"]["measurements"]), 3)
            save_json(output / "run_config.json", config)
            save_jsonl(output / "graph.jsonl", [record])
            save_jsonl(output / "sample_status.jsonl", [status])
            save_jsonl(output / "measured_nodes.jsonl", [measured])
            audit = validate_run(output, public, "unused")
            self.assertTrue(audit["passed"], audit)
            # The actual Planner response remains intact, but only categories are
            # used. Validator re-derives all full-precision source boxes.
            trace_path = output / "traces" / "joint.json"
            trace = json.loads(trace_path.read_text())
            round_record = trace["rounds"][1]
            self.assertEqual(round_record["ignored_planner_arguments"], ["box_prompts"])
            self.assertEqual(len(round_record["action"]["arguments"]["box_prompts"]), 1)
            self.assertEqual(len(round_record["resolved_arguments"]["box_prompts"]), 2)
            self.assertEqual(round_record["resolved_arguments"]["box_prompts"][0]["bbox"][0], 2.00123)
            for mutation in ("missing_audit", "old_contract", "tampered_execution"):
                changed = copy.deepcopy(trace)
                changed_round = changed["rounds"][1]
                if mutation == "missing_audit":
                    changed_round.pop("ignored_planner_arguments")
                elif mutation == "old_contract":
                    changed.pop("sam3_planner_contract")
                    changed_round.pop("ignored_planner_arguments")
                else:
                    changed_round["resolved_arguments"]["box_prompts"][0]["bbox"][0] = 2
                save_json(trace_path, changed)
                self.assertFalse(validate_run(output, public, "unused")["passed"], mutation)
            save_json(trace_path, trace)
            # Retaining only the last call, or dropping a matched measurement, is invalid.
            next(n for n in measured["nodes"] if len(n["measurements"]) == 3)["measurements"].pop(0)
            save_jsonl(output / "measured_nodes.jsonl", [measured])
            self.assertFalse(validate_run(output, public, "unused")["passed"])


class TopologyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.g = graph([obs("segment_objects", [
            segment(self.root, "region", "expressway-service-area", rect([5, 5, 20, 20])),
            segment(self.root, "in", "vehicle", rect([8, 8, 12, 12])),
            segment(self.root, "part", "vehicle", rect([18, 18, 22, 22])),
            segment(self.root, "out", "vehicle", rect([25, 25, 29, 29])),
        ])])
        self.r, self.i, self.p, self.o = [node_by_source(self.g, s)["id"] for s in ("region", "in", "part", "out")]

    def test_intersection_cover_iou_and_topology_semantics(self):
        g, r, i, p, o = self.g, self.r, self.i, self.p, self.o
        self.assertEqual(find_edge(g, i, "intersection_area_px2", r)["value"], 16)
        self.assertIsNotNone(find_edge(g, i, "mask_inside", r))
        self.assertIsNotNone(find_edge(g, r, "mask_contains", i))
        self.assertIsNotNone(find_edge(g, i, "mask_intersects", r))
        self.assertIsNone(find_edge(g, i, "mask_partial_overlap", r))
        self.assertEqual(find_edge(g, p, "intersection_area_px2", r)["value"], 4)
        self.assertAlmostEqual(find_edge(g, p, "mask_iou", r)["value"], 4 / 237)
        self.assertEqual(find_edge(g, p, "mask_coverage_fraction", r)["value"], .25)
        self.assertAlmostEqual(find_edge(g, r, "mask_coverage_fraction", p)["value"], 4 / 225)
        self.assertIsNotNone(find_edge(g, p, "mask_partial_overlap", r))
        self.assertEqual(find_edge(g, o, "intersection_area_px2", r)["value"], 0)
        self.assertIsNotNone(find_edge(g, o, "mask_disjoint", r))
        self.assertIsNone(find_edge(g, o, "mask_intersects", r))

    def test_mask_answers_check_true_false_direction_and_intersection(self):
        g, r, i, p = self.g, self.r, self.i, self.p
        parsed = {"answer_type": "boolean", "answer": True, "relation": "mask_inside",
                  "evidence": [edge_evidence(g, i, "intersection_area_px2", r)], "reason": "实测全部在内"}
        self.assertEqual(decode(g, parsed)["status"], "answered")
        parsed["answer"] = False
        self.assertEqual(decode(g, parsed)["status"], "answer_conflict")
        parsed["evidence"] = [edge_evidence(g, r, "intersection_area_px2", i)]
        self.assertEqual(decode(g, parsed)["status"], "answered")
        parsed["answer"] = True
        parsed["evidence"] = []
        self.assertEqual(decode(g, parsed)["status"], "needs_evidence")
        for operation, relation, value, unit in [
            ("intersection", "intersection_area_px2", 4, "pixel^2"),
            ("coverage", "mask_coverage_fraction", .25, "fraction"),
            ("iou", "mask_iou", 4/237, "fraction"),
        ]:
            parsed = {"answer_type": "number", "answer": value, "unit": unit,
                      "calculation": {"operation": operation, "operand_ids": [p, r]},
                      "evidence": [edge_evidence(g, p, relation, r)], "reason": "读取真实测量"}
            self.assertEqual(decode(g, parsed)["status"], "answered")
            parsed["answer"] = 1
            self.assertEqual(decode(g, parsed)["status"], "answer_conflict")

    def test_object_topology_selection_and_missing_mask(self):
        g, r, i, p = self.g, self.r, self.i, self.p
        answer = {"answer_type": "objects", "answer": [i], "reference_ids": [r], "relation": "mask_inside",
                  "evidence": [edge_evidence(g, i, "intersection_area_px2", r)], "reason": "车辆完全包含"}
        self.assertEqual(decode(g, answer)["status"], "answered")
        answer["answer"] = [p]
        answer["evidence"] = [edge_evidence(g, p, "intersection_area_px2", r)]
        self.assertEqual(decode(g, answer)["status"], "answer_conflict")
        only_boxes = graph([obs("hbb_detect", [detection("x", "vehicle", [8, 8, 12, 12]),
                                               detection("y", "expressway-service-area", [5, 5, 20, 20])])])
        self.assertFalse(any(e["relation"].startswith("mask_") for e in only_boxes["V"]))
        data = copy.deepcopy(g)
        data["V"] = [e for e in data["V"] if e["relation"] not in {"intersection_area_px2", "mask_iou",
                             "mask_coverage_fraction", "mask_inside", "mask_contains", "mask_partial_overlap",
                             "mask_intersects", "mask_disjoint"}]
        self.assertEqual(decode(data, answer)["status"], "needs_evidence")

    def test_bad_ratio_or_topology_cannot_pass_graph_validation(self):
        g = copy.deepcopy(self.g)
        find_edge(g, self.p, "mask_iou", self.r)["value"] = .9
        with self.assertRaisesRegex(ValueError, "Mask ratio"):
            validate_spatial_graph(g)
        g = copy.deepcopy(self.g)
        g["V"].append({"source": self.p, "target": self.r, "relation": "mask_inside"})
        with self.assertRaisesRegex(ValueError, "Mask topology"):
            validate_spatial_graph(g)

    def test_bridge_spanning_is_stronger_than_overlap_and_requires_axis(self):
        bridge = rect([5, 10, 45, 14])
        corridor = rect([20, 0, 30, 40])
        seg = obs("segment_objects", [segment(self.root, "bridge", "bridge", bridge),
                                     segment(self.root, "river", "river_corridor", corridor)])
        rot = obs("obb_detect", [obb("bridge_obb", "bridge", [5, 10, 45, 14])])
        g = graph([seg, rot])
        a, b = (node_by_source(g, s)["id"] for s in ("bridge", "river"))
        self.assertIs(find_edge(g, a, "bridge_spans_corridor", b)["value"], True)
        answer = {"answer_type": "boolean", "answer": True, "relation": "bridge_spans_corridor",
                  "evidence": [edge_evidence(g, a, "bridge_spans_corridor", b)], "reason": "穿过两岸"}
        self.assertEqual(decode(g, answer)["status"], "answered")
        self.assertFalse(any(e["relation"] == "bridge_spans_corridor" for e in graph([seg])["V"]))
        broken = bridge.copy()
        broken[:, 23:27] = 0
        broken_seg = obs("segment_objects", [segment(self.root, "broken", "bridge", broken), seg["detections"][1]])
        g = graph([broken_seg, rot])
        a, b = (node_by_source(g, s)["id"] for s in ("broken", "river"))
        self.assertIsNotNone(find_edge(g, a, "mask_partial_overlap", b))
        self.assertIsNone(find_edge(g, a, "bridge_spans_corridor", b))


if __name__ == "__main__":
    unittest.main()
