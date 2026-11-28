"""Start the planner as a detached process and record its PID and log path."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gpus", default="0,1")
    parser.add_argument("--port", type=int, default=18000)
    parser.add_argument("--max-model-len", type=int, default=8192)
    parser.add_argument("--gpu-memory-utilization", type=float, default=0.90)
    parser.add_argument("--reasoning-parser", default="")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    output = root / "output/planner"
    output.mkdir(parents=True, exist_ok=True)
    launch_path = output / "launch.json"
    if launch_path.exists():
        previous = json.loads(launch_path.read_text())
        try:
            os.kill(previous["pid"], 0)
        except ProcessLookupError:
            pass
        else:
            proc = Path("/proc") / str(previous["pid"])
            try:
                stat = (proc / "stat").read_text()
                state = stat[stat.rfind(")") + 2:].split()[0]
            except FileNotFoundError:
                state = None
            if state not in (None, "Z"):
                raise SystemExit(f"Previously launched PID is still alive: {previous['pid']}")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", args.port))
    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = args.gpus
    env["PLANNER_PORT"] = str(args.port)
    env["PLANNER_MAX_MODEL_LEN"] = str(args.max_model_len)
    env["PLANNER_GPU_MEMORY_UTILIZATION"] = str(args.gpu_memory_utilization)
    env["PLANNER_REASONING_PARSER"] = args.reasoning_parser
    log_path = output / "server.log"
    with log_path.open("ab", buffering=0) as log:
        process = subprocess.Popen(
            ["bash", str(root / "scripts/serve_planner.sh")],
            cwd=root,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    launch = {
        "pid": process.pid,
        "gpus": args.gpus,
        "port": args.port,
        "max_model_len": args.max_model_len,
        "gpu_memory_utilization": args.gpu_memory_utilization,
        "reasoning_parser": args.reasoning_parser or None,
        "base_url": f"http://127.0.0.1:{args.port}/v1",
        "model": "qwen3-32b",
        "model_path": "/data/lz/models/Qwen3-32B",
        "interpreter": env.get("RS_AGENT_PYTHON", "/data/wgq/anaconda3/envs/rs_agent/bin/python"),
        "log_path": str(log_path),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    launch_path.write_text(json.dumps(launch, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(launch, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
