"""Transition boundary driver; downstream code and runtime stay independent."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

from .trace import save_json


def run_frozen_downstream(config, sample, graph, output_dir, *, max_tokens=4096, max_model_len=16384, thinking=True):
    output = Path(output_dir).resolve()
    interpreter = Path(config["downstream_python"])
    if not interpreter.is_file():
        raise ValueError("Missing fixed downstream interpreter: " + str(interpreter))
    payload = output.parent / "downstream_input.json"
    save_json(payload, {"sample_id": sample["sample_id"], "query": sample["question"], "TEXT": graph})
    command = [str(interpreter), "-B", "-m", "rs_agent.downstream_cli", "run", "--input", str(payload),
               "--output-dir", str(output), "--base-url", config["planner"]["base_url"],
               "--model", config["planner"]["model"], "--max-tokens", str(max_tokens),
               "--max-model-len", str(max_model_len)]
    if not thinking:
        command.append("--no-thinking")
    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    save_json(output.parent / "downstream_command.json", {"command": command, "interpreter": str(interpreter),
              "reason": "Keep downstream model/prompts/code and Transformers runtime fixed during upstream migration"})
    with (output.parent / "downstream_stdout.log").open("w") as stdout, (output.parent / "downstream_stderr.log").open("w") as stderr:
        process = subprocess.run(command, cwd=root, env=env, stdout=stdout, stderr=stderr, timeout=2100)
    if not (output / "answer.json").is_file() or not (output / "summary.json").is_file():
        raise RuntimeError("Fixed downstream driver did not produce an answer; inspect its logs")
    answer = json.loads((output / "answer.json").read_text())
    summary = json.loads((output / "summary.json").read_text())
    return {"status": answer["status"], "answer": answer, "model_call_count": summary["model_call_count"],
            "driver_exit_code": process.returncode, "downstream_interpreter": str(interpreter)}
