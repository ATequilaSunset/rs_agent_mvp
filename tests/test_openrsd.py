"""Offline regressions for cached-class OpenRSD; not detection accuracy tests."""
import copy
import json
from pathlib import Path
import pickle
import random
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from rs_agent.cli import load_config, tool_registry
from rs_agent.extraction_graph import extractions_to_graph
from rs_agent.openrsd import OpenRSDBackend, normalize_predictions, obb_parameters
from rs_agent.openrsd_worker import bind_request
from rs_agent.spatial_graph import validate_spatial_graph
from rs_agent.tools import ToolRegistry
from rs_agent.upstream import run_upstream


def fixture(root):
    repo = root / "repo"
    (repo / "SimpleRun").mkdir(parents=True)
    (repo / "SimpleRun/inference_single_image.py").write_text("# local entry")
    for name in ("config.py", "model.pth"):
        (root / name).write_text("fixture")
    support = {c: {"text_embeds": np.ones((15, 768)), "visual_embeds": np.ones((15, 1024))}
               for c in ("storagetank", "airplane", "ship")}
    with (root / "support.pkl").open("wb") as stream:
        pickle.dump(support, stream)
    return {"backend": "openrsd", "python": sys.executable, "repo_dir": str(repo),
            "model_config": str(root / "config.py"), "checkpoint": str(root / "model.pth"),
            "support": str(root / "support.pkl")}


def raw_predictions():
    return {"labels": [0, 0], "scores": [.9, .2],
            "rboxes": [[20, 15, 20, 10, 0], [60, 45, 20, 10, 0]],
            "polygons": [[[10, 10], [30, 10], [30, 20], [10, 20]],
                         [[50, 40], [70, 40], [70, 50], [50, 50]]]}


def reply(classes=None):
    return {"image_size": {"width": 100, "height": 80}, "classes": classes or ["airplane"],
            "predictions": raw_predictions()}


