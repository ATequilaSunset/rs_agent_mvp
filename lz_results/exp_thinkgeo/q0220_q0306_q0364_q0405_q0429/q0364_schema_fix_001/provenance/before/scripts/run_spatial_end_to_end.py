"""Run public question/image -> planner -> real tools -> full spatial graph -> LLM.

Reads public inputs.jsonl and the chosen original image only. Annotation files,
prepared graphs and reference answers are never inference inputs.
"""
from __future__ import annotations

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
from rs_agent.qwen4_downstream import DEFAULT_PROFILE
from rs_agent.spatial_graph import SYSTEM_TEMPLATE
from rs_agent.trace import save_json, save_jsonl, sha256
from rs_agent.validation import validate_run


def public_sample(input_path, sample_id):
    input_path = Path(input_path).resolve(strict=True)
    rows = [json.loads(line) for line in input_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [r for r in rows if r.get("sample_id") == sample_id]
    if len(selected) != 1:
        raise ValueError("Expected exactly one public input with sample_id=" + sample_id)
    row = selected[0]
    # center50 inputs contain a prepared TEXT path and task_type. Ignore those
    # fields completely, without opening the prepared graph or revealing task labels.
    if not {"sample_id", "image", "question"} <= set(row) or set(row) - {"sample_id", "image", "question", "image_size", "TEXT", "task_type"}:
        raise ValueError("Unexpected fields in public input")
    if not isinstance(row["question"], str) or not row["question"].strip():
        raise ValueError("Missing question text")
    if not isinstance(row["image"], str) or Path(row["image"]).is_absolute():
        raise ValueError("Public image path must be relative to the input file")
    image_path = (input_path.parent / row["image"]).resolve(strict=True)
    if not image_path.is_relative_to(input_path.parent):
        raise ValueError("Public image path must stay within its dataset directory")
    with Image.open(image_path) as image:
        size = {"width": image.width, "height": image.height}
    if "image_size" in row and row["image_size"] != size:
        raise ValueError("Public input image_size disagrees with original image")
    return {"sample_id": sample_id, "question": row["question"], "image_size": size}, image_path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-jsonl", type=Path, required=True)
    parser.add_argument("--sample-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--config", default=str(DEFAULT_PROFILE))
    parser.add_argument("--downstream-max-tokens", type=int)
    parser.add_argument("--downstream-max-model-len", type=int)
    parser.add_argument("--no-thinking", action="store_true")
    parser.add_argument("--upstream-only", action="store_true",
                        help="Stop after real upstream inference and graph validation; do not call downstream")
    args = parser.parse_args(argv)
    output = args.output_dir.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError("Refuse to overwrite nonempty output: " + str(output))
    output.mkdir(parents=True, exist_ok=True)

    def progress(stage, **details):
        value = {"stage": stage, "at_utc": datetime.now(timezone.utc).isoformat(), **details}
        save_json(output / "progress.json", value)
        print(json.dumps(value, ensure_ascii=False), flush=True)

    stage = "input"
    try:
        config = load_config(args.config)
        if config.get("upstream", {}).get("mode") == "react_extraction":
            from rs_agent.extraction_pipeline import run_pipeline
            row, image_path = public_sample(args.input_jsonl, args.sample_id)
            stage = "react_extraction_pipeline"
            return run_pipeline(config, {**row, "image": str(image_path)}, output,
                                profile=args.config, upstream_only=args.upstream_only,
                                max_tokens=args.downstream_max_tokens,
                                max_model_len=args.downstream_max_model_len, no_thinking=args.no_thinking)
        from rs_agent.planner import Planner
        if config.get("graph_mode") != "spatial_v2":
            raise ValueError("This runner requires graph_mode: spatial_v2")
        if type(config.get("max_tool_calls")) is not int or config["max_tool_calls"] < 1:
            raise ValueError("Spatial runner requires a positive tool budget (three for joint HBB+SAM3+OBB)")
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", config["physical_tool_gpu"])
        os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
        os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
        os.environ.setdefault("MPLBACKEND", "Agg")
        row, image_path = public_sample(args.input_jsonl, args.sample_id)
        runtime_dataset = output / "runtime_inputs"
        runtime_dataset.mkdir()
        shutil.copyfile(image_path, runtime_dataset / "original.jpg")
        save_jsonl(runtime_dataset / "inputs.jsonl", [{**row, "image": "original.jpg"}])
        sample = load_inputs(runtime_dataset)[0]
        save_json(output / "inference_input.json", sample)
        source_names = ["src/rs_agent/" + n + ".py" for n in
                        ("agent", "tools", "categories", "lae_dino", "lae_worker", "sam3_backend", "sam3_worker", "planner", "geometry",
                         "graph_io", "spatial_graph", "spatial_downstream", "downstream", "validation")]
        source_names += ["scripts/run_spatial_end_to_end.py", "prompts/planner_system.txt",
                         "prompts/downstream_spatial_system.txt", "prompts/downstream_spatial_workflow.txt", "skill.md"]
        save_json(output / "provenance.json", {
            "source_files_read": [str(args.input_jsonl.resolve()), str(image_path)],
            "public_input_sha256": sha256(args.input_jsonl), "image_sha256": sha256(image_path),
            "runtime_image_sha256": sha256(sample["image"]), "gold_used_for_inference": False,
            "prepared_dataset_TEXT_used": False, "config_sha256": sha256(args.config),
            "source_sha256": {name: sha256(ROOT / name) for name in source_names}})
        stage = "preflight"
        progress(stage, sample_id=sample["sample_id"])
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
        progress(stage, question=sample["question"])
        with tool_registry(config) as registry:
            capabilities = registry.capabilities()
            save_json(upstream / "tool_capabilities.json", capabilities)
            planner = Planner(config["planner"])
            save_json(output / "service_models.json", planner.client.models.list().model_dump(mode="json"))
            prompt = Path(config["planner_prompt"]).read_text() + "\n\n工具skill说明：\n" + Path(config["skill_path"]).read_text()
            graph, status, measured = run_sample(sample, planner, registry, capabilities, config,
                                                upstream, SYSTEM_TEMPLATE, prompt)
        save_jsonl(upstream / "graph.jsonl", [graph])
        save_jsonl(upstream / "sample_status.jsonl", [status])
        save_jsonl(upstream / "measured_nodes.jsonl", [measured])
        write_report(upstream, [status])
        validation = validate_run(upstream, runtime_dataset, config["reference_graph"])
        if status["execution_status"] != "completed" or not validation["passed"]:
            raise RuntimeError("Upstream failed; inspect saved status/validation/trace")
        payload = json.loads(graph["messages"][1]["content"])
        save_json(output / "downstream_input.json", {"sample_id": sample["sample_id"], **payload})
        if args.upstream_only:
            save_json(output / "report.json", {"sample_id": sample["sample_id"], "question": sample["question"],
                      "operation": "upstream_only", "upstream": status, "upstream_validation_passed": True,
                      "graph_schema": payload["TEXT"]["schema_version"], "gold_used_for_inference": False,
                      "downstream_model_calls": 0, "accuracy_evaluated": False})
            progress("upstream_completed", status=status["execution_status"], downstream_model_calls=0)
            return 0
        stage = "downstream"
        progress(stage, upstream=status)
        cfg = DownstreamConfig(base_url=config["planner"]["base_url"], model=config["planner"]["model"],
                               tokenizer_path="/data/lz/models/Qwen3-32B", thinking=not args.no_thinking,
                               max_tokens=args.downstream_max_tokens if args.downstream_max_tokens is not None else 4096,
                               max_model_len=args.downstream_max_model_len if args.downstream_max_model_len is not None else 16384)
        result = run_query(payload["query"], payload["TEXT"], cfg,
                           sample_id=sample["sample_id"], output_dir=output / "downstream")
        report = {"sample_id": sample["sample_id"], "question": sample["question"],
                  "graph_schema": payload["TEXT"]["schema_version"], "gold_used_for_inference": False,
                  "upstream": status, "upstream_validation_passed": validation["passed"],
                  "graph_unchanged_for_downstream": result["prepared"]["audit"].get("graph_unchanged", False),
                  "planner_selected_obb_only": status["tool_calls"] == ["obb_detect"],
                  "downstream_status": result["status"], "downstream_model_calls": result["model_call_count"],
                  "answer_type": result.get("answer_type"), "target_ids": result["target_ids"],
                  "reference_ids": result.get("reference_ids"), "reference_objects": result.get("reference_objects"),
                  "relation": result.get("relation"), "value": result.get("value"),
                  "unit": result.get("unit"), "calculation": result.get("calculation"),
                  "object_ids": result.get("object_ids"), "angle_difference_deg": result.get("angle_difference_deg"),
                  "angle_evidence": result.get("angle_evidence"), "evidence": result.get("evidence"),
                  "objects": result["objects"], "feedback": result["feedback"],
                  "answer_received_and_consistent": result["status"] == "answered", "accuracy_evaluated": False}
        save_json(output / "report.json", report)
        progress("completed", status=result["status"], value=result.get("value"), target_ids=result["target_ids"],
                 reference_ids=result.get("reference_ids"), object_ids=result.get("object_ids"))
        return 0 if result["status"] in {"answered", "needs_evidence", "excluded_ambiguous_axis", "abstained"} else 1
    except Exception as error:
        save_json(output / "error.json", {"stage": stage, "error": f"{type(error).__name__}: {error}",
                                          "traceback": traceback.format_exc()})
        progress("failed", failed_stage=stage, error=f"{type(error).__name__}: {error}")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
