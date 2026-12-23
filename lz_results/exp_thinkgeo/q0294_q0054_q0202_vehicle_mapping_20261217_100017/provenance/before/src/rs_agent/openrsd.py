"""OpenRSD OBB adapter using only the configured, trusted support cache.

The model can use open prompts, but this adapter does not encode new classes.
MMDetection/MMRotate imports are confined to a persistent child interpreter.
"""
from __future__ import annotations

import copy
import math
import os
import pickle
from pathlib import Path
import time

from .categories import canonical_category
from .semantic_categories import coarse_category_adapters, semantic_category
from .lae_dino import JsonLineWorker, hbb_parameters
from .spatial_graph import axis_attributes
from .trace import save_json, sha256


DEFAULT_PARAMETERS = {"conf": 0.3, "max_det": 300}


def obb_parameters(arguments, supported_categories):
    """Require explicit cached categories, resolving known English aliases."""
    if not isinstance(arguments, dict):
        raise TypeError("Tool arguments must be a JSON object")
    unknown = set(arguments) - {"categories", "conf", "max_det"}
    if unknown:
        raise ValueError(f"Unsupported arguments for OpenRSD obb_detect: {sorted(unknown)}")
    if "categories" not in arguments:
        raise ValueError("OpenRSD obb_detect requires categories from supported_categories")
    params = hbb_parameters({**DEFAULT_PARAMETERS, **arguments})
    categories = [semantic_category(c) for c in params["categories"]]
    missing = [c for c, canonical in zip(params["categories"], categories)
               if canonical not in supported_categories]
    if missing:
        raise ValueError(f"OpenRSD categories missing from support cache: {missing}; "
                         f"supported_categories={sorted(supported_categories)}. "
                         "For vehicle subtypes, explicitly query cached vehicle for coarse geometry only; "
                         "use open-vocabulary HBB for car/truck evidence. Coarse detections do not prove subtypes.")
    if len(set(categories)) != len(categories):
        raise ValueError("OpenRSD categories must be unique after alias normalization")
    return {**params, "categories": categories}


def normalize_predictions(raw, classes, width, height, conf, max_det):
    """Keep raw rboxes/polygons; derive the shared undirected axis from corners."""
    if not isinstance(raw, dict):
        raise RuntimeError("OpenRSD predictions must be an object")
    values = [raw.get(k) for k in ("labels", "scores", "rboxes", "polygons")]
    if not all(isinstance(v, list) for v in values) or len({len(v) for v in values}) != 1:
        raise RuntimeError("OpenRSD labels/scores/rboxes/polygons must be aligned lists")
    detections = []
    for index, (label, score, rbox, quad) in enumerate(zip(*values)):
        if type(label) is not int or not 0 <= label < len(classes):
            raise RuntimeError("OpenRSD label is outside the request vocabulary")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 1:
            raise RuntimeError("OpenRSD score must be finite and in [0,1]")
        if (not isinstance(rbox, list) or len(rbox) != 5 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in rbox)
                or rbox[2] <= 0 or rbox[3] <= 0):
            raise RuntimeError("Invalid OpenRSD cx/cy/w/h/angle_radians box")
        attrs = axis_attributes({"obb_corners": quad}, min_aspect_ratio=0)
        if score <= conf:
            continue
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        box = [max(0., min(float(width), min(xs))), max(0., min(float(height), min(ys))),
               max(0., min(float(width), max(xs))), max(0., min(float(height), max(ys)))]
        if box[0] >= box[2] or box[1] >= box[3]:
            raise RuntimeError("OpenRSD retained box has no area inside the original image")
        detections.append({"source_id": f"obb_detect:{index}", "raw_class_id": label,
            "raw_class_name": classes[label], "category": canonical_category(classes[label]),
            "confidence": float(score), "bbox": box, "raw_rbox": list(rbox),
            **{k: attrs[k] for k in ("obb_corners", "axis_orientation_deg", "axis_length_px", "minor_axis_length_px")},
            "axis_orientation_ambiguous": attrs["minor_axis_length_px"] / attrs["axis_length_px"] > .95})
    return sorted(detections, key=lambda d: -d["confidence"])[:max_det]


