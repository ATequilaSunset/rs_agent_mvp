"""Commands for preparing data, checking tools, running and validating the agent."""
import argparse
from collections import Counter
from datetime import datetime
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import yaml

from .data import load_inputs, prepare_dataset
from .trace import save_json, save_jsonl, sha256

ROOT = Path(__file__).resolve().parents[2]


def load_config(path, _seen=None):
    path = Path(path).resolve()
    seen = set() if _seen is None else set(_seen)
    if path in seen:
        raise ValueError("Config inheritance cycle: " + str(path))
    seen.add(path)
    config = yaml.safe_load(path.read_text())
    if "base_config" in config:
        base = Path(config.pop("base_config"))
        base = base if base.is_absolute() else ROOT / base
        config = {**load_config(base, seen), **config}
    for key in ["dataset_dir", "gold_root", "images_root", "weights_dir", "reference_graph", "skill_path", "planner_prompt", "output_root"]:
        config[key] = str((ROOT / config[key]).resolve())
    if not isinstance(config.get("hbb"), dict):
        raise ValueError("Missing hbb configuration; see configs/default.yaml for LAE-DINO paths")
    for key in ["python", "repo_dir", "model_config", "checkpoint", "bert_dir", "vocabulary_file"]:
        config["hbb"][key] = str((ROOT / config["hbb"][key]).resolve())
    if config.get("segmentation") is not None:
        for key in ("python", "checkpoint", "bpe_path", "vocabulary_file"):
            config["segmentation"][key] = str((ROOT / config["segmentation"][key]).resolve())
    if config.get("obb") is not None:
        for key in ("python", "repo_dir", "model_config", "checkpoint", "support"):
            config["obb"][key] = str((ROOT / config["obb"][key]).resolve())
    if config.get("upstream"):
        config["upstream"]["prompt_path"] = str((ROOT / config["upstream"]["prompt_path"]).resolve())
    return config


