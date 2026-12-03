"""Small independent Exp8 runtime helpers (no legacy runner dependency)."""
from __future__ import annotations

from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path


def compact(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)


def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError(f"Duplicate JSON key: {k}")
        result[k]=v
    return result


def _reject_constant(value):
    raise ValueError(f"Nonfinite JSON number: {value}")


def _response_content(response):
    try:
        choices=response["choices"]
        if not isinstance(choices,list) or len(choices)!=1 or choices[0]["finish_reason"]!="stop":
            raise ValueError("Expected one normal stop completion")
        raw=choices[0]["message"]["content"]
        if not isinstance(raw,str):raise ValueError("Missing JSON output")
        return json.loads(raw,object_pairs_hook=_unique,parse_constant=_reject_constant)
    except (TypeError,KeyError,IndexError) as exc:
        raise ValueError("Malformed completion") from exc


def _tokens(counter,messages):return counter(messages) if counter is not None else None
def now():return datetime.now(timezone.utc).isoformat()
def sha256(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def message_fingerprint(messages):
    return hashlib.sha256(json.dumps(messages,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def read_rows(path):
    with Path(path).open(encoding="utf-8") as f:return [json.loads(line) for line in f if line.strip()]


def load_token_counter(path,thinking):
    from transformers import AutoTokenizer
    tokenizer=AutoTokenizer.from_pretrained(str(path),local_files_only=True)
    return lambda messages:len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=thinking))
