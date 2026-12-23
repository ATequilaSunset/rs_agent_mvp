"""Offline adapter/protocol regressions; real GPU checks are separate."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from rs_agent.agent import question_categories
from rs_agent.categories import canonical_category
from rs_agent.graph_io import DIOR_CATEGORY_ZH
from rs_agent.lae_dino import JsonLineWorker, LaeDinoBackend, normalize_predictions, hbb_parameters, hbb_vocabulary
from rs_agent.tools import _parameters


ROOT = Path(__file__).resolve().parents[1]


def backend_fixture(root):
    repo = root / "repo"
    (repo / "mmdetection_lae" / "mmdet").mkdir(parents=True)
    bert = root / "bert"
    bert.mkdir()
    for name in ("config.json", "tokenizer_config.json", "vocab.txt", "pytorch_model.bin"):
        (bert / name).write_text("fixture")
    for name in ("config.py", "model.pth"):
        (root / name).write_text("fixture")
    (root / "vocabulary.json").write_bytes((ROOT / "configs/lae_dino_dior20.json").read_bytes())
    return LaeDinoBackend({"backend": "lae_dino", "python": sys.executable, "repo_dir": str(repo),
                           "model_config": str(root / "config.py"), "checkpoint": str(root / "model.pth"),
                           "bert_dir": str(bert), "vocabulary_file": str(root / "vocabulary.json")})


class LAEPredictionTests(unittest.TestCase):
    def test_filters_raw_scores_strictly_then_caps_and_preserves_source_ids(self):
        raw = {"labels": [1, 0, 1, 0], "scores": [0.2, 0.8, 0.9, 0.1],
               "bboxes": [[1, 1, 9, 9], [10, 10, 20, 20], [-1, 780, 805, 790], [0, 0, 0, 0]]}
        original = copy.deepcopy(raw)
        result = normalize_predictions(raw, ["vehicle", "bridge"], 800, 787, 0.2, 1)
        self.assertEqual(result, [{"source_id": "hbb_detect:2", "raw_class_id": 1, "raw_class_name": "bridge",
                                   "category": "bridge", "bbox": [0.0, 780.0, 800.0, 787.0], "confidence": 0.9}])
        self.assertEqual(raw, original)
        self.assertEqual(normalize_predictions({"labels": [], "scores": [], "bboxes": []}, ["bridge"], 800, 787, 0.2, 300), [])

    def test_label_ids_resolve_against_each_actual_vocabulary_order(self):
        raw = {"labels": [0], "scores": [0.8], "bboxes": [[2, 3, 20, 30]]}
        a = normalize_predictions(raw, ["vehicle", "bridge"], 800, 787, 0.2, 300)
        b = normalize_predictions(raw, ["bridge", "vehicle"], 800, 787, 0.2, 300)
        self.assertEqual(a[0]["category"], "vehicle")
        self.assertEqual(b[0]["category"], "bridge")

    def test_invalid_predictions_fail_without_returning_partial_detections(self):
        raw = {"labels": [0], "scores": [0.9], "bboxes": [[0, 0, 10, 10]]}
        for update in ({"labels": [True]}, {"labels": [1]}, {"scores": [float("nan")]},
                       {"scores": [True]}, {"scores": [1.1]}, {"bboxes": [[0, 0, float("inf"), 10]]},
                       {"bboxes": [[0, 0, 0, 10]]}, {"bboxes": [[900, 0, 1000, 10]]},
                       {"bboxes": []}):
            with self.subTest(update=update), self.assertRaises(RuntimeError):
                normalize_predictions({**raw, **update}, ["vehicle"], 800, 787, 0.2, 300)

    def test_per_tool_arguments_and_yolo_defaults(self):
        self.assertEqual(_parameters("hbb_detect", {"categories": ["storage tank"]}),
                         {"categories": ["storage tank"], "conf": 0.2, "max_det": 300})
        self.assertEqual(_parameters("obb_detect", {})["imgsz"], 1024)
        self.assertEqual(_parameters("segment_objects", {})["imgsz"], 800)
        for arguments in ({}, {"imgsz": 800}, {"texts": "vehicle"},
                          {"conf": True}, {"conf": float("nan")}, {"max_det": 301},
                          {"max_det": 0}, {"max_det": 3.0}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                _parameters("hbb_detect", arguments if not arguments else {"categories": ["vehicle"], **arguments})

    def test_categories_are_required_but_not_limited_to_the_catalog(self):
        self.assertEqual(hbb_parameters({"categories": ["Parking Lot", " swimming pool "]})['categories'],
                         ['parking lot', 'swimming pool'])
        vocab = hbb_vocabulary(['storage tank', 'parking lot'])
        self.assertEqual(vocab['text_prompt'], 'storage tank . parking lot .')
        self.assertEqual(vocab['category_mapping'], {'0': 'storagetank', '1': 'parking_lot'})
        for value in (None, [], 'vehicle', [1], [''], ['vehicle', 'VEHICLE'], ['vehicle . ship'],
                      ['vehicle\nship'], ['储罐'], ['a'*81], ['vehicle']*65):
            with self.subTest(value=value), self.assertRaises(ValueError):
                hbb_parameters({'categories': value})

    def test_dior_vocabulary_matches_question_scope_for_every_category(self):
        classes = json.loads((ROOT / "configs/lae_dino_dior20.json").read_text())["classes"]
        self.assertEqual(len(classes), 20)
        for name in classes:
            canonical = canonical_category(name)
            key = "".join(c for c in canonical if c.isalnum())
            question = "标出所有" + DIOR_CATEGORY_ZH[key] + "。"
            with self.subTest(category=name):
                self.assertIn(canonical, question_categories(question))


class LAEBackendTests(unittest.TestCase):
    def test_capabilities_do_not_start_a_model_and_preserve_vocabulary_identity(self):
        with tempfile.TemporaryDirectory() as directory, patch("rs_agent.lae_dino.JsonLineWorker") as start:
            backend = backend_fixture(Path(directory))
            cap = backend.capabilities()
            start.assert_not_called()
            self.assertEqual(cap["raw_names"]["15"], "vehicle")
            self.assertEqual(cap["category_mapping"]["12"], "expressway-service-area")
            self.assertEqual(cap["category_mapping"]["14"], "expressway-toll-station")
            self.assertEqual(len(cap["model_sha256"]), 64)
            self.assertTrue(cap['open_vocabulary'])
            self.assertEqual(cap['required_arguments'], ['categories'])
            cap["raw_names"]["0"] = "tampered"
            self.assertEqual(backend.capabilities()["raw_names"]["0"], "airplane")

    def test_reuses_worker_archives_unfiltered_predictions_and_closes_explicitly(self):
        with tempfile.TemporaryDirectory() as directory, patch("rs_agent.lae_dino.JsonLineWorker") as start:
            root = Path(directory)
            backend = backend_fixture(root)
            raw = {"labels": [0, 0], "scores": [0.8, 0.1], "bboxes": [[1, 1, 20, 20], [40, 40, 50, 50]]}
            reply = {"image_size": {"width": 800, "height": 787}, "classes": ["storage tank"], "predictions": raw}
            worker = Mock(log_path=root / "worker.log")
            worker.request.side_effect = [{"python_version": "3.8.20"}, reply, {**reply, 'classes': ['parking lot']}]
            start.return_value = worker
            try:
                one = backend.call(root / "original.jpg", 800, 787, {"categories": ["storage tank"]}, root / "one")
                two = backend.call(root / "original.jpg", 800, 787, {"categories": ["parking lot"]}, root / "two")
                self.assertEqual(len(one["detections"]), 1)
                self.assertEqual(one['detections'][0]['category'], 'storagetank')
                self.assertEqual(two['detections'][0]['category'], 'parking_lot')
                self.assertEqual(one['raw_names'], {'0': 'storage tank'})
                self.assertEqual(two['raw_names'], {'0': 'parking lot'})
                self.assertNotEqual(one['request_vocabulary_sha256'], two['request_vocabulary_sha256'])
                self.assertEqual(worker.request.call_args_list[1].args[1]['classes'], ['storage tank'])
                self.assertEqual(worker.request.call_args_list[2].args[1]['classes'], ['parking lot'])
                self.assertEqual(one["raw_prediction_count"], 2)
                self.assertEqual(json.loads((root / "one/raw_predictions.json").read_text())["predictions"], raw)
                self.assertEqual(one["worker_log"], two["worker_log"])
                start.assert_called_once()
                self.assertEqual([c.args[0] for c in worker.request.call_args_list], ["initialize", "infer", "infer"])
            finally:
                backend.close()
            worker.close.assert_called_once()

    def test_vocabulary_or_size_mismatch_rejects_the_result_and_stops_worker(self):
        for change in ({"classes": ["vehicle"]}, {"image_size": {"width": 800, "height": 800}}):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory, patch("rs_agent.lae_dino.JsonLineWorker") as start:
                root = Path(directory)
                backend = backend_fixture(root)
                reply = {"image_size": {"width": 800, "height": 787}, "classes": ['storage tank'],
                         "predictions": {"labels": [], "scores": [], "bboxes": []}, **change}
                worker = Mock(log_path=root / "worker.log")
                worker.request.side_effect = [{}, reply]
                start.return_value = worker
                with self.assertRaises(RuntimeError):
                    backend.call(root / "original.jpg", 800, 787, {"categories": ['storage tank']}, root / "out")
                worker.close.assert_called_once()
                self.assertIsNone(backend._worker)

    def test_missing_categories_never_starts_a_worker(self):
        with tempfile.TemporaryDirectory() as directory, patch('rs_agent.lae_dino.JsonLineWorker') as start:
            backend = backend_fixture(Path(directory))
            with self.assertRaises(ValueError):
                backend.call('unused.jpg', 4, 3, {}, Path(directory)/'out')
            start.assert_not_called()


class RequestVocabularyWorkerTests(unittest.TestCase):
    def test_each_inference_uses_new_classes_and_checks_text_budget(self):
        from PIL import Image
        from rs_agent.lae_worker import infer
        language = SimpleNamespace(max_tokens=256, tokenizer=Mock(return_value={'input_ids': [1, 2]}))
        model = SimpleNamespace(language_model=language, dataset_meta={})
        predictor = Mock(model=model, visualizer=SimpleNamespace(dataset_meta={}),
                         return_value={'predictions': [{'labels': [], 'scores': [], 'bboxes': []}]})
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory)/'image.png'
            Image.new('RGB', (4, 3)).save(image)
            for classes in (['storage tank'], ['parking lot', 'swimming pool']):
                result = infer(predictor, ['vehicle'], {'image': str(image), 'classes': classes})
                self.assertEqual(result['classes'], classes)
                self.assertEqual(predictor.call_args.kwargs['texts'], ' . '.join(classes)+' .')
                self.assertEqual(model.dataset_meta['classes'], tuple(classes))
            before = predictor.call_count
            language.tokenizer.return_value = {'input_ids': list(range(257))}
            with self.assertRaisesRegex(ValueError, 'token budget'):
                infer(predictor, [], {'image': str(image), 'classes': ['parking lot']})
            self.assertEqual(predictor.call_count, before)


class WorkerTransportTests(unittest.TestCase):
    def test_two_requests_share_a_process_and_stderr_stays_out_of_json(self):
        script = """import json,sys
