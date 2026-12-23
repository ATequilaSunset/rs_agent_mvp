"""LAE-DINO adapter; the MMDetection stack lives in a separate interpreter."""
from __future__ import annotations

import atexit
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import selectors
import signal
import subprocess
import time

from .categories import canonical_category
from .semantic_categories import semantic_category
from .trace import save_json, sha256


DEFAULT_PARAMETERS = {"conf": 0.2, "max_det": 300}
HBB_PLANNER_CONTRACT = "fixed_full_vocabulary_hbb_v1"
HBB_QUERY_CATEGORY_ADAPTERS = {"car": "vehicle", "truck": "vehicle", "bus": "vehicle"}


def hbb_parameters(arguments):
    """Validate full-vocabulary controls; accept legacy category intent for audit."""
    if not isinstance(arguments, dict):
        raise TypeError("Tool arguments must be a JSON object")
    unknown = set(arguments) - {"categories", "conf", "max_det"}
    if unknown:
        raise ValueError(f"Unsupported arguments for hbb_detect: {sorted(unknown)}")
    categories = {}
    if "categories" in arguments:
        values = arguments["categories"]
        if not isinstance(values, list) or not 1 <= len(values) <= 64:
            raise ValueError("Legacy categories must be a nonempty list of up to 64 English names")
        normalized = []
        for category in values:
            if (not isinstance(category, str) or not 1 <= len(category) <= 80
                    or re.fullmatch(r"[A-Za-z][A-Za-z0-9 _'-]*", category.strip()) is None
                    or any(ord(c) < 32 for c in category)):
                raise ValueError("HBB category names must be English noun phrases without delimiters")
            normalized.append(" ".join(category.lower().split()))
        if len(set(normalized)) != len(normalized):
            raise ValueError("HBB categories must be unique")
        categories = {"categories": normalized}
    conf = arguments.get("conf", DEFAULT_PARAMETERS["conf"])
    if (isinstance(conf, bool) or not isinstance(conf, (int, float))
            or not math.isfinite(conf) or not 0 <= conf <= 1):
        raise ValueError("conf must be a finite number in [0, 1]")
    max_det = arguments.get("max_det", DEFAULT_PARAMETERS["max_det"])
    if type(max_det) is not int or not 1 <= max_det <= 300:
        raise ValueError("max_det must be an integer in [1, 300]")
    return {**categories, "conf": float(conf), "max_det": max_det}


def hbb_vocabulary(categories):
    """Bind raw labels to this request's ordered names, including novel concepts."""
    classes = hbb_parameters({"categories": categories})["categories"]
    names = {str(i): name for i, name in enumerate(classes)}
    mapping = {}
    for key, name in names.items():
        mapping[key] = semantic_category(name)
    return {"raw_names": names, "category_mapping": mapping,
            "text_prompt": " . ".join(classes) + " .", "custom_entities": True,
            "request_vocabulary_sha256": hashlib.sha256(json.dumps(classes, ensure_ascii=False,
                                                                     separators=(",", ":")).encode()).hexdigest()}


def resolve_hbb_query(arguments, full_vocabulary):
    """Always use the complete configured vocabulary, in its original order."""
    requested = hbb_parameters(arguments)
    classes = list(hbb_vocabulary(full_vocabulary)["raw_names"].values())
    mapping = {name: HBB_QUERY_CATEGORY_ADAPTERS.get(semantic_category(name), semantic_category(name))
               for name in requested.get("categories", [])}
    resolved = {"categories": classes, "conf": requested["conf"], "max_det": requested["max_det"]}
    return {"requested_parameters": requested, "resolved_parameters": resolved,
            "query_category_mapping": mapping}