class ParametersTests(unittest.TestCase):
    def test_required_cached_categories_and_aliases(self):
        self.assertEqual(obb_parameters({"categories": ["Storage Tank", "Plane"]}, ["storagetank", "airplane"]),
                         {"categories": ["storagetank", "airplane"], "conf": .3, "max_det": 300})
        for args in ({}, {"categories": []}, {"categories": ["swimming pool"]},
                     {"categories": ["plane", "airplane"]}, {"categories": ["ship"], "imgsz": 800},
                     {"categories": ["ship"], "head": "fusion"}, {"categories": ["ship . airplane"]},
                     {"categories": ["ship"], "conf": True}, {"categories": ["ship"], "max_det": 301}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                obb_parameters(args, ["airplane", "ship"])

    def test_uncached_class_error_is_distinct_from_an_empty_valid_detection(self):
        with self.assertRaisesRegex(ValueError, "missing from support cache"):
            obb_parameters({"categories": ["pool"]}, ["ship"])
        self.assertEqual(normalize_predictions({k: [] for k in raw_predictions()}, ["ship"], 100, 80, .3, 300), [])


class PredictionTests(unittest.TestCase):
    def test_request_label_order_threshold_and_limit(self):
        raw = raw_predictions()
        raw["labels"] = [1, 0]
        original = copy.deepcopy(raw)
        detections = normalize_predictions(raw, ["ship", "airplane"], 100, 80, .2, 1)
        self.assertEqual(len(detections), 1)
        self.assertEqual(detections[0]["category"], "airplane")
        self.assertEqual(detections[0]["source_id"], "obb_detect:0")
        self.assertEqual(detections[0]["raw_rbox"], raw["rboxes"][0])
        self.assertEqual(detections[0]["axis_orientation_deg"], 0)
        self.assertEqual(raw, original)
        self.assertEqual(normalize_predictions(raw, ["ship", "airplane"], 100, 80, .9, 300), [])

    def test_axis_comes_from_corners_instead_of_raw_angle(self):
        raw = raw_predictions()
        raw["rboxes"][0] = [15, 20, 10, 20, 0]
        raw["polygons"][0] = [[10, 10], [20, 10], [20, 30], [10, 30]]
        detection = normalize_predictions(raw, ["airplane"], 100, 80, .3, 300)[0]
        self.assertEqual(detection["axis_orientation_deg"], 90)
        self.assertNotIn("heading", detection)
        self.assertNotIn("mask_area_px", detection)

    def test_clip_only_axis_aligned_envelope_preserving_raw_corners(self):
        raw = raw_predictions()
        raw["polygons"][0] = [[-5, 10], [30, 10], [30, 20], [-5, 20]]
        result = normalize_predictions(raw, ["ship"], 100, 80, .3, 300)[0]
        self.assertEqual(result["bbox"], [0., 10., 30., 20.])
        self.assertEqual(result["obb_corners"][0][0], -5)

    def test_invalid_raw_results_are_rejected(self):
        for change in ({"labels": [True, 0]}, {"labels": [2, 0]}, {"scores": [float("nan"), .2]},
                       {"scores": [1.1, .2]}, {"polygons": []},
                       {"rboxes": [[0, 0, 0, 1, 0], [1, 1, 2, 2, 0]]},
                       {"polygons": [[[10, 10], [30, 20], [30, 10], [10, 20]]] * 2}):
            with self.subTest(change=change), self.assertRaises((ValueError, RuntimeError)):
                normalize_predictions({**raw_predictions(), **change}, ["airplane"], 100, 80, .3, 300)


class WorkerStateTests(unittest.TestCase):
    def test_request_switch_updates_head_vocabulary_and_repeats_seed(self):
        model = SimpleNamespace(test_cfg={}, bbox_head=SimpleNamespace(test_cfg={}))
        state = {"model": model, "support": {"ship": {"x": 1}, "airplane": {"x": 2}},
                 "config": {"support_shot": 8, "seed": 42}}
        bind_request(state, ["ship", "airplane"], {"conf": .3, "max_det": 300})
        first = (random.random(), np.random.rand())
        bind_request(state, ["airplane"], {"conf": .7, "max_det": 1})
        self.assertEqual(list(model.val_support_data), ["airplane"])
        self.assertEqual(model.val_name2id, {"airplane": 0})
        self.assertEqual(model.val_id2name, {0: "airplane"})
        self.assertEqual(model.bbox_head.test_cfg, {"score_thr": .7, "max_per_img": 1})
        self.assertEqual((random.random(), np.random.rand()), first)
        self.assertEqual(len(state["support"]), 2)

    def test_unknown_and_duplicate_keys_cannot_corrupt_previous_state(self):
        model = SimpleNamespace(val_name2id={"ship": 0})
        for classes in (["pool"], ["ship", "ship"], []):
            with self.subTest(classes=classes), self.assertRaises(ValueError):
                bind_request({"model": model, "support": {"ship": {}}}, classes, {})
        self.assertEqual(model.val_name2id, {"ship": 0})


class BackendTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = fixture(self.root)
        self.backend = OpenRSDBackend(self.config)
        self.addCleanup(self.backend.close)
        self.image = self.root / "image.png"
        Image.new("RGB", (100, 80)).save(self.image)

    def test_truthful_capabilities_do_not_start_gpu_or_expose_mutable_state(self):
        with patch("rs_agent.openrsd.JsonLineWorker") as start:
            cap = self.backend.capabilities()
        start.assert_not_called()
        self.assertFalse(cap["open_vocabulary"])
        self.assertEqual(cap["vocabulary_mode"], "cached_text_prompts")
        self.assertEqual(cap["required_arguments"], ["categories"])
        self.assertEqual(len(cap["support_sha256"]), 64)
        cap["supported_categories"].clear()
        self.assertEqual(len(self.backend.capabilities()["supported_categories"]), 3)

    def test_worker_reuse_archives_raw_scores_and_request_label_mapping(self):
        with patch("rs_agent.openrsd.JsonLineWorker") as start:
            worker = Mock(log_path=self.root / "worker.log")
            worker.request.side_effect = [{"device": "cuda:0"}, reply(), reply(["storagetank"])]
            start.return_value = worker
            one = self.backend.call(self.image, 100, 80, {"categories": ["plane"]}, self.root / "one")
            two = self.backend.call(self.image, 100, 80, {"categories": ["storage tank"]}, self.root / "two")
            self.assertEqual(one["raw_prediction_count"], 2)
            self.assertEqual(len(one["detections"]), 1)
            self.assertEqual(two["category_mapping"], {"0": "storagetank"})
            self.assertEqual(two["raw_names"], {"0": "storagetank"})
            self.assertEqual(worker.request.call_args_list[-1].args[1]["classes"], ["storagetank"])
            self.assertEqual(json.loads((self.root / "one/raw_predictions.json").read_text())["predictions"], raw_predictions())
            start.assert_called_once()
            self.backend.close()
            worker.close.assert_called_once()

    def test_failed_request_closes_worker_and_preserves_error_artifact(self):
        with patch("rs_agent.openrsd.JsonLineWorker") as start:
            worker = Mock(log_path=self.root / "worker.log")
            worker.request.side_effect = [{}, reply(["ship"])]
            start.return_value = worker
            with self.assertRaisesRegex(RuntimeError, "differs from the request"):
                self.backend.call(self.image, 100, 80, {"categories": ["plane"]}, self.root / "out")
            self.assertTrue((self.root / "out/raw_predictions.json").is_file())
            worker.close.assert_called_once()
            self.assertIsNone(self.backend._worker)

    def test_invalid_categories_do_not_start_worker(self):
        with patch("rs_agent.openrsd.JsonLineWorker") as start:
            for args in ({}, {"categories": ["pool"]}):
                with self.assertRaises(ValueError):
                    self.backend.call(self.image, 100, 80, args, self.root / "unused")
            start.assert_not_called()

    def test_registry_uses_openrsd_without_requiring_yolo_weights(self):
        with patch("rs_agent.tools.LaeDinoBackend"), patch("rs_agent.sam3_backend.Sam3Backend"), \
             ToolRegistry(self.root / "no_yolo", hbb={}, segmentation={}, obb=self.config) as registry:
            self.assertEqual(registry.capabilities()["obb_detect"]["backend"], "openrsd")
            with patch.object(registry._obb, "call", return_value={"status": "ok"}) as call:
                registry.call("obb_detect", str(self.image), {"categories": ["plane"]}, self.root / "tool")
                self.assertEqual(call.call_args.args[3]["categories"], ["airplane"])
            with self.assertRaisesRegex(ValueError, "requires categories"):
                registry.call("obb_detect", str(self.image), {}, self.root / "bad")

    def test_upstream_to_existing_graph_with_real_adapter_and_synthetic_planner(self):
        requirements = [{"category": "airplane", "attributes": ["bbox", "axis_orientation_deg"]}]
        actions = iter([{"requirements": requirements, "action": "call_tool", "name": "obb_detect",
                         "arguments": {"categories": ["plane"]}, "evidence_sufficient": False, "reason": "Get axes"},
                        {"requirements": requirements, "action": "finish", "evidence_sufficient": True, "reason": "Evidence available"}])
        planner = SimpleNamespace(decide=lambda *a: next(actions))
        with patch("rs_agent.tools.LaeDinoBackend"), patch("rs_agent.sam3_backend.Sam3Backend"), \
             patch("rs_agent.openrsd.JsonLineWorker") as start, \
             ToolRegistry(self.root / "no_yolo", hbb={}, segmentation={}, obb=self.config) as registry:
            registry._hbb.capabilities.return_value = {}
            registry._segmentation.capabilities.return_value = {}
            start.return_value = Mock(log_path=self.root / "worker.log")
            start.return_value.request.side_effect = [{}, reply()]
            status, extraction = run_upstream({"sample_id": "synthetic", "question": "Get all plane axes",
                "image": str(self.image)}, planner, registry, self.root / "run")
        self.assertEqual(status["status"], "completed")
        self.assertEqual(status["counters"]["external_tool_calls"], 1)
        graph = extractions_to_graph(extraction)
        validate_spatial_graph(graph, 100, 80)
        self.assertEqual(graph["schema_version"], "spatial_v2")
        self.assertEqual(len(graph["E"]), 1)

    def test_undeclared_obb_category_is_rejected_before_registry_execution(self):
        from rs_agent.extraction import ExtractionState
        from rs_agent.trace import sha256
        from rs_agent.upstream import _call_tool
        state = ExtractionState({"path": str(self.image), "sha256": sha256(self.image), "width": 100, "height": 80})
        state.set_requirements([{"category": "ship", "attributes": ["bbox"]}])
        registry = Mock()
        registry.capabilities.return_value = {"obb_detect": self.backend.capabilities()}
        with self.assertRaisesRegex(ValueError, "declared requirements"):
            _call_tool("obb_detect", {"categories": ["plane"]}, self.image, registry, state, self.root, {})
        registry.call.assert_not_called()


class ConfigTests(unittest.TestCase):
    def test_active_react_config_selects_openrsd_and_legacy_profile_stays_yolo(self):
        root = Path(__file__).resolve().parents[1]
        config = load_config(root / "configs/react_extraction.yaml")
        self.assertEqual(config["obb"]["backend"], "openrsd")
        self.assertEqual(config["physical_tool_gpu"], "6")
        self.assertNotIn("obb", load_config(root / "configs/spatial_v2.yaml"))
        with patch("rs_agent.tools.ToolRegistry") as registry:
            tool_registry(config)
            self.assertEqual(registry.call_args.kwargs["obb"], config["obb"])


if __name__ == "__main__":
    unittest.main()
