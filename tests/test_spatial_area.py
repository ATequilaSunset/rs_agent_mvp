"""Synthetic mask/answer fixtures; these do not measure SAM3 or LLM accuracy."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from rs_agent.agent import run_sample
from rs_agent.downstream import decode_response, prepare_query_graph
from rs_agent.spatial_graph import (SYSTEM_TEMPLATE, build_spatial_graph, spatial_nodes,
                                    spatial_observation, validate_spatial_graph)
from rs_agent.trace import save_json, save_jsonl
from rs_agent.validation import validate_run


SIZE = {"width": 30, "height": 20}
QUERY = "下方储罐的面积比上方储罐大多少平方像素？"


def observation(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    masks = np.zeros((3, 20, 30), dtype=np.uint8)
    masks[0, 1:4, 1:4] = 1
    masks[0, 2, 2] = 0  # Hole: eight foreground pixels, not the nine-pixel box.
    masks[1, 10:14, 8:13] = 1
    masks[2, 2:4, 20:24] = 1
    detections = []
    for index, mask in enumerate(masks):
        path = folder / f"instance_{index}.npz"
        np.savez_compressed(path, mask=mask)
        detections.append({"source_id": f"segment_objects:{index}",
                           "category": "vehicle" if index == 2 else "storagetank",
                           "bbox": [0, 0, 30, 20], "confidence": .9,
                           "mask_path": str(path), "mask_area_px": int(mask.sum())})
    return {"tool": "segment_objects", "status": "ok", "detections": detections,
            "image_size": SIZE, "model_path": "synthetic-mask-fixture-only",
            "model_sha256": "0" * 64}


def graph(obs):
    return build_spatial_graph(spatial_nodes([obs]), measurement_source="segment_objects", image_size=SIZE)


def by_source(data, index):
    return next(n for n in data["E"] if n["provenance"]["source_id"] == f"segment_objects:{index}")


def numeric_response(data, answer=12, indices=(1, 0)):
    operands = [by_source(data, index) for index in indices]
    facts = [{"kind": "node", "object_id": n["id"], "attribute": "attributes.area_px2",
              "value": n["attributes"]["area_px2"]} for n in operands]
    facts.extend({"kind": "node", "object_id": n["id"], "attribute": "center", "value": n["center"]}
                 for n in operands)
    parsed = {"answer_type": "number", "answer": answer, "unit": "pixel^2",
              "calculation": {"operation": "subtract", "operand_ids": [n["id"] for n in operands]},
              "evidence": facts, "reason": "合成测试：由模型提供操作数、面积差和定位证据。"}
    return {"id": "synthetic-area-response", "choices": [{"finish_reason": "stop",
            "message": {"content": json.dumps(parsed, ensure_ascii=False)}}]}


class SpatialAreaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.obs = observation(self.temp.name)
        self.data = graph(self.obs)

    def test_counts_pixels_preserves_holes_and_derives_bbox_and_center(self):
        tank = by_source(self.data, 0)
        self.assertEqual(tank["attributes"]["area_px2"], 8)
        self.assertEqual(tank["bbox"], [1, 1, 4, 4])
        self.assertEqual(tank["center"], [2.5, 2.5])
        self.assertEqual(tank["attributes"]["axis_status"], "missing")
        self.assertEqual(len(tank["attributes"]["mask_sha256"]), 64)
        self.assertNotIn("area_px2", self.obs["detections"][0])

    def test_compares_all_categories_and_generates_no_equal_or_difference_edge(self):
        edges = [e for e in self.data["V"] if e["relation"].startswith("area_")]
        self.assertEqual(len(edges), 4)
        first, larger, vehicle = [by_source(self.data, i)["id"] for i in range(3)]
        self.assertIn({"source": larger, "relation": "area_greater_than", "target": vehicle}, edges)
        self.assertIn({"source": vehicle, "relation": "area_less_than", "target": larger}, edges)
        self.assertFalse(any({e["source"], e["target"]} == {first, vehicle} for e in edges))
        self.assertTrue(all(set(e) == {"source", "relation", "target"} for e in edges))

    def test_does_not_split_disconnected_pixels_of_one_instance(self):
        obs = copy.deepcopy(self.obs)
        mask = np.zeros((20, 30), dtype=np.uint8)
        mask[1, 1] = mask[9, 9] = 1
        np.savez_compressed(obs["detections"][0]["mask_path"], mask=mask)
        obs["detections"] = obs["detections"][:1]
        obs["detections"][0]["mask_area_px"] = 2
        data = graph(obs)
        self.assertEqual(len(data["E"]), 1)
        self.assertEqual(data["E"][0]["attributes"]["area_px2"], 2)

    def test_uses_latest_successful_selected_tool_without_fusion(self):
        failed = {"tool": "segment_objects", "status": "error"}
        hbb = {"tool": "hbb_detect", "status": "ok", "detections": []}
        observations = [self.obs, hbb, failed]
        self.assertIs(spatial_observation(observations), self.obs)
        self.assertEqual(len(spatial_nodes(observations)), 3)

    def test_rejects_wrong_dimensions_nonbinary_and_empty_masks(self):
        detection = self.obs["detections"][0]
        for mask in [np.zeros((10, 15), dtype=np.uint8), np.full((20, 30), 255, dtype=np.uint8),
                     np.full((20, 30), .5, dtype=np.float32), np.zeros((20, 30), dtype=np.uint8)]:
            with self.subTest(shape=mask.shape, dtype=mask.dtype):
                np.savez_compressed(detection["mask_path"], mask=mask)
                with self.assertRaises(ValueError):
                    graph(self.obs)

    def test_recounts_mask_and_rejects_stale_reported_area_or_missing_file(self):
        self.obs["detections"][0]["mask_area_px"] = 9
        with self.assertRaisesRegex(ValueError, "Tool-reported area"):
            graph(self.obs)
        Path(self.obs["detections"][0]["mask_path"]).unlink()
        with self.assertRaisesRegex(ValueError, "Cannot read"):
            graph(self.obs)

    def test_graph_validation_rejects_contradictory_or_unmeasured_area_edges(self):
        for mutation in ["reverse", "missing_area", "difference"]:
            data = copy.deepcopy(self.data)
            edge = next(e for e in data["V"] if e["relation"] == "area_greater_than")
            if mutation == "reverse":
                edge["source"], edge["target"] = edge["target"], edge["source"]
            elif mutation == "missing_area":
                next(n for n in data["E"] if n["id"] == edge["source"])["attributes"].pop("area_px2")
            else:
                edge["value"] = 12
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_spatial_graph(data)

    def test_llm_numeric_answer_is_verified_and_graph_is_unchanged(self):
        before = copy.deepcopy(self.data)
        result = decode_response(numeric_response(self.data), prepare_query_graph(QUERY, self.data))
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["value"], 12)
        self.assertEqual(result["unit"], "pixel^2")
        self.assertTrue(result["checks"]["arithmetic_consistent"])
        self.assertFalse(result["question_semantics_certified"])
        self.assertEqual(self.data, before)

    def test_bad_arithmetic_and_reversed_operands_are_not_repaired(self):
        for raw in [numeric_response(self.data, 11), numeric_response(self.data, 12, (0, 1))]:
            expected = json.loads(raw["choices"][0]["message"]["content"])
            result = decode_response(raw, prepare_query_graph(QUERY, self.data))
            self.assertEqual(result["status"], "answer_conflict")
            self.assertIsNone(result["value"])
            self.assertEqual(result["raw_answer"], expected)

    def test_zero_difference_is_valid_even_without_an_equal_area_edge(self):
        raw = numeric_response(self.data, 0, (0, 2))
        result = decode_response(raw, prepare_query_graph("这两个对象的面积差是多少？", self.data))
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["value"], 0)

    def test_missing_operand_evidence_is_not_filled_in_by_python(self):
        raw = numeric_response(self.data)
        parsed = json.loads(raw["choices"][0]["message"]["content"])
        parsed["evidence"] = parsed["evidence"][1:]
        raw["choices"][0]["message"]["content"] = json.dumps(parsed)
        result = decode_response(raw, prepare_query_graph(QUERY, self.data))
        self.assertEqual(result["status"], "needs_evidence")
        self.assertIsNone(result["value"])

    def test_numeric_contract_rejects_wrong_units_types_and_repeated_operands(self):
        for mutation in ["unit", "bool", "fractional", "same_id", "missing_calculation"]:
            raw = numeric_response(self.data)
            parsed = json.loads(raw["choices"][0]["message"]["content"])
            if mutation == "unit":
                parsed["unit"] = "m^2"
            elif mutation == "bool":
                parsed["answer"] = True
            elif mutation == "fractional":
                parsed["answer"] = 12.5
            elif mutation == "same_id":
                parsed["calculation"]["operand_ids"] = [by_source(self.data, 0)["id"]] * 2
            else:
                parsed.pop("calculation")
            raw["choices"][0]["message"]["content"] = json.dumps(parsed)
            with self.subTest(mutation=mutation):
                self.assertEqual(decode_response(raw, prepare_query_graph(QUERY, self.data))["status"], "invalid_response")

    def test_hbb_then_seg_exports_all_instances_and_passes_provenance_validation(self):
        actions = iter([{"action": "call_tool", "name": "hbb_detect", "arguments": {}},
                        {"action": "call_tool", "name": "segment_objects",
                         "arguments": {"categories": ["storagetank", "vehicle"]}},
                        {"action": "finish", "scope": {"categories": ["storagetank"]}}])

        class SyntheticPlanner:
            def next_action(self, messages):
                action = next(actions)
                return {"messages": copy.deepcopy(messages)}, {"id": "synthetic-planner",
                        "choices": [{"message": {"content": json.dumps(action)}}]}, action, None

        class SyntheticRegistry:
            def __init__(self):
                self.calls = []

            def call(self, name, image, arguments, folder):
                self.calls.append(name)
                if name == "hbb_detect":
                    return {"tool": name, "backend": "lae_dino", "status": "ok", "image_size": SIZE,
                            "model_path": "synthetic-hbb", "model_sha256": "0" * 64,
                            "detections": [{"source_id": f"hbb_detect:{i}", "category": category,
                                            "bbox": [0, 0, 30, 20], "confidence": .9}
                                           for i, category in enumerate(["storagetank", "storagetank", "vehicle"])]}
                return {**observation(folder), "backend": "sam3", "parameters": arguments}

        root = Path(self.temp.name)
        public = root / "public"
        public.mkdir()
        Image.new("RGB", (30, 20)).save(public / "original.jpg")
        row = {"sample_id": "unit-area", "question": QUERY, "image": "original.jpg", "image_size": SIZE}
        save_jsonl(public / "inputs.jsonl", [row])
        sample = {**row, "image": str(public / "original.jpg")}
        config = {"graph_mode": "spatial_v2", "split": "all", "limit": 1,
                  "input_ids": ["unit-area"], "max_tool_calls": 2,
                  "segmentation": {"backend": "sam3", "requires_hbb": True}}
        output = root / "run"
        output.mkdir()
        registry = SyntheticRegistry()
        record, status, measured = run_sample(sample, SyntheticPlanner(), registry,
                {"segment_objects": {"backend": "sam3", "supported_categories": ["storagetank", "vehicle"]},
                 "hbb_detect": {"supported_categories": ["storagetank", "vehicle"]}},
                config, output, SYSTEM_TEMPLATE, "synthetic test")
        self.assertEqual(registry.calls, ["hbb_detect", "segment_objects"])
        self.assertEqual(status["execution_status"], "completed")
        self.assertEqual(status["n_nodes"], 3)
        save_json(output / "run_config.json", config)
        save_jsonl(output / "graph.jsonl", [record])
        save_jsonl(output / "sample_status.jsonl", [status])
        save_jsonl(output / "measured_nodes.jsonl", [measured])
        report = validate_run(output, public, "unused-legacy-template")
        self.assertTrue(report["passed"], report)
        trace_path = output / "traces/unit-area.json"
        original_trace = json.loads(trace_path.read_text())
        self.assertEqual(original_trace["rounds"][1]["action"]["arguments"],
                         {"categories": ["storagetank", "vehicle"]})
        self.assertEqual(len(original_trace["rounds"][1]["resolved_arguments"]["box_prompts"]), 3)
        # Even a valid graph must fail audit if the resolved HBB evidence was altered.
        changed = copy.deepcopy(original_trace)
        changed["rounds"][1]["resolved_arguments"]["box_prompts"].pop()
        save_json(trace_path, changed)
        invalid = validate_run(output, public, "unused-legacy-template")
        self.assertFalse(invalid["passed"])
        self.assertTrue(any("HBB-to-segmentation" in e for e in invalid["errors"]), invalid)
        save_json(trace_path, original_trace)
        # The run validator must audit the saved masks, not just JSON attributes.
        mask_measurement = next(m for node in measured["nodes"] for m in node["measurements"]
                                if m["tool"] == "segment_objects")
        Path(mask_measurement["detection"]["mask_path"]).unlink()
        self.assertFalse(validate_run(output, public, "unused-legacy-template")["passed"])


if __name__ == "__main__":
    unittest.main()