def normalize_predictions(raw, classes, width, height, conf, max_det, category_mapping=None):
    """Filter raw model scores and resolve labels in the actual prompt's order."""
    if not isinstance(raw, dict):
        raise RuntimeError("LAE-DINO predictions must be an object")
    labels, scores, boxes = (raw.get(key) for key in ("labels", "scores", "bboxes"))
    if not all(isinstance(values, list) for values in (labels, scores, boxes)):
        raise RuntimeError("LAE-DINO requires labels, scores and bboxes lists")
    if not len(labels) == len(scores) == len(boxes):
        raise RuntimeError("LAE-DINO predictions are misaligned")
    selected = []
    for index, (label, score, box) in enumerate(zip(labels, scores, boxes)):
        if type(label) is not int or not 0 <= label < len(classes):
            raise RuntimeError(f"LAE-DINO label {label!r} is outside the prompt vocabulary")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 1:
            raise RuntimeError("LAE-DINO score must be finite and in [0,1]")
        if not isinstance(box, list) or len(box) != 4 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in box
        ) or box[0] > box[2] or box[1] > box[3]:
            raise RuntimeError("Invalid LAE-DINO original-image xyxy box")
        if score > conf:
            selected.append((index, label, score, box))
    detections = []
    for index, label, score, box in sorted(selected, key=lambda item: (-item[2], item[0]))[:max_det]:
        bbox = [max(0.0, min(float(limit), float(value)))
                for value, limit in zip(box, (width, height, width, height))]
        if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
            raise RuntimeError("LAE-DINO retained box has no area inside the original image")
        raw_name = classes[label]
        detections.append({"source_id": f"hbb_detect:{index}", "raw_class_id": label,
                           "raw_class_name": raw_name, "category": (category_mapping[str(label)] if category_mapping is not None
                                                                       else semantic_category(raw_name)),
                           "bbox": bbox, "confidence": float(score)})
    return detections


class JsonLineWorker:
    """Bounded JSONL transport with logs on stderr and explicit process cleanup."""

    def __init__(self, command, cwd, env, log_path, label="LAE-DINO"):
        self.label = label
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = self.log_path.open("ab")
        self._process = None
        self._buffer = b""
        self._sequence = 0
        try:
            self._process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=self._log,
                                             start_new_session=True)
        except BaseException:
            self.close()
            raise
        atexit.register(self.close)

    def request(self, action, payload, timeout):
        self._sequence += 1
        request_id = self._sequence
        deadline = time.monotonic() + timeout
        try:
            self._process.stdin.write(json.dumps({"id": request_id, "action": action, **payload},
                                                 allow_nan=False).encode("utf-8") + b"\n")
            self._process.stdin.flush()
            with selectors.DefaultSelector() as selector:
                selector.register(self._process.stdout, selectors.EVENT_READ)
                while b"\n" not in self._buffer:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise TimeoutError(f"{self.label} worker {action} exceeded {timeout}s")
                    chunk = os.read(self._process.stdout.fileno(), 65536)
                    if not chunk:
                        raise RuntimeError(f"{self.label} worker exited during {action}; see {self.log_path}")
                    self._buffer += chunk
                    if len(self._buffer) > 4 * 1024 * 1024:
                        raise RuntimeError(f"{self.label} worker response exceeds the protocol limit")
            line, self._buffer = self._buffer.split(b"\n", 1)
            response = json.loads(line)
            if not isinstance(response, dict) or response.get("id") != request_id:
                raise RuntimeError(f"{self.label} worker returned a mismatched response")
            if response.get("status") != "ok":
                raise RuntimeError(f"{self.label} worker: {response.get('error', 'invalid response')}; see {self.log_path}")
            result = response.get("result")
            if not isinstance(result, dict):
                raise RuntimeError(f"{self.label} worker result must be an object")
            return result
        except BaseException:
            # Includes the enclosing agent's SIGALRM: timed-out workers must not
            # keep consuming GPU memory or deliver a stale response next round.
            self.close()
            raise

    def close(self):
        process, self._process = self._process, None
        if process is not None:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=3)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    if process.poll() is None:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait()
            for stream in (process.stdin, process.stdout):
                if stream is not None:
                    stream.close()
        if self._log is not None:
            self._log.close()
            self._log = None
        atexit.unregister(self.close)


