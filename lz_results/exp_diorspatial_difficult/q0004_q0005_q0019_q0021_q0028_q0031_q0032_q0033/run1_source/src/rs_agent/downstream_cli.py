"""CLI for live spatial question answering."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import replace
import json
import os
from pathlib import Path
import re

from .qwen4_downstream import standalone_client
from .downstream import DownstreamConfig, execute_record, _reserve_output, _save
from .downstream_core.routing import BOARD_CONDITION, CONDITIONS
from .downstream_core.transport import _unique_fields, _reject_constant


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
                records.append({"_input_error": f"Invalid JSONL at line {line_number}: {error}"})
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


def _select_records(records, sample_ids):
    """Keep input order and reject ambiguous selections before loading weights."""
    if not sample_ids:
        return records
    requested = set(sample_ids)
    selected = [(sid, record) for i, record in enumerate(records, 1)
                if (sid := _sample_id(record, i)) in requested]
    counts = Counter(sid for sid, _ in selected)
    invalid = sorted(sid for sid in requested if counts[sid] != 1)
    if invalid:
        raise ValueError("Missing or nonunique sample IDs: " + ", ".join(invalid))
    return [record for _, record in selected]


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True).add_parser("run")
    sub.add_argument("--input", required=True, type=Path, help="spatial_v2 JSON or JSONL")
    sub.add_argument("--sample-id", action="append", help="Repeat to select a small set in input order")
    sub.add_argument("--output-dir", required=True, type=Path, help="New or empty output directory")
    sub.add_argument("--condition", action="append", choices=CONDITIONS, help="Repeat for a live comparison")
    sub.add_argument("--force-subgraph", action="store_true", help="Force B/C on small graphs too")
    sub.add_argument("--max-nodes", type=int, default=15)
    sub.add_argument("--max-edges", type=int, default=200)
    sub.add_argument("--locator-max-tokens", type=int, default=1536)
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
    return parser


def run_records(records, responses, operation, config, output, client=None, *, conditions=None):
    """Share a loaded client and only identical per-question locator calls."""
    if operation != "live" or not records or len(responses) != len(records) or any(r is not None for r in responses):
        raise ValueError("Expected live input records without prior responses")
    conditions = conditions or [config.condition]
    if len(set(conditions)) != len(conditions):
        raise ValueError("Duplicate condition")
    rows = []
    for index, record in enumerate(records, 1):
        sid = _sample_id(record, index)
        shared = {}
        for condition in conditions:
            folder = output if len(records) == 1 else output / "samples" / _folder_name(sid, index)
            if len(conditions) > 1:
                folder = folder / condition
            result = execute_record(record, operation, replace(config, condition=condition), client=client,
                                    sample_id=sid, output_dir=folder, shared=shared)
            row = {k: result.get(k) for k in ("sample_id", "condition", "route", "status", "target_ids",
                                             "model_called", "model_call_count", "answer_type", "value")}
            row.update(output_dir=str(folder.relative_to(output)),
                       prompt_tokens=sum(s["prompt_tokens"] for s in result["steps"]),
                       output_edges=result["prepared"]["audit"].get("output_edge_count"))
            if condition == BOARD_CONDITION:
                called = [s for s in result["steps"] if s["model_called"]]
                prep = result["prepared"]
                row.update(selected_boards=prep.get("board_plan", {}).get("selected_boards"),
                           output_edges=prep.get("projection_audit", {}).get("kept_edges"),
                           prompt_tokens=sum(s["prompt_tokens"] for s in called),
                           completion_tokens=sum(s.get("response", {}).get("usage", {}).get("completion_tokens", 0)
                                                 for s in called))
            rows.append(row)
            with (output / "answers.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(result["answer"], ensure_ascii=False, allow_nan=False) + "\n")
            summary = {"operation": operation, "model": config.model, "conditions": conditions,
                       "sample_count": len(records), "processed_count": len(rows),
                       "status_counts": dict(Counter(r["status"] for r in rows)),
                       "model_call_count": sum(r["model_call_count"] for r in rows),
                       "automatic_retries": 0, "upstream_coverage": "unknown", "samples": rows}
            _save(output / "summary.json", summary)
            print(sid, condition, row["route"], row["status"], row["prompt_tokens"], flush=True)
    return summary, result


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        records = _select_records(_load_inputs(args.input), args.sample_id)
        conditions = args.condition or [DownstreamConfig.condition]
        if len(set(conditions)) != len(conditions):
            raise ValueError("Duplicate condition")
        output = _reserve_output(args.output_dir)
        config = DownstreamConfig(condition=conditions[0], force_subgraph=args.force_subgraph,
                                  max_nodes=args.max_nodes, max_edges=args.max_edges,
                                  locator_max_tokens=args.locator_max_tokens, model=args.model,
                                  base_url=args.base_url, profile=args.config,
                                  api_key=os.environ.get(args.api_key_env, "EMPTY"), timeout=args.timeout,
                                  thinking=not args.no_thinking, seed=args.seed, temperature=args.temperature,
                                  top_p=args.top_p, top_k=args.top_k, min_p=args.min_p,
                                  max_tokens=args.max_tokens, max_model_len=args.max_model_len,
                                  tokenizer_path=args.tokenizer_path).validate()
        with ExitStack() as stack:
            client = None
            if config.base_url == "local" and len(records) * len(conditions) > 1:
                client = stack.enter_context(standalone_client(
                    config.profile, output / "runtime", config.max_model_len, config.tokenizer_path))
            summary, _ = run_records(records, [None] * len(records), "live", config, output, client, conditions=conditions)
        print(json.dumps({"output_dir": str(output), "status_counts": summary["status_counts"]}, ensure_ascii=False))
        return int(bool(set(summary["status_counts"]) - {"answered", "needs_evidence", "excluded_ambiguous_axis"}))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
