"""Offline SAM3 adapter/contract checks, with no real model or GPU calls."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch

from rs_agent.agent import observation_summary, run_sample
from rs_agent.sam3_backend import (Sam3Backend, resolve_planner_sam3_arguments,
                                   resolve_sam3_arguments, validate_box_prompt_sources)
from rs_agent.sam3_worker import UNUSED_INTERACTIVE_NECK_PREFIX, ground_with_prompts, infer, initialize, load_detector_weights
from rs_agent.spatial_graph import SYSTEM_TEMPLATE


def fixture(root):
    for name in ("checkpoint.pt", "bpe.gz"):
        (root / name).write_bytes(b"synthetic fixture only")
    (root / "vocabulary.json").write_text(json.dumps({"version": "synthetic-v1", "category_prompts":
                  {"storagetank": "storage tank", "ship": "ship"}}))
    return Sam3Backend({"backend": "sam3", "python": sys.executable,
                       "checkpoint": str(root / "checkpoint.pt"), "bpe_path": str(root / "bpe.gz"),
                       "vocabulary_file": str(root / "vocabulary.json"),
                       "confidence_threshold": .5, "mask_threshold": .5})


def box_arguments():
    return {"categories": ["storagetank"], "box_prompts": [
        {"category": "storagetank", "bbox": [0, 0, 4, 3],
         "source_tool": "hbb_detect", "source_id": "hbb_detect:0"}]}


def hbb_result():
    box = box_arguments()["box_prompts"][0]
    return {"tool": "hbb_detect", "backend": "lae_dino", "status": "ok",
            "image_size": {"width": 4, "height": 3}, "model_path": "synthetic-hbb",
            "model_sha256": "0" * 64, "parameters": {"categories": ["storagetank"], "conf": .2, "max_det": 300},
            "detections": [{k: copy.deepcopy(v) for k, v in box.items() if k != "source_tool"} | {"confidence": .8}]}


def raw_result(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "mask.npz"
    np.savez_compressed(path, mask=np.ones((3, 4), dtype=np.uint8))
    return {"image_size": {"width": 4, "height": 3},
            "prompts": [{"category": "storagetank", "text": "storage tank", "boxes": [
                {**box_arguments()["box_prompts"][0], "positive": True, "cxcywh_normalized": [.5, .5, 1., 1.]}]}],
            "detections": [{"source_id": "segment_objects:0:0", "category": "storagetank",
                            "confidence": .8, "bbox": [0, 0, 4, 3],
                            "mask_path": str(path), "mask_area_px": 12}]}


class Sam3DeviceTests(unittest.TestCase):
    def test_constructor_cuda_cache_follows_worker_device_before_model_to(self):
        # Native SAM3 creates plain cached tensors on device="cuda" in its
        # constructor. Moving parameters later does not move these tensors.
        for target in ('cuda:0', 'cuda:1'):
            with self.subTest(target=target):
                current = [0]
                class Model:
                    def __init__(self):
                        self.cache_device = f'cuda:{current[0]}'
                    def to(self, device):
                        self.device = device
                        return self
                    def eval(self):
                        return self
                def processor(model, **kwargs):
                    if model.cache_device != kwargs['device']:
                        raise RuntimeError('Constructor cache and model inputs are on different devices')
                    return types.SimpleNamespace(model=model, **kwargs)
                package = types.ModuleType('sam3')
                package.__file__, package.__version__, package.__path__ = '/synthetic/sam3/__init__.py', 'fixture', []
                builder = types.ModuleType('sam3.model_builder')
                builder.build_sam3_image_model = lambda **kwargs: Model()
                model_package = types.ModuleType('sam3.model');model_package.__path__ = []
                image_processor = types.ModuleType('sam3.model.sam3_image_processor')
                image_processor.Sam3Processor = processor
                request = {'device':target, 'seed':0, 'bpe_path':'fixture', 'checkpoint':'fixture',
                           'resolution':1008, 'confidence_threshold':.5, 'mask_threshold':.5}
                modules = {'sam3':package, 'sam3.model_builder':builder, 'sam3.model':model_package,
                           'sam3.model.sam3_image_processor':image_processor}
                with patch.dict(sys.modules, modules), patch.object(torch.cuda, 'is_available', return_value=True), \
                     patch.object(torch.cuda, 'set_device', side_effect=lambda device: current.__setitem__(0, int(str(device).split(':')[1]))), \
                     patch.object(torch.cuda, 'current_device', side_effect=lambda: current[0]), \
                     patch.object(torch, 'manual_seed'), patch.object(torch, 'set_num_threads'), \
                     patch.object(torch, 'load', return_value={}), patch('rs_agent.sam3_worker.load_detector_weights', return_value={}):
                    result, _, runtime = initialize(request)
                self.assertEqual(result.model.cache_device, target)
                self.assertEqual(runtime['device'], target)
                self.assertEqual(runtime['cuda_current_device'], int(target.split(':')[1]))

    def test_unavailable_cuda_fails_before_loading_sam3(self):
        with patch.object(torch.cuda, 'is_available', return_value=False), self.assertRaisesRegex(RuntimeError, 'unavailable'):
            initialize({'device':'cuda:1'})


class Sam3CheckpointTests(unittest.TestCase):
    """Real PyTorch state-dict checks on tiny CPU modules, without SAM3 weights."""

    def test_excludes_only_unused_interactive_keys_and_records_them(self):
        model = torch.nn.Linear(2, 3)
        weight = torch.full_like(model.weight, 2)
        bias = torch.full_like(model.bias, 3)
        extra = UNUSED_INTERACTIVE_NECK_PREFIX + "0.conv_1x1.weight"
        checkpoint = {"detector.weight": weight, "detector.bias": bias,
                      "detector." + extra: torch.zeros(1), "tracker.unused": torch.zeros(1)}
        keys_before = set(checkpoint)
        audit = load_detector_weights(model, checkpoint)
        torch.testing.assert_close(model.weight, weight)
        torch.testing.assert_close(model.bias, bias)
        self.assertEqual(audit["ignored_unused_keys"], [extra])
        self.assertEqual(audit["loaded_key_count"], 2)
        self.assertEqual(audit["detector_key_count"], 3)
        self.assertEqual(audit["missing_keys"], [])
        self.assertEqual(audit["unexpected_keys"], [])
        self.assertEqual(set(checkpoint), keys_before)

    def test_wrapped_native_checkpoint_is_supported(self):
        model = torch.nn.Linear(2, 3)
        checkpoint = {"model": {"detector." + key: value.clone() for key, value in model.state_dict().items()}}
        self.assertEqual(load_detector_weights(model, checkpoint)["ignored_key_count"], 0)

    def test_missing_active_parameter_is_still_rejected(self):
        model = torch.nn.Linear(2, 3)
        with self.assertRaisesRegex(RuntimeError, "Missing key"):
            load_detector_weights(model, {"detector.weight": model.weight.detach().clone()})

    def test_unexpected_key_outside_interactive_prefix_is_still_rejected(self):
        model = torch.nn.Linear(2, 3)
        checkpoint = {"detector." + key: value.clone() for key, value in model.state_dict().items()}
        checkpoint["detector.unknown_branch.weight"] = torch.zeros(1)
        with self.assertRaisesRegex(RuntimeError, "Unexpected key"):
            load_detector_weights(model, checkpoint)

    def test_active_tensor_shape_mismatch_is_still_rejected(self):
        model = torch.nn.Linear(2, 3)
        checkpoint = {"detector.weight": torch.zeros(4, 2), "detector.bias": model.bias.detach().clone()}
        with self.assertRaisesRegex(RuntimeError, "size mismatch"):
            load_detector_weights(model, checkpoint)

    def test_present_interactive_neck_parameters_are_not_discarded(self):
        model = torch.nn.Module()
        model.backbone = torch.nn.Module()
        model.backbone.vision_backbone = torch.nn.Module()
        model.backbone.vision_backbone.sam2_convs = torch.nn.Linear(2, 3)
        checkpoint = {"detector." + key: torch.full_like(value, 5) for key, value in model.state_dict().items()}
        audit = load_detector_weights(model, checkpoint)
        self.assertEqual(audit["ignored_unused_keys"], [])
        torch.testing.assert_close(model.backbone.vision_backbone.sam2_convs.weight, torch.full((3, 2), 5.0))
        checkpoint.pop("detector." + UNUSED_INTERACTIVE_NECK_PREFIX + "bias")
        with self.assertRaisesRegex(RuntimeError, "Missing key"):
            load_detector_weights(model, checkpoint)

    def test_checkpoint_without_detector_or_wrong_mode_is_rejected(self):
        model = torch.nn.Linear(2, 3)
        with self.assertRaisesRegex(RuntimeError, "no detector weights"):
            load_detector_weights(model, {"tracker.weight": torch.zeros(1)})
        model.inst_interactive_predictor = object()
        with self.assertRaisesRegex(RuntimeError, "interactivity"):
            load_detector_weights(model, {})


class Sam3ContractTests(unittest.TestCase):
    def test_planner_boxes_never_override_raw_hbb_candidates(self):
        hbb = hbb_result()
        hbb["detections"][0]["bbox"][0] = .123456789
        hbb["detections"].append({**hbb["detections"][0], "source_id": "hbb_detect:1",
                                  "category": "ship"})
        categories = ["storagetank", "ship"]
        expected = resolve_sam3_arguments({"categories": categories}, [hbb])
        rounded = copy.deepcopy(expected["box_prompts"][:1])
        rounded[0]["bbox"][0] = .12
        for redundant in (rounded, [], None, [{"source_id": "invented"}]):
            requested = {"categories": categories, "box_prompts": redundant}
            original = copy.deepcopy(requested)
            with self.subTest(redundant=redundant):
                self.assertEqual(resolve_planner_sam3_arguments(requested, [hbb]), expected)
                self.assertEqual(requested, original)
        for args, observations in [
            ({"categories": categories, "conf": .1}, [hbb]),
            ({"categories": ["missing"], "box_prompts": rounded}, [hbb]),
            ({"categories": categories, "box_prompts": rounded}, []),
            ({"categories": categories, "box_prompts": rounded},
             [hbb, {"tool": "hbb_detect", "status": "error"}]),
        ]:
            with self.subTest(args=args, observations=observations), self.assertRaises(ValueError):
                resolve_planner_sam3_arguments(args, observations)

    def test_executor_binds_all_candidates_beyond_the_planner_summary(self):
        hbb = hbb_result()
        original = hbb["detections"][0]
        hbb["detections"] = [{**original, "source_id": f"hbb_detect:{i}",
                               "bbox": [.123456789 + i / 100, 0, 4, 3]} for i in range(12)]
        self.assertEqual(len(observation_summary(hbb)["detections"]), 8)
        requested = {"categories": ["storagetank"]}
        resolved = resolve_sam3_arguments(requested, [hbb])
        self.assertEqual(len(resolved["box_prompts"]), 12)
        self.assertEqual(resolved["box_prompts"][0]["bbox"][0], .123456789)
        self.assertNotIn("box_prompts", requested)
        self.assertEqual(resolve_sam3_arguments(resolved, [hbb]), resolved)

    def test_missing_hbb_and_missing_category_prevent_segmentation(self):
        for observations, categories in [([], ["storagetank"]), ([hbb_result()], ["storagetank", "ship"]),
                ([{**hbb_result(), "detections": []}], ["storagetank"]),
                ([hbb_result(), {"tool": "hbb_detect", "status": "error"}], ["storagetank"])]:
            with self.subTest(observations=observations, categories=categories), self.assertRaises(ValueError):
                resolve_sam3_arguments({"categories": categories}, observations)

    def test_explicit_boxes_cannot_drop_candidates_or_use_rounded_coordinates(self):
        hbb = hbb_result()
        hbb["detections"].append({**hbb["detections"][0], "source_id": "hbb_detect:1",
                                  "bbox": [.123456, 0, 4, 3]})
        all_boxes = resolve_sam3_arguments({"categories": ["storagetank"]}, [hbb])
        for mutation in ("subset", "rounded", "invented", "bool", "duplicate"):
            args = copy.deepcopy(all_boxes)
            if mutation == "subset":
                args["box_prompts"].pop()
            elif mutation == "rounded":
                args["box_prompts"][1]["bbox"][0] = .12
            elif mutation == "invented":
                args["box_prompts"][1]["source_id"] = "invented"
            elif mutation == "bool":
                args["box_prompts"][0]["bbox"][0] = False
            else:
                args["box_prompts"].append(args["box_prompts"][0])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                resolve_sam3_arguments(args, [hbb])

    def test_multi_category_boxes_stay_with_their_own_text_prompt(self):
        hbb = hbb_result()
        hbb["detections"].append({**hbb["detections"][0], "source_id": "hbb_detect:1", "category": "ship"})
        with tempfile.TemporaryDirectory() as temp:
            backend = fixture(Path(temp))
            resolved = resolve_sam3_arguments({"categories": ["ship", "storagetank"]}, [hbb])
            prompts = backend.build_prompts(resolved, 4, 3)
            self.assertEqual([p["text"] for p in prompts], ["ship", "storage tank"])
            for prompt in prompts:
                self.assertTrue(all(b["category"] == prompt["category"] for b in prompt["boxes"]))

    def test_worker_rejects_text_only_request_before_image_or_model_access(self):
        processor = Mock()
        for prompts in ([], [{"text": "storage tank", "category": "storagetank"}]):
            with self.subTest(prompts=prompts), self.assertRaisesRegex(ValueError, "HBB box guidance"):
                infer(processor, .5, {"prompts": prompts})
        processor.set_image.assert_not_called()

    def test_box_guidance_preserves_source_and_normalizes_non_square_image(self):
        with tempfile.TemporaryDirectory() as temp:
            backend = fixture(Path(temp))
            box = {"category": "storagetank", "bbox": [100, 50, 400, 200],
                   "source_tool": "hbb_detect", "source_id": "hbb_detect:0"}
            args = {"categories": ["storagetank"], "box_prompts": [box]}
            original = copy.deepcopy(args)
            prompts = backend.build_prompts(args, width=1000, height=500)
            self.assertEqual(prompts[0]["text"], "storage tank")
            self.assertEqual(prompts[0]["boxes"][0]["bbox"], box["bbox"])
            self.assertEqual(prompts[0]["boxes"][0]["cxcywh_normalized"], [.25, .25, .3, .3])
            self.assertTrue(prompts[0]["boxes"][0]["positive"])
            self.assertEqual(args, original)

    def test_box_guidance_rejects_invalid_bounds_labels_and_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            backend = fixture(Path(temp))
            base = {"category": "storagetank", "bbox": [1, 1, 10, 10],
                    "source_tool": "hbb_detect", "source_id": "hbb_detect:0"}
            for changes in [{"bbox": [1, 1, 11, 10]}, {"bbox": [1, 1, 1, 10]},
                            {"bbox": [True, 1, 10, 10]}, {"bbox": [1, 1, float('nan'), 10]},
                            {"category": "ship"}, {"source_tool": "GT"}, {"source_id": ""}]:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    backend.build_prompts({"categories": ["storagetank"], "box_prompts": [{**base, **changes}]}, 10, 10)
            with self.assertRaises(ValueError):
                backend.parameters({"categories": ["storagetank"], "box_prompts": []})
            with self.assertRaises(ValueError):
                backend.parameters({"categories": ["storagetank"], "box_prompts": [base, base]})

    def test_boxes_must_match_actual_latest_hbb_observation(self):
        box = {"category": "storagetank", "bbox": [1, 2, 10, 20],
               "source_tool": "hbb_detect", "source_id": "hbb_detect:0"}
        observation = {"tool": "hbb_detect", "status": "ok", "detections": [
            {"source_id": box["source_id"], "category": box["category"], "bbox": box["bbox"]}]}
        validate_box_prompt_sources([box], [observation])
        for changed in [{**box, "bbox": [2, 2, 10, 20]}, {**box, "source_id": "invented"}]:
            with self.assertRaises(ValueError):
                validate_box_prompt_sources([changed], [observation])
        with self.assertRaises(ValueError):
            validate_box_prompt_sources([box], [])
        with self.assertRaises(ValueError):
            validate_box_prompt_sources([box], [observation, {"tool": "hbb_detect", "status": "ok", "detections": []}])

    def test_text_and_all_boxes_are_present_before_single_grounding_pass(self):
        geometry = Mock()
        processor = Mock(device="cpu")
        processor.model.backbone.forward_text.return_value = {"language_features": "text-encoded"}
        processor.model._get_dummy_prompt.return_value = geometry
        state = {"backbone_out": {"image_features": "image-encoded"}}
        prompt = {"text": "storage tank", "boxes": [
            {"cxcywh_normalized": [.2, .3, .1, .2]}, {"cxcywh_normalized": [.7, .8, .2, .1]}]}

        def grounded(actual):
            self.assertIs(actual, state)
            self.assertEqual(actual["backbone_out"]["language_features"], "text-encoded")
            self.assertIs(actual["geometric_prompt"], geometry)
            geometry.append_boxes.assert_called_once()
            return {"synthetic": "joint result"}

        processor._forward_grounding.side_effect = grounded
        result = ground_with_prompts(processor, prompt, state)
        self.assertEqual(result, {"synthetic": "joint result"})
        processor._forward_grounding.assert_called_once()
        processor.set_text_prompt.assert_not_called()
        coordinates, labels = geometry.append_boxes.call_args.args
        self.assertEqual(tuple(coordinates.shape), (2, 1, 4))
        self.assertEqual(tuple(labels.shape), (2, 1))
        self.assertTrue(labels.all())
        torch.testing.assert_close(coordinates[:, 0], torch.tensor([[.2, .3, .1, .2], [.7, .8, .2, .1]]))

    def test_text_only_path_keeps_the_existing_processor_api(self):
        processor = Mock()
        state = {"backbone_out": {}}
        ground_with_prompts(processor, {"text": "storage tank"}, state)
        processor.set_text_prompt.assert_called_once_with("storage tank", state)
        processor._forward_grounding.assert_not_called()

    def test_capabilities_keep_thresholds_fixed_and_do_not_start_worker(self):
        with tempfile.TemporaryDirectory() as temp, patch("rs_agent.sam3_backend.JsonLineWorker") as worker:
            backend = fixture(Path(temp))
            cap = backend.capabilities()
            worker.assert_not_called()
            self.assertEqual(cap["allowed_arguments"], ["categories"])
            self.assertNotIn("box_prompts", cap["parameter_constraints"])
            self.assertEqual(cap["requires_tools"], ["hbb_detect"])
            self.assertEqual(cap["execution_required_arguments"], ["categories", "box_prompts"])
            self.assertEqual(cap["fixed_parameters"]["confidence_threshold"], .5)
            self.assertEqual(cap["category_prompts"]["storagetank"], "storage tank")
            cap["fixed_parameters"]["confidence_threshold"] = .1
            self.assertEqual(backend.capabilities()["fixed_parameters"]["confidence_threshold"], .5)

    def test_rejects_threshold_overrides_and_noncategory_prompts(self):
        with tempfile.TemporaryDirectory() as temp:
            backend = fixture(Path(temp))
            self.assertEqual(backend.parameters(box_arguments()), box_arguments())
            for args in [{}, {"categories": []}, {"categories": ["lower storage tank"]},
                         {"categories": ["storagetank", "storagetank"]},
                         {"categories": ["storagetank"], "conf": .2},
                         {"categories": ["storagetank"], "mask_threshold": .4},
                         {"categories": ["storagetank"], "imgsz": 800}]:
                with self.subTest(arguments=args), self.assertRaises(ValueError):
                    backend.parameters({**box_arguments(), **args} if args else args)
            with self.assertRaisesRegex(ValueError, "requires categories and HBB"):
                backend.parameters({"categories": ["storagetank"]})
            with self.assertRaisesRegex(ValueError, "Every requested"):
                backend.parameters({**box_arguments(), "categories": ["storagetank", "ship"]})

    def test_worker_protocol_preserves_masks_prompts_and_fixed_parameters(self):
        with tempfile.TemporaryDirectory() as temp, patch("rs_agent.sam3_backend.JsonLineWorker") as start:
            root = Path(temp)
            backend = fixture(root)
            folder = root / "call"
            raw = raw_result(folder)
            worker = Mock(log_path=folder / "worker.log")
            worker.request.side_effect = [{"checkpoint_load": "strict"}, raw]
            start.return_value = worker
            try:
                result = backend.call(root / "original.jpg", 4, 3, box_arguments(), folder)
                self.assertEqual(result["backend"], "sam3")
                self.assertEqual(result["detections"], raw["detections"])
                self.assertEqual(result["parameters"], box_arguments())
                payload = worker.request.call_args_list[0].args[1]
                self.assertEqual(payload["confidence_threshold"], .5)
                self.assertEqual(payload["mask_threshold"], .5)
                self.assertTrue((folder / "raw_predictions.json").is_file())
            finally:
                backend.close()
            worker.close.assert_called_once()

    def test_stale_area_or_threshold_violation_fails_and_closes_worker(self):
        for field, value in (("mask_area_px", 13), ("confidence", .5)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temp, patch("rs_agent.sam3_backend.JsonLineWorker") as start:
                root = Path(temp)
                backend = fixture(root)
                raw = raw_result(root / "call")
                raw["detections"][0][field] = value
                worker = Mock(log_path=root / "worker.log")
                worker.request.side_effect = [{}, raw]
                start.return_value = worker
                with self.assertRaises((ValueError, RuntimeError)):
                    backend.call(root / "original.jpg", 4, 3, box_arguments(), root / "call")
                worker.close.assert_called_once()

    def test_mask_artifacts_cannot_reference_files_outside_the_call(self):
        with tempfile.TemporaryDirectory() as temp, patch("rs_agent.sam3_backend.JsonLineWorker") as start:
            root = Path(temp)
            backend = fixture(root)
            worker = Mock(log_path=root / "worker.log")
            worker.request.side_effect = [{}, raw_result(root / "other")]
            start.return_value = worker
            with self.assertRaisesRegex(RuntimeError, "current tool call"):
                backend.call(root / "original.jpg", 4, 3, box_arguments(), root / "call")
            worker.close.assert_called_once()

    def test_segmentation_without_hbb_is_rejected_before_tool_execution(self):
        calls = []

        class Planner:
            def next_action(self, messages):
                calls.append("planner")
                action = {"action": "call_tool", "name": "segment_objects", "arguments": {"categories": ["storagetank"]}}
                return {}, {"choices": [{"message": {"content": json.dumps(action)}}]}, action, None

        class Registry:
            def call(self, *args):
                calls.append("tool")
                raise RuntimeError("synthetic SAM3 failure")

        with tempfile.TemporaryDirectory() as temp:
            sample = {"sample_id": "synthetic-area", "question": "储罐面积差是多少？", "image": "unused.jpg",
                      "image_size": {"width": 4, "height": 3}}
            _, status, _ = run_sample(sample, Planner(), Registry(),
                    {"segment_objects": {"backend": "sam3", "supported_categories": ["storagetank"]}},
                    {"graph_mode": "spatial_v2", "max_tool_calls": 2, "stop_on_error": True},
                    temp, SYSTEM_TEMPLATE, "synthetic test")
            self.assertEqual(calls, ["planner"])
            self.assertEqual(status["execution_status"], "failed")
            self.assertIn("preceding successful hbb_detect", status["error"])

    def test_finish_checks_actually_requested_sam3_categories(self):
        actions = iter([{"action": "call_tool", "name": "hbb_detect", "arguments": {"categories": ["ship"]}},
                        {"action": "call_tool", "name": "segment_objects", "arguments": {"categories": ["ship"]}},
                        {"action": "finish", "scope": {"categories": ["storagetank"]}}])

        class Planner:
            def next_action(self, messages):
                action = next(actions)
                return {}, {"choices": [{"message": {"content": json.dumps(action)}}]}, action, None

        class Registry:
            def call(self, name, image, arguments, folder):
                if name == "hbb_detect":
                    result = hbb_result()
                    result["detections"][0]["category"] = "ship"
                    return result
                return {"tool": "segment_objects", "backend": "sam3", "status": "ok", "detections": [],
                        "parameters": arguments}

        with tempfile.TemporaryDirectory() as temp:
            sample = {"sample_id": "synthetic-scope", "question": "储罐面积差是多少？", "image": "unused.jpg",
                      "image_size": {"width": 4, "height": 3}}
            _, status, _ = run_sample(sample, Planner(), Registry(),
                    {"segment_objects": {"backend": "sam3", "supported_categories": ["storagetank", "ship"]},
                     "hbb_detect": {"supported_categories": ["storagetank", "ship"]}},
                    {"graph_mode": "spatial_v2", "max_tool_calls": 2, "stop_on_error": True},
                    temp, SYSTEM_TEMPLATE, "synthetic test")
            self.assertEqual(status["execution_status"], "failed")
            self.assertIn("not yet covered", status["error"])

    def test_sam3_error_after_hbb_stops_without_retry(self):
        calls = []
        actions = iter([{"action": "call_tool", "name": "hbb_detect", "arguments": {"categories": ["storagetank"]}},
                        {"action": "call_tool", "name": "segment_objects", "arguments": {"categories": ["storagetank"]}}])

        class Planner:
            def next_action(self, messages):
                calls.append("planner")
                action = next(actions)
                return {}, {"choices": [{"message": {"content": json.dumps(action)}}]}, action, None

        class Registry:
            def call(self, name, image, arguments, folder):
                calls.append(name)
                if name == "hbb_detect":
                    return hbb_result()
                raise RuntimeError("synthetic SAM3 failure")

        with tempfile.TemporaryDirectory() as temp:
            sample = {"sample_id": "synthetic-failure", "question": "储罐面积差是多少？", "image": "unused.jpg",
                      "image_size": {"width": 4, "height": 3}}
            _, status, _ = run_sample(sample, Planner(), Registry(),
                    {"segment_objects": {"backend": "sam3", "supported_categories": ["storagetank"]},
                     "hbb_detect": {"supported_categories": ["storagetank"]}},
                    {"graph_mode": "spatial_v2", "max_tool_calls": 2, "stop_on_error": True},
                    temp, SYSTEM_TEMPLATE, "synthetic test")
            self.assertEqual(calls, ["planner", "hbb_detect", "planner", "segment_objects"])
            self.assertEqual(status["execution_status"], "failed")
            self.assertIn("synthetic SAM3 failure", status["error"])


class RegistryGuidanceTests(unittest.TestCase):
    """Exercise image/provenance isolation without loading either real model."""

    def setUp(self):
        from PIL import Image
        from rs_agent.tools import ToolRegistry

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / "image.jpg"
        Image.new("RGB", (4, 3)).save(self.image)
        (self.root / "yolo26x-obb.pt").write_bytes(b"synthetic fixture")
        self.backend = fixture(self.root)
        self.backend.call = Mock(return_value={"tool": "segment_objects", "status": "ok"})
        self.hbb = Mock()
        self.hbb.call.side_effect = lambda *args: hbb_result()
        with patch("rs_agent.tools.LaeDinoBackend", return_value=self.hbb), \
                patch("rs_agent.sam3_backend.Sam3Backend", return_value=self.backend):
            self.registry = ToolRegistry(self.root, hbb={}, segmentation={"backend": "sam3"})
        self.addCleanup(self.registry.close)

    def call_hbb(self):
        return self.registry.call("hbb_detect", str(self.image), {"categories": ["storagetank"]}, self.root / "hbb")

    def call_sam3(self, image=None, arguments=None):
        return self.registry.call("segment_objects", str(image or self.image),
                                  arguments if arguments is not None else {"categories": ["storagetank"]},
                                  self.root / "sam3")

    def test_registry_requires_hbb_even_when_caller_supplies_forged_boxes(self):
        with self.assertRaisesRegex(ValueError, "preceding successful hbb_detect"):
            self.call_sam3(arguments=box_arguments())
        self.backend.call.assert_not_called()

    def test_registry_binds_real_boxes_and_records_image_provenance(self):
        hbb = self.call_hbb()
        # Mutating the returned dictionary cannot mutate the registry's source snapshot.
        hbb["detections"][0]["bbox"][0] = 1
        observation = self.call_sam3()
        self.assertEqual(self.backend.call.call_args.args[3], box_arguments())
        self.assertEqual(observation["hbb_guidance"]["source_ids"], ["hbb_detect:0"])
        self.assertEqual(len(observation["hbb_guidance"]["image_sha256"]), 64)

    def test_boxes_from_another_image_cannot_be_used(self):
        self.call_hbb()
        other = self.root / "other.jpg"
        other.write_bytes(self.image.read_bytes())
        with self.assertRaisesRegex(ValueError, "same image"):
            self.call_sam3(image=other)
        self.backend.call.assert_not_called()

    def test_changed_image_content_invalidates_hbb(self):
        from PIL import Image
        self.call_hbb()
        Image.new("RGB", (4, 3), "red").save(self.image)
        with self.assertRaisesRegex(ValueError, "changed after hbb_detect"):
            self.call_sam3()
        self.backend.call.assert_not_called()

    def test_failed_new_hbb_call_invalidates_previous_guidance(self):
        self.call_hbb()
        self.hbb.call.side_effect = RuntimeError("synthetic HBB failure")
        with self.assertRaises(RuntimeError):
            self.call_hbb()
        with self.assertRaisesRegex(ValueError, "preceding successful hbb_detect"):
            self.call_sam3()
        self.backend.call.assert_not_called()

    def test_empty_hbb_does_not_fall_back_to_text_only_sam3(self):
        self.hbb.call.side_effect = lambda *args: {**hbb_result(), "detections": []}
        self.call_hbb()
        with self.assertRaisesRegex(ValueError, "no boxes"):
            self.call_sam3()
        self.backend.call.assert_not_called()

    def test_registry_rejects_altered_explicit_box_coordinates(self):
        self.call_hbb()
        args = box_arguments()
        args["box_prompts"][0]["bbox"][0] = .1
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.call_sam3(arguments=args)
        self.backend.call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
