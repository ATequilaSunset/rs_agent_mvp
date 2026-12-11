"""Plot accepted participants on separate review figures, never edit dataset images."""
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patches
from PIL import Image

images = {"sr16": "12129", "sr14": "12091", "sr10_gt_obb_control": "07674"}
for case, image_id in images.items():
    folder = BASE / ("sr10_gt_obb_control_format_replay" if case == "sr10_gt_obb_control" else case)
    answer = json.loads((folder / "answer.json").read_text())
    payload = json.loads(json.loads((folder / "request.json").read_text())["messages"][1]["content"])
    image = Image.open(ROOT / "dataset/DIOR_spatial_reasoning_pilot/samples" / image_id / "original.jpg").convert("RGB")
    refs, targets = set(answer["reference_ids"]), set(answer["target_ids"] or [])
    compared = set(answer.get("object_ids") or []) if answer["answer_type"] == "boolean" else set()
    fig, ax = plt.subplots(figsize=(8, 8.5), dpi=160)
    ax.imshow(image)
    for n in payload["TEXT"]["E"]:
        identifier = n["id"]
        role = "model reference" if identifier in refs else "selected" if identifier in targets else "compared" if identifier in compared else None
        color = "#00e5ff" if role == "model reference" else "#ffe238" if role else "#bbbbbb"
        quad = n["attributes"].get("obb_corners")
        if quad:
            ax.add_patch(patches.Polygon(quad, fill=False, closed=True, edgecolor=color,
                                        linewidth=2 if role else .7, alpha=1 if role else .4))
        if role:
            x, y = n["bbox"][:2]
            ax.annotate(f"{identifier}: {role}", (x, y), xytext=(0, 3), textcoords="offset points",
                        color="white", fontsize=9, bbox={"facecolor": "black", "edgecolor": "none", "alpha": .8, "pad": 2})
    ax.set_title(f"{case}: {answer['status']} | {answer['answer_type']}")
    ax.set_xlim(0, image.width)
    ax.set_ylim(image.height, 0)
    ax.set_xlabel("x (pixels)")
    ax.set_ylabel("y (pixels)")
    fig.tight_layout()
    fig.savefig(BASE / (case + "_result.png"), facecolor="white")
    plt.close(fig)
