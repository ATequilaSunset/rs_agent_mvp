"""Wait for the local planner and verify a non-thinking JSON action response."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import urllib.error
import urllib.request


def request_json(url, payload=None, timeout=10):
    request = urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18000")
    parser.add_argument("--wait-seconds", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    started = time.monotonic()
    result = {"base_url": base, "checked_at_utc": datetime.now(timezone.utc).isoformat()}
    try:
        deadline = started + args.wait_seconds
        while True:
            try:
                result["models"] = request_json(base + "/v1/models")
                break
            except (OSError, urllib.error.URLError) as error:
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Planner did not become ready: {error}") from error
                time.sleep(min(5, max(0, deadline - time.monotonic())))
        if "qwen3-32b" not in [m["id"] for m in result["models"]["data"]]:
            raise RuntimeError("Expected qwen3-32b was not returned by /v1/models")
        payload = {
            "model": "qwen3-32b",
            "messages": [
                {"role": "system", "content": "你是工具规划器。只返回一个JSON对象，不要解释，不要使用Markdown代码围栏。"},
                {"role": "user", "content": '本次仅测试动作格式，不执行工具。请原样返回：{"action":"call_tool","name":"hbb_detect","arguments":{"categories":["vehicle"],"conf":0.2,"max_det":300}}'},
            ],
            "temperature": 0.7,
            "top_p": 0.8,
            "top_k": 20,
            "seed": 42,
            "max_tokens": 256,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_object"},
        }
        result["request"] = payload
        response = request_json(base + "/v1/chat/completions", payload, timeout=180)
        result["response"] = response
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise RuntimeError(f"Unexpected finish reason: {choice.get('finish_reason')}")
        action = json.loads(choice["message"]["content"])
        expected = {"action": "call_tool", "name": "hbb_detect", "arguments": {"categories": ["vehicle"], "conf": 0.2, "max_det": 300}}
        if action != expected:
            raise RuntimeError(f"Unexpected action: {action}")
        result["parsed_action"] = action
        result["status"] = "passed"
    except Exception as error:
        result["status"] = "failed"
        result["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
