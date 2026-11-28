"""Verify CUDA calculations and write the observed environment to a JSON file."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import socket

import torch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18000)
    args = parser.parse_args()
    result = {
        "torch": torch.__version__,
        "cuda_build": torch.version.cuda,
        "vllm": importlib.metadata.version("vllm"),
        "transformers": importlib.metadata.version("transformers"),
        "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "cuda_available": torch.cuda.is_available(),
        "device_count": torch.cuda.device_count(),
        "devices": [],
    }
    try:
        if not result["cuda_available"]:
            raise RuntimeError("CUDA is unavailable in this execution session")
        for index in range(torch.cuda.device_count()):
            device = torch.device(f"cuda:{index}")
            with torch.cuda.device(device):
                value = torch.arange(16, dtype=torch.float32).reshape(4, 4)
                actual = value.to(device) @ value.to(device).T
                torch.testing.assert_close(actual.cpu(), value @ value.T)
                bf16 = torch.ones((8, 8), dtype=torch.bfloat16, device=device)
                torch.testing.assert_close((bf16 @ bf16).float().cpu(), torch.full((8, 8), 8.0))
                free, total = torch.cuda.mem_get_info()
                result["devices"].append({
                    "logical_index": index,
                    "name": torch.cuda.get_device_name(index),
                    "free_mib": round(free / 1024**2),
                    "total_mib": round(total / 1024**2),
                    "float32_matmul": "pass",
                    "bfloat16_matmul": "pass",
                })
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", args.port))
        result["port_available"] = args.port
        result["status"] = "passed"
    except Exception as error:
        result["status"] = "failed"
        result["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
