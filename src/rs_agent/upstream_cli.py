"""Run upstream extraction and the independent spatial_v2 transition, not downstream."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import traceback

from .cli import ROOT, load_config, tool_registry
from .trace import save_json, save_jsonl, sha256


def configure_environment(config):
    upstream = config["upstream"]
    # Must run before CUDA is initialized; no implicit fallback to other GPUs.
    os.environ["CUDA_VISIBLE_DEVICES"] = upstream["physical_gpus"]
    os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    for name, value in {"YOLO_CONFIG_DIR": ".cache/ultralytics", "MPLCONFIGDIR": ".cache/matplotlib",
                        "HF_HOME": ".cache/upstream-hf", "HF_MODULES_CACHE": ".cache/upstream-hf/modules"}.items():
        os.environ.setdefault(name, str(ROOT / value))
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    extra = Path(upstream["backend"].get("extra_python_path", ROOT / ".cache/upstream-python"))
    if not extra.is_absolute():
        extra = ROOT / extra
    if extra.is_dir():
        import sys
        sys.path.insert(0, str(extra))


def read_public_inputs(path):
    path = Path(path).resolve(strict=True)
    samples = []
    from PIL import Image
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if not {"sample_id", "image", "question"} <= set(row) or set(row) - {"sample_id", "image", "question", "image_size"}:
            raise ValueError("Public inputs contain only sample_id/image/question/optional image_size")
        if not isinstance(row["question"], str) or not row["question"].strip():
            raise ValueError("Question must be nonempty text")
        image = (path.parent / row["image"]).resolve(strict=True)
        if Path(row["image"]).is_absolute() or not image.is_relative_to(path.parent):
            raise ValueError("Public JSONL images must be relative and stay inside its directory")
        with Image.open(image) as im:
            size = {"width": im.width, "height": im.height}
        if row.get("image_size", size) != size:
            raise ValueError("Image size mismatch")
        samples.append({**row, "image": str(image), "image_size": size})
    return samples


def run_samples(config, samples, output_dir, *, backend=None):
    if config.get("graph_mode") != "spatial_v2" or config.get("upstream", {}).get("mode") != "react_extraction":
        raise ValueError("New extraction runs require react_extraction with spatial_v2")
    if not samples:
        raise ValueError("No samples selected")
    identifiers = [s["sample_id"] for s in samples]
    if len(set(identifiers)) != len(identifiers) or any(not isinstance(i, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", i) for i in identifiers):
        raise ValueError("Sample IDs must be unique safe directory names")
    output = Path(output_dir).resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Refuse to overwrite nonempty run: " + str(output))
    output.mkdir(parents=True, exist_ok=True)
    if backend is None:
        configure_environment(config)
    save_json(output / "config.json", config)
    protected = [ROOT / "src/rs_agent/downstream.py", ROOT / "src/rs_agent/spatial_downstream.py",
                 *sorted((ROOT / "prompts").glob("downstream*"))]
    save_json(output / "downstream_before.json", {str(p): sha256(p) for p in protected})
    save_json(output / "source_sha256.json", {str(p.relative_to(ROOT)): sha256(p) for p in
        [*sorted((ROOT / "src/rs_agent").glob("*.py")), Path(config["upstream"]["prompt_path"])]})
    from .extraction_graph import extractions_to_graph
    from .multimodal_planner import MultimodalPlanner
    from .spatial_graph import make_spatial_record, SYSTEM_TEMPLATE
    from .agent import run_extraction_sample
    from .vlm_backend import Qwen4Backend
    records, statuses = [], []
    try:
        # An end-to-end caller owns the model until after graph validation and QA.
        session = (nullcontext(backend) if backend is not None else
                   Qwen4Backend(config["upstream"]["backend"], output / "runtime"))
        with session as backend, tool_registry(config) as registry:
            planner = MultimodalPlanner(backend, config["upstream"]["prompt_path"],
                decision_tokens=config["upstream"].get("decision_tokens", 1024),
                perception_tokens=config["upstream"].get("perception_tokens", 384))
            planner.zoom_enabled = config["upstream"].get("zoom_in") is True
            for sample in samples:
                folder = output / "samples" / sample["sample_id"]
                folder.mkdir(parents=True)
                status, extraction = run_extraction_sample(sample, planner, registry, folder / "upstream",
                    policy=config.get("spatial_policy"), iou_threshold=config.get("fusion_iou_threshold", .5),
                    step_timeout_seconds=config["upstream"].get("step_timeout_seconds", 300))
                if status["status"] == "completed":
                    graph = extractions_to_graph(extraction, policy=config.get("spatial_policy"),
                                                  iou_threshold=config.get("fusion_iou_threshold", .5))
                    save_json(folder / "transition/graph.json", graph)
                    record = make_spatial_record(sample["sample_id"], sample["question"], graph, SYSTEM_TEMPLATE)
                    save_json(folder / "transition/record.json", record)
                    records.append(record)
                    status["transition_passed"] = True
                else:
                    status["transition_passed"] = False
                statuses.append(status)
                save_jsonl(output / "graph.jsonl", records)
                save_json(output / "report.json", {"cases": statuses, "downstream_called": False,
                    "graph_protocol": "spatial_v2", "answer_protocol": "spatial_answers_v2"})
                print(json.dumps(status, ensure_ascii=False), flush=True)
    except Exception as error:
        save_json(output / "error.json", {"error": repr(error), "traceback": traceback.format_exc()})
        raise
    after = {str(p): sha256(p) for p in protected}
    before = json.loads((output / "downstream_before.json").read_text())
    save_json(output / "downstream_integrity.json", {"passed": before == after})
    validation = validate_upstream_run(output)
    save_json(output / "validation.json", validation)
    return 0 if validation["passed"] and all(s["status"] == "completed" for s in statuses) else 1


def validate_upstream_run(output_dir):
    from .extraction import ExtractionState, normalize_requirements, validate_extractions
    from .extraction_graph import extractions_to_graph
    from .upstream import check_decision
    from .task_evidence import question_evidence_policy
    output = Path(output_dir)
    config = json.loads((output / "config.json").read_text())
    report = json.loads((output / "report.json").read_text())
    errors = []
    integrity = json.loads((output / "downstream_integrity.json").read_text())
    if integrity.get("passed") is not True:
        errors.append({"error": "Downstream source integrity check failed"})
    for status in report["cases"]:
        root = output / "samples" / status["sample_id"]
        try:
            if status.get("downstream_called") is not False:
                raise ValueError("Upstream validation cannot include a downstream model call")
            c = status["counters"]
            zoom_limit = 2 if config["upstream"].get("zoom_in") is True else 0
            if not 0 <= c["acquisition_slots_used"] <= 3 or not 1 <= c["main_decision_requests"] <= 4 + zoom_limit:
                raise ValueError("Acquisition/decision budget exceeded")
            trace = json.loads((root / "upstream/trace.json").read_text())
            if len(trace["rounds"]) != c["main_decision_requests"] or trace["counters"] != c:
                raise ValueError("Missing decision trace")
            slots = zooms = 0
            for index, entry in enumerate(trace["rounds"]):
                if entry["round"] != index+1 or entry["read_only"] != (slots >= 3):
                    raise ValueError("Decision trace has inconsistent round/budget state")
                if entry.get("zoom_slot_consumed"):
                    zooms += 1
                    if (zooms > zoom_limit or entry["read_only"] or entry.get("slot_consumed")
                            or entry["decision"].get("name") != "zoom_in"
                            or (index and trace["rounds"][index-1].get("zoom_slot_consumed"))):
                        raise ValueError("Invalid ZoomIn budget or consecutive ZoomIn")
                elif entry.get("slot_consumed"):
                    if slots >= 3 or entry.get("finish_accepted") or entry.get("failed_finish_accepted"):
                        raise ValueError("Read-only/accepted finish consumed an acquisition slot")
                    slots += 1
                elif not entry["read_only"] and not entry.get("finish_accepted"):
                    raise ValueError("Rejected decision did not consume its acquisition slot")
                if (entry.get("finish_accepted") or entry.get("failed_finish_accepted")) and index != len(trace["rounds"])-1:
                    raise ValueError("Decisions continued after accepted finish")
                if entry.get("failed_finish_accepted") and (not entry["read_only"] or entry.get("error")):
                    raise ValueError("Normal failed finish must be read-only and have no validation error")
            if slots != c["acquisition_slots_used"] or zooms != c.get("zoom_slots_used", 0):
                raise ValueError("Acquisition counter differs from its trace")
            file = "extraction_results.json" if status["status"] == "completed" else "extraction_results.partial.json"
            extraction = json.loads((root / "upstream" / file).read_text())
            validate_extractions(extraction, policy=config.get("spatial_policy"))
            requirements = json.loads((root / "upstream/requirements.json").read_text())
            if status["requirements"] != requirements or (requirements and normalize_requirements(requirements) != requirements):
                raise ValueError("Requirement audit disagrees with final status")
            state = ExtractionState(extraction["image"], policy=config.get("spatial_policy"))
            state.localization_first = "geometry_convention" in extraction
            state.task_policy = question_evidence_policy(json.loads((root / "upstream/request.json").read_text())["question"],
                                                         partitioned_geometry=state.localization_first)
            state.requirements, state.objects, state.observations = requirements, extraction["objects"], extraction["observations"]
            if status["status"] == "completed":
                if not trace["rounds"][-1].get("finish_accepted"):
                    raise ValueError("No accepted finish")
                # Recheck all candidates from saved facts, independently of the
                # model's evidence_sufficient flag and the recorded status.
                check_decision(trace["rounds"][-1]["decision"], state, read_only=True)
                if status["missing_evidence"] or status["objects"] != len(state.objects):
                    raise ValueError("Completed status disagrees with final object evidence")
                actual = json.loads((root / "transition/graph.json").read_text())
                expected = extractions_to_graph(extraction, policy=config.get("spatial_policy"),
                                               iou_threshold=config.get("fusion_iou_threshold", .5),
                                               graph_revision=actual["metadata"]["graph_revision"])
                if actual != expected:
                    raise ValueError("Graph differs from its extraction results")
            else:
                if (root / "transition").exists():
                    raise ValueError("Failed extraction entered normal transition")
                if trace["rounds"][-1].get("failed_finish_accepted"):
                    if (status.get("failure") != "budget_exhausted_with_incomplete_evidence"
                            or check_decision(trace["rounds"][-1]["decision"], state, read_only=True) != "finish_failed"):
                        raise ValueError("Normal failure termination disagrees with its saved evidence")
        except (ValueError, OSError, KeyError, TypeError) as error:
            errors.append({"sample_id": status["sample_id"], "error": str(error)})
    return {"passed": not errors, "errors": errors, "cases": len(report["cases"]),
            "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}


def run_dataset(config, args):
    from .data import load_inputs
    from datetime import datetime
    from zoneinfo import ZoneInfo
    samples = load_inputs(config["dataset_dir"], args.split, allow_prepared_fields=True)
    if args.limit is not None:
        if args.limit < 1:
            raise ValueError("limit must be positive")
        samples = samples[:args.limit]
    run_id = args.run_id or datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", run_id):
        raise ValueError("Invalid run ID")
    return run_samples(config, samples, Path(config["output_root"]) / run_id)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/react_extraction.yaml"))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input-jsonl", type=Path)
    source.add_argument("--image", type=Path)
    source.add_argument("--validate-dir", type=Path)
    parser.add_argument("--question")
    parser.add_argument("--sample-id", action="append")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    if args.validate_dir:
        result = validate_upstream_run(args.validate_dir)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["passed"] else 1
    config = load_config(args.config)
    if not args.output_dir:
        parser.error("--output-dir is required for inference")
    if args.input_jsonl:
        samples = read_public_inputs(args.input_jsonl)
        if args.sample_id:
            samples = [s for s in samples if s["sample_id"] in args.sample_id]
            if {s["sample_id"] for s in samples} != set(args.sample_id):
                parser.error("Some requested sample IDs were not found")
    else:
        if not args.question or len(args.sample_id or []) != 1:
            parser.error("--image requires --question and exactly one --sample-id")
        samples = [{"sample_id": args.sample_id[0], "image": str(args.image.resolve(strict=True)), "question": args.question}]
    return run_samples(config, samples, args.output_dir)


if __name__ == "__main__":
    raise SystemExit(main())
