"""Synthetic contract/state-machine tests; these are not perception accuracy runs."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from rs_agent.extraction import ExtractionState, category_name, validate_extractions
from rs_agent.extraction_graph import extractions_to_graph
from rs_agent.multimodal_planner import MultimodalPlanner
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from rs_agent.downstream import decode_response, prepare_query_graph
from rs_agent.trace import save_json, sha256
from rs_agent.upstream import check_perception, run_upstream
from rs_agent.upstream_cli import read_public_inputs, run_samples, validate_upstream_run
from rs_agent.vlm_backend import parse_object


def det(sid="d0", category="airplane", bbox=None, **extra):
    return {"source_id": sid, "category": category, "bbox": bbox or [10, 10, 30, 30], "confidence": .9, **extra}


def decision(action, requirements=None, **extra):
    return {"requirements": requirements or [{"category": "airplane", "attributes": ["bbox"]}],
            "action": action, "reason": "synthetic test decision", "evidence_sufficient": action == "finish", **extra}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / "image.png"
        Image.new("RGB", (100, 80), "white").save(self.image)
        self.identity = {"path": str(self.image), "sha256": sha256(self.image), "width": 100, "height": 80}
        self.sample = {"sample_id": "synthetic", "image": str(self.image),
                       "question": "Synthetic contract test; not a real visual benchmark"}
        self.state = ExtractionState(self.identity)
        self.sequence = 0

    def observe(self, source="hbb_detect", detections=None, categories=None):
        self.sequence += 1
        oid = f"obs{self.sequence}"
        body = {"tool": source, "status": "ok", "image_sha256": self.identity["sha256"],
                "image_size": {"width": 100, "height": 80}, "detections": detections if detections is not None else [det()]}
        path = self.root / (oid + ".json")
        save_json(path, body)
        self.state.ingest_detections(oid, body, path, categories or sorted({d["category"] for d in body["detections"]}) or ["airplane"])
        return body, path

    def color(self, identifier="o001", value="blue"):
        self.sequence += 1
        oid = f"obs{self.sequence}"
        body = {"tool": "vlm_perception", "status": "ok", "image_sha256": self.identity["sha256"],
                "image_size": {"width": 100, "height": 80}, "object_id": identifier,
                "bound_bbox": list(self.state.object(identifier)["bbox"]), "attributes": {"fuselage_color": value}}
        path = self.root / (oid + ".json")
        save_json(path, body)
        self.state.ingest_attributes(oid, body, path)
        return path


class ExtractionTests(Fixture):
    def test_all_candidates_stable_ids_and_cross_category_accumulation(self):
        self.observe(detections=[det("a", bbox=[40, 10, 60, 30]), det("b", bbox=[10, 10, 30, 30])])
        before = {o["id"]: list(o["bbox"]) for o in self.state.objects}
        self.observe(detections=[det("a", "vehicle", [1, 50, 9, 59])], categories=["vehicle"])
        self.assertEqual(len(self.state.objects), 3)
        self.assertEqual({o["id"]: o["bbox"] for o in self.state.objects[:2]}, before)
        self.observe(detections=[det("a", bbox=[41, 10, 61, 30])])
        self.assertEqual(len(self.state.objects), 3)
        self.assertEqual(self.state.objects[1]["bbox"], [41, 10, 61, 30])
        graph = extractions_to_graph(self.state.export())
        self.assertEqual(len(graph["E"]), 3)
        self.assertEqual(len({m["source_id"] for o in graph["E"] for m in o["provenance"]["measurements"]}), 3)

    def test_appearance_survives_transition_and_existing_downstream_can_cite_it(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["bbox", "fuselage_color"]}])
        self.observe()
        self.assertTrue(self.state.missing())
        self.color()
        self.assertFalse(self.state.missing())
        result = self.state.export()
        self.assertNotIn("V", result)
        graph = extractions_to_graph(result)
        validate_spatial_graph(graph, 100, 80)
        node = graph["E"][0]
        self.assertEqual(node["attributes"]["fuselage_color"], "blue")
        response = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({
            "answer_type": "objects", "answer": ["o001"], "evidence": [{"kind": "node", "object_id": "o001",
            "attribute": "attributes.fuselage_color", "value": "blue"}], "reason": "Synthetic evidence check"})}}]}
        self.assertEqual(decode_response(response, prepare_query_graph("Synthetic test", graph))["status"], "answered")

    def test_mask_area_is_recounted_and_not_bbox_area(self):
        self.observe()
        mask = np.zeros((80, 100), dtype=np.uint8)
        mask[10:30, 10:30] = 1
        mask[15:20, 15:20] = 0
        path = self.root / "mask.npz"
        np.savez_compressed(path, mask=mask)
        self.observe("segment_objects", [det("s", mask_path=str(path), mask_area_px=375)])
        self.assertEqual(self.state.objects[0]["attributes"]["area_px2"], 375)
        corrupt = self.state.export()
        corrupt["objects"][0]["attributes"]["area_px2"] = 400
        with self.assertRaises(ValueError):
            extractions_to_graph(corrupt)

    def test_raw_artifact_tampering_and_free_attribute_invention_are_rejected(self):
        self.observe()
        self.color()
        corrupt = self.state.export()
        corrupt["objects"][0]["attributes"]["fuselage_color"] = "red"
        with self.assertRaises(ValueError):
            validate_extractions(corrupt)
        path = Path(next(iter(self.state.observations.values()))["path"])
        path.write_text("{}")
        with self.assertRaises(ValueError):
            validate_extractions(self.state.export())

    def test_available_status_cannot_be_forged_without_value_and_source(self):
        self.observe()
        corrupt = self.state.export()
        corrupt["objects"][0]["attribute_status"]["fuselage_color"] = "available"
        with self.assertRaises(ValueError):
            validate_extractions(corrupt)

    def test_conflicts_and_unknown_values_do_not_complete_requirements(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["fuselage_color"]}])
        self.observe()
        self.color(value=None)
        self.assertTrue(self.state.missing())
        self.color(value="blue")
        self.assertFalse(self.state.missing())
        self.color(value="red")
        self.assertEqual(self.state.objects[0]["attribute_status"]["fuselage_color"], "conflict")
        with self.assertRaises(ValueError):
            extractions_to_graph(self.state.export())

    def test_requirements_cannot_drop_missing_attributes(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["bbox", "fuselage_color"]}])
        with self.assertRaises(ValueError):
            self.state.set_requirements([{"category": "airplane", "attributes": ["bbox"]}])

    def test_later_candidate_cannot_be_omitted_from_attribute_completion(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["fuselage_color"]}])
        self.observe()
        self.color()
        self.assertFalse(self.state.missing())
        self.observe(detections=[det("new", bbox=[60, 50, 80, 70])])
        self.assertEqual(self.state.objects[0]["id"], "o001")
        self.assertTrue(any(x.get("object_id") == "o002" for x in self.state.missing()))

    def test_invalid_bbox_commits_nothing(self):
        with self.assertRaises(ValueError):
            self.observe(detections=[det("a"), det("b", bbox=[90, 10, 110, 30])])
        self.assertFalse(self.state.objects)
        self.assertFalse(self.state.observations)

    def test_empty_search_is_not_vacuous_success_and_allows_detection_fallback(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["bbox"]}])
        args = {"mode": "detect", "categories": ["airplane"], "fallback_reason": "HBB did not detect"}
        caps = {"hbb_detect": {"open_vocabulary": True}}
        with self.assertRaises(ValueError):
            check_perception(args, self.state, caps)
        self.observe(detections=[])
        self.assertTrue(self.state.missing())
        check_perception(args, self.state, caps)

    def test_vlm_only_bbox_has_honest_source_and_null_confidence(self):
        observation, _ = self.observe("vlm_perception", [det(confidence=None)])
        graph = extractions_to_graph(self.state.export())
        entity = graph["E"][0]
        self.assertEqual(entity["provenance"]["tool"], "vlm_perception")
        self.assertIsNone(entity["attributes"]["confidence"])
        self.assertEqual(entity["attributes"]["axis_status"], "missing")
        self.assertNotIn("area_px2", entity["attributes"])
        # Shared observation helpers must also accept the explicitly unknown score.
        direct = build_spatial_graph(spatial_nodes([observation]), measurement_sources=["vlm_perception"],
                                    image_size={"width": 100, "height": 80})
        self.assertIsNone(direct["E"][0]["attributes"]["confidence"])

    def test_same_tool_geometry_has_identical_existing_relationships(self):
        body, _ = self.observe(detections=[det("a"), det("b", bbox=[50, 30, 70, 50])])
        new = extractions_to_graph(self.state.export())
        old = build_spatial_graph(spatial_nodes([body]), measurement_sources=["hbb_detect"],
                                  image_size={"width": 100, "height": 80})
        self.assertEqual(new["V"], old["V"])
        for a, b in zip(new["E"], old["E"]):
            for key in ["id", "category", "bbox", "center", "attributes"]:
                self.assertEqual(a[key], b[key])


class SyntheticRegistry:
    def __init__(self, image, detections=None):
        self.image, self.calls = image, []
        self.detections = detections if detections is not None else [det()]

    def capabilities(self):
        return {"hbb_detect": {"open_vocabulary": True, "supported_categories": ["airplane"],
                               "required_arguments": ["categories"]}}

    def call(self, name, image, arguments, folder):
        self.calls.append((name, arguments))
        return {"tool": name, "status": "ok", "image_size": {"width": 100, "height": 80},
                "image_sha256": sha256(self.image), "detections": copy.deepcopy(self.detections)}


class SyntheticPlanner:
    def __init__(self, actions):
        self.actions, self.contexts = iter(actions), []

    def decide(self, context, output):
        self.contexts.append(copy.deepcopy(context))
        value = next(self.actions)
        return value(context) if callable(value) else copy.deepcopy(value)


class LoopTests(Fixture):
    def run_loop(self, actions, *, detections=None):
        planner = SyntheticPlanner(actions)
        registry = SyntheticRegistry(self.image, detections)
        result, extraction = run_upstream(self.sample, planner, registry, self.root / "run")
        return result, extraction, planner, registry

    def test_three_actions_then_read_only_finish_succeeds(self):
        tool = decision("call_tool", name="hbb_detect", arguments={"categories": ["airplane"]})
        result, extraction, planner, registry = self.run_loop([tool, tool, tool, decision("finish")])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["counters"]["acquisition_slots_used"], 3)
        self.assertEqual(result["counters"]["main_decision_requests"], 4)
        self.assertTrue(planner.contexts[-1]["budget"]["read_only"])
        self.assertEqual(len(registry.calls), 3)
        self.assertEqual(len(extraction["objects"]), 1)

    def test_fourth_action_is_forbidden_and_failure_retains_partial(self):
        tool = decision("call_tool", name="hbb_detect", arguments={"categories": ["airplane"]})
        result, extraction, _, registry = self.run_loop([tool]*4)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(registry.calls), 3)
        self.assertEqual(len(extraction["objects"]), 1)
        self.assertTrue((self.root/"run/extraction_results.partial.json").exists())
        self.assertFalse((self.root/"run/extraction_results.json").exists())
        self.assertFalse(result["downstream_called"])

    def test_empty_detections_and_early_finish_are_not_success(self):
        actions = [decision("call_tool", name="hbb_detect", arguments={"categories": ["airplane"]})] + [decision("finish")]*3
        result, _, planner, _ = self.run_loop(actions, detections=[])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(planner.contexts), 4)

    def test_invalid_decisions_cannot_create_infinite_repair_requests(self):
        result, _, planner, registry = self.run_loop([{"answer": ["o001"]}]*4)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(planner.contexts), 4)
        self.assertFalse(registry.calls)
        trace = json.loads((self.root/"run/trace.json").read_text())
        self.assertEqual(sum(bool(r.get("slot_consumed")) for r in trace["rounds"]), 3)

    def test_finish_does_not_add_an_acquisition_slot(self):
        result, _, _, _ = self.run_loop([decision("call_tool", name="hbb_detect", arguments={"categories": ["airplane"]}), decision("finish")])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["counters"]["acquisition_slots_used"], 1)


class PerceptionTests(Fixture):
    def test_batch_has_bound_crops_keeps_every_candidate_and_counts_real_requests(self):
        self.observe(detections=[det("a"), det("b", bbox=[50, 30, 70, 50])])
        self.state.set_requirements([{"category": "airplane", "attributes": ["bbox", "fuselage_color"]}])
        class Backend:
            usage = {}
            calls = []
            def generate(self, system, prompt, image, output, **kwargs):
                self.calls.append(image)
                return {"attributes": {"fuselage_color": "white"}, "visual_evidence": "Synthetic test output"}
        backend = Backend()
        planner = MultimodalPlanner(backend, Path(__file__).resolve().parents[1]/"prompts/planner_extraction.txt")
        counters = {"vision_generation_requests": 0, "processed_images": 0}
        args = {"mode": "attributes", "object_ids": ["o001", "o002"], "attributes": ["fuselage_color"], "fallback_reason": "no color tool"}
        planner.perceive(self.state, args, self.root/"perception", counters)
        self.assertEqual(counters["vision_generation_requests"], 2)
        self.assertEqual(len(self.state.objects), 2)
        self.assertFalse(self.state.missing())
        binding = json.loads((self.root/"perception/o001/binding.json").read_text())
        self.assertEqual(binding["crop_region_xyxy"], [5, 5, 35, 35])
        validate_extractions(self.state.export())

    def test_perception_does_not_accept_numeric_measurements_or_unknown_ids(self):
        self.observe()
        self.state.set_requirements([{"category": "airplane", "attributes": ["area_px2"]}])
        for attrs, ids in [(["area_px2"], ["o001"]), (["color"], ["missing"])]:
            with self.assertRaises(ValueError):
                check_perception({"mode": "attributes", "attributes": attrs, "object_ids": ids, "fallback_reason": "test"}, self.state, {})

    def test_public_inputs_reject_gt_and_path_traversal(self):
        path = self.root/"inputs.jsonl"
        path.write_text(json.dumps({"sample_id": "x", "image": "image.png", "question": "test", "gt": "blue"}))
        with self.assertRaises(ValueError):
            read_public_inputs(path)
        path.write_text(json.dumps({"sample_id": "x", "image": str(self.image), "question": "test"}))
        with self.assertRaises(ValueError):
            read_public_inputs(path)

    def test_json_parser_rejects_embedded_prose_duplicates_and_nonfinite(self):
        self.assertEqual(parse_object('```json\n{"x":1}\n```'), {"x": 1})
        for value in ['Text {"x":1}', '{"x":1,"x":2}', '{"x":NaN}', '{"x":1e999}', '[]']:
            with self.assertRaises(ValueError):
                parse_object(value)

    def test_partial_batch_failure_preserves_successful_sibling(self):
        self.observe(detections=[det("a"), det("b", bbox=[50, 30, 70, 50])])
        self.state.set_requirements([{"category": "airplane", "attributes": ["fuselage_color"]}])
        class Backend:
            usage = {}
            count = 0
            def generate(self, *args, **kwargs):
                self.count += 1
                if self.count == 2:
                    raise ValueError("Synthetic truncated second item")
                return {"attributes": {"fuselage_color": "white"}, "visual_evidence": "Synthetic"}
        planner = MultimodalPlanner(Backend(), Path(__file__).resolve().parents[1]/"prompts/planner_extraction.txt")
        summary = planner.perceive(self.state, {"mode": "attributes", "object_ids": ["o001", "o002"],
            "attributes": ["fuselage_color"]}, self.root/"batch", {"vision_generation_requests": 0, "processed_images": 0})
        self.assertEqual(summary["successful"], ["o001"])
        self.assertEqual(self.state.objects[0]["attribute_status"]["fuselage_color"], "available")
        self.assertTrue(any(x.get("object_id") == "o002" for x in self.state.missing()))

    def test_detect_mode_converts_coordinates_without_inventing_confidence(self):
        self.state.set_requirements([{"category": "airplane", "attributes": ["bbox"]}])
        self.observe(detections=[])
        class Backend:
            usage = {}
            def generate(self, *args, **kwargs):
                return {"detections": [{"category": "airplane", "bbox_1000": [100, 250, 300, 500]}],
                        "visual_evidence": "Synthetic box"}
        planner = MultimodalPlanner(Backend(), Path(__file__).resolve().parents[1]/"prompts/planner_extraction.txt")
        planner.perceive(self.state, {"mode": "detect", "categories": ["airplane"]}, self.root/"detect",
                        {"vision_generation_requests": 0, "processed_images": 0})
        self.assertEqual(self.state.objects[0]["bbox"], [10, 20, 30, 40])
        self.assertIsNone(self.state.objects[0]["attributes"]["confidence"])
        validate_extractions(self.state.export())


class EntryTests(Fixture):
    def test_full_entry_uses_object_extractions_and_validates_transition_without_downstream(self):
        from rs_agent.cli import load_config
        config = load_config(Path(__file__).resolve().parents[1]/"configs/react_extraction.yaml")
        class Backend:
            def __init__(self, config, output):
                self.usage = {"backend_generation_requests": 0, "input_tokens": 0, "output_tokens": 0}
            def __enter__(self):return self
            def __exit__(self, *exc):pass
            def generate(self, system, prompt, image, output, **kwargs):
                self.usage["backend_generation_requests"] += 1
                if kwargs["purpose"] == "perceive_attributes":
                    return {"attributes": {"fuselage_color": "white"}, "visual_evidence": "Synthetic fixture"}
                ctx = json.loads(prompt)
                req = [{"category": "airplane", "attributes": ["bbox", "fuselage_color"]}]
                if not ctx["extraction_results"]["objects"]:
                    return decision("call_tool", req, name="hbb_detect", arguments={"categories": ["airplane"]})
                if ctx["missing_evidence"]:
                    return decision("perceive", req, arguments={"mode": "attributes", "object_ids": ["o001"],
                        "attributes": ["fuselage_color"], "fallback_reason": "no color tool"})
                return decision("finish", req)
        class Registry(SyntheticRegistry):
            def __enter__(self):return self
            def __exit__(self, *exc):pass
        output = self.root/"entry"
        with patch.dict(os.environ), patch("rs_agent.vlm_backend.Qwen4Backend", Backend), patch("rs_agent.upstream_cli.tool_registry", return_value=Registry(self.image)):
            self.assertEqual(run_samples(config, [self.sample], output), 0)
        self.assertTrue(validate_upstream_run(output)["passed"])
        status = json.loads((output/"samples/synthetic/upstream/status.json").read_text())
        self.assertEqual(status["counters"]["acquisition_slots_used"], 2)
        self.assertEqual(status["counters"]["main_decision_requests"], 3)
        self.assertEqual(status["counters"]["vision_generation_requests"], 1)
        self.assertFalse(status["downstream_called"])
        graph = json.loads((output/"samples/synthetic/transition/graph.json").read_text())
        self.assertEqual(graph["schema_version"], "spatial_v2")
        self.assertEqual(graph["E"][0]["attributes"]["fuselage_color"], "white")
        self.assertTrue(json.loads((output/"downstream_integrity.json").read_text())["passed"])

        # A saved success marker must not bypass independent requirement checks.
        report_path = output/"report.json"
        trace_path = output/"samples/synthetic/upstream/trace.json"
        requirements_path = output/"samples/synthetic/upstream/requirements.json"
        report = json.loads(report_path.read_text())
        trace = json.loads(trace_path.read_text())
        with self.subTest("inconsistent acquisition counter"):
            changed = copy.deepcopy(trace)
            changed["counters"]["acquisition_slots_used"] = 3
            save_json(trace_path, changed)
            self.assertFalse(validate_upstream_run(output)["passed"])
            save_json(trace_path, trace)
        with self.subTest("missing required mask despite success flags"):
            requirements = [{"category": "airplane", "attributes": ["bbox", "fuselage_color", "mask"]}]
            report["cases"][0]["requirements"] = requirements
            trace["rounds"][-1]["decision"]["requirements"] = requirements
            save_json(report_path, report)
            save_json(trace_path, trace)
            save_json(requirements_path, requirements)
            audit = validate_upstream_run(output)
            self.assertFalse(audit["passed"])
            self.assertIn("mask", audit["errors"][0]["error"])

    def test_hbb_sam3_color_uses_three_slots_then_finishes_read_only(self):
        from hbb_fixtures import synthetic_hbb
        from rs_agent.sam3_backend import resolve_sam3_arguments
        requirement = [{"category": "airplane", "attributes": ["bbox", "mask", "area_px2", "fuselage_color"]}]
        class Backend:
            usage = {}
            def generate(self, system, prompt, image, output, **kwargs):
                if kwargs["purpose"] == "perceive_attributes":
                    return {"attributes": {"fuselage_color": "white"}, "visual_evidence": "Synthetic"}
                ctx = json.loads(prompt)
                objects = ctx["extraction_results"]["objects"]
                if not objects:
                    return decision("call_tool", requirement, name="hbb_detect", arguments={"categories": ["airplane"]})
                if "area_px2" not in objects[0]["attributes"]:
                    return decision("call_tool", requirement, name="segment_objects", arguments={"categories": ["airplane"]})
                if "fuselage_color" not in objects[0]["attributes"]:
                    return decision("perceive", requirement, arguments={"mode": "attributes", "object_ids": ["o001"],
                        "attributes": ["fuselage_color"], "fallback_reason": "no color tool"})
                return decision("finish", requirement)
        class Registry(SyntheticRegistry):
            guidance = None
            def capabilities(self):
                return {**super().capabilities(), "segment_objects": {"backend": "sam3", "supported_categories": ["airplane"]}}
            def call(self, name, image, arguments, folder):
                self.calls.append((name, copy.deepcopy(arguments)))
                if name == "hbb_detect":
                    self.guidance = synthetic_hbb([det(bbox=[10.125, 10, 30, 30])], arguments, folder, {"width": 100, "height": 80})
                    return self.guidance
                bound = resolve_sam3_arguments(arguments, [self.guidance])
                assert bound["box_prompts"][0]["bbox"][0] == 10.125
                path = Path(folder)/"mask.npz";path.parent.mkdir(parents=True, exist_ok=True)
                mask = np.zeros((80, 100), dtype=np.uint8);mask[10:30, 10:30]=1
                np.savez_compressed(path, mask=mask)
                return {"tool": name, "status": "ok", "image_size": {"width": 100, "height": 80},
                        "detections": [det("s", mask_path=str(path), mask_area_px=400)]}
        registry = Registry(self.image)
        planner = MultimodalPlanner(Backend(), Path(__file__).resolve().parents[1]/"prompts/planner_extraction.txt")
        result, extraction = run_upstream(self.sample, planner, registry, self.root/"three")
        self.assertEqual(result["status"], "completed", result)
        self.assertEqual(result["counters"]["acquisition_slots_used"], 3)
        self.assertEqual(result["counters"]["main_decision_requests"], 4)
        self.assertEqual([c[0] for c in registry.calls], ["hbb_detect", "segment_objects"])
        self.assertEqual(extractions_to_graph(extraction)["E"][0]["attributes"]["area_px2"], 400)


if __name__ == "__main__":
    unittest.main()
