"""Run the current pipeline unchanged for SR16; never supply annotation facts."""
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
            raise TimeoutError("Local Qwen service did not become ready")
        time.sleep(4)
(BASE / "service_models.json").write_text(json.dumps(models, indent=2) + "\n")
command = [sys.executable, "scripts/run_spatial_end_to_end.py", "--input-jsonl",
           "dataset/DIOR_spatial_reasoning_pilot/inputs.jsonl", "--sample-id", "dior-spatial-SR16",
           "--output-dir", str(BASE / "current_framework")]
(BASE / "command.json").write_text(json.dumps({"argv": command, "cwd": str(ROOT), "python": sys.executable}, indent=2) + "\n")
print(json.dumps({"stage": "end_to_end", "sample_id": "dior-spatial-SR16", "python": sys.executable}), flush=True)
process = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
(BASE / "run.log").write_text(process.stdout)
print(process.stdout, end="", flush=True)
raise SystemExit(process.returncode)
