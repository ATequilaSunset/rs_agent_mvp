"""Continue an interrupted GT-HBB run, preserving only complete question checkpoints."""
import argparse
from pathlib import Path
import re
import shutil

import run_gt_hbb as gt
from wrj_scripts.exp8_runtime import save, sha256


def run_id(value):
    if not re.fullmatch(r"live_gt_hbb_[a-zA-Z0-9_-]+", value):
        raise argparse.ArgumentTypeError("Expected a GT-HBB run ID")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-run", required=True, type=run_id)
    parser.add_argument("--run-id", required=True, type=run_id)
    args = parser.parse_args()
    exp = gt.exp9
    source = exp.QWEN4_RESULTS / args.from_run
    dest = exp.QWEN4_RESULTS / args.run_id
    if dest.exists() or (source / "benchmark_evaluation.json").exists():
        parser.error("Use an interrupted, unscored source and a fresh destination")
    before = exp.read(source / "config.json")
    if before["dry_run"] or before["run_id"] != args.from_run or before["common"]["base_url"] != "local":
        parser.error("Only local live runs may be continued")
    checkpoints = {}
    for sid in gt.CASES:
        folders = [source / c / "samples" / sid for c in gt.CONDITIONS]
        if all((p / "result.json").is_file() for p in folders):
            checkpoints[sid] = folders
    if not checkpoints or len(checkpoints) == len(gt.CASES):
        parser.error("A continuation requires both completed and unfinished questions")

    old_loader, execute = exp.load_frozen_dataset, exp.execute_case
    audit = {"source": args.from_run, "source_config_sha256": sha256(source / "config.json"),
             "resume_script_sha256": sha256(Path(__file__)), "checkpoint_questions": list(checkpoints),
             "live_questions": [s for s in gt.CASES if s not in checkpoints],
             "unfinished_requests": [str(p.relative_to(source)) for p in source.glob("*/samples/*/*/attempt.json")
                                     if exp.read(p)["status"] == "request_started"],
             "checkpoint_results": {}}
    prior, live = [], []

    def continue_case(query, graph, condition, plan, folder, *params):
        sid = query["sample_id"]
        if sid not in checkpoints:
            result = execute(query, graph, condition, plan, folder, *params)
            live.extend(result["actual_completion_attempts"])
            return result
        after = exp.read(dest / "config.json")
        if {**before, "run_id": args.run_id} != after:
            raise ValueError("Source, model, sampling parameters or code changed")
        src = source / folder.relative_to(dest)
        if (exp.read(src / "input_record.json") != {"query": query, "TEXT": graph}
                or exp.read(src / "plan.json") != plan):
            raise ValueError("Checkpoint graph or request plan changed")
        result = exp.read(src / "result.json")
        if (result["sample_id"] != sid or result["condition"] != condition
                or result["status"] in {"api_error", "pipeline_error"}):
            raise ValueError("Inconsistent or failed checkpoint")
        for step, attempt in enumerate(result["actual_completion_attempts"], 1):
            path = src / f"{step:02d}_{attempt['stage']}"
            if (attempt["status"] != "completed" or exp.read(path / "attempt.json") != attempt
                    or sha256(path / "request.json") != attempt["request_sha256"]
                    or sha256(path / "response.json") != attempt["response_sha256"]):
                raise ValueError("Incomplete checkpoint transport")
        # Do not call the model, decode a cached response or rerun the pipeline
        # for a terminal step. All conditions of a question stay together.
        shutil.copytree(src, folder)
        prior.extend(result["actual_completion_attempts"])
        audit["checkpoint_results"][str(src.relative_to(source))] = sha256(src / "result.json")
        save(dest / "continuation.json", audit)
        print("Restored complete question", condition, sid, flush=True)
        return result

    argv = ["--version-id", gt.VERSION, "--run-id", args.run_id]
    for sid in gt.CASES:
        argv.extend(["--sample-id", sid])
    for condition in gt.CONDITIONS:
        argv.extend(["--condition", condition])
    try:
        exp.load_frozen_dataset = gt.load_annotations
        exp.execute_case = continue_case
        status = exp.main(argv)
    finally:
        exp.load_frozen_dataset, exp.execute_case = old_loader, execute
    if status == 0:
        summary = exp.read(dest / "summary.json")
        summary["completed_run_physical_usage"] = summary["session_physical_usage"]
        summary["session_physical_usage"] = exp.usage(live)
        summary["checkpoint_physical_usage"] = exp.usage(prior)
        summary["continuation"] = audit
        save(dest / "summary.json", summary)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