for line in sys.stdin:
    request=json.loads(line)
    print('diagnostic',file=sys.stderr,flush=True)
    print(json.dumps({'id':request['id'],'status':'ok','result':{'sequence':request['id']}}),flush=True)
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = JsonLineWorker([sys.executable, "-u", "-c", script], root, os.environ.copy(), root / "worker.log")
            process = worker._process
            try:
                self.assertEqual(worker.request("infer", {}, 5), {"sequence": 1})
                self.assertEqual(worker.request("infer", {}, 5), {"sequence": 2})
                self.assertIsNone(process.poll())
            finally:
                worker.close()
            self.assertIsNotNone(process.poll())
            self.assertIn("diagnostic", (root / "worker.log").read_text())
            worker.close()

    def test_partial_protocol_frame_times_out_and_releases_the_process(self):
        script = "import sys,time; sys.stdin.readline(); sys.stdout.write('{'); sys.stdout.flush(); time.sleep(60)"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = JsonLineWorker([sys.executable, "-u", "-c", script], root, os.environ.copy(), root / "worker.log")
            process = worker._process
            with self.assertRaises(TimeoutError):
                worker.request("infer", {}, 0.5)
            self.assertIsNotNone(process.poll())
            self.assertIsNone(worker._process)

    def test_worker_error_never_becomes_an_empty_successful_observation(self):
        script = "import json,sys; r=json.loads(sys.stdin.readline()); print(json.dumps({'id':r['id'],'status':'error','error':'fixture failure'}),flush=True)"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = JsonLineWorker([sys.executable, "-u", "-c", script], root, os.environ.copy(), root / "worker.log")
            process = worker._process
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                worker.request("infer", {}, 5)
            self.assertIsNotNone(process.poll())


if __name__ == "__main__":
    unittest.main()
