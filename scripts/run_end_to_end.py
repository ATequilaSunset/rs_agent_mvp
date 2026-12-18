"""Run question/image -> planner/tools -> graph -> TEXT* -> live LLM answer.

Only question.json and original.jpg are read from the selected sample directory.
Annotations, prepared TEXT, tasks and reference answers are not inference inputs.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import traceback

from PIL import Image

from rs_agent.agent import run_sample
from rs_agent.cli import ROOT, environment, load_config, tool_registry, write_report
from rs_agent.data import load_inputs
from rs_agent.downstream import DownstreamConfig, run_query
from rs_agent.spatial_graph import SYSTEM_TEMPLATE
from rs_agent.planner import Planner
from rs_agent.trace import save_json, save_jsonl, sha256
from rs_agent.validation import validate_run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--config", default=str(ROOT / "configs/default.yaml"))
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError(f"Refuse to overwrite nonempty output: {output}")
    output.mkdir(parents=True, exist_ok=True)

    def progress(stage, **details):
        value = {"stage": stage, "at_utc": datetime.now(timezone.utc).isoformat(), **details}
        save_json(output / "progress.json", value)
        print(json.dumps(value, ensure_ascii=False), flush=True)

    stage = "input"
    try:
        config = load_config(args.config)
        if config.get("graph_mode", "spatial_v2") != "spatial_v2":
            raise ValueError("New end-to-end runs require spatial_v2")
        config["graph_mode"] = "spatial_v2"
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", config["physical_tool_gpu"])
        os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
        os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
        os.environ.setdefault("MPLBACKEND", "Agg")
        source = args.sample_dir.resolve(strict=True)
        question_path = source / "question.json"
        image_path = source / "original.jpg"
        question = json.loads(question_path.read_text(encoding="utf-8"))
        with Image.open(image_path) as image:
            width, height = image.size
        if question["image_size"] != {"width": width, "height": height}:
            raise ValueError("Question image_size differs from original.jpg")
        runtime_dataset = output / "runtime_inputs"
        runtime_dataset.mkdir()
        shutil.copyfile(image_path, runtime_dataset / "original.jpg")
        runtime_input = {"sample_id": question["sample_id"], "image": "original.jpg",
                         "question": question["question"], "image_size": question["image_size"]}
        save_jsonl(runtime_dataset / "inputs.jsonl", [runtime_input])
        sample = load_inputs(runtime_dataset)[0]
        save_json(output / "inference_input.json", sample)
        save_json(output / "provenance.json", {
            "source_directory": str(source), "source_files_read": ["question.json", "original.jpg"],
            "question_sha256": sha256(question_path), "image_sha256": sha256(image_path),
            "runtime_image_sha256": sha256(sample["image"]), "gold_used_for_inference": False,
            "prepared_dataset_TEXT_used": False,
            "source_sha256": {name: sha256(ROOT / name) for name in (
                "src/rs_agent/agent.py", "src/rs_agent/tools.py", "src/rs_agent/categories.py",
                "src/rs_agent/lae_dino.py", "src/rs_agent/lae_worker.py", "src/rs_agent/planner.py",
                "src/rs_agent/geometry.py", "src/rs_agent/graph_io.py", "src/rs_agent/query_graph.py",
                "src/rs_agent/downstream.py", "src/rs_agent/vllm_compat.py", "scripts/serve_planner.sh",
                "scripts/run_end_to_end.py", "configs/lae_dino_dior20.json", "skill.md",
                "prompts/planner_system.txt", "prompts/downstream_system.txt", "prompts/downstream_workflow.txt")}})
        launch = ROOT / "output/planner/launch.json"
        if launch.is_file():
            save_json(output / "service_launch.json", json.loads(launch.read_text()))
        save_json(output / "environment.json", environment(config))
        upstream = output / "upstream"
        upstream.mkdir()
        save_json(upstream / "run_config.json", {**config, "dataset_dir": str(runtime_dataset),
                  "split": "all", "limit": 1, "input_ids": [sample["sample_id"]],
                  "input_sha256": sha256(runtime_dataset / "inputs.jsonl")})
        stage = "upstream"
        progress(stage, sample_id=sample["sample_id"], question=sample["question"])
        with tool_registry(config) as registry:
            capabilities = registry.capabilities()
            save_json(upstream / "tool_capabilities.json", capabilities)
            planner = Planner(config["planner"])
            save_json(output / "service_models.json", planner.client.models.list().model_dump(mode="json"))
            template = SYSTEM_TEMPLATE
            prompt = Path(config["planner_prompt"]).read_text() + "\n\n工具skill说明：\n" + Path(config["skill_path"]).read_text()
            graph, status, measured = run_sample(sample, planner, registry, capabilities, config,
                                                   upstream, template, prompt)
        save_jsonl(upstream / "graph.jsonl", [graph])
        save_jsonl(upstream / "sample_status.jsonl", [status])
        save_jsonl(upstream / "measured_nodes.jsonl", [measured])
        write_report(upstream, [status])
        validation = validate_run(upstream, runtime_dataset, config["reference_graph"])
        if status["execution_status"] != "completed" or not validation["passed"]:
            raise RuntimeError(f"Upstream failed: {status}; validation: {validation}")
        payload = json.loads(graph["messages"][1]["content"])
        save_json(output / "downstream_input.json", {"sample_id": sample["sample_id"], **payload})
        stage = "downstream"
        progress(stage, upstream=status)
        downstream_config = DownstreamConfig(base_url=config["planner"]["base_url"], model=config["planner"]["model"],
                                             tokenizer_path="/data/lz/models/Qwen3-32B")
        result = run_query(payload["query"], payload["TEXT"], downstream_config,
                           sample_id=sample["sample_id"], output_dir=output / "downstream")
        report = {"sample_id": sample["sample_id"], "question": sample["question"],
                  "image": str(image_path), "gold_used_for_inference": False,
                  "upstream": status, "upstream_validation_passed": validation["passed"],
                  "downstream_status": result["status"], "target_ids": result["target_ids"],
                  "objects": result["objects"], "feedback": result["feedback"],
                  "downstream_model_calls": result["model_call_count"],
                  "answer_received_and_consistent": result["status"] == "answered",
                  "accuracy_evaluated": False}
        save_json(output / "report.json", report)
        progress("completed", status=result["status"], target_ids=result["target_ids"])
        return 0 if result["status"] in {"answered", "abstained"} else 1
    except Exception as error:
        save_json(output / "error.json", {"stage": stage, "error": f"{type(error).__name__}: {error}",
                                          "traceback": traceback.format_exc()})
        progress("failed", failed_stage=stage, error=f"{type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
