"""Render recorded detection coordinates over the original image; no inference."""
import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, patches
from PIL import Image


def read_row(path, key, value):
    with Path(path).open(encoding="utf-8") as source:
        return next(row for row in map(json.loads, source) if row[key] == value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image-id", default="12995")
    parser.add_argument("--run-dir", type=Path, default=ROOT / "output/runs/dior39_001")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output/visualizations")
    args = parser.parse_args()
    sample_id = f"dior-{args.image_id}-distance_top_k"
    graph = read_row(args.run_dir / "graph.jsonl", "id", sample_id)
    nodes = json.loads(graph["messages"][1]["content"])["TEXT"]["E"]
    measured = read_row(args.run_dir / "measured_nodes.jsonl", "sample_id", sample_id)
    by_id = {node["id"]: node for node in measured["nodes"]}
    dataset = ROOT / "dataset/DIOR_650"
    sample = read_row(dataset / "inputs.jsonl", "sample_id", sample_id)
    image_path = dataset / sample["image"]
    with Image.open(image_path) as source:
        original = source.convert("RGB")
    width, height = original.size
    for node in nodes:
        if node["bbox"] != by_id[node["id"]]["bbox"]:
            raise ValueError(f"Graph and recorded measurement disagree for {node['id']}")
    output = args.output_dir / args.image_id
    output.mkdir(parents=True, exist_ok=True)
    cjk = next((font for font in font_manager.fontManager.ttflist if "CJK" in font.name), None)
    title_font = font_manager.FontProperties(fname=cjk.fname) if cjk else font_manager.FontProperties(family="DejaVu Sans")
    label_font = font_manager.FontProperties(family="DejaVu Sans", weight="bold", size=9)

    def draw(axis, rotated=False):
        axis.imshow(original, extent=(0, width, height, 0), interpolation="nearest")
        for node in nodes:
            x1, y1, x2, y2 = node["bbox"]
            obb = next((m["detection"].get("obb_corners") for m in by_id[node["id"]]["measurements"]
                        if m["detection"].get("obb_corners")), None)
            if rotated and obb:
                axis.add_patch(patches.Polygon(obb, closed=True, fill=False, edgecolor="#00d5ff", linewidth=1.5))
            else:
                axis.add_patch(patches.Rectangle((x1, y1), x2-x1, y2-y1, fill=False,
                                                edgecolor="#26ef73", linewidth=1.5))
            axis.annotate(node["id"], (x1, y1), xytext=(1, -3 if y1 < 18 else 3),
                          textcoords="offset points", va="top" if y1 < 18 else "bottom", ha="left",
                          color="white", fontproperties=label_font,
                          bbox={"boxstyle": "round,pad=0.15", "facecolor": "#101820", "edgecolor": "none", "alpha": 0.85})
        axis.set_xlim(0, width)
        axis.set_ylim(height, 0)
        axis.set_xticks(range(0, width + 1, 200))
        axis.set_yticks(range(0, height + 1, 200))
        axis.set_xlabel("x (px)")
        axis.set_ylabel("y (px)")
        axis.tick_params(labelsize=8)

    single, axis = plt.subplots(figsize=(8.5, 8.9), dpi=180)
    draw(axis)
    axis.set_title(f"DIOR {args.image_id} | {len(nodes)} airplane bbox | graph node IDs", fontsize=12, pad=12)
    single.tight_layout()
    bbox_path = output / f"{args.image_id}_detection_bbox.png"
    single.savefig(bbox_path, dpi=180, facecolor="white")
    plt.close(single)

    figure, axes = plt.subplots(1, 2, figsize=(14.5, 8), dpi=180)
    draw(axes[0])
    draw(axes[1], rotated=True)
    titles = ["Graph 中的水平 bbox", "检测工具原始 OBB"] if cjk else ["Graph bbox (axis-aligned)", "Detector OBB (rotated)"]
    for axis, title in zip(axes, titles):
        axis.set_title(title, fontproperties=title_font, fontsize=14, pad=12)
    heading = f"DIOR {args.image_id} | {len(nodes)} 个飞机目标" if cjk else f"DIOR {args.image_id} | {len(nodes)} detected airplanes"
    figure.suptitle(heading, fontproperties=title_font, fontsize=17, y=0.98)
    footnote = "两图节点 ID 一致；使用已保存的检测坐标，未重新推理。" if cjk else "Node IDs match graph.jsonl. Coordinates come from saved detections; no new inference."
    figure.text(0.5, 0.022, footnote, ha="center", fontproperties=title_font, fontsize=10, color="#334155")
    figure.tight_layout(rect=(0, 0.045, 1, 0.95), w_pad=2)
    comparison_path = output / f"{args.image_id}_bbox_vs_obb.png"
    figure.savefig(comparison_path, dpi=180, facecolor="white")
    figure.savefig(output / f"{args.image_id}_bbox_vs_obb.svg", facecolor="white")
    plt.close(figure)
    metadata = {"sample_id": sample_id, "image": str(image_path), "image_size": [width, height],
                "graph": str(args.run_dir / "graph.jsonl"), "node_count": len(nodes),
                "nodes": [{**node, "measurements": by_id[node["id"]]["measurements"]} for node in nodes],
                "bbox_png": str(bbox_path), "comparison_png": str(comparison_path)}
    (output / "visualization_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"targets": len(nodes), "bbox": str(bbox_path), "comparison": str(comparison_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
