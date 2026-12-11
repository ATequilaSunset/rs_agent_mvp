"""Standalone LAE worker. Keep this file compatible with the LAE Python 3.8 env."""
import contextlib
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import traceback


def initialize(request):
    import torch
    import mmdet
    from mmengine.config import Config
    from mmdet.apis import DetInferencer
    from mmdet.utils import get_test_pipeline_cfg

    source_root = Path(request["repo_dir"]).resolve() / "mmdetection_lae"
    if source_root not in Path(mmdet.__file__).resolve().parents:
        raise RuntimeError("Imported MMDetection is not the configured LAE-DINO fork")
    torch.set_num_threads(4)
    torch.manual_seed(0)
    config = Config.fromfile(request["model_config"])
    config.model.language_model.name = request["bert_dir"]
    config.lang_model_name = request["bert_dir"]
    config.load_from = None
    config.model.test_cfg.max_per_img = 300
    config.model.test_cfg.chunked_size = -1
    inferencer = DetInferencer(model=config, weights=request["checkpoint"], device=request["device"],
                              palette="random", show_progress=False)
    inferencer.model.dataset_meta["classes"] = tuple(request["classes"])
    inferencer.visualizer.dataset_meta = {"classes": tuple(request["classes"]), "palette": "random"}
    pipeline = get_test_pipeline_cfg(config)
    if any(type(step).__name__ == "LoadAnnotations" for step in inferencer.pipeline.transforms):
        raise RuntimeError("Inference pipeline must not load annotations")
    packages = {}
    for name in ("torch", "torchvision", "transformers", "numpy", "mmdet", "mmcv", "mmengine"):
        packages[name] = importlib.metadata.version(name)
    runtime = {"python": sys.executable, "python_version": sys.version.split()[0], "packages": packages,
               "mmdet_source": mmdet.__file__, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
               "device": request["device"], "seed": 0, "model_type": type(inferencer.model).__name__,
               "resolved_config_sha256": hashlib.sha256(config.pretty_text.encode("utf-8")).hexdigest(),
               "resize_transforms": [dict(step) for step in pipeline if "Resize" in step["type"]],
               "annotation_loading": False}
    return inferencer, list(request["classes"]), runtime


def infer(inferencer, classes, request):
    # The model stays resident; label IDs are local to each infer request.
    import re
    classes = request.get("classes")
    if (not isinstance(classes, list) or not 1 <= len(classes) <= 64
            or any(not isinstance(name, str) or not 1 <= len(name) <= 80
                   or re.fullmatch(r"[A-Za-z][A-Za-z0-9 _'-]*", name) is None for name in classes)
            or len(set(classes)) != len(classes)):
        raise ValueError("infer requires explicit unique English classes for this request")
    text = " . ".join(classes) + " ."
    language = inferencer.model.language_model
    tokens = language.tokenizer(text, truncation=False)["input_ids"]
    if len(tokens) > language.max_tokens:
        raise ValueError("Requested vocabulary exceeds the model text-token budget; use fewer categories")
    inferencer.model.dataset_meta["classes"] = tuple(classes)
    inferencer.visualizer.dataset_meta = {"classes": tuple(classes), "palette": "random"}
    from PIL import Image
    with Image.open(request["image"]) as image:
        width, height = image.size
    result = inferencer(request["image"], texts=text, custom_entities=True,
                        no_save_pred=True, no_save_vis=True, return_vis=False,
                        print_result=False, out_dir="")
    predictions = result["predictions"]
    if len(predictions) != 1:
        raise RuntimeError("LAE-DINO expected exactly one image prediction")
    return {"image_size": {"width": width, "height": height}, "classes": classes,
            "predictions": predictions[0]}


def main():
    # All third-party Python output, including checkpoint metadata printed by
    # this local fork, goes to stderr. Stdout contains JSON protocol frames only.
    protocol = sys.stdout
    model, classes = None, None
    for line in sys.stdin:
        request = {}
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                if request["action"] == "initialize":
                    if model is not None:
                        raise RuntimeError("Worker is already initialized")
                    model, classes, result = initialize(request)
                elif request["action"] == "infer" and model is not None:
                    result = infer(model, classes, request)
                else:
                    raise ValueError("Expected initialize followed by infer")
            response = {"id": request["id"], "status": "ok", "result": result}
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            response = {"id": request.get("id"), "status": "error", "error": "%s: %s" % (type(error).__name__, error)}
        protocol.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
        protocol.flush()


if __name__ == "__main__":
    main()