class OpenRSDBackend:
    def __init__(self, config, device="0"):
        if not isinstance(config, dict) or config.get("backend") != "openrsd":
            raise ValueError("obb.backend must be openrsd")
        self.config = copy.deepcopy(config)
        for key in ("python", "repo_dir", "model_config", "checkpoint", "support"):
            path = Path(config.get(key, "")).expanduser().resolve()
            if not config.get(key) or not (path.is_dir() if key == "repo_dir" else path.is_file()):
                raise FileNotFoundError(f"Missing OpenRSD {key}: {path}")
            self.config[key] = str(path)
        self.entry = Path(self.config["repo_dir"]) / "SimpleRun/inference_single_image.py"
        if not self.entry.is_file():
            raise FileNotFoundError(self.entry)
        for key, default in (("startup_timeout_seconds", 180), ("inference_timeout_seconds", 120)):
            value = config.get(key, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"obb.{key} must be finite and positive")
            self.config[key] = value
        for key, default, upper in (("imgsz", 800, 2048), ("support_shot", 8, 1000), ("seed", 42, 2**32-1)):
            value = config.get(key, default)
            if type(value) is not int or not (0 if key == "seed" else 1) <= value <= upper:
                raise ValueError(f"Invalid obb.{key}")
            self.config[key] = value
        # Only load the local administrator-configured pickle, never request data.
        import numpy as np
        with Path(self.config["support"]).open("rb") as stream:
            support = pickle.load(stream)
        if not isinstance(support, dict) or not support:
            raise ValueError("OpenRSD support must be a nonempty class dictionary")
        self.class_by_category = {}
        for name, info in support.items():
            if not isinstance(name, str):
                raise ValueError("OpenRSD support class names must be strings")
            category = canonical_category(name)
            if category.startswith("unmapped:") or category in self.class_by_category:
                raise ValueError(f"Unmapped or ambiguous OpenRSD support category: {name}")
            for field, width in (("text_embeds", 768), ("visual_embeds", 1024)):
                values = np.asarray(info.get(field)) if isinstance(info, dict) else np.asarray(None)
                if values.ndim != 2 or not len(values) or values.shape[1] != width or not np.isfinite(values).all():
                    raise ValueError(f"Invalid OpenRSD {field} for {name}")
            self.class_by_category[category] = name
        self.device = f"cuda:{device}" if str(device).isdigit() else str(device)
        self._worker = self._runtime = self._capability = None

    def parameters(self, arguments):
        return obb_parameters(arguments, self.class_by_category)

    def capabilities(self):
        if self._capability is None:
            names = list(self.class_by_category.values())
            self._capability = {
                "backend": "openrsd", "task": "obb", "geometry": "obb",
                "model_path": self.config["checkpoint"], "model_sha256": sha256(self.config["checkpoint"]),
                "model_config": self.config["model_config"], "config_sha256": sha256(self.config["model_config"]),
                "support_path": self.config["support"], "support_sha256": sha256(self.config["support"]),
                "entry_sha256": sha256(self.entry), "python": self.config["python"],
                "open_vocabulary": False, "vocabulary_mode": "cached_text_prompts",
                "raw_names": {str(i): n for i, n in enumerate(names)},
                "category_mapping": {str(i): canonical_category(n) for i, n in enumerate(names)},
                "supported_categories": sorted(self.class_by_category),
                "coarse_category_adapters": coarse_category_adapters(self.class_by_category),
                "category_semantics": "Explicit coarse queries only. Cached vehicle observations remain vehicle; they do not satisfy car/truck/bus subtype requirements. Query HBB for subtype locations. No cross-label geometry attachment is performed.",
                "parameters": dict(DEFAULT_PARAMETERS), "required_arguments": ["categories"],
                "allowed_arguments": ["categories", "conf", "max_det"],
                "parameter_constraints": {
                    "categories": "required nonempty unique list from supported_categories; known English aliases accepted; only requested categories are detected; uncached classes rejected",
                    "conf": "finite number in [0,1]; retain score > conf",
                    "max_det": "integer in [1,300]"},
                "fixed_parameters": {"imgsz": self.config["imgsz"], "head": "align", "prompt_type": "text",
                                     "support_shot": self.config["support_shot"], "seed": self.config["seed"]},
                "provided_attributes": ["category", "bbox", "center", "axis_orientation_deg", "axis_length_px"],
                "coverage_note": "OpenRSD with cached text prompts only. supported_categories is an allowlist in this integration; no online new-category encoder. Requires categories. Returns original-pixel OBB corners, axis_length_px measured from the OBB major side and an undirected 0..180 degree long axis, not head/tail heading, masks or measured area. The major side is an image-plane extent, not a guaranteed semantic fuselage length. Detection completeness/accuracy is not guaranteed."}
        return copy.deepcopy(self._capability)

    def _start(self, folder):
        if self._worker is not None:
            return
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": self.config["repo_dir"],
               "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "MPLBACKEND": "Agg",
               "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4"}
        cache = Path(__file__).resolve().parents[2] / ".cache/openrsd"
        env.update(MPLCONFIGDIR=str(cache / "matplotlib"), TORCH_HOME=str(cache / "torch"))
        self._worker = JsonLineWorker([self.config["python"], "-B", "-u", str(Path(__file__).with_name("openrsd_worker.py"))],
            self.config["repo_dir"], env, folder / "worker_stderr.log", label="OpenRSD")
        payload = {**self.config, "device": self.device, "classes": list(self.class_by_category.values())}
        save_json(folder / "worker_init_request.json", payload)
        self._runtime = self._worker.request("initialize", payload, self.config["startup_timeout_seconds"])

    def call(self, image, width, height, parameters, artifact_dir):
        started = time.monotonic()
        params = self.parameters(parameters)
        classes = [self.class_by_category[c] for c in params["categories"]]
        folder = Path(artifact_dir).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        cap = self.capabilities()
        digest = sha256(image)
        request = {"image": str(image), "image_size": {"width": width, "height": height},
                   "classes": classes, "parameters": params}
        save_json(folder / "worker_request.json", request)
        try:
            self._start(folder)
            save_json(folder / "worker_runtime.json", self._runtime)
            result = self._worker.request("infer", request, self.config["inference_timeout_seconds"])
            save_json(folder / "raw_predictions.json", result)
            if result.get("image_size") != request["image_size"] or result.get("classes") != classes:
                raise RuntimeError("OpenRSD worker image size or vocabulary differs from the request")
            if sha256(image) != digest:
                raise RuntimeError("Source image changed during OpenRSD inference")
            detections = normalize_predictions(result.get("predictions"), classes, width, height, params["conf"], params["max_det"])
        except BaseException:
            self.close()
            raise
        return {"tool": "obb_detect", "backend": "openrsd", "status": "ok", "image": str(image),
            "image_sha256": digest, "image_size": request["image_size"],
            **{k: cap[k] for k in ("model_path", "model_sha256", "model_config", "config_sha256", "support_path", "support_sha256", "entry_sha256", "vocabulary_mode")},
            "raw_names": {str(i): n for i, n in enumerate(classes)},
            "category_mapping": {str(i): c for i, c in enumerate(params["categories"])},
            "supported_categories": params["categories"], "parameters": params,
            "fixed_parameters": cap["fixed_parameters"], "score_filter": "score > conf",
            "raw_prediction_stage": "model NMS with requested score threshold and max_per_img; before adapter filtering",
            "raw_prediction_count": len(result["predictions"]["scores"]), "detections": detections,
            "raw_predictions_file": str(folder / "raw_predictions.json"),
            "raw_predictions_sha256": sha256(folder / "raw_predictions.json"),
            "worker_runtime": copy.deepcopy(self._runtime), "worker_log": str(self._worker.log_path),
            "warnings": [cap["coverage_note"]], "latency_seconds": round(time.monotonic()-started, 6)}

    def close(self):
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.close()
