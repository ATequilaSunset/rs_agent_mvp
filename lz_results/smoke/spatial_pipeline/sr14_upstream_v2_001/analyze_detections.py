"""Summarize saved upstream results and plot predictions; never run inference."""
from collections import Counter
import json
import math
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


def read_json(path):
    return json.loads(path.read_text())


run = BASE / "upstream"
trace = read_json(run / "traces/dior-spatial-SR14.json")
observations = [read_json(run / name) for name in trace["observations"]]
record = json.loads((run / "graph.jsonl").read_text())
graph = json.loads(record["messages"][1]["content"])["TEXT"]
status = json.loads((run / "sample_status.jsonl").read_text())
validation = read_json(run / "validation.json")
by_source = {(n["provenance"]["tool"], n["provenance"]["source_id"]): n for n in graph["E"]}
summary = []
for observation in observations:
    counts = Counter(d["category"] for d in observation["detections"])
    items = []
    for detection in observation["detections"]:
        node = by_source.get((observation["tool"], detection["source_id"]))
        items.append({"graph_id": node["id"] if node else None, **detection,
                      "axis_status": node["attributes"]["axis_status"] if node else None,
                      "axis_aspect_ratio": node["attributes"].get("axis_aspect_ratio") if node else None})
    summary.append({"tool": observation["tool"], "parameters": observation["parameters"],
                    "category_counts": dict(counts), "total_detections": sum(counts.values()),
                    "model_path": observation["model_path"], "model_sha256": observation["model_sha256"],
                    "latency_seconds": observation["latency_seconds"], "detections": items})
counts = Counter(n["category"] for n in graph["E"])
required = ("tenniscourt", "vehicle")
reliable = {c: sum(n["category"] == c and n["attributes"]["axis_status"] == "valid" for n in graph["E"]) for c in required}
courts = [n for n in graph["E"] if n["category"] == "tenniscourt"]
rightmost = max(courts, key=lambda n: n["center"][0]) if courts else None
report = {"sample_id": "dior-spatial-SR14", "question": trace["input"]["question"], "experiment_scope": "upstream_only",
          "execution_status": status["execution_status"], "planner_actions": [r["action"] for r in trace["rounds"]],
          "upstream_validation_passed": validation["passed"], "graph_schema": graph["schema_version"],
          "graph_category_counts": dict(counts), "both_required_categories_detected": all(counts[c] > 0 for c in required),
          "reliable_axis_counts": reliable, "rightmost_detected_tennis_court": rightmost,
          "rightmost_definition": "largest bbox midpoint x among current tennis-court detections",
          "gold_used_for_inference": False, "accuracy_evaluated": False, "downstream_model_calls": 0,
          "observations": summary,
          "claim": "Counts and axes describe predictions; no completeness or accuracy claim is made.",
          "visualization": str(BASE / "detection_overview.png")}

image = Image.open(BASE / "runtime_inputs/original.jpg").convert("RGB")
fig, axes = plt.subplots(1, 2, figsize=(16, 8.5), dpi=150)
colors = {"tenniscourt": "#00e5ff", "vehicle": "#ffe03b"}
for ax, title, category in [(axes[0], "All OBB detections", None), (axes[1], "Vehicle detections (court boxes as context)", "vehicle")]:
    ax.imshow(image)
    for node in graph["E"]:
        name = node["category"]
        if category and name not in {category, "tenniscourt"}:
            continue
        color = colors.get(name, "#ff70bc")
        attrs = node["attributes"]
        if attrs.get("obb_corners"):
            ax.add_patch(patches.Polygon(attrs["obb_corners"], closed=True, fill=False, edgecolor=color,
                                        linewidth=1.5, alpha=.45 if category and name == "tenniscourt" else 1))
        else:
            x1, y1, x2, y2 = node["bbox"]
            ax.add_patch(patches.Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color))
        if category and name == "tenniscourt":
            continue
        x1, y1, _, _ = node["bbox"]
        text = f"{node['id']} {name} {attrs.get('confidence', 0):.2f}"
        ax.annotate(text, (x1, y1), xytext=(1, 3), textcoords="offset points", fontsize=7, color="white",
                    bbox={"facecolor": "black", "alpha": .75, "edgecolor": "none", "pad": 1})
        if attrs["axis_status"] == "valid":
            cx, cy = node["center"]
            angle = math.radians(attrs["axis_orientation_deg"])
            half = attrs["axis_length_px"] * .4
            ax.plot([cx-half*math.cos(angle), cx+half*math.cos(angle)],
                    [cy-half*math.sin(angle), cy+half*math.sin(angle)], color=color, linewidth=1)
    ax.set_title(title, fontsize=11)
    ax.set_xlim(0, image.width)
    ax.set_ylim(image.height, 0)
    ax.set_xlabel("x (pixels)")
    ax.set_ylabel("y (pixels)")
fig.suptitle("SR14 / DIOR 12091 | predicted OBBs, no ground truth overlay", fontsize=14)
fig.tight_layout()
fig.savefig(BASE / "detection_overview.png", facecolor="white")
plt.close(fig)
with (BASE / "report.json").open("w") as stream:
    json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps({k:report[k] for k in ("execution_status", "planner_actions", "graph_category_counts", "both_required_categories_detected", "reliable_axis_counts")}, ensure_ascii=False, indent=2))
