"""SR14 upstream experiment using the existing CLI in the current environment."""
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
        if "qwen3-32b" not in [m["id"] for m in models["data"]]:
            raise ValueError("Unexpected model service")
        break
    except OSError:
        if time.monotonic() >= deadline:
            raise TimeoutError("Local Planner service did not become ready")
        time.sleep(4)
(BASE / "service_models.json").write_text(json.dumps(models, indent=2) + "\n")
command = [sys.executable, "-m", "rs_agent.cli", "run", "--config", str(BASE / "runtime_config.yaml"),
           "--split", "all", "--limit", "1", "--run-id", "upstream"]
(BASE / "command.json").write_text(json.dumps({"argv": command, "cwd": str(ROOT), "python": sys.executable}, indent=2) + "\n")
print(json.dumps({"stage": "upstream", "question_id": "SR14", "python": sys.executable}), flush=True)
process = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
(BASE / "run.log").write_text(process.stdout)
print(process.stdout, end="", flush=True)
raise SystemExit(process.returncode)
