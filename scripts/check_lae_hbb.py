"""Run real HBB detections through fusion/graph export without a planner or GT."""
import argparse
from collections import Counter
from pathlib import Path

from rs_agent.agent import question_categories
from rs_agent.cli import ROOT, environment, load_config, tool_registry
from rs_agent.data import load_inputs
from rs_agent.geometry import build_edges, fuse_observations
from rs_agent.graph_io import load_system_template, make_record, validate_record
from rs_agent.trace import save_json, save_jsonl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/default.yaml"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refuse to overwrite nonempty output: {output}")
    output.mkdir(parents=True, exist_ok=True)
    config = load_config(args.config)
    # Use the same device binding as run_agent.sh, before loading either stack.
    import os
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", config["physical_tool_gpu"])
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
    os.environ.setdefault("MPLBACKEND", "Agg")
    save_json(output / "environment.json", environment(config))
    samples = {s["sample_id"]: s for s in load_inputs(config["dataset_dir"])}
    selected = ["dior-14333-distance_top_k", "dior-15776-distance_top_k",
                "dior-18404-distance_top_k", "dior-16269-distance_top_k"]
    template = load_system_template(config["reference_graph"])
    graphs, measurements, checks = [], [], []
    with tool_registry(config) as registry:
        capabilities = registry.capabilities()
        save_json(output / "tool_capabilities.json", capabilities)
        for sid in selected:
            sample = samples[sid]
            folder = output / "observations" / sid
            observation = registry.call("hbb_detect", sample["image"], {}, folder)
            save_json(folder / "observation.json", observation)
            nodes = fuse_observations([observation])
            scope = question_categories(sample["question"])
            nodes = [n for n in nodes if n["category"] in scope]
            graph = make_record(sid, sample["question"], nodes, build_edges(nodes), template)
            validate_record(graph, **sample["image_size"], system_template=template)
            graphs.append(graph)
            measurements.append({"sample_id": sid, "nodes": nodes})
            checks.append({"sample_id": sid, "status": observation["status"], "graph_valid": True,
                           "image_size": observation["image_size"], "raw_predictions": observation["raw_prediction_count"],
                           "detected_categories": dict(Counter(d["category"] for d in observation["detections"])),
                           "graph_nodes": len(nodes), "worker_log": observation["worker_log"]})
            print(checks[-1], flush=True)
    save_jsonl(output / "graph.jsonl", graphs)
    save_jsonl(output / "measured_nodes.jsonl", measurements)
    report = {"passed": all(c["status"] == "ok" and c["graph_valid"] for c in checks),
              "claim": "Real HBB inference and graph contract; not planner/QA/accuracy evaluation",
              "planner_calls": 0, "gold_read": False, "sample_count": len(checks), "checks": checks}
    save_json(output / "report.json", report)
    print({"passed": report["passed"], "output_dir": str(output)}, flush=True)


if __name__ == "__main__":
    main()
