"""HBB-guided SAM3 adapter with globally fixed segmentation parameters."""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import time

from .lae_dino import JsonLineWorker, hbb_vocabulary
from .trace import save_json, sha256


SAM3_PLANNER_CONTRACT = "categories_only_v1"


def sam3_categories(categories):
    """Use the HBB canonical names at every segmentation boundary."""
    canonical = list(hbb_vocabulary(categories)["category_mapping"].values())
    if len(set(canonical)) != len(canonical):
        raise ValueError("SAM3 categories must be unique after canonicalization")
    return canonical


def latest_hbb_observation(observations):
    """A failed/empty new HBB result must never fall back to older boxes."""
    latest = next((o for o in reversed(observations) if o.get("tool") == "hbb_detect"), None)
    if latest is None or latest.get("status") != "ok":
        raise ValueError("segment_objects requires a preceding successful hbb_detect call on the same image")
    return latest


def validate_box_prompt_sources(boxes, observations, categories=None):
    """Require every matching HBB candidate, with unchanged IDs and coordinates."""
    latest = latest_hbb_observation(observations)
    if not isinstance(boxes, list) or not boxes:
        raise ValueError("Box guidance requires a nonempty list of real HBB detections")
    detections = {d["source_id"]: d for d in latest["detections"]}
    seen = set()
    for box in boxes:
        if (not isinstance(box, dict) or set(box) != {"category", "bbox", "source_tool", "source_id"}
                or not isinstance(box["source_id"], str) or box["source_id"] in seen):
            raise ValueError("Box guidance must identify unique real HBB detections")
        seen.add(box["source_id"])
        coords = box["bbox"]
        if (not isinstance(coords, list) or len(coords) != 4
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in coords)):
            raise ValueError("Box guidance requires finite original-image coordinates")
        source = detections.get(box.get("source_id"))
        if (source is None or box.get("source_tool") != "hbb_detect"
                or box.get("category") != source["category"] or box.get("bbox") != source["bbox"]):
            raise ValueError("Box guidance does not match its saved HBB category and coordinates")
    requested = set(categories) if categories is not None else {b["category"] for b in boxes}
    expected = {identifier for identifier, d in detections.items() if d["category"] in requested}
    if seen != expected or {b["category"] for b in boxes} != requested:
        raise ValueError("Box guidance must include all HBB detections for every requested category; no subsets or top-k")


def resolve_sam3_arguments(arguments, observations):
    """Bind categories and strictly validate any execution-side explicit boxes."""
    if (not isinstance(arguments, dict) or set(arguments) - {"categories", "box_prompts"}
            or not isinstance(arguments.get("categories"), list) or not arguments["categories"]
            or any(not isinstance(c, str) or not c for c in arguments["categories"])
            or len(set(arguments["categories"])) != len(arguments["categories"])):
        raise ValueError("SAM3 requires unique categories; only categories and box_prompts are accepted")
    latest = latest_hbb_observation(observations)
    categories = sam3_categories(arguments["categories"])
    boxes = [{"category": d["category"], "bbox": copy.deepcopy(d["bbox"]),
              "source_tool": "hbb_detect", "source_id": d["source_id"]}
             for d in latest["detections"] if d["category"] in categories]
    missing = set(categories) - {b["category"] for b in boxes}
    if missing:
        raise ValueError(f"HBB has no boxes for requested categories: {sorted(missing)}; segmentation cannot start")
    validate_box_prompt_sources(arguments.get("box_prompts", boxes), [latest], categories)
    return {"categories": list(categories), "box_prompts": boxes}


def resolve_planner_sam3_arguments(arguments, observations):
    """Use only Planner category choices; never trust Planner-generated boxes.

    A redundant box_prompts field is tolerated but wholly discarded at this
    boundary. Other argument overrides still fail. The execution-side resolver
    and registry retain exact source/coordinate/completeness validation.
    """
    if not isinstance(arguments, dict) or set(arguments) - {"categories", "box_prompts"}:
        raise ValueError("SAM3 Planner accepts only categories")
    return resolve_sam3_arguments({"categories": arguments.get("categories")}, observations)