class LaeDinoBackend:
    def __init__(self, config, device="0"):
        if not isinstance(config, dict) or config.get("backend") != "lae_dino":
            raise ValueError("hbb.backend must be lae_dino; configure the LAE-DINO paths")
        self.config = copy.deepcopy(config)
        for key in ("python", "repo_dir", "model_config", "checkpoint", "bert_dir", "vocabulary_file"):
            value = config.get(key)
            if not isinstance(value, str) or not value:
                raise ValueError(f"hbb.{key} must be a local path")
            path = Path(value).expanduser().resolve()
            if not path.exists() or (key not in {"repo_dir", "bert_dir"} and not path.is_file()):
                raise FileNotFoundError(f"Missing LAE-DINO {key}: {path}")
            self.config[key] = str(path)
        self.cwd = Path(self.config["repo_dir"]) / "mmdetection_lae"
        if not (self.cwd / "mmdet").is_dir():
            raise FileNotFoundError(f"Local LAE-DINO MMDetection source missing: {self.cwd}")
        bert = Path(self.config["bert_dir"])
        for name in ("config.json", "tokenizer_config.json", "vocab.txt"):
            if not (bert / name).is_file():
                raise FileNotFoundError(f"Local LAE-DINO BERT file missing: {bert / name}")
        if not any((bert / name).is_file() for name in ("model.safetensors", "pytorch_model.bin")):
            raise FileNotFoundError(f"Local LAE-DINO BERT weights missing: {bert}")
        for key in ("startup_timeout_seconds", "inference_timeout_seconds"):
            value = config.get(key, 120)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"hbb.{key} must be positive and finite")
            self.config[key] = value
        vocabulary = json.loads(Path(self.config["vocabulary_file"]).read_text(encoding="utf-8"))
        classes = vocabulary.get("classes") if isinstance(vocabulary, dict) else None
        if not isinstance(classes, list) or not classes or any(
            not isinstance(name, str) or not name.strip() or "." in name or name != name.strip() for name in classes
        ) or len(set(classes)) != len(classes) or not isinstance(vocabulary.get("version"), str) or not vocabulary["version"]:
            raise ValueError("LAE-DINO vocabulary needs a version and unique nonempty entity names without periods")
        self.classes = classes
        self.vocabulary_version = vocabulary["version"]
        self.prompt = " . ".join(classes) + " ."
        self.device = f"cuda:{device}" if str(device).isdigit() else str(device)
        self._capability = None
        self._worker = None
        self._runtime = None

    def capabilities(self):
        if self._capability is None:
            names = {str(i): name for i, name in enumerate(self.classes)}
            mapping = {key: semantic_category(name) for key, name in names.items()}
            self._capability = {
                "backend": "lae_dino", "task": "detect", "geometry": "hbb",
                "model_path": self.config["checkpoint"], "model_sha256": sha256(self.config["checkpoint"]),
                "model_config": self.config["model_config"], "config_sha256": sha256(self.config["model_config"]),
                "bert_dir": self.config["bert_dir"], "python": self.config["python"],
                "vocabulary_mode": "fixed_full_vocabulary", "open_vocabulary": False,
                "vocabulary_version": self.vocabulary_version,
                "vocabulary_file": self.config["vocabulary_file"],
                "vocabulary_sha256": sha256(self.config["vocabulary_file"]),
                "custom_entities": True,
                "raw_names": names, "category_mapping": mapping,
                "supported_categories": sorted({v for v in mapping.values() if not v.startswith("unmapped:")}),
                "unmapped_raw_categories": [name for name in self.classes if canonical_category(name).startswith("unmapped:")],
                "parameters": dict(DEFAULT_PARAMETERS), "allowed_arguments": ["conf", "max_det"],
                "required_arguments": [], "fixed_parameters": {"categories": list(self.classes)},
                "query_category_adapters": dict(HBB_QUERY_CATEGORY_ADAPTERS),
                "category_semantics": "Every call detects the entire configured vocabulary, including vehicle. No Planner categories argument is needed. Task labels car/truck/bus and their aliases all normalize to vehicle; no subtype confirmation is requested. Raw detector labels remain available. Appearance is acquired only when required by the question. Legacy category intents are audited only and never restrict or expand the vocabulary. Categories outside the full list can be acquired with VLM detection.",
                "parameter_constraints": {"conf": "finite number in [0,1]; retain score > conf", "max_det": "integer in [1,300]"},
                "resize_policy": "model-config pipeline; no imgsz argument; return original-image xyxy",
                "coverage_note": "Fixed full-vocabulary text-conditioned HBB. All configured classes are prompted every time, preserving order and all retained detections. The interface does not accept novel classes for model querying. Extra categories are observations, not new task requirements. Detection accuracy/completeness is not guaranteed. SAM3 binds matching actual HBB boxes.",
            }
        return copy.deepcopy(self._capability)

    def _start(self, artifact_dir):
        if self._worker is not None:
            return
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   MPLBACKEND="Agg", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", PYTHONPATH=str(self.cwd))
        cache = Path(__file__).resolve().parents[2] / ".cache" / "lae_dino"
        env["MPLCONFIGDIR"] = str(cache / "matplotlib")
        env["TORCH_HOME"] = str(cache / "torch")
        worker_path = Path(__file__).with_name("lae_worker.py")
        self._worker = JsonLineWorker([self.config["python"], "-u", str(worker_path)],
                                      str(self.cwd), env, artifact_dir / "worker_stderr.log")
        payload = {key: self.config[key] for key in ("repo_dir", "model_config", "checkpoint", "bert_dir")}
        payload.update(classes=self.classes, device=self.device)
        save_json(artifact_dir / "worker_init_request.json", payload)
        try:
            self._runtime = self._worker.request("initialize", payload, self.config["startup_timeout_seconds"])
            save_json(artifact_dir / "worker_runtime.json", self._runtime)
        except BaseException:
            self.close()
            raise

    def call(self, image, width, height, parameters, artifact_dir):
        started = time.monotonic()
        resolution = resolve_hbb_query(parameters, self.classes)
        parameters = resolution["resolved_parameters"]
        vocabulary = hbb_vocabulary(parameters["categories"])
        classes = list(vocabulary["raw_names"].values())
        artifact_dir = Path(artifact_dir).resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        capability = self.capabilities()
        request = {"image": str(image), "image_size": {"width": width, "height": height},
                   **vocabulary, "parameters": parameters,
                   **{k: resolution[k] for k in ("requested_parameters", "query_category_mapping")}}
        save_json(artifact_dir / "worker_request.json", request)
        try:
            self._start(artifact_dir)
            result = self._worker.request("infer", {"image": str(image), "classes": classes}, self.config["inference_timeout_seconds"])
            if result.get("image_size") != request["image_size"]:
                raise RuntimeError("LAE-DINO worker image dimensions differ from the source image")
            if result.get("classes") != classes:
                raise RuntimeError("LAE-DINO worker vocabulary differs from the requested label order")
            raw = result.get("predictions")
            save_json(artifact_dir / "raw_predictions.json", result)
            detections = normalize_predictions(raw, classes, width, height, parameters["conf"], parameters["max_det"],
                                               vocabulary["category_mapping"])
        except BaseException:
            self.close()
            raise
        return {
            "tool": "hbb_detect", "backend": "lae_dino", "status": "ok",
            "image_size": request["image_size"],
            **{key: capability[key] for key in ("model_path", "model_sha256", "model_config", "config_sha256",
                "bert_dir", "vocabulary_mode", "vocabulary_version", "vocabulary_sha256", "resize_policy")},
            **vocabulary, "supported_categories": sorted(set(vocabulary["category_mapping"].values())),
            "hbb_planner_contract": HBB_PLANNER_CONTRACT,
            "query_category_adapters": dict(HBB_QUERY_CATEGORY_ADAPTERS),
            **{k: resolution[k] for k in ("requested_parameters", "query_category_mapping")},
            "parameters": parameters, "score_filter": "score > conf", "detections": detections,
            "raw_prediction_count": len(raw["scores"]), "raw_predictions_file": str(artifact_dir / "raw_predictions.json"),
            "worker_runtime": copy.deepcopy(self._runtime), "worker_log": str(self._worker.log_path),
            "warnings": ["Requested open vocabulary does not certify detection accuracy or completeness.",
                         "HBB does not measure a rotated long axis, head/tail or semantic inside."],
            "latency_seconds": round(time.monotonic() - started, 6),
        }

    def close(self):
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.close()
