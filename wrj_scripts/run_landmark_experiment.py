"""Shared runner utilities and alias to the unified spatial_v2 experiment."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def message_fingerprint(messages: list[dict]) -> str:
    """Hash canonical UTF-8 JSON of the complete message list, preserving content exactly."""
    return hashlib.sha256(json.dumps(
        messages, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")).hexdigest()

def system_prompt_fingerprint(messages: list[dict]) -> str:
    """Hash the literal UTF-8 system content with no added newline."""
    return hashlib.sha256(messages[0]["content"].encode("utf-8")).hexdigest()

def save(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]

def load_token_counter(path: Path, thinking: bool, *, profile=None):
    from rs_agent.qwen4_downstream import DEFAULT_PROFILE, load_text_tokenizer, text_ids

    tokenizer = load_text_tokenizer(path, profile or DEFAULT_PROFILE)
    return lambda messages: len(text_ids(tokenizer, messages, thinking))


def main(argv=None):
    if __package__:
        from .run_landmark_roles_experiment import main as run
    else:
        from run_landmark_roles_experiment import main as run
    return run(argv)


if __name__ == "__main__":
    sys.exit(main())
