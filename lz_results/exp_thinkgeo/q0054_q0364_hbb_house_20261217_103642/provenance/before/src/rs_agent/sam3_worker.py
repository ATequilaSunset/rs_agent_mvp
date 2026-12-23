"""Native SAM3 in its own interpreter; stdout is JSONL, model logs use stderr."""
import contextlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import traceback


UNUSED_INTERACTIVE_NECK_PREFIX = "backbone.vision_backbone.sam2_convs."


def load_detector_weights(model, checkpoint):
    """Strictly load the active text detector, auditing the unused SAM2 neck.

    Full native checkpoints may also contain the optional interactive neck.
    Exclude its keys only when absent from this model; every active parameter,
    buffer, tensor shape and unexpected key outside that prefix remains strict.
    """
    if getattr(model, "inst_interactive_predictor", None) is not None:
        raise RuntimeError("Text-detector loading requires instance interactivity to be disabled")
    if "model" in checkpoint and isinstance(checkpoint["model"], dict):
        checkpoint = checkpoint["model"]
    detector = {key[len("detector."):]: value for key, value in checkpoint.items() if key.startswith("detector.")}
    if not detector:
        raise RuntimeError("Native SAM3 checkpoint contains no detector weights")
    active_keys = set(model.state_dict())
    ignored = sorted(key for key in detector
                     if key.startswith(UNUSED_INTERACTIVE_NECK_PREFIX) and key not in active_keys)
    ignored_set = set(ignored)
    active = {key: value for key, value in detector.items() if key not in ignored_set}
    result = model.load_state_dict(active, strict=True)
    return {"policy": "strict_active_detector_with_audited_unused_interactive_neck",
            "allowed_unused_prefix": UNUSED_INTERACTIVE_NECK_PREFIX,
            "detector_key_count": len(detector), "loaded_key_count": len(active),
            "ignored_key_count": len(ignored), "ignored_unused_keys": ignored,
            "missing_keys": list(result.missing_keys), "unexpected_keys": list(result.unexpected_keys)}


def initialize(request):
    import torch

    device = request["device"]
    if device.startswith("cuda"):
        if not torch.cuda.is_available():
            raise RuntimeError("SAM3 CUDA device is unavailable")
        # SAM3 constructs unregistered coordinate caches on device="cuda".
        # Bind the worker before construction: model.to() cannot move them.
        torch.cuda.set_device(device)

    import sam3
    from sam3.model_builder import build_sam3_image_model
    from sam3.model.sam3_image_processor import Sam3Processor

    torch.set_num_threads(4)
    torch.manual_seed(request["seed"])
    model = build_sam3_image_model(bpe_path=request["bpe_path"], device="cpu", load_from_HF=False,
                                  enable_inst_interactivity=False, compile=False)
    checkpoint = torch.load(request["checkpoint"], map_location="cpu", weights_only=True, mmap=True)
    checkpoint_audit = load_detector_weights(model, checkpoint)
    del checkpoint
    model.to(device).eval()
    processor = Sam3Processor(model, resolution=request["resolution"], device=device,
                              confidence_threshold=request["confidence_threshold"])
    runtime = {"python": sys.executable, "python_version": sys.version.split()[0],
               "sam3_source": str(Path(sam3.__file__).resolve()), "sam3_version": getattr(sam3, "__version__", None),
               "packages": {name: importlib.metadata.version(name) for name in ("torch", "torchvision", "numpy", "Pillow")},
               "device": device, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
               "cuda_current_device": torch.cuda.current_device() if device.startswith("cuda") else None,
               "checkpoint_load": "strict", "checkpoint_audit": checkpoint_audit,
               "precision": "float32", "seed": request["seed"],
               "confidence_threshold": request["confidence_threshold"], "mask_threshold": request["mask_threshold"],
               "resolution": request["resolution"], "annotation_loading": False}
    return processor, request["mask_threshold"], runtime


