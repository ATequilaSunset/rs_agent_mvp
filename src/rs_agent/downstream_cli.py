"""CLI for offline preparation, one-pass live execution, and explicit replay."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re

from .qwen4_downstream import standalone_client
from .downstream import (DownstreamConfig, execute_record, _reserve_output, _save,
                         _unique_fields, _reject_constant)


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_fields,
                      parse_constant=_reject_constant)


def _load_inputs(path):
    path = Path(path)
    if path.suffix.lower() == ".jsonl":
        records = []
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line, object_pairs_hook=_unique_fields,
                                          parse_constant=_reject_constant))
            except ValueError as error:
                raise ValueError(f"Invalid input JSONL at line {line_number}: {error}") from error
    else:
        value = _load_json(path)
        records = value if isinstance(value, list) else [value]
    if not records:
        raise ValueError("Input contains no records")
    return records


def _sample_id(record, index):
    if isinstance(record, dict):
        value = record.get("sample_id", record.get("id"))
        if value is not None:
            return str(value)
    return f"sample_{index:04d}"


def _folder_name(sample_id, index):
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", sample_id).strip("._")[:100] or "sample"
    return f"{index:04d}_{slug}"


def _responses(args, records):
    if args.command != "replay":
        return [None] * len(records)
    if args.response:
        data = _load_json(args.response)
        if len(records) == 1 and isinstance(data, dict) and "choices" in data:
            return [data]
        if not isinstance(data, dict):
            raise ValueError("Batch --response must map sample IDs to response objects")
        result = []
        for index, record in enumerate(records, 1):
            sid = _sample_id(record, index)
            if sid not in data:
                raise ValueError("No saved replay response for sample: " + sid)
            result.append(data[sid])
        return result
    root = Path(args.responses_dir).resolve()
    result = []
    for index, record in enumerate(records, 1):
        sid = _sample_id(record, index)
        safe = re.fullmatch(r"[A-Za-z0-9_.-]+", sid) and sid not in {".", ".."}
        candidates = ([root / sid / "response.json", root / (sid + ".json")] if safe else [])
        candidates.append(root / _folder_name(sid, index) / "response.json")
        source = next((p for p in candidates if p.is_file()), None)
        if source is None:
            raise ValueError("No saved replay response file for sample: " + sid)
        result.append(_load_json(source))
    return result


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "run", "replay"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--input", required=True, type=Path, help="spatial_v2 JSON or JSONL for live QA, or saved records for replay")
        sub.add_argument("--output-dir", required=True, type=Path, help="New or empty output directory")
        sub.add_argument("--mode", choices=["workflow", "baseline", "knowledge"], default="workflow")
        sub.add_argument("--config", default=DownstreamConfig.profile, help="Local Qwen4 deployment profile")
        sub.add_argument("--base-url", default=DownstreamConfig.base_url, help="local (default) or explicit API endpoint")
        sub.add_argument("--model", default=DownstreamConfig.model)
        sub.add_argument("--api-key-env", default="OPENAI_API_KEY")
        sub.add_argument("--timeout", type=float, default=1800.0)
        sub.add_argument("--seed", type=int, default=42)
        sub.add_argument("--temperature", type=float, default=0.6)
        sub.add_argument("--top-p", type=float, default=0.95)
        sub.add_argument("--top-k", type=int, default=20)
        sub.add_argument("--min-p", type=float, default=0.0)
        sub.add_argument("--max-tokens", type=int, default=4096)
        sub.add_argument("--max-model-len", type=int, default=40960)
        sub.add_argument("--tokenizer-path", default=DownstreamConfig.tokenizer_path)
        sub.add_argument("--no-thinking", action="store_true")
        sub.add_argument("--kb-dir", type=Path, default=Path(DownstreamConfig.kb_dir))
        if command == "replay":
            group = sub.add_mutually_exclusive_group(required=True)
            group.add_argument("--response", type=Path, help="Saved response, or sample-ID to response mapping")
            group.add_argument("--responses-dir", type=Path, help="Saved <sample_id>/response.json files")
    return parser


def run_records(records, responses, operation, config, output, client=None):
    if not records or len(responses) != len(records):
        raise ValueError("Expected one response slot per input record")
    answers, rows = [], []
    for index, (record, response) in enumerate(zip(records, responses), 1):
        sid = _sample_id(record, index)
        folder = output if len(records) == 1 else output / "samples" / _folder_name(sid, index)
        result = execute_record(record, operation, config, client=client, response=response,
                                sample_id=sid, output_dir=folder)
        answers.append(result["answer"])
        rows.append({"sample_id": result["sample_id"], "status": result["status"],
                     "target_ids": result["target_ids"], "model_called": result["model_called"],
                     "model_call_count": result["model_call_count"],
                     "output_dir": str(folder.relative_to(output))})
        for key in ("answer_type", "reference_ids", "relation", "value", "object_ids", "angle_difference_deg", "angle_evidence"):
            if key in result:
                rows[-1][key] = result[key]
        (output / "answers.jsonl").write_text("".join(json.dumps(a, ensure_ascii=False, allow_nan=False) + "\n"
                                                     for a in answers), encoding="utf-8")
        summary = {"operation": operation, "model": config.model, "replay_only": operation == "replay",
                   "sample_count": len(records), "processed_count": len(answers),
                   "status_counts": dict(Counter(a["status"] for a in answers)),
                   "model_call_count": sum(a["model_call_count"] for a in answers),
                   "automatic_retries": 0, "upstream_coverage": "unknown", "samples": rows}
        _save(output / "summary.json", summary)
    return summary, result


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        records = _load_inputs(args.input)
        responses = _responses(args, records)
        output = _reserve_output(args.output_dir)
        config = DownstreamConfig(mode=args.mode, model=args.model, base_url=args.base_url, profile=args.config,
                                  api_key=os.environ.get(args.api_key_env, "EMPTY"), timeout=args.timeout,
                                  thinking=not args.no_thinking, seed=args.seed, temperature=args.temperature,
                                  top_p=args.top_p, top_k=args.top_k, min_p=args.min_p,
                                  max_tokens=args.max_tokens, max_model_len=args.max_model_len,
                                  tokenizer_path=args.tokenizer_path, kb_dir=str(args.kb_dir))
        operation = {"prepare": "prepare", "run": "live", "replay": "replay"}[args.command]
        with ExitStack() as stack:
            client = None
            if operation == "live" and config.base_url == "local" and len(records) > 1:
                config.validate()
                client = stack.enter_context(standalone_client(
                    config.profile, output / "runtime", config.max_model_len, config.tokenizer_path))
            summary, _ = run_records(records, responses, operation, config, output, client)
        print(json.dumps({"output_dir": str(output), **summary}, ensure_ascii=False, indent=2))
        return 0 if set(summary["status_counts"]) <= {"ready", "answered", "needs_evidence", "excluded_ambiguous_axis", "abstained"} else 1
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
