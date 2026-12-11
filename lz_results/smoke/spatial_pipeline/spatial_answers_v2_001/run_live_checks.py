"""Real Qwen downstream checks on unchanged saved graphs; no detector reruns."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
deadline = time.monotonic() + 360
while True:
    try:
        with urllib.request.urlopen("http://127.0.0.1:18000/v1/models", timeout=3) as response:
            models = json.load(response)
        model = next(m for m in models["data"] if m["id"] == "qwen3-32b")
        if model.get("max_model_len", 0) < 24576:
            raise ValueError("Service context does not match the prepared requests")
        break
    except OSError:
        if time.monotonic() >= deadline:
            raise TimeoutError("Local service did not become ready")
        time.sleep(4)
(BASE / "service_models.json").write_text(json.dumps(models, indent=2) + "\n")
cases = json.loads((BASE / "cases.json").read_text())
rows = []
for case in cases:
    name = case["name"]
    source = Path(case["source"])
    command = [sys.executable, "-m", "rs_agent.downstream_cli", "run", "--input", str(source),
               "--output-dir", str(BASE / name), "--max-model-len", "24576"]
    print(json.dumps({"stage": "live", "case": name, "input_tokens": case["input_tokens"]}), flush=True)
    (BASE / (name + "_command.json")).write_text(json.dumps({"argv": command, "cwd": str(ROOT)}, indent=2) + "\n")
    process = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (BASE / (name + "_run.log")).write_text(process.stdout)
    answer = json.loads((BASE / name / "answer.json").read_text())
    request = json.loads((BASE / name / "request.json").read_text())
    prepared = json.loads((BASE / (name + "_prepare") / "request.json").read_text())
    assert request["messages"] == prepared["messages"]
    rows.append({"case": name, "source": str(source), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                 "gt_object_measurements_used": case["source_contains_gt_objects"], "upstream_repeated": False,
                 "graph_and_original_question_unchanged": True, "status": answer["status"],
                 "answer_type": answer.get("answer_type"), "reference_ids": answer.get("reference_ids"),
                 "target_ids": answer["target_ids"], "value": answer.get("value"),
                 "angle_evidence": answer.get("angle_evidence"), "raw_answer": answer.get("raw_answer"),
                 "model_call_count": answer["model_call_count"], "cli_exit_code": process.returncode})
    (BASE / "summary.json").write_text(json.dumps({"python": sys.executable, "cases": rows,
             "automatic_model_retries": 0, "expected_answers_supplied_to_model": False}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"stage": "completed", **rows[-1]}, ensure_ascii=False), flush=True)
