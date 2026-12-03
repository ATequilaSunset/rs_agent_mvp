"""Synthetic unit/regression fixtures. These are not real-model acceptance runs."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from rs_agent.agent import run_sample
from rs_agent.downstream import build_request, decode_response, prepare_query_graph, run_query
from rs_agent.graph_io import validate_record
from rs_agent.spatial_graph import (SYSTEM_TEMPLATE, axis_difference, build_spatial_graph,
                                    make_spatial_record, obb_nodes, validate_spatial_graph)
from rs_agent.trace import save_json, save_jsonl
from rs_agent.validation import validate_run

QUERY = "图中的两座桥梁是平行关系么？"


def detection(index, angle, category="bridge", major=100, minor=10):
    theta = math.radians(angle)
    center = (200 + index * 150, 300)
    points = [[center[0] + x * math.cos(theta) - y * math.sin(theta),
               center[1] + x * math.sin(theta) + y * math.cos(theta)]
              for x, y in [(-major/2, -minor/2), (major/2, -minor/2), (major/2, minor/2), (-major/2, minor/2)]]
    return {"source_id": f"obb_detect:{index}", "category": category,
            "bbox": [min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)],
            "confidence": .9, "obb_corners": points, "axis_orientation_deg": angle}


def observation(detections):
    return {"tool": "obb_detect", "status": "ok", "detections": detections,
            "image_size": {"width": 1000, "height": 1000},
            "model_path": "synthetic-unit-test-only.pt", "model_sha256": "0" * 64}


def graph(detections=None):
    # Retain the positive-threshold fixtures to exercise historical graph
    # replay and the downstream uncertainty handling independently of exp3.
    if detections is None:
        detections = [detection(0, 179), detection(1, 1), detection(2, 45, "vehicle", 20, 20)]
    return build_spatial_graph(obb_nodes([observation(detections)]), policy={"min_axis_aspect_ratio": 1.5})


def response(value=True, angle=2, ids=None, relation="parallel", finish="stop"):
    return {"id": "synthetic-test-response", "choices": [{"finish_reason": finish,
            "message": {"content": json.dumps({"relation": relation, "value": value,
            "object_ids": ["o001", "o002"] if ids is None else ids,
            "angle_difference_deg": angle, "reason": "合成单元测试。"}, ensure_ascii=False)}}]}


class SpatialGeometryTests(unittest.TestCase):
    def test_default_config_and_new_cli_use_the_same_graph_contract(self):
        from rs_agent.cli import ROOT, load_config, run
        default = load_config(ROOT / "configs/default.yaml")
        spatial = load_config(ROOT / "configs/spatial_v2.yaml")
        self.assertEqual(default["graph_mode"], spatial["graph_mode"])
        self.assertEqual(default["graph_mode"], "spatial_v2")
        self.assertEqual(default["spatial_policy"], spatial["spatial_policy"])
        with self.assertRaisesRegex(ValueError, "require spatial_v2"):
            run({"graph_mode": "legacy"}, None)

    def test_zero_aspect_ratio_threshold_accepts_every_valid_obb_axis(self):
        square = detection(0, 0, major=20, minor=20)
        square["axis_orientation_ambiguous"] = True
        near_square = detection(1, 8, major=28, minor=20)
        elongated = detection(2, 30, "vehicle")
        nodes = obb_nodes([observation([square, near_square, elongated])])
        data = build_spatial_graph(nodes)
        self.assertEqual(data["metadata"]["policy"]["min_axis_aspect_ratio"], 0)
        self.assertEqual([n["attributes"]["axis_status"] for n in data["E"]], ["valid"] * 3)
        self.assertTrue(data["E"][0]["attributes"]["tool_axis_ambiguous"])
        self.assertEqual(len([e for e in data["V"] if e["relation"] == "axis_angle_difference"]), 3)
        validate_spatial_graph(data)
        # A positive threshold still supports the original conservative policy.
        old = build_spatial_graph(nodes, policy={"min_axis_aspect_ratio": 1.5})
        self.assertEqual([n["attributes"]["axis_status"] for n in old["E"]], ["ambiguous", "ambiguous", "valid"])

    def test_wraparound_and_undirected_axis(self):
        self.assertEqual(axis_difference(179, 1), 2)
        self.assertEqual(axis_difference(0, 90), 90)
        self.assertEqual(axis_difference(10, 190), 0)
        data = graph()
        angles = [e for e in data["V"] if e["relation"] == "axis_angle_difference"]
        self.assertEqual(len(angles), 1)
        self.assertAlmostEqual(angles[0]["value"], 2)
        self.assertEqual(len(data["E"]), 3)
        self.assertEqual(data["E"][2]["attributes"]["axis_status"], "ambiguous")
        self.assertFalse(any(e["relation"] in {"parallel", "perpendicular"} for e in data["V"]))

    def test_full_graph_has_every_pair_for_reliable_objects(self):
        data = graph([detection(0, 10), detection(1, 45), detection(2, 100, "vehicle")])
        self.assertEqual(len([e for e in data["V"] if e["relation"] == "axis_angle_difference"]), 3)
        self.assertEqual(len([e for e in data["V"] if e["relation"] == "dist_center_px"]), 6)

    def test_extensible_attributes_and_relations_survive_record_and_request(self):
        data = graph()
        data["E"][0]["attributes"]["future_area_px"] = 321
        data["V"].append({"source": "o001", "target": "o003", "relation": "future_relation", "value": {"score": .5}})
        record = make_spatial_record("test", QUERY, data)
        validate_record(record, 1000, 1000, SYSTEM_TEMPLATE)
        prepared = prepare_query_graph(QUERY, data)
        self.assertEqual(prepared["status"], "ready")
        self.assertIsNone(prepared["bindings"])
        self.assertEqual(prepared["audit"]["projection"], "none")
        request = build_request(prepared)
        self.assertEqual(json.loads(request["messages"][1]["content"])["TEXT"], data)
        self.assertEqual(prepared["TEXT_star"], data)

    def test_measurement_conflicts_and_precomputed_judgements_are_rejected(self):
        for mutate in [
            lambda d: d["E"][0]["attributes"].update(axis_orientation_deg=30),
            lambda d: d["V"].append({"source": "o001", "target": "o002", "relation": "parallel"}),
            lambda d: d["E"][0]["attributes"].update(extra=float("nan")),
            lambda d: d["E"][0].update(center=[0, 0]),
        ]:
            data = graph()
            mutate(data)
            with self.assertRaises(ValueError):
                validate_spatial_graph(data)

    def test_reverse_duplicate_axis_edge_is_rejected(self):
        data = graph()
        edge = copy.deepcopy(next(e for e in data["V"] if e["relation"] == "axis_angle_difference"))
        edge["source"], edge["target"] = edge["target"], edge["source"]
        data["V"].append(edge)
        self.assertEqual(prepare_query_graph(QUERY, data)["status"], "invalid_input")

    def test_unknown_graph_version_is_not_silently_downgraded(self):
        data = graph()
        data["schema_version"] = "spatial_v99"
        prepared = prepare_query_graph(QUERY, data)
        self.assertEqual(prepared["status"], "invalid_input")
        self.assertEqual(prepared["feedback"][0]["code"], "unsupported_graph_version")

    def test_policy_changes_axis_reliability_and_relation_tolerance(self):
        detections = [detection(0, 0, major=40, minor=20), detection(1, 8)]
        nodes = obb_nodes([observation(detections)])
        data = build_spatial_graph(nodes, policy={"min_axis_aspect_ratio": 3})
        result = decode_response(response(None, None), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "excluded_ambiguous_axis")
        data = build_spatial_graph(nodes, policy={"parallel_tolerance_deg": 5})
        result = decode_response(response(False, angle=8), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "answered")
        self.assertFalse(result["value"])


class SpatialAnswerTests(unittest.TestCase):
    def test_boolean_answer_returns_objects_and_angle_without_target_selection_parser(self):
        prepared = prepare_query_graph(QUERY, graph())
        result = decode_response(response(), prepared)
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["value"])
        self.assertEqual(result["object_ids"], ["o001", "o002"])
        self.assertEqual(len(result["objects"]), 2)
        self.assertEqual(result["angle_difference_deg"], 2)

    def test_incorrect_judgement_angle_or_objects_are_not_repaired(self):
        for raw in [response(False), response(angle=20)]:
            result = decode_response(raw, prepare_query_graph(QUERY, graph()))
            self.assertEqual(result["status"], "answer_conflict")
            self.assertIsNone(result["value"])
            self.assertIsNone(result["object_ids"])
            self.assertEqual(result["raw_answer"], json.loads(raw["choices"][0]["message"]["content"]))

    def test_perpendicular_and_nonparallel_judgements(self):
        data = graph([detection(0, 0), detection(1, 90)])
        result = decode_response(response(angle=90, relation="perpendicular"), prepare_query_graph("图中的两座桥梁垂直吗？", data))
        self.assertEqual(result["status"], "answered")
        result = decode_response(response(False, angle=90), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "answered")
        self.assertFalse(result["value"])

    def test_model_null_is_preserved_as_insufficient_evidence(self):
        for count in [0, 1, 3]:
            data = graph([detection(i, 5) for i in range(count)])
            result = decode_response(response(None, None, ids=[]), prepare_query_graph(QUERY, data))
            self.assertEqual(result["status"], "needs_evidence")
            self.assertIsNone(result["value"])

    def test_ambiguous_comparison_is_excluded_but_unrelated_square_does_not_exclude(self):
        data = graph([detection(0, 0, major=20, minor=20), detection(1, 5)])
        result = decode_response(response(None, None), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "excluded_ambiguous_axis")
        self.assertEqual(decode_response(response(), prepare_query_graph(QUERY, graph()))["status"], "answered")

    def test_missing_axis_edge_and_missing_corners_report_insufficient_evidence(self):
        data = graph()
        data["V"] = [e for e in data["V"] if e["relation"] != "axis_angle_difference"]
        result = decode_response(response(None, None), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "needs_evidence")
        d = detection(0, 0)
        del d["obb_corners"]
        data = graph([d, detection(1, 5)])
        result = decode_response(response(None, None), prepare_query_graph(QUERY, data))
        self.assertEqual(result["status"], "needs_evidence")

    def test_unknown_id_or_truncated_generation_cannot_be_used(self):
        prepared = prepare_query_graph(QUERY, graph())
        for raw in [response(ids=["o001", "invented"]), response(finish="length")]:
            result = decode_response(raw, prepared)
            self.assertEqual(result["status"], "invalid_response")
            self.assertIsNone(result["value"])

    def test_saved_replay_is_explicit_and_preserves_raw_boolean(self):
        with tempfile.TemporaryDirectory() as root:
            result = run_query(QUERY, graph(), replay=True, response=response(False), output_dir=root)
            self.assertFalse(result["model_called"])
            self.assertTrue(result["replay_only"])
            self.assertEqual(result["status"], "answer_conflict")
            self.assertFalse(json.loads((Path(root)/"answer.json").read_text())["raw_answer"]["value"])


class PlannerExecutorTests(unittest.TestCase):
    def test_executor_runs_llm_action_and_retains_all_obb_objects_with_provenance(self):
        actions = iter([{"action": "call_tool", "name": "obb_detect", "arguments": {}},
                        {"action": "finish", "scope": {"categories": ["bridge"]}}])

        class SyntheticPlanner:
            def next_action(self, messages):
                action = next(actions)
                return {"messages": copy.deepcopy(messages)}, {"id": "synthetic-planner-response",
                        "choices": [{"message": {"content": json.dumps(action)}}]}, action, None

        class SyntheticRegistry:
            calls = []
            def call(self, name, image, arguments, folder):
                self.calls.append(name)
                return observation([detection(0, 179), detection(1, 1), detection(2, 45, "vehicle")])

        registry = SyntheticRegistry()
        config = {"graph_mode": "spatial_v2", "split": "all", "limit": 1, "input_ids": ["unit"], "max_tool_calls": 1}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dataset = root / "public"
            dataset.mkdir()
            (dataset / "original.jpg").write_bytes(b"synthetic test placeholder")
            row = {"sample_id": "unit", "image": "original.jpg", "question": QUERY,
                   "image_size": {"width": 1000, "height": 1000}}
            save_jsonl(dataset / "inputs.jsonl", [row])
            sample = {**row, "image": str(dataset/"original.jpg")}
            output = root / "run"
            output.mkdir()
            record, status, measured = run_sample(sample, SyntheticPlanner(), registry,
                    {"hbb_detect": {"supported_categories": ["bridge", "vehicle"]},
                     "obb_detect": {"supported_categories": ["bridge", "vehicle"]}}, config, output, SYSTEM_TEMPLATE, "synthetic unit test")
            self.assertEqual(registry.calls, ["obb_detect"])
            self.assertEqual(status["execution_status"], "completed")
            self.assertEqual(status["n_nodes"], 3)
            self.assertEqual(json.loads(record["messages"][1]["content"])["TEXT"]["E"][2]["category"], "vehicle")
            save_json(output / "run_config.json", config)
            save_jsonl(output / "graph.jsonl", [record])
            save_jsonl(output / "sample_status.jsonl", [status])
            save_jsonl(output / "measured_nodes.jsonl", [measured])
            report = validate_run(output, dataset, "unused-legacy-template")
            self.assertTrue(report["passed"], report)
            # A cropped measured graph must fail provenance/completeness checks.
            measured["nodes"] = measured["nodes"][:2]
            save_jsonl(output / "measured_nodes.jsonl", [measured])
            self.assertFalse(validate_run(output, dataset, "unused-legacy-template")["passed"])


if __name__ == "__main__":
    unittest.main()
