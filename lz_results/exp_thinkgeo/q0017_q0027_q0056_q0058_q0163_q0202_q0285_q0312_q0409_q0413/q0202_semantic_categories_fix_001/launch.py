"""Launch q0202 with semantic vehicle subcategories with 1024-pixel Planner previews and original tool images."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def gpu():
    result = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.used,memory.free,utilization.gpu",
                             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15)
    return {"at": now(), "returncode": result.returncode, "csv": result.stdout, "stderr": result.stderr}


def main():
    command = [sys.executable, "-B", "-u", "-m", "rs_agent.upstream_cli", "--config", str(BASE / "config.yaml"),
        "--input-jsonl", str(BASE / "inputs/inputs.jsonl"), "--output-dir", str(BASE / "run_001")]
    environment = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                   "CUDA_VISIBLE_DEVICES": "3,6,0,1,7,4", "CUDA_DEVICE_ORDER": "PCI_BUS_ID"}
    audit = {"started_at": now(), "command": command, "cwd": str(ROOT),
             "CUDA_VISIBLE_DEVICES": environment["CUDA_VISIBLE_DEVICES"], "native_config_modified": False,
             "model": "Qwen4-35B-A3B", "scope": "native upstream + existing spatial_v2 transition; no downstream model"}
    (BASE / "run_command_run_001.json").write_text(json.dumps(audit, indent=2) + "\n")
    samples = [gpu()]
    (BASE / "gpu_before_run_001.json").write_text(json.dumps(samples[0], indent=2) + "\n")
    start = time.monotonic()
    with (BASE / "inference_run_001.log").open("w") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        (BASE / "native_process_run_001.json").write_text(json.dumps({"pid": process.pid, "started_at": now(), "command": command}, indent=2) + "\n")
        print(f"NATIVE_STARTED pid={process.pid}", flush=True)
        while process.poll() is None:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                samples.append(gpu())
                (BASE / "gpu_monitor_run_001.json").write_text(json.dumps(samples, indent=2) + "\n")
        code = process.returncode
    after = gpu()
    (BASE / "gpu_after_run_001.json").write_text(json.dumps(after, indent=2) + "\n")
    samples.append(after)
    (BASE / "gpu_monitor_run_001.json").write_text(json.dumps(samples, indent=2) + "\n")
    result = {**audit, "finished_at": now(), "returncode": code,
              "elapsed_seconds": time.monotonic() - start}
    (BASE / "execution_run_001.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
