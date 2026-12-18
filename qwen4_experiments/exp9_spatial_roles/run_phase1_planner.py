"""Live image + public question -> Qwen4 acquisition -> original Exp9 C.

The paired run supplies only its public sample order and configuration. No
saved graph, model response or ground truth is used to construct an input.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from rs_agent.cli import load_config
from rs_agent.qwen4_downstream import local_backend, Qwen4TextClient, text_ids
from rs_agent.spatial_graph import validate_spatial_graph
from rs_agent.upstream_cli import run_samples
from wrj_scripts import run_exp9_spatial as exp9
from wrj_scripts.exp8_runtime import read_rows, save, sha256, now

BASE = Path(__file__).resolve().parent
PAIRED = BASE / "phase1_step3_pred_001/config.json"
CONDITION = "C_optimized"


def inputs(run_id):
    previous = exp9.read(PAIRED)
    public = ROOT / "dataset/DIOR_unified_spatial/benchmark_77/versions" / previous["source"]["version_id"]
    manifest = exp9.read(public / "manifest.json")
    digest = sha256(public / "manifest.json")
    if manifest["status"] != "frozen" or digest != previous["source"]["manifest_sha256"]:
        raise ValueError("Public question manifest changed")
    for name in ("queries", "images"):
        if sha256(public / (name + ".jsonl")) != manifest[name + "_sha256"]:
            raise ValueError("Public inputs changed: " + name)
    questions = {r["sample_id"]: r for r in read_rows(public / "queries.jsonl")}
    images = {r["image_id"]: r for r in read_rows(public / "images.jsonl")}
    queries = [questions[sid] for sid in previous["sample_ids"]]
    if len(queries) != 7 or len({q["image_id"] for q in queries}) != 7:
        raise ValueError("Expected seven paired public questions on distinct images")
    samples, sources = [], {}
    for q in queries:
        image = images[q["image_id"]]
        path = ROOT / image["image_path"]
        if sha256(path) != image["image_sha256"]:
            raise ValueError("Image changed: " + q["sample_id"])
        samples.append(dict(sample_id=q["sample_id"], image=str(path),
                            image_size=image["image_size"], question=q["query"]))
        sources[q["sample_id"]] = image

    common = exp9.read(exp9.EXP / "model_config.json")
    experiment = exp9.read(exp9.EXP / "experiment.json")
    if previous["conditions"] != [CONDITION] or common["base_url"] != "local" or common["model"] != exp9.MODEL:
        raise ValueError("Expected local Qwen4 with the paired C condition")
    options = dict(experiment["inference_options"], max_model_len=common["max_model_len"],
                   answer_max_tokens=common["answer_max_tokens"])
    config = load_config(ROOT / common["profile"])
    if Path(config["upstream"]["backend"]["model_path"]).resolve() != Path(common["tokenizer_path"]).resolve():
        raise ValueError("Shared backend checkpoint must match Exp9")
    source = dict(kind="live_qwen4_planner", public_manifest_sha256=digest,
                  public_questions=str(public / "queries.jsonl"), images=sources,
                  paired_config_sha256=sha256(PAIRED), runner_sha256=sha256(Path(__file__)),
                  original_image_to_planner=True, original_image_to_downstream=False,
                  shared_qwen4_backend=True, tool_choice="planner", prior_graph_used=False,
                  model_response_replay=False, acquisition="acquisition")
    cfg = dict(run_id=run_id, source=source, sample_ids=previous["sample_ids"],
               conditions=[CONDITION], shared_locator=True, options=options, common=common,
               experiment=experiment, dry_run=False,
               code_hashes={p: sha256(ROOT / p) for p in previous["code_hashes"]})
    source["changed_files_since_paired_run"] = {
        path: {"previous": previous["code_hashes"][path], "current": digest}
        for path, digest in cfg["code_hashes"].items() if digest != previous["code_hashes"][path]}
    differences = [k for k in cfg if k not in ("source", "run_id", "code_hashes") and cfg[k]!=previous[k]]
    if differences:
        raise ValueError(f"Paired downstream configuration differs: {differences}")
    return cfg, config, queries, samples


def acquire(config, samples, queries, out, backend):
    folder = out / "acquisition"
    code = run_samples(config, samples, folder, backend=backend)
    validation = exp9.read(folder / "validation.json")
    statuses = exp9.read(folder / "report.json")["cases"]
    if not validation["passed"] or [r["sample_id"] for r in statuses] != [q["sample_id"] for q in queries]:
        raise ValueError("Incomplete or invalid acquisition audit")
    graphs, audit = {}, {}
    for q, status in zip(queries, statuses):
        sid, iid = q["sample_id"], q["image_id"]
        sample = folder / "samples" / sid
        trace = exp9.read(sample / "upstream/trace.json")
        actions = []
        for step in trace["rounds"]:
            decision = step.get("decision") or {}
            actions.append(dict(round=step["round"], action=decision.get("action"),
                                tool=decision.get("name"), arguments=decision.get("arguments"),
                                execution=step.get("execution"), error=step.get("error"),
                                accepted_finish=step.get("finish_accepted", False)))
        audit[sid] = {**status, "actions":actions}
        if status["transition_passed"]:
            path = sample / "transition/graph.json"
            graph = exp9.read(path)
            image = exp9.read(sample / "upstream/request.json")["image"]
            if graph["metadata"]["image_sha256"] != image["sha256"]:
                raise ValueError("Graph image mismatch " + sid)
            validate_spatial_graph(graph, width=image["width"], height=image["height"])
            graphs[iid] = {"image_id":iid, "TEXT":graph}
            audit[sid].update(graph=str(path.relative_to(out)), graph_sha256=sha256(path),
                              edges=len(graph["V"]), sources=graph["metadata"]["measurement_sources"])
    save(out / "acquisition_audit.json", audit)
    print("ACQUISITION_FINISHED", len(graphs), "graphs, exit", code, flush=True)
    return graphs, audit


def answer(queries, graphs, audit, cfg, out, client):
    common, options = cfg["common"], cfg["options"]
    def count(messages):
        return len(text_ids(client.tokenizer, messages, common["thinking"]))
    plans, rows = [], []
    for q in queries:
        sid, iid = q["sample_id"], q["image_id"]
        if iid in graphs:
            plan = exp9.prepare_spatial_plan_v9(q, graphs[iid]["TEXT"], CONDITION, token_counter=count, **options)
        else:
            plan = dict(sample_id=sid, image_id=iid, status="upstream_failed",
                        route="not_entered", error=audit[sid]["failure"])
        plans.append(plan)
    save(out / "plan.json", {CONDITION:plans})
    for i,(q, plan) in enumerate(zip(queries, plans), 1):
        sid, iid = q["sample_id"], q["image_id"]
        folder = out / CONDITION / "samples" / sid
        if iid in graphs:
            result = exp9.execute_case(q, graphs[iid]["TEXT"], CONDITION, plan, folder,
                                       common, count, options, client, {})
        else:
            # Do not invent a graph for cases where the planner did not finish.
            result = dict(**plan, condition=CONDITION, source_dataset=q["source_dataset"],
                          answer_kind=q["answer_kind"], answer=None, answer_status="not_attempted",
                          answer_prediction=None, evidence_status="not_evaluated", actual_completion_attempts=[])
            save(folder / "plan.json", plan)
            save(folder / "result.json", result)
        rows.append(result)
        with (out / CONDITION / "outcomes.jsonl").open("a",encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n")
        print(f"{i}/{len(queries)} {CONDITION} {sid} {result['route']} {result['status']}",flush=True)
    return plans, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    run_id = parser.parse_args().run_id
    if not re.fullmatch(r"phase1_step3_planner_[a-zA-Z0-9_-]+", run_id):
        parser.error("Provide a fresh phase1_step3_planner_* ID")
    cfg, config, queries, samples = inputs(run_id)
    out = BASE / run_id
    out.mkdir(exist_ok=False)
    save(out / "config.json", cfg)
    save(out / "public_inputs.json", samples)
    summary = dict(status="initializing", started_at_utc=now(), dry_run=False, gold_read=False,
                   selected_questions=len(queries), selected_images=len(samples))
    try:
        with local_backend(config, out / "runtime") as backend:
            graphs, audit = acquire(config, samples, queries, out, backend)
            summary.update(acquisition_completed=len(graphs), upstream_usage=dict(backend.usage))
            client = Qwen4TextClient(backend, cfg["common"]["max_model_len"])
            plans, rows = answer(queries, graphs, audit, cfg, out, client)
        # An acquisition failure is terminal, with no answer, in the same denominator.
        from wrj_scripts import exp8_benchmark_scoring as scoring
        previous = scoring.TERMINAL
        try:
            scoring.TERMINAL = previous | {"upstream_failed"}
            ev = exp9._score_selected(queries, graphs, {CONDITION:rows}, cfg["experiment"])
        finally:
            scoring.TERMINAL = previous
        save(out / "benchmark_evaluation.json", ev)
        stats = exp9.summarize(rows)
        stats.update(planned_samples=len(plans), planned_routes=dict(Counter(p["route"] for p in plans)),
                     planned_statuses=dict(Counter(p["status"] for p in plans)),
                     by_source={s: exp9.summarize([r for r in rows if r["source_dataset"]==s])
                                for s in sorted({r["source_dataset"] for r in rows})})
        summary.update(status="live_completed", conditions={CONDITION:stats}, gold_read=True,
                       model_inference_performed=True, session_physical_usage=stats["physical_usage"],
                       session_usage_scope="downstream only; see upstream_usage for acquisition",
                       benchmark_scores={CONDITION:{k:v for k,v in ev["groups"][CONDITION].items() if k!="rows"}})
        print("LIVE_COMPLETED", summary["benchmark_scores"], flush=True)
    except BaseException as exc:
        summary.update(status="error",error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        save(out / "summary.json", {**summary, "finished_at_utc":now()})


if __name__ == "__main__":
    main()
