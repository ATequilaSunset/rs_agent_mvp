"""Retry only downstream with sufficient context, reusing the saved full graph."""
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
        target = next(m for m in models["data"] if m["id"] == "qwen3-32b")
        if target.get("max_model_len", 0) < 16384:
            raise ValueError("The running service context is still too small")
        break
    except OSError:
        if time.monotonic() >= deadline:
            raise TimeoutError("16K local Qwen service did not become ready")
        time.sleep(4)
(BASE / "service_models_16k.json").write_text(json.dumps(models, indent=2) + "\n")
command = [sys.executable, "-m", "rs_agent.downstream_cli", "run", "--input",
           str(BASE / "current_framework/downstream_input.json"), "--output-dir",
           str(BASE / "downstream_context16k"), "--max-model-len", "16384"]
(BASE / "downstream_command_16k.json").write_text(json.dumps({"argv": command, "cwd": str(ROOT), "python": sys.executable}, indent=2) + "\n")
print(json.dumps({"stage": "downstream", "sample_id": "dior-spatial-SR16", "max_model_len": 16384}), flush=True)
process = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
(BASE / "downstream_run_16k.log").write_text(process.stdout)
print(process.stdout, end="", flush=True)
raise SystemExit(process.returncode)
