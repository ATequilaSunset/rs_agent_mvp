"""Audit and visualize saved SR16 results, without additional inference."""
from collections import Counter
import hashlib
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


def read(path):
    return json.loads(path.read_text())


run = BASE / "current_framework"
report = read(run / "report.json")
trace = read(run / "upstream/traces/dior-spatial-SR16.json")
payload = read(run / "downstream_input.json")
graph = payload["TEXT"]
answer = read(run / "downstream/answer.json")
request = read(run / "downstream/request.json")
generation = read(run / "downstream/generation.json")
request_payload = json.loads(request["messages"][1]["content"])
assert request_payload["TEXT"] == graph
assert request_payload["query"] == payload["query"]
provenance = read(run / "provenance.json")
source_checks = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
                 for name, digest in provenance["source_sha256"].items()}
assert all(source_checks.values())
counts = Counter(n["category"] for n in graph["E"])
observations = [read(run / "upstream" / name) for name in trace["observations"]]
summary = {"sample_id": "dior-spatial-SR16", "question": payload["query"],
           "python": read(run / "environment.json")["python"],
           "test_type": "current framework unchanged; real upstream and downstream calls",
           "planner_actions": [r["action"] for r in trace["rounds"]],
           "upstream_execution_status": report["upstream"]["execution_status"],
           "upstream_validation_passed": report["upstream_validation_passed"],
           "category_counts": dict(counts), "node_count": len(graph["E"]), "edge_count": len(graph["V"]),
           "ships": [n for n in graph["E"] if n["category"] == "ship"],
           "detector_settings": [{"tool": o["tool"], "parameters": o["parameters"],
                                  "model_path": o["model_path"], "model_sha256": o["model_sha256"]} for o in observations],
           "downstream_model_calls": report["downstream_model_calls"],
           "downstream_status": answer["status"], "model_finish_reason": generation["finish_reason"],
           "full_graph_and_original_question_sent": True,
           "model_raw_answer": answer.get("raw_answer"), "accepted_target_ids": answer["target_ids"],
           "feedback": answer["feedback"], "gold_used_for_inference": False,
           "framework_modified_for_this_test": False, "source_hashes_unchanged": all(source_checks.values()),
           "accuracy_evaluated": False,
           "known_contract_limit": "spatial_v2 current decoder/prompt require a two-object parallel/perpendicular boolean judgement; SR16 requires reference grounding and selecting other objects"}
(BASE / "report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
with Image.open(run / "runtime_inputs/original.jpg") as source:
    original = source.convert("RGB")
figure, axes = plt.subplots(1, 2, figsize=(15, 8), dpi=150)
for axis, title in zip(axes, ("Original image", "Saved OBB detections and long axes")):
    axis.imshow(original)
    axis.set_xlim(0, original.width)
    axis.set_ylim(original.height, 0)
    axis.set_xlabel("x (pixels)")
    axis.set_ylabel("y (pixels)")
    axis.set_title(title)
for node in graph["E"]:
    attrs = node["attributes"]
    color = "#ffe238" if node["category"] == "ship" else "#00e5ff"
    corners = attrs.get("obb_corners")
    if corners:
        axes[1].add_patch(patches.Polygon(corners, fill=False, closed=True, edgecolor=color, linewidth=1.5))
    x1, y1, _, _ = node["bbox"]
    angle = attrs.get("axis_orientation_deg")
    label = f"{node['id']} {node['category']} {attrs.get('confidence',0):.2f}"
    if angle is not None:
        label += f" | {angle:.2f} deg"
    axes[1].annotate(label, (x1, y1), xytext=(1, 4), textcoords="offset points", fontsize=7, color="white",
                     bbox={"facecolor": "black", "edgecolor": "none", "alpha": .8, "pad": 1})
    if attrs["axis_status"] == "valid":
        cx, cy = node["center"]
        a = math.radians(angle)
        half = attrs["axis_length_px"] * .4
        axes[1].plot([cx-half*math.cos(a),cx+half*math.cos(a)],
                     [cy-half*math.sin(a),cy+half*math.sin(a)], color=color, linewidth=1)
figure.suptitle("SR16 / DIOR 12129 | real predictions, no GT or answer overlay", fontsize=13)
figure.tight_layout()
figure.savefig(BASE / "detections.png", facecolor="white")
plt.close(figure)
print(json.dumps({k: summary[k] for k in ("category_counts", "node_count", "edge_count", "downstream_model_calls", "downstream_status", "model_raw_answer", "accepted_target_ids")}, ensure_ascii=False, indent=2))