class Sam3Backend:
    def __init__(self, config, device="0"):
        if not isinstance(config, dict) or config.get("backend") != "sam3":
            raise ValueError("segmentation.backend must be sam3")
        if config.get("requires_hbb", True) is not True:
            raise ValueError("SAM3 requires_hbb must be true; standalone segmentation is not supported")
        self.config = copy.deepcopy(config)
        for key in ("python", "checkpoint", "bpe_path", "vocabulary_file"):
            value = config.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"segmentation.{key} must be a local file path")
            path = Path(value).expanduser().resolve(strict=True)
            if not path.is_file():
                raise ValueError(f"segmentation.{key} must be a file")
            self.config[key] = str(path)
        for name in ("confidence_threshold", "mask_threshold"):
            value = config.get(name, .5)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value < 1:
                raise ValueError(f"segmentation.{name} must be in (0,1)")
            self.config[name] = float(value)
        for name, default in (("resolution", 1008), ("seed", 0)):
            value = config.get(name, default)
            if type(value) is not int or value < (1 if name == "resolution" else 0):
                raise ValueError(f"Invalid segmentation.{name}")
            self.config[name] = value
        for name in ("startup_timeout_seconds", "inference_timeout_seconds"):
            value = config.get(name, 180)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"segmentation.{name} must be positive and finite")
            self.config[name] = value
        vocabulary = json.loads(Path(self.config["vocabulary_file"]).read_text())
        prompts = vocabulary.get("category_prompts")
        if (not isinstance(prompts, dict) or not prompts
                or any(not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
                       for k, v in prompts.items())
                or not isinstance(vocabulary.get("version"), str) or not vocabulary["version"]):
            raise ValueError("SAM3 vocabulary requires a version and category_prompts mapping")
        self.prompts = prompts
        self.vocabulary_version = vocabulary["version"]
        self.device = f"cuda:{device}" if str(device).isdigit() else str(device)
        self._capability = self._worker = self._runtime = None

    def parameters(self, arguments):
        if (not isinstance(arguments, dict) or not {"categories", "box_prompts"}.issubset(arguments)
                or set(arguments) - {"categories", "box_prompts"}):
            raise ValueError("SAM3 execution requires categories and HBB box_prompts; use hbb_detect first. Thresholds, resolution and model paths are globally fixed")
        categories = sam3_categories(arguments["categories"])
        result = {"categories": list(categories)}
        if "box_prompts" in arguments:
            boxes = arguments["box_prompts"]
            if not isinstance(boxes, list) or not boxes:
                raise ValueError("box_prompts must be a nonempty list when supplied")
            seen = set()
            for box in boxes:
                if not isinstance(box, dict) or set(box) != {"category", "bbox", "source_tool", "source_id"}:
                    raise ValueError("Each box prompt needs category/bbox/source_tool/source_id")
                if box["category"] not in categories or box["source_tool"] != "hbb_detect":
                    raise ValueError("Box prompts must refer to requested categories from hbb_detect")
                identifier = box["source_id"]
                if not isinstance(identifier, str) or not identifier or identifier in seen:
                    raise ValueError("Box prompt source IDs must be nonempty and unique")
                seen.add(identifier)
                coords = box["bbox"]
                if (not isinstance(coords, list) or len(coords) != 4
                        or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in coords)
                        or not (0 <= coords[0] < coords[2] and 0 <= coords[1] < coords[3])):
                    raise ValueError("Box prompts require finite positive-area xyxy coordinates")
            result["box_prompts"] = copy.deepcopy(boxes)
        if set(categories) != {box["category"] for box in result["box_prompts"]}:
            raise ValueError("Every requested SAM3 category requires HBB box guidance")
        return result

    def build_prompts(self, parameters, width, height):
        parameters = self.parameters(parameters)
        # The configured vocabulary supplies preferred text for known aliases;
        # novel HBB categories are grounded by their noun phrase and real boxes.
        prompts = [{"category": category, "text": self.prompts.get(category, category.replace("_", " "))}
                   for category in parameters["categories"]]
        for box in parameters.get("box_prompts", []):
            x1, y1, x2, y2 = box["bbox"]
            if x2 > width or y2 > height:
                raise ValueError("Box prompt lies outside the original image")
            target = next(p for p in prompts if p["category"] == box["category"])
            target.setdefault("boxes", []).append({**copy.deepcopy(box), "positive": True,
                "cxcywh_normalized": [(x1 + x2) / (2 * width), (y1 + y2) / (2 * height),
                                       (x2 - x1) / width, (y2 - y1) / height]})
        return prompts

    def capabilities(self):
        if self._capability is None:
            self._capability = {
                "backend": "sam3", "task": "segment", "model_path": self.config["checkpoint"],
                "model_sha256": sha256(self.config["checkpoint"]), "python": self.config["python"],
                "bpe_path": self.config["bpe_path"], "bpe_sha256": sha256(self.config["bpe_path"]),
                "vocabulary_mode": "category_text_prompts", "open_vocabulary": True,
                "vocabulary_version": self.vocabulary_version,
                "vocabulary_file": self.config["vocabulary_file"],
                "vocabulary_sha256": sha256(self.config["vocabulary_file"]),
                "category_prompts": self.prompts, "supported_categories": sorted(self.prompts),
                "allowed_arguments": ["categories"], "parameters": {},
                "requires_tools": ["hbb_detect"], "required_arguments": ["categories"],
                "execution_required_arguments": ["categories", "box_prompts"],
                "box_prompt_binding": "executor alone binds all matching detections from the latest successful HBB call on the same unchanged image with full-precision coordinates; do not supply box_prompts",
                "fixed_parameters": {key: self.config[key] for key in
                                     ("confidence_threshold", "mask_threshold", "resolution", "seed")},
                "parameter_constraints": {"categories": "unique English category names, including novel HBB categories; aliases are canonicalized; all matching HBB instances required; no spatial/ranking prompts; no text-only fallback"},
                "resize_policy": "SAM3 internal square resize; probabilities restored to original dimensions before binarization",
                "coverage_note": "Open-vocabulary HBB-guided segmentation. supported_categories lists known aliases, not an allowlist. Novel categories use their canonical noun phrase and all matching real HBB boxes. Correct and complete segmentation is not certified.",
            }
        return copy.deepcopy(self._capability)

    def _start(self, artifact_dir):
        if self._worker is not None:
            return
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
        env["TORCH_HOME"] = str(Path(__file__).resolve().parents[2] / ".cache/sam3/torch")
        env["TORCHINDUCTOR_CACHE_DIR"] = str(Path(__file__).resolve().parents[2] / ".cache/sam3/inductor")
        env["TRITON_CACHE_DIR"] = str(Path(__file__).resolve().parents[2] / ".cache/sam3/triton")
        self._worker = JsonLineWorker([self.config["python"], "-u", str(Path(__file__).with_name("sam3_worker.py"))],
                                      str(Path(__file__).resolve().parents[2]), env, artifact_dir / "worker_stderr.log",
                                      label="SAM3")
        payload = {key: self.config[key] for key in ("checkpoint", "bpe_path", "confidence_threshold",
                                                    "mask_threshold", "resolution", "seed")}
        payload["device"] = self.device
        save_json(artifact_dir / "worker_init_request.json", payload)
        try:
            self._runtime = self._worker.request("initialize", payload, self.config["startup_timeout_seconds"])
            save_json(artifact_dir / "worker_runtime.json", self._runtime)
        except BaseException:
            self.close()
            raise

    def call(self, image, width, height, parameters, artifact_dir):
        started = time.monotonic()
        parameters = self.parameters(parameters)
        artifact_dir = Path(artifact_dir).resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        cap = self.capabilities()
        prompts = self.build_prompts(parameters, width, height)
        request = {"image": str(image), "prompts": prompts, "artifact_dir": str(artifact_dir),
                   "image_size": {"width": width, "height": height}}
        save_json(artifact_dir / "worker_request.json", request)
        try:
            self._start(artifact_dir)
            raw = self._worker.request("infer", request, self.config["inference_timeout_seconds"])
            save_json(artifact_dir / "raw_predictions.json", raw)
            if raw.get("image_size") != request["image_size"] or raw.get("prompts") != prompts:
                raise RuntimeError("SAM3 worker image size or category prompts disagree with the request")
            detections = raw.get("detections")
            if not isinstance(detections, list):
                raise RuntimeError("SAM3 worker detections must be a list")
            from .spatial_graph import mask_geometry
            seen = set()
            for detection in detections:
                if not isinstance(detection, dict) or detection.get("category") not in parameters["categories"]:
                    raise RuntimeError("SAM3 returned an unrequested category")
                identifier = detection.get("source_id")
                score = detection.get("confidence")
                if (not isinstance(identifier, str) or identifier in seen or not identifier
                        or isinstance(score, bool) or not isinstance(score, (int, float))
                        or not math.isfinite(score) or not self.config["confidence_threshold"] < score <= 1):
                    raise RuntimeError("SAM3 returned an invalid source ID or confidence")
                seen.add(identifier)
                path = Path(detection.get("mask_path", "")).resolve()
                if not path.is_relative_to(artifact_dir) or not path.is_file():
                    raise RuntimeError("SAM3 mask must be an artifact of the current tool call")
                box, _ = mask_geometry(detection, request["image_size"])
                if box != detection.get("bbox"):
                    raise RuntimeError("SAM3 bbox disagrees with its saved binary mask")
        except BaseException:
            self.close()
            raise
        return {"tool": "segment_objects", "backend": "sam3", "status": "ok", "image_size": request["image_size"],
                **{key: cap[key] for key in ("model_path", "model_sha256", "supported_categories", "vocabulary_mode",
                                            "vocabulary_version", "vocabulary_sha256", "fixed_parameters", "bpe_sha256")},
                "parameters": parameters, "prompts": prompts, "detections": detections,
                "worker_runtime": copy.deepcopy(self._runtime),
                "worker_log": str(self._worker.log_path),
                "raw_predictions_file": str(artifact_dir / "raw_predictions.json"),
                "warnings": ["Category-prompt coverage does not certify instance correctness or completeness."],
                "latency_seconds": round(time.monotonic() - started, 6)}

    def close(self):
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.close()