def environment(config=None):
    packages = {}
    for name in ["torch", "torchvision", "vllm", "transformers", "openai", "ultralytics", "numpy", "Pillow"]:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    result = {"python": sys.executable, "python_version": platform.python_version(),
              "packages": packages, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES")}
    if config is not None:
        hbb = config["hbb"]
        metadata_script = (
            "import json,sys; from importlib.metadata import version; "
            "print(json.dumps({'python':sys.executable,'python_version':sys.version.split()[0],"
            "'packages':{n:version(n) for n in "
            "['torch','torchvision','transformers','numpy','mmdet','mmcv','mmengine']}}))"
        )
        process = subprocess.run([hbb["python"], "-c", metadata_script], capture_output=True,
                                 text=True, timeout=15, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if process.returncode:
            raise RuntimeError("Cannot inspect LAE-DINO environment: " + process.stderr)
        result["hbb_environment"] = {"backend": hbb["backend"], **json.loads(process.stdout)}
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.free", "--format=csv,noheader"],
                         capture_output=True, text=True, timeout=15)
    result["gpu_query"] = gpu.stdout if gpu.returncode == 0 else gpu.stderr
    return result


def tool_registry(config):
    from .tools import ToolRegistry
    return ToolRegistry(config["weights_dir"], device=config["tool_device"], hbb=config["hbb"],
                        segmentation=config.get("segmentation"), obb=config.get("obb"))


def write_report(run_dir, statuses):
    report = {
        "sample_count": len(statuses),
        "completed": sum(s["execution_status"] == "completed" for s in statuses),
        "failed": sum(s["execution_status"] != "completed" for s in statuses),
        "empty_graphs": sum(s["n_nodes"] == 0 for s in statuses),
        "nonempty_graphs": sum(s["n_nodes"] > 0 for s in statuses),
        "total_nodes": sum(s["n_nodes"] for s in statuses),
        "total_edges": sum(s["n_edges"] for s in statuses),
        "tool_calls": dict(Counter(name for s in statuses for name in s["tool_calls"])),
        "limitations": dict(Counter(item for s in statuses for item in s["limitations"])),
        "total_sample_seconds": round(sum(s["elapsed_seconds"] for s in statuses), 3),
        "claim": "Engineering execution and graph validity; no accuracy threshold or QA evaluation",
    }
    save_json(run_dir / "report.json", report)
    return report


def run(config, args):
    if config.get("upstream", {}).get("mode") == "react_extraction":
        from .upstream_cli import run_dataset
        return run_dataset(config, args)
    from .agent import run_sample
    from .planner import Planner
    # Historical records remain verifiable, but new runs emit one graph schema.
    config = dict(config)
    if config.get("graph_mode", "spatial_v2") != "spatial_v2":
        raise ValueError("New upstream runs require spatial_v2; use historical artifacts for legacy replay")
    config["graph_mode"] = "spatial_v2"
    inputs = load_inputs(config["dataset_dir"], args.split, allow_prepared_fields=True)
    requested_count = len(inputs)
    if args.limit is not None:
        if args.limit < 1:
            raise ValueError("--limit must be positive")
        inputs = inputs[:args.limit]
    run_id = args.run_id or datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S") + "_" + args.split
    if Path(run_id).name != run_id:
        raise ValueError("run_id must be a directory name")
    run_dir = Path(config["output_root"]) / run_id
    if run_dir.exists() and any(run_dir.iterdir()):
        raise FileExistsError(f"Run directory already exists: {run_dir}; choose a new --run-id")
    run_dir.mkdir(parents=True, exist_ok=True)
    resolved = {**config, "split": args.split, "limit": args.limit, "requested_count": requested_count,
                "input_ids": [s["sample_id"] for s in inputs],
                "input_sha256": sha256(Path(config["dataset_dir"]) / "inputs.jsonl"),
                "skill_sha256": sha256(config["skill_path"]),
                "planner_prompt_sha256": sha256(config["planner_prompt"]),
                "reference_sha256": None}
    save_json(run_dir / "run_config.json", resolved)
    save_json(run_dir / "environment.json", environment(config))
    with tool_registry(config) as registry:
        capabilities = registry.capabilities()
        save_json(run_dir / "tool_capabilities.json", capabilities)
        planner = Planner(config["planner"])
        planner.client.models.list()
        from .spatial_graph import SYSTEM_TEMPLATE as system_template
        prompt = Path(config["planner_prompt"]).read_text() + "\n\n工具skill说明：\n" + Path(config["skill_path"]).read_text()
        records, statuses, measurements = [], [], []
        started = time.monotonic()
        for index, sample in enumerate(inputs, 1):
            record, status, measured = run_sample(sample, planner, registry, capabilities, config, run_dir, system_template, prompt)
            records.append(record)
            statuses.append(status)
            measurements.append(measured)
            save_jsonl(run_dir / "graph.jsonl", records)
            save_jsonl(run_dir / "sample_status.jsonl", statuses)
            save_jsonl(run_dir / "measured_nodes.jsonl", measurements)
            write_report(run_dir, statuses)
            print(json.dumps({"progress": f"{index}/{len(inputs)}", **status}, ensure_ascii=False), flush=True)
    report = write_report(run_dir, statuses)
    report["wall_seconds"] = round(time.monotonic() - started, 3)
    from .validation import validate_run
    validation = validate_run(run_dir, config["dataset_dir"], config["reference_graph"])
    report["validation_passed"] = validation["passed"]
    save_json(run_dir / "report.json", report)
    print(json.dumps({"run_dir": str(run_dir), "report": report}, ensure_ascii=False, indent=2), flush=True)
    return 0 if report["failed"] == 0 and validation["passed"] else 1


def check_tools(config, args):
    inputs = load_inputs(config["dataset_dir"], "smoke")
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tool_registry(config) as registry:
        capabilities = registry.capabilities()
        save_json(output / "tool_capabilities.json", capabilities)
        # Select images without labels; exercise different scenes for each model.
        selected = inputs[:3]
        statuses = []
        for name, sample in zip(capabilities, selected):
            arguments = {}
            if "categories" in capabilities[name].get("required_arguments", []):
                arguments = {"categories": capabilities[name]["supported_categories"]}
            if name == "segment_objects" and capabilities[name].get("backend") == "sam3":
                hbb = registry.call("hbb_detect", sample["image"],
                                    {"categories": capabilities["segment_objects"]["supported_categories"]}, output / name / "hbb")
                save_json(output / name / "hbb" / "observation.json", hbb)
                categories = sorted({d["category"] for d in hbb["detections"]}
                                    & set(capabilities[name]["supported_categories"]))
                if not categories:
                    raise ValueError("SAM3 tool check has no supported HBB boxes on the selected image")
                arguments = {"categories": categories}
            observation = registry.call(name, sample["image"], arguments, output / name)
            save_json(output / name / "observation.json", observation)
            entry = {"tool": name, "backend": observation["backend"], "sample_id": sample["sample_id"],
                     "status": observation["status"], "detections": len(observation["detections"]),
                     "model_sha256": observation["model_sha256"]}
            statuses.append(entry)
            print(json.dumps(entry, ensure_ascii=False), flush=True)
    save_json(output / "report.json", {"checks": statuses, "passed": all(s["status"] == "ok" for s in statuses)})
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "preflight", "check-tools", "run", "validate"])
    parser.add_argument("--config", default=str(ROOT / "configs/default.yaml"))
    parser.add_argument("--split", choices=["all", "smoke"], default="smoke")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--run-id")
    parser.add_argument("--run-dir")
    parser.add_argument("--output-dir", default=str(ROOT / "output/tool_checks"))
    parser.add_argument("--dataset-dir", help="Override the input directory for run/validate")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.dataset_dir:
        if args.command not in {"run", "validate"}:
            parser.error("--dataset-dir is only valid for run/validate")
        config["dataset_dir"] = str(Path(args.dataset_dir).expanduser().resolve(strict=True))
    # Bind tools before importing torch or Ultralytics; planner uses its own process.
    if config.get("upstream", {}).get("mode") == "react_extraction":
        from .upstream_cli import configure_environment
        configure_environment(config)
    else:
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", config["physical_tool_gpu"])
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache/ultralytics"))
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
    os.environ.setdefault("MPLBACKEND", "Agg")
    if args.command == "prepare":
        value = prepare_dataset(config["gold_root"], config["images_root"], config["dataset_dir"])
        print(json.dumps({key: value[key] for key in ["sample_count", "group_counts", "image_size_counts", "smoke"]}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "preflight":
        if config.get("upstream", {}).get("mode") == "react_extraction":
            from .vlm_backend import Qwen4Backend
            target = ROOT / "output/upstream_preflight" / datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S")
            with Qwen4Backend(config["upstream"]["backend"], target):
                print(json.dumps({"passed": True, "runtime_dir": str(target)}))
            return 0
        from .planner import Planner
        import torch
        result = environment(config)
        result["cuda_available"] = torch.cuda.is_available()
        if not result["cuda_available"]:
            raise RuntimeError("Tool GPU is not accessible")
        result["models"] = Planner(config["planner"]).client.models.list().model_dump(mode="json")
        save_json(ROOT / "output/runtime_preflight.json", result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "check-tools":
        return check_tools(config, args)
    if args.command == "run":
        return run(config, args)
    if not args.run_dir:
        parser.error("validate requires --run-dir")
    if config.get("upstream", {}).get("mode") == "react_extraction":
        from .upstream_cli import validate_upstream_run
        value = validate_upstream_run(args.run_dir)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0 if value["passed"] else 1
    from .validation import validate_run
    value = validate_run(args.run_dir, config["dataset_dir"], config["reference_graph"])
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return 0 if value["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
