"""Run graph QA on the same local Qwen4 weights used by acquisition."""
from __future__ import annotations

import json
from pathlib import Path

from .downstream import DownstreamConfig
from .downstream_cli import run_records
from .qwen4_downstream import Qwen4TextClient, local_backend
from .trace import save_json


def run_pipeline(config, sample, output, *, profile, upstream_only=False,
                 max_tokens=None, max_model_len=None, no_thinking=False):
    from .upstream_cli import run_samples

    acquisition = output / "acquisition"
    settings = dict(config.get("downstream", {}))
    if max_tokens is not None:
        settings["max_tokens"] = max_tokens
    if max_model_len is not None:
        settings["max_model_len"] = max_model_len
    if no_thinking:
        settings["thinking"] = False
    with local_backend(config, output / "runtime") as backend:
        code = run_samples(config, [sample], acquisition, backend=backend)
        report = {"operation": "react_extraction_pipeline", "sample_id": sample["sample_id"],
                  "upstream": json.loads((acquisition / "report.json").read_text()),
                  "downstream_model_calls": 0}
        if code or upstream_only:
            report.update(operation="react_extraction" if code else "upstream_only",
                          status="failed" if code else "completed", graph_schema="spatial_v2")
            save_json(output / "report.json", report)
            return code

        graph = acquisition / "samples" / sample["sample_id"] / "transition/graph.json"
        payload = {"sample_id": sample["sample_id"], "query": sample["question"],
                   "TEXT": json.loads(graph.read_text())}
        save_json(output / "downstream_input.json", payload)
        cfg = DownstreamConfig(profile=str(Path(profile).resolve()),
                               tokenizer_path=config["upstream"]["backend"]["model_path"],
                               **settings).validate()
        client = Qwen4TextClient(backend, cfg.max_model_len)
        _, result = run_records([payload], [None], "live", cfg, output / "downstream", client)
        report.update(graph_schema="spatial_v2", downstream_model=cfg.model, shared_backend=True,
                      downstream_status=result["status"], downstream_model_calls=result["model_call_count"],
                      graph_unchanged_for_downstream=result["prepared"]["audit"].get("graph_unchanged", False),
                      answer=result["answer"])
        save_json(output / "report.json", report)
        return 0 if result["status"] in {"answered", "needs_evidence", "excluded_ambiguous_axis", "abstained"} else 1
