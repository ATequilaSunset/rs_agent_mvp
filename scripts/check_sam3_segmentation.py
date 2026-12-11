"""Run HBB then configured SAM3 on one image and save masks/graph/overlay.

This is a tool-only acceptance check. Categories are supplied by the caller;
no Planner/downstream LLM is called, and no ground-truth files are read.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import traceback

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from rs_agent.cli import ROOT, load_config, tool_registry
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from rs_agent.trace import save_json, sha256


def visualize(image_path, graph, output):
    import numpy as np

    with Image.open(image_path) as source:
        picture = source.convert("RGB")
    colors = [(255, 70, 55), (0, 210, 230), (255, 195, 35), (170, 90, 255)]
    labels = []
    for index, node in enumerate(graph["E"]):
        with np.load(node["attributes"]["mask_path"], allow_pickle=False) as artifact:
            mask = Image.fromarray(artifact["mask"].astype("uint8") * 255)
        color = colors[index % len(colors)]
        layer = Image.new("RGB", picture.size, color)
        picture = Image.composite(layer, picture, mask.point(lambda value: 100 if value else 0))
        border = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
        picture = Image.composite(layer, picture, border)
        text = f"{node['id']}  area={node['attributes']['area_px2']} px2  score={node['attributes']['confidence']:.3f}"
        labels.append((node["bbox"], color, text))
    draw = ImageDraw.Draw(picture)
    font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    font = ImageFont.truetype(str(font_path), 15) if font_path.is_file() else ImageFont.load_default()
    for box, color, text in labels:
        x = int(box[0])
        y = max(0, int(box[1]) - 25)
        text_box = draw.textbbox((0, 0), text, font=font)
        width, height = text_box[2] - text_box[0], text_box[3] - text_box[1]
        x = max(0, min(x, picture.width - width - 8))
        draw.rectangle((x, y, x + width + 8, y + height + 8), fill=(15, 20, 25))
        draw.text((x + 4, y + 2), text, font=font, fill=color)
    picture.save(output, quality=95, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--categories", nargs="+", default=["storagetank"])
    parser.add_argument("--config", type=Path, default=ROOT / "configs/spatial_v2.yaml")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError("Refuse to overwrite a nonempty output directory: " + str(output))
    output.mkdir(parents=True, exist_ok=True)

    def progress(stage, **details):
        value = {"stage": stage, "at_utc": datetime.now(timezone.utc).isoformat(), **details}
        save_json(output / "progress.json", value)
        print(json.dumps(value, ensure_ascii=False), flush=True)

    stage = "preflight"
    try:
        config = load_config(args.config)
        if config.get("segmentation", {}).get("backend") != "sam3":
            raise ValueError("This check requires segmentation.backend=sam3")
        if Path(sys.prefix).name != "rs_agent":
            raise ValueError("The tool check must run in rs_agent")
        os.environ["CUDA_VISIBLE_DEVICES"] = config["physical_tool_gpu"]
        os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
        os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
        os.environ.setdefault("MPLBACKEND", "Agg")
        image_path = args.image.resolve(strict=True)
        with Image.open(image_path) as image:
            size = {"width": image.width, "height": image.height}
        save_json(output / "run_config.json", config)
        save_json(output / "input.json", {"image": str(image_path), "image_size": size,
                  "categories": args.categories, "operation": "hbb_guided_segmentation_tools",
                  "planner_model_calls": 0, "downstream_model_calls": 0, "gold_used_for_inference": False})
        source_names = ["scripts/check_sam3_segmentation.py", "src/rs_agent/sam3_backend.py",
                        "src/rs_agent/sam3_worker.py", "src/rs_agent/tools.py", "src/rs_agent/spatial_graph.py"]
        save_json(output / "provenance.json", {"python": sys.executable, "image_sha256": sha256(image_path),
                  "config_sha256": sha256(args.config), "gold_used_for_inference": False,
                  "source_sha256": {name: sha256(ROOT / name) for name in source_names}})
        progress(stage, image=str(image_path), image_size=size, physical_gpu=config["physical_tool_gpu"])
        with tool_registry(config) as registry:
            capabilities = registry.capabilities()
            save_json(output / "tool_capabilities.json", capabilities)
            if capabilities["segment_objects"]["backend"] != "sam3":
                raise ValueError("Registry did not select the configured SAM3 backend")
            stage = "hbb_detect"
            progress(stage)
            hbb = registry.call("hbb_detect", str(image_path), {"categories": args.categories}, output / "hbb")
            save_json(output / "hbb" / "observation.json", hbb)
            stage = "segment_objects"
            progress(stage, arguments={"categories": args.categories},
                     fixed_parameters=capabilities["segment_objects"]["fixed_parameters"])
            observation = registry.call("segment_objects", str(image_path), {"categories": args.categories}, output / "tool")
            save_json(output / "observation.json", observation)

        stage = "graph"
        progress(stage, instance_count=len(observation["detections"]))
        nodes = spatial_nodes([observation])
        graph = build_spatial_graph(nodes, measurement_source="segment_objects", image_size=size,
                                    policy=config.get("spatial_policy"))
        validate_spatial_graph(graph, size["width"], size["height"])
        save_json(output / "measured_nodes.json", nodes)
        save_json(output / "graph.json", graph)
        stage = "visualization"
        visualize(image_path, graph, output / "vis.jpg")
        report = {"status": "completed", "operation": "hbb_guided_segmentation_tools", "backend": "sam3",
                  "python": sys.executable, "image": str(image_path), "image_size": size,
                  "checkpoint": observation["model_path"], "checkpoint_load": observation["worker_runtime"]["checkpoint_load"],
                  "checkpoint_audit": observation["worker_runtime"]["checkpoint_audit"],
                  "prompts": observation["prompts"], "fixed_parameters": observation["fixed_parameters"],
                  "tool_calls": ["hbb_detect", "segment_objects"], "planner_model_calls": 0, "downstream_model_calls": 0,
                  "model_loaded": True, "real_segmentation_executed": True,
                  "instance_count": len(graph["E"]), "graph_validated": True,
                  "area_edges": [e for e in graph["V"] if e["relation"].startswith("area_")],
                  "instances": [{"id": n["id"], "source_id": n["provenance"]["source_id"], "bbox": n["bbox"],
                                 "center": n["center"], "area_px2": n["attributes"]["area_px2"],
                                 "confidence": n["attributes"]["confidence"], "mask_path": n["attributes"]["mask_path"],
                                 "png_mask": str(Path(n["attributes"]["mask_path"]).with_suffix(".png"))} for n in graph["E"]],
                  "latency_seconds": observation["latency_seconds"], "visualization": str(output / "vis.jpg"),
                  "gold_used_for_inference": False, "accuracy_evaluated": False}
        save_json(output / "report.json", report)
        progress("completed", instance_count=report["instance_count"], graph_validated=True)
        return 0
    except Exception as error:
        save_json(output / "error.json", {"stage": stage, "error": f"{type(error).__name__}: {error}",
                  "traceback": traceback.format_exc(), "automatic_retries": 0,
                  "planner_model_calls": 0, "downstream_model_calls": 0})
        progress("failed", failed_stage=stage, error=f"{type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
