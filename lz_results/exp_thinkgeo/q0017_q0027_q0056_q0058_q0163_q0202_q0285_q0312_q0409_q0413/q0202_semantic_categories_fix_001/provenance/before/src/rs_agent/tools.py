"""LAE-DINO HBB, selectable OpenRSD/YOLO OBB and SAM3/YOLO segmentation."""

from __future__ import annotations

import hashlib
import copy
import math
import os
import time
import uuid
from pathlib import Path
from typing import Any

from .categories import canonical_category
from .lae_dino import DEFAULT_PARAMETERS as LAE_PARAMETERS, LaeDinoBackend, hbb_parameters


TOOL_SPECS = {
    "hbb_detect": {"backend": "lae_dino", "task": "detect", **LAE_PARAMETERS},
    "obb_detect": {"backend": "ultralytics", "filename": "yolo26x-obb.pt", "task": "obb", "imgsz": 1024},
    "segment_objects": {"backend": "ultralytics", "filename": "yolo26x-seg.pt", "task": "segment", "imgsz": 800},
}

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parameters(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "hbb_detect":
        return hbb_parameters(arguments)
    if not isinstance(arguments, dict):
        raise TypeError("Tool arguments must be a JSON object")
    allowed = {"conf", "imgsz", "max_det"}
    unknown = set(arguments) - allowed
    if unknown:
        raise ValueError(f"Unsupported arguments for {name}: {sorted(unknown)}")
    conf = arguments.get("conf", TOOL_SPECS[name].get("conf", 0.25))
    if isinstance(conf, bool) or not isinstance(conf, (float, int)):
        raise ValueError("conf must be a number in [0, 1]")
    if not math.isfinite(conf) or not 0 <= conf <= 1:
        raise ValueError("conf must be a finite number in [0, 1]")
    max_det = arguments.get("max_det", 300)
    limit = 1000
    if type(max_det) is not int or not 1 <= max_det <= limit:
        raise ValueError(f"max_det must be an integer in [1, {limit}]")
    imgsz = arguments.get("imgsz", TOOL_SPECS[name]["imgsz"])
    if type(imgsz) is not int or not 32 <= imgsz <= 2048 or imgsz % 32:
        raise ValueError("imgsz must be an integer multiple of 32 in [32, 2048]")
    return {"conf": float(conf), "imgsz": imgsz, "max_det": max_det}


def _bbox(values: Any, width: int, height: int) -> list[float]:
    box = [float(value) for value in values]
    if len(box) != 4 or not all(math.isfinite(value) for value in box):
        raise RuntimeError(f"Invalid detector bounding box: {box}")
    x1, y1, x2, y2 = box
    box = [max(0.0, min(float(width), x1)), max(0.0, min(float(height), y1)),
           max(0.0, min(float(width), x2)), max(0.0, min(float(height), y2))]
    if box[2] <= box[0] or box[3] <= box[1]:
        raise RuntimeError(f"Detector returned an empty bounding box: {box}")
    return box


class ToolRegistry:
    """Isolate non-YOLO backends; load any selected YOLO metadata on CPU."""

    def __init__(self, weights_dir: str | Path, device: str = "0", hbb: dict | None = None,
                 segmentation: dict | None = None, obb: dict | None = None) -> None:
        self.weights_dir = Path(weights_dir).expanduser().resolve()
        self.device = str(device)
        self._models: dict[str, Any] = {}
        self._capabilities: dict[str, dict[str, Any]] = {}
        self._hbb = LaeDinoBackend(hbb, device=self.device)
        self._hbb_observation = self._hbb_image = self._hbb_image_sha256 = None
        self._segmentation = None
        self._obb = None
        if obb is not None:
            from .openrsd import OpenRSDBackend
            self._obb = OpenRSDBackend(obb, device=self.device)
        if segmentation is not None:
            from .sam3_backend import Sam3Backend
            self._segmentation = Sam3Backend(segmentation, device=self.device)
        for name, spec in TOOL_SPECS.items():
            if name == "obb_detect" and self._obb is not None:
                continue
            if name == "segment_objects" and self._segmentation is not None:
                continue
            if spec["backend"] != "ultralytics":
                continue
            path = self.weights_dir / str(spec["filename"])
            if not path.is_file():
                raise FileNotFoundError(f"Required local checkpoint missing: {path}")

    def _load(self, name: str) -> Any:
        if name not in TOOL_SPECS or TOOL_SPECS[name]["backend"] != "ultralytics":
            raise ValueError(f"{name!r} is not a YOLO tool")
        if name not in self._models:
            # Disable dependency auto-install and online asset discovery before
            # importing Ultralytics. Missing packages/checkpoints must fail.
            os.environ["YOLO_AUTOINSTALL"] = "false"
            os.environ["YOLO_OFFLINE"] = "true"
            from ultralytics import YOLO

            spec = TOOL_SPECS[name]
            path = self.weights_dir / str(spec["filename"])
            if not path.is_file():
                raise FileNotFoundError(f"Required local checkpoint missing: {path}")
            model = YOLO(str(path), verbose=False)
            model.to("cpu")
            task = str(model.task)
            if task != spec["task"]:
                raise ValueError(f"{path.name}: checkpoint task {task!r}, expected {spec['task']!r}")
            names = model.names
            if isinstance(names, (list, tuple)):
                names = dict(enumerate(names))
            if not isinstance(names, dict) or not names:
                raise RuntimeError(f"Checkpoint has no usable class-name table: {path}")
            raw_names = {str(int(key)): str(value) for key, value in names.items()}
            mapped = {key: canonical_category(value) for key, value in raw_names.items()}
            self._capabilities[name] = {
                "backend": "ultralytics",
                "task": task,
                "model_path": str(path),
                "model_sha256": _sha256(path),
                "raw_names": raw_names,
                "supported_categories": sorted({value for value in mapped.values()
                                                  if not value.startswith("unmapped:")}),
                "category_mapping": mapped,
                "unmapped_raw_categories": sorted({value for value in raw_names.values()
                                                    if canonical_category(value).startswith("unmapped:")}),
                "parameters": {"conf": 0.25, "imgsz": spec["imgsz"], "max_det": 300},
                "allowed_arguments": ["conf", "imgsz", "max_det"],
                "parameter_constraints": {"conf": "finite number in [0,1]", "imgsz": "multiple of 32 in [32,2048]",
                                          "max_det": "integer in [1,1000]"},
            }
            self._models[name] = model
        return self._models[name]

    def capabilities(self) -> dict[str, dict[str, Any]]:
        """Report the selected backends' actual category and parameter contracts."""
        import copy

        for name in TOOL_SPECS:
            if name == "hbb_detect":
                self._capabilities[name] = self._hbb.capabilities()
            elif name == "obb_detect" and self._obb is not None:
                self._capabilities[name] = self._obb.capabilities()
            elif name == "segment_objects" and self._segmentation is not None:
                self._capabilities[name] = self._segmentation.capabilities()
            else:
                self._load(name)
        return copy.deepcopy(self._capabilities)

    def close(self):
        self._hbb_observation = self._hbb_image = self._hbb_image_sha256 = None
        try:
            self._hbb.close()
        finally:
            try:
                if self._segmentation is not None:
                    self._segmentation.close()
            finally:
                if self._obb is not None:
                    self._obb.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def call(self, name: str, image_path: str, arguments: dict[str, Any],
             artifact_dir: str | Path) -> dict[str, Any]:
        """Run one real prediction. Errors propagate to the agent's trace layer."""
        if name not in TOOL_SPECS:
            raise ValueError(f"Unknown tool {name!r}; allowed: {list(TOOL_SPECS)}")
        if name == "hbb_detect":
            # A new HBB attempt invalidates older guidance even if it fails.
            self._hbb_observation = self._hbb_image = self._hbb_image_sha256 = None
        sam3 = name == "segment_objects" and self._segmentation is not None
        openrsd = name == "obb_detect" and self._obb is not None
        params = (self._obb.parameters(arguments) if openrsd else
                  None if sam3 else _parameters(name, arguments))
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise FileNotFoundError(f"Input image missing: {image}")
        from PIL import Image

        with Image.open(image) as opened:
            width, height = opened.size
        if width <= 0 or height <= 0:
            raise ValueError(f"Invalid image dimensions: {width} x {height}")
        if openrsd:
            return self._obb.call(image, width, height, params, artifact_dir)
        if name == "hbb_detect":
            digest = _sha256(image)
            observation = self._hbb.call(image, width, height, params, artifact_dir)
            if observation.get("status") == "ok":
                if _sha256(image) != digest:
                    raise RuntimeError("Source image changed during HBB inference; discard its guidance")
                self._hbb_observation = copy.deepcopy(observation)
                self._hbb_image, self._hbb_image_sha256 = image, digest
            return observation
        if sam3:
            from .sam3_backend import resolve_sam3_arguments
            if self._hbb_observation is None or self._hbb_image != image:
                raise ValueError("segment_objects requires a preceding successful hbb_detect call on the same image")
            if _sha256(image) != self._hbb_image_sha256:
                raise ValueError("Source image changed after hbb_detect; run HBB again before segmentation")
            params = self._segmentation.parameters(resolve_sam3_arguments(arguments, [self._hbb_observation]))
            observation = self._segmentation.call(image, width, height, params, artifact_dir)
            observation["hbb_guidance"] = {"source_tool": "hbb_detect", "image": str(image),
                "image_sha256": self._hbb_image_sha256,
                "model_sha256": self._hbb_observation.get("model_sha256"),
                "source_ids": [box["source_id"] for box in params["box_prompts"]]}
            return observation
        import numpy as np
        started = time.perf_counter()
        model = self._load(name)
        capability = self._capabilities[name]
        predict_args = dict(source=str(image), device=self.device, verbose=False,
                            save=False, save_txt=False, save_conf=False,
                            show=False, stream=False, classes=None, batch=1, **params)
        if name == "segment_objects":
            predict_args["retina_masks"] = True
        results = model.predict(**predict_args)
        if len(results) != 1:
            raise RuntimeError(f"Expected one image result, received {len(results)}")
        result = results[0]
        if tuple(result.orig_shape) != (height, width):
            raise RuntimeError(f"Prediction shape {result.orig_shape} differs from source {(height, width)}")
        predictions = result.obb if name == "obb_detect" else result.boxes
        detections: list[dict[str, Any]] = []
        warnings = ["Checkpoint class coverage is limited; an unsupported category is unknown, not absent."]
        if name == "obb_detect":
            warnings.append("OBB orientation is an undirected long-axis angle, not head/tail or semantic heading.")
        if name == "segment_objects":
            warnings.append("Mask overlap or containment does not establish semantic inside relationships.")
        if predictions is not None and len(predictions):
            boxes = predictions.xyxy.detach().cpu().numpy()
            class_ids = predictions.cls.detach().cpu().numpy()
            confidences = predictions.conf.detach().cpu().numpy()
            corners = predictions.xyxyxyxy.detach().cpu().numpy() if name == "obb_detect" else None
            masks = None
            if name == "segment_objects":
                if result.masks is None or len(result.masks.data) != len(predictions):
                    raise RuntimeError("Segmentation boxes and instance masks are missing or misaligned")
                mask_tensor = result.masks.data
                if tuple(mask_tensor.shape[-2:]) != (height, width):
                    from ultralytics.utils.ops import scale_masks
                    mask_tensor = scale_masks(mask_tensor.unsqueeze(0).float(), (height, width))[0]
                    warnings.append("Masks were unletterboxed and rescaled to the original image dimensions.")
                masks = mask_tensor.detach().cpu().numpy() > 0.5
                if tuple(masks.shape[1:]) != (height, width):
                    raise RuntimeError("Segmentation masks could not be restored to source-image dimensions")
            artifact_path = Path(artifact_dir).expanduser().resolve()
            if masks is not None:
                # Preserve earlier observations if a tool is called again with
                # the same artifact directory during a planning trajectory.
                artifact_path = artifact_path / name / uuid.uuid4().hex
                artifact_path.mkdir(parents=True, exist_ok=True)
            for index, (box, class_id, confidence) in enumerate(zip(boxes, class_ids, confidences)):
                raw_class_id = int(class_id)
                raw_class_name = capability["raw_names"].get(str(raw_class_id))
                if raw_class_name is None:
                    raise RuntimeError(f"Class ID {raw_class_id} not present in checkpoint names")
                confidence = float(confidence)
                if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                    raise RuntimeError(f"Invalid prediction confidence: {confidence}")
                detection = {
                    "source_id": f"{name}:{index}",
                    "raw_class_id": raw_class_id,
                    "raw_class_name": raw_class_name,
                    "category": canonical_category(raw_class_name),
                    "bbox": _bbox(box, width, height),
                    "confidence": confidence,
                }
                if corners is not None:
                    quad = np.asarray(corners[index], dtype=float)
                    if quad.shape != (4, 2) or not np.isfinite(quad).all():
                        raise RuntimeError("Invalid oriented-box corners")
                    edges = np.roll(quad, -1, axis=0) - quad
                    lengths = np.linalg.norm(edges, axis=1)
                    edge = edges[int(np.argmax(lengths))]
                    if float(np.max(lengths)) <= 0:
                        raise RuntimeError("Degenerate oriented box")
                    detection["obb_corners"] = quad.tolist()
                    detection["axis_orientation_deg"] = float(math.degrees(math.atan2(edge[1], edge[0])) % 180)
                    detection["axis_length_px"] = float(np.max(lengths))
                    detection["minor_axis_length_px"] = float(np.min(lengths))
                    detection["axis_orientation_ambiguous"] = bool(np.min(lengths) / np.max(lengths) > 0.95)
                if masks is not None:
                    import cv2

                    mask = masks[index].astype(np.uint8)
                    mask_path = artifact_path / f"{name}_{index:04d}_mask.npz"
                    np.savez_compressed(mask_path, mask=mask)
                    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    detection["mask_path"] = str(mask_path)
                    detection["mask_area_px"] = int(mask.sum())
                    detection["contours"] = [contour.reshape(-1, 2).astype(float).tolist()
                                             for contour in contours if len(contour)]
                detections.append(detection)
        if any(detection["category"].startswith("unmapped:") for detection in detections):
            warnings.append("Unmapped detector classes are retained with their original class names.")
        broad = sorted({detection["raw_class_name"] for detection in detections
                        if detection["category"] == "vehicle" and detection["raw_class_name"] != "vehicle"})
        if broad:
            warnings.append(f"Broad category mapping to vehicle combines {broad}; original labels remain available.")
        return {
            "tool": name,
            "backend": "ultralytics",
            "status": "ok",
            "image_size": {"width": width, "height": height},
            "model_path": capability["model_path"],
            "model_sha256": capability["model_sha256"],
            "raw_names": dict(capability["raw_names"]),
            "supported_categories": list(capability["supported_categories"]),
            "parameters": params,
            "detections": detections,
            "warnings": warnings,
            "latency_seconds": float(time.perf_counter() - started),
        }