def ground_with_prompts(processor, prompt, state):
    """Combine category text and all positive boxes before one grounding pass.

    This follows Sam3Processor.set_text_prompt/add_geometric_prompt, preparing
    their state together to avoid intermediate text-only or one-box predictions.
    """
    boxes = prompt.get("boxes", [])
    if not boxes:
        return processor.set_text_prompt(prompt["text"], state)
    import torch

    text_outputs = processor.model.backbone.forward_text([prompt["text"]], device=processor.device)
    state["backbone_out"].update(text_outputs)
    geometry = processor.model._get_dummy_prompt()
    coordinates = torch.tensor([box["cxcywh_normalized"] for box in boxes],
                               device=processor.device, dtype=torch.float32).unsqueeze(1)
    labels = torch.ones((len(boxes), 1), device=processor.device, dtype=torch.bool)
    geometry.append_boxes(coordinates, labels)
    state["geometric_prompt"] = geometry
    return processor._forward_grounding(state)


def infer(processor, mask_threshold, request):
    if (not isinstance(request.get("prompts"), list) or not request["prompts"]
            or any(not p.get("boxes") for p in request["prompts"])):
        raise ValueError("SAM3 inference requires text and HBB box guidance for every category")
    import numpy as np
    import torch
    from PIL import Image

    with Image.open(request["image"]) as opened:
        image = opened.convert("RGB")
    width, height = image.size
    if request["image_size"] != {"width": width, "height": height}:
        raise ValueError("SAM3 source image dimensions disagree with the request")
    folder = Path(request["artifact_dir"]).resolve() / "masks"
    folder.mkdir(parents=True, exist_ok=False)
    detections, summaries = [], []
    with torch.inference_mode():
        state = processor.set_image(image)
        for prompt_index, prompt in enumerate(request["prompts"]):
            processor.reset_all_prompts(state)
            result = ground_with_prompts(processor, prompt, state)
            probabilities = result["masks_logits"].detach().float().cpu().numpy()
            scores = result["scores"].detach().float().cpu().numpy().reshape(-1)
            model_boxes = result["boxes"].detach().float().cpu().numpy()
            if probabilities.ndim != 4 or probabilities.shape != (len(scores), 1, height, width):
                raise RuntimeError("SAM3 mask probabilities were not restored to original-image dimensions")
            if not np.isfinite(probabilities).all() or np.any((probabilities < 0) | (probabilities > 1)):
                raise RuntimeError("SAM3 returned invalid mask probabilities")
            summaries.append({"category": prompt["category"], "text": prompt["text"],
                              "positive_box_count": len(prompt.get("boxes", [])),
                              "scores": scores.tolist(), "model_boxes": model_boxes.tolist()})
            for index, (probability, score) in enumerate(zip(probabilities[:, 0], scores)):
                mask = (probability > mask_threshold).astype(np.uint8)
                ys, xs = np.nonzero(mask)
                if not len(xs):
                    raise RuntimeError("SAM3 returned a retained instance with an empty binary mask")
                path = folder / f"category_{prompt_index:02d}_instance_{index:04d}.npz"
                np.savez_compressed(path, mask=mask)
                Image.fromarray(mask * 255, mode="L").save(path.with_suffix(".png"))
                detections.append({"source_id": f"segment_objects:{prompt_index}:{index}",
                                   "raw_class_id": prompt_index, "raw_class_name": prompt["text"],
                                   "category": prompt["category"], "confidence": float(score),
                                   "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                                   "model_bbox": model_boxes[index].tolist(),
                                   "mask_path": str(path), "mask_area_px": int(mask.sum())})
    return {"image_size": {"width": width, "height": height}, "prompts": request["prompts"],
            "detections": detections, "category_predictions": summaries}


def main():
    protocol = sys.stdout
    processor = None
    threshold = None
    for line in sys.stdin:
        request = {}
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                if request["action"] == "initialize" and processor is None:
                    processor, threshold, result = initialize(request)
                elif request["action"] == "infer" and processor is not None:
                    result = infer(processor, threshold, request)
                else:
                    raise ValueError("Expected one initialize followed by infer requests")
            response = {"id": request["id"], "status": "ok", "result": result}
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            response = {"id": request.get("id"), "status": "error", "error": f"{type(error).__name__}: {error}"}
        protocol.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
        protocol.flush()


if __name__ == "__main__":
    main()
