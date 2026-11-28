"""Stop only the verified, detached planner process group owned by this project."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time


ROOT = Path(__file__).resolve().parent.parent


def processes_in_group(group):
    result = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            stat = (path / "stat").read_text()
            fields = stat[stat.rfind(")") + 2:].split()
            if int(fields[2]) == group and fields[0] != "Z":
                result.append({"pid": int(path.name), "state": fields[0],
                               "name": (path / "comm").read_text().strip()})
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return sorted(result, key=lambda item: item["pid"])


def gpu_snapshot(gpus):
    result = subprocess.run(
        ["nvidia-smi", "-i", gpus, "--query-gpu=index,memory.used,memory.free", "--format=csv,noheader"],
        text=True, capture_output=True, timeout=20,
    )
    return {"returncode": result.returncode, "output": result.stdout.strip(), "error": result.stderr.strip()}


def main():
    launch_path = ROOT / "output/planner/launch.json"
    launch = json.loads(launch_path.read_text())
    pid = int(launch["pid"])
    report = {"target_pid": pid, "model_path": launch["model_path"], "port": launch["port"],
              "gpus": launch["gpus"], "started_at_utc": datetime.now(timezone.utc).isoformat()}
    try:
        report["gpu_before"] = gpu_snapshot(launch["gpus"])
        members = processes_in_group(pid)
        report["group_members_before"] = members
        if members:
            proc = Path("/proc") / str(pid)
            args = [item.decode() for item in (proc / "cmdline").read_bytes().split(b"\0") if item]
            expected_model = str(Path(launch["model_path"]).resolve())
            expected_interpreter = Path(launch["interpreter"]).resolve()
            if (proc / "exe").resolve() != expected_interpreter:
                raise RuntimeError("PID interpreter does not match the project's recorded interpreter")
            if (proc / "cwd").resolve() != ROOT:
                raise RuntimeError("PID working directory does not match this project")
            if "vllm.entrypoints.openai.api_server" not in args:
                raise RuntimeError("PID is not the recorded vLLM API server")
            for flag, value in [("--model", expected_model), ("--port", str(launch["port"])),
                                ("--served-model-name", launch["model"])]:
                if flag not in args or args[args.index(flag) + 1] != value:
                    raise RuntimeError(f"PID has unexpected {flag}")
            if os.getpgid(pid) != pid or os.getsid(pid) != pid:
                raise RuntimeError("PID is not the leader of its own detached process group/session")
            report["identity_verified"] = True
            os.killpg(pid, signal.SIGTERM)
            report["signal"] = "SIGTERM"
            deadline = time.monotonic() + 30
            while processes_in_group(pid) and time.monotonic() < deadline:
                time.sleep(0.5)
            if processes_in_group(pid):
                os.killpg(pid, signal.SIGKILL)
                report["escalated_signal"] = "SIGKILL"
                deadline = time.monotonic() + 10
                while processes_in_group(pid) and time.monotonic() < deadline:
                    time.sleep(0.5)
        report["group_members_after"] = processes_in_group(pid)
        if report["group_members_after"]:
            raise RuntimeError("The recorded planner process group still contains live processes")
        with socket.socket() as sock:
            sock.settimeout(2)
            report["port_closed"] = sock.connect_ex(("127.0.0.1", launch["port"])) != 0
        time.sleep(2)
        report["gpu_after"] = gpu_snapshot(launch["gpus"])
        report["status"] = "stopped" if members else "already_stopped"
        report["stopped_at_utc"] = datetime.now(timezone.utc).isoformat()
        launch["status"] = report["status"]
        launch["stopped_at_utc"] = report["stopped_at_utc"]
        launch_path.write_text(json.dumps(launch, ensure_ascii=False, indent=2) + "\n")
    except Exception as error:
        report["status"] = "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        (ROOT / "output/planner/shutdown.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
