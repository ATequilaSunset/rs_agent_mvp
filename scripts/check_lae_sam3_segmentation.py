"""Real LAE HBB -> category boxes + text -> SAM3, without Planner or GT input."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import traceback

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from rs_agent.cli import ROOT, load_config, tool_registry
from rs_agent.sam3_backend import validate_box_prompt_sources
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from rs_agent.trace import save_json, sha256


def render(image_path, detections, graph, output):
    with Image.open(image_path) as source:
        original = source.convert("RGB")
    boxes_image = original.copy()
    masks_image = original.copy()
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = ImageFont.truetype(font_path, 17)
    small = ImageFont.truetype(font_path, 15)
    colors = [(255, 70, 55), (0, 190, 220), (230, 175, 15), (160, 85, 240), (35, 190, 85)]
    draw = ImageDraw.Draw(boxes_image)
    for index, detection in enumerate(detections):
        box = detection["bbox"]
        color = colors[index % len(colors)]
        draw.rectangle(box, outline=color, width=3)
        text = f"LAE {index + 1}  score={detection['confidence']:.3f}"
        position = (max(0, box[0]), max(0, box[1] - 23))
        draw.text(position, text, font=small, fill="white", stroke_width=2, stroke_fill="black")
    for index, node in enumerate(graph["E"]):
        with np.load(node["attributes"]["mask_path"], allow_pickle=False) as archive:
            mask = Image.fromarray(archive["mask"].astype("uint8") * 255)
        layer = Image.new("RGB", original.size, colors[index % len(colors)])
        masks_image = Image.composite(layer, masks_image, mask.point(lambda v: 95 if v else 0))
        border = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
        masks_image = Image.composite(layer, masks_image, border)
    draw = ImageDraw.Draw(masks_image)
    for index, node in enumerate(graph["E"]):
        draw.text(tuple(node["center"]), str(index + 1), font=font, anchor="mm",
                  fill="white", stroke_width=2, stroke_fill="black")
    boxes_image.save(output / "lae_boxes.jpg", quality=95, subsampling=0)
    masks_image.save(output / "vis.jpg", quality=95, subsampling=0)
    width, height = original.size
    panel_height = max(height + 50, 160 + 85 * len(graph["E"]))
    comparison = Image.new("RGB", (2 * width + 320, panel_height), "white")
    comparison.paste(boxes_image, (0, 50))
    comparison.paste(masks_image, (width, 50))
    draw = ImageDraw.Draw(comparison)
    draw.text((15, 15), f"LAE-DINO: {len(detections)} storage tank boxes", font=font, fill="black")
    draw.text((width + 15, 15), "SAM3: storage tank + LAE positive boxes", font=font, fill="black")
    x = 2 * width + 15
    draw.text((x, 60), f"{len(graph['E'])} SAM3 instances", font=font, fill="black")
    for index, node in enumerate(graph["E"]):
        y = 110 + 85 * index
        draw.rectangle((x, y + 2, x + 12, y + 16), fill=colors[index % len(colors)])
        draw.text((x + 22, y), f"{index + 1}. {node['id']}", font=font, fill="black")
        draw.text((x + 22, y + 25), f"Area: {node['attributes']['area_px2']} px2", font=small, fill="black")
        draw.text((x + 22, y + 47), f"Score: {node['attributes']['confidence']:.4f}", font=small, fill="black")
    comparison.save(output / "comparison.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--category", default="storagetank")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/spatial_v2.yaml")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError("Refuse to overwrite nonempty output: " + str(output))
    output.mkdir(parents=True, exist_ok=True)

    def progress(stage, **details):
        value = {"stage": stage, "at_utc": datetime.now(timezone.utc).isoformat(), **details}
        save_json(output / "progress.json", value)
        print(json.dumps(value, ensure_ascii=False), flush=True)

    stage = "preflight"
    try:
        config = load_config(args.config)
        if Path(sys.prefix).name != "rs_agent" or config["segmentation"]["backend"] != "sam3":
            raise ValueError("This experiment requires rs_agent and the configured SAM3 backend")
        os.environ["CUDA_VISIBLE_DEVICES"] = config["physical_tool_gpu"]
        os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
        os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
        os.environ.setdefault("MPLBACKEND", "Agg")
        image_path = args.image.resolve(strict=True)
        with Image.open(image_path) as image:
            size = {"width": image.width, "height": image.height}
        save_json(output / "run_config.json", config)
        save_json(output / "input.json", {"image": str(image_path), "image_size": size, "category": args.category,
                  "operation": "lae_then_sam3_text_and_boxes", "experiment_tool_budget": 2,
                  "base_profile_tool_budget": config["max_tool_calls"],
                  "planner_model_calls": 0, "downstream_model_calls": 0, "gold_used_for_inference": False})
        sources = ["src/rs_agent/" + name + ".py" for name in
                   ("tools", "lae_dino", "lae_worker", "sam3_backend", "sam3_worker", "spatial_graph")]
        sources.append("scripts/check_lae_sam3_segmentation.py")
        save_json(output / "provenance.json", {"python": sys.executable, "image_sha256": sha256(image_path),
                  "config_sha256": sha256(args.config), "gold_used_for_inference": False,
                  "source_sha256": {name: sha256(ROOT / name) for name in sources}})
        progress(stage, image=str(image_path), physical_gpu=config["physical_tool_gpu"])
        with tool_registry(config) as registry:
            capabilities = registry.capabilities()
            save_json(output / "tool_capabilities.json", capabilities)
            if any(args.category not in capabilities[name]["supported_categories"] for name in ("hbb_detect", "segment_objects")):
                raise ValueError("The requested category is not supported by both configured backends")
            stage = "hbb_detect"
            hbb_parameters = dict(capabilities["hbb_detect"]["parameters"])
            hbb_parameters["categories"] = [args.category]
            progress(stage, parameters=hbb_parameters, vocabulary=capabilities["hbb_detect"]["vocabulary_version"])
            hbb = registry.call("hbb_detect", str(image_path), hbb_parameters, output / "lae")
            save_json(output / "lae/observation.json", hbb)
            selected = [d for d in hbb["detections"] if d["category"] == args.category]
            save_json(output / "lae_boxes.json", selected)
            if not selected:
                raise RuntimeError("LAE returned no requested-category boxes; stop without a text-only fallback")
            boxes = [{"category": d["category"], "bbox": d["bbox"],
                      "source_tool": "hbb_detect", "source_id": d["source_id"]} for d in selected]
            validate_box_prompt_sources(boxes, [hbb])
            save_json(output / "prompt_provenance.json", {"box_source": "real LAE-DINO observation",
                      "observation_file": str(output / "lae/observation.json"),
                      "observation_sha256": sha256(output / "lae/observation.json"), "box_prompts": boxes,
                      "selection": "all detections of the requested category; no spatial or ranking filter"})
            stage = "segment_objects"
            arguments = {"categories": [args.category], "box_prompts": boxes}
            progress(stage, positive_box_count=len(boxes), text_prompt=capabilities["segment_objects"]["category_prompts"][args.category],
                     fixed_parameters=capabilities["segment_objects"]["fixed_parameters"])
            sam = registry.call("segment_objects", str(image_path), arguments, output / "sam3")
            save_json(output / "sam3/observation.json", sam)
        stage = "graph"
        progress(stage, instance_count=len(sam["detections"]))
        graph = build_spatial_graph(spatial_nodes([sam]), measurement_source="segment_objects", image_size=size,
                                    policy=config.get("spatial_policy"))
        validate_spatial_graph(graph, **size)
        save_json(output / "graph.json", graph)
        stage = "visualization"
        render(image_path, selected, graph, output)
        report = {"status": "completed", "operation": "lae_then_sam3_text_and_positive_boxes",
                  "python": sys.executable, "image": str(image_path), "image_size": size,
                  "tool_calls": ["hbb_detect", "segment_objects"], "planner_model_calls": 0, "downstream_model_calls": 0,
                  "lae_parameters": hbb_parameters, "lae_total_detections": len(hbb["detections"]),
                  "lae_selected_boxes": selected, "positive_box_count": len(boxes),
                  "sam3_prompts": sam["prompts"], "sam3_fixed_parameters": sam["fixed_parameters"],
                  "checkpoint_audit": sam["worker_runtime"]["checkpoint_audit"],
                  "instance_count": len(graph["E"]), "graph_validated": True,
                  "instances": [{"id": n["id"], "source_id": n["provenance"]["source_id"], "bbox": n["bbox"],
                                 "center": n["center"], "area_px2": n["attributes"]["area_px2"],
                                 "confidence": n["attributes"]["confidence"], "mask_path": n["attributes"]["mask_path"]}
                                for n in graph["E"]],
                  "latency_seconds": {"lae": hbb["latency_seconds"], "sam3": sam["latency_seconds"]},
                  "comparison": str(output / "comparison.png"), "visualization": str(output / "vis.jpg"),
                  "gold_used_for_inference": False, "accuracy_evaluated": False}
        save_json(output / "report.json", report)
        progress("completed", positive_box_count=len(boxes), sam3_instances=report["instance_count"])
        return 0
    except Exception as error:
        save_json(output / "error.json", {"stage": stage, "error": f"{type(error).__name__}: {error}",
                  "traceback": traceback.format_exc(), "automatic_retries": 0,
                  "planner_model_calls": 0, "downstream_model_calls": 0})
        progress("failed", failed_stage=stage, error=f"{type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
