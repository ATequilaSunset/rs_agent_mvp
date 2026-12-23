"""Isolated JSONL worker for the locally verified OpenRSD single-image entry."""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import random
import sys
import time
import traceback
from types import SimpleNamespace


def initialize(request):
    sys.path.insert(0, request["repo_dir"])
    import torch
    if request["device"].startswith("cuda"):
        if not torch.cuda.is_available():
            raise RuntimeError("OpenRSD CUDA device is unavailable")
        torch.cuda.set_device(request["device"])
    torch.set_num_threads(4)
    entry = Path(request["repo_dir"]) / "SimpleRun/inference_single_image.py"
    spec = importlib.util.spec_from_file_location("openrsd_single_image", entry)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    support = module.load_support(Path(request["support"]))
    if list(support) != request["classes"]:
        raise ValueError("OpenRSD support vocabulary changed since initialization")
    args = SimpleNamespace(config=Path(request["model_config"]), support=Path(request["support"]),
        checkpoint=Path(request["checkpoint"]), prompt_type="text", head="align",
        support_shot=request["support_shot"], score_thr=.3, device=request["device"])
    reset_seed(request["seed"])
    model = module.build_model(args, request["classes"])
    runtime = {"python": sys.executable, "torch": torch.__version__, "torch_cuda": torch.version.cuda,
               "device": request["device"], "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
               "cuda_current_device": torch.cuda.current_device() if request["device"].startswith("cuda") else None,
               "checkpoint_load": "strict", "annotation_loading": False,
               "sources": {n: str(__import__(n).__file__) for n in ("mmcv", "mmengine", "mmdet", "mmrotate")}}
    return {"model": model, "support": dict(model.val_support_data), "config": request, "module": module}, runtime


def reset_seed(seed):
    import numpy as np
    import torch
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def bind_request(state, classes, parameters):
    """Reset all class-dependent state and active-head thresholds per request."""
    if not isinstance(classes, list) or not classes or len(set(classes)) != len(classes) or any(c not in state["support"] for c in classes):
        raise ValueError("OpenRSD request classes must be unique cached support keys")
    model = state["model"]
    model.val_support_data = {c: state["support"][c] for c in classes}
    model.val_name2id = {c: i for i, c in enumerate(classes)}
    model.val_id2name = dict(enumerate(classes))
    model.val_support_classes = list(classes)
    model.num_val_prompts = state["config"]["support_shot"]
    for cfg in (model.test_cfg, model.bbox_head.test_cfg):
        cfg["score_thr"] = parameters["conf"]
        cfg["max_per_img"] = parameters["max_det"]
    reset_seed(state["config"]["seed"])


def infer(state, request):
    import torch
    from PIL import Image
    module = state["module"]
    with Image.open(request["image"]) as im:
        size = {"width": im.width, "height": im.height}
    if size != request["image_size"]:
        raise ValueError("OpenRSD source image size differs from request")
    bind_request(state, request["classes"], request["parameters"])
    imgsz = state["config"]["imgsz"]
    pipeline = module.Compose([
        dict(type="mmdet.LoadImageFromFile"),
        dict(type="mmdet.Resize", scale=(imgsz, imgsz), keep_ratio=True),
        dict(type="mmdet.Pad", size_divisor=32, pad_val=dict(img=(114, 114, 114))),
        dict(type="mmdet.PackDetInputs", meta_keys=("img_id", "img_path", "ori_shape", "img_shape", "scale_factor"))])
    sample = pipeline(dict(img_path=request["image"], img_id=0))
    device = state["config"]["device"]
    if device.startswith("cuda"):
        torch.cuda.synchronize(device)
    started = time.monotonic()
    with torch.inference_mode():
        prediction = state["model"].test_step(dict(inputs=[sample["inputs"]], data_samples=[sample["data_samples"]]))[0]
    if device.startswith("cuda"):
        torch.cuda.synchronize(device)
    elapsed = time.monotonic() - started
    instances = prediction.pred_instances.cpu()
    boxes = module.get_box_tensor(instances.bboxes)
    polygons = module.rbox2qbox(boxes).reshape(-1, 4, 2)
    return {"image_size": size, "classes": request["classes"], "inference_seconds": elapsed,
            "effective_support_shot": min(state["config"]["support_shot"],
                min(len(v["text_embeds"]) for v in state["model"].val_support_data.values())),
            "bbox_format": "cx,cy,w,h,angle_radians; original image pixels",
            "predictions": {"labels": instances.labels.tolist(), "scores": instances.scores.tolist(),
                            "rboxes": boxes.tolist(), "polygons": polygons.tolist()}}


def main():
    protocol = sys.stdout
    state = None
    for line in sys.stdin:
        request = {}
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                if request["action"] == "initialize" and state is None:
                    state, result = initialize(request)
                elif request["action"] == "infer" and state is not None:
                    result = infer(state, request)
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
