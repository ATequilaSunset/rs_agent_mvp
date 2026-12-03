"""Auditable three-route landmark-role experiment runner.

Dry-run checks the actual local tokenizer and graph/prompt structure; no model
service or gold is accessed. Live execution only uses an already-running local
service. Only native spatial_v2 graphs produced by the upstream are accepted.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import itertools
import json
import os
from pathlib import Path
import re
import sys
import time

if __package__:
    from .landmark_pipeline import read_record
    from .landmark_roles_pipeline import (
        prepare_plan, projected_role_answer_messages, run_roles_pipeline,
    )
    from .run_landmark_experiment import (
        load_token_counter, message_fingerprint, now, read_rows, save,
        sha256, system_prompt_fingerprint,
    )
else:
    from landmark_pipeline import read_record
    from landmark_roles_pipeline import (
        prepare_plan, projected_role_answer_messages, run_roles_pipeline,
    )
    from run_landmark_experiment import (
        load_token_counter, message_fingerprint, now, read_rows, save,
        sha256, system_prompt_fingerprint,
    )

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "wrj_experiments" / "exp7_landmark_roles" / "experiment.json"
COMMON = ROOT / "wrj_experiments" / "common_config.json"
RESULTS = ROOT / "wrj_results" / "exp7_landmark_roles"
LANDMARK_ROUTES = {"single_landmark", "multi_landmark"}
HYPOTHETICAL_COMBINATION_CAP = 1024


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def select_records(source, requested=None, limit=None):
    """Reject duplicate or unsafe IDs even if a later filter could hide them."""
    records = read_rows(source)
    ids = []
    for record in records:
        sid = record.get("id") if isinstance(record, dict) else None
        if (not isinstance(sid, str) or not re.fullmatch(r"[\w.-]+", sid)
                or sid in {".", ".."}):
            raise ValueError(f"Missing/unsafe graph identifier: {sid!r}")
        read_record(record)
        ids.append(sid)
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate graph identifiers")
    if requested:
        missing = set(requested) - set(ids)
        if missing:
            raise ValueError(f"Requested IDs not in input: {sorted(missing)}")
        records = [row for row in records if row["id"] in set(requested)]
    if limit is not None:
        records = records[:limit]
    if not records:
        raise ValueError("No input records selected")
    return records


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Upstream spatial_v2 graph.jsonl")
    parser.add_argument("--gold", type=Path, help="Optional verified object-set GT JSONL (bbox/category scoring), read only after live completion")
    parser.add_argument("--no-gold", action="store_true", help="Skip post-inference scoring")
    parser.add_argument("--dry-run", action="store_true", help="Offline exact first-request budget and hypothetical structural bounds")
    parser.add_argument("--sample-id", action="append", help="Select graph IDs, repeatable")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--run-id", help="New wrj_results/exp7_landmark_roles/<run-id> directory")
    parser.add_argument("--max-nodes", type=int, help="Optional explicit experiment threshold override")
    parser.add_argument("--max-edges", type=int, help="Optional explicit experiment threshold override")
    parser.add_argument("--route-policy", choices=["adaptive", "direct", "landmark"], default="adaptive",
                        help="Routing strategy; only safe positional tasks may be projected")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    if any(value is not None and value < 0 for value in (args.max_nodes, args.max_edges)):
        parser.error("Thresholds must be nonnegative")
    if args.gold is not None and args.no_gold:
        parser.error("--gold and --no-gold are mutually exclusive")
    if args.run_id is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Invalid --run-id")
    return args


def preflight(records, token_counter, options):
    rows = []
    for record in records:
        plan = prepare_plan(record, token_counter=token_counter, **options)
        route = plan.get("route")
        if route not in {"direct", "single_landmark", "multi_landmark", "unsupported"}:
            raise ValueError(f"Unexpected route: {route!r}")
        plan = {**plan, "sample_id": record["id"]}
        messages = plan.get("messages")
        if messages is not None:
            plan["first_request_messages_sha256"] = message_fingerprint(messages)
            plan["first_request_system_prompt_sha256"] = system_prompt_fingerprint(messages)
            count = token_counter(messages)
            if plan.get("first_prompt_tokens") not in (None, count):
                raise ValueError("Core and runner first prompt token counts disagree")
            plan["first_prompt_tokens"] = count
            budget = options["landmark_max_tokens"] if route in LANDMARK_ROUTES else options["answer_max_tokens"]
            plan["first_request_context_fits"] = count + budget <= options["max_model_len"]
        else:
            plan["first_request_messages_sha256"] = None
            plan["first_request_context_fits"] = None
        if plan.get("status") == "ready" and (
            messages is None or not plan["first_request_context_fits"] or route == "unsupported"
        ):
            raise ValueError("Ready plan lacks a supported first request fitting context")
        rows.append(plan)
    return rows


def structural_bounds(records, plans, token_counter, options):
    """Project hypothetical known-ID assignments, not predicted or gold IDs.

    The Cartesian product deliberately is not narrowed by reference categories
    or coordinates: the runtime locator decides the binding.  Bounds are only
    presented as exact over the enumerated domain; if cap exceeded, or a
    projection cannot be constructed, coverage is explicitly marked unknown.
    """
    rows = []
    for record, plan in zip(records, plans):
        if plan.get("route") not in LANDMARK_ROUTES or plan.get("status") != "ready":
            continue
        graph = read_record(record)["TEXT"]
        ids = [node["id"] for node in graph["E"]]
        roles = [role["role_id"] for role in plan["roles"]]
        space = len(ids) ** len(roles)
        row = {"sample_id": record["id"], "route": plan["route"],
               "role_count": len(roles), "hypothetical_assignment_count": space,
               "enumeration_cap": HYPOTHETICAL_COMBINATION_CAP}
        if space > HYPOTHETICAL_COMBINATION_CAP or space == 0:
            row.update(status="unknown", reason="assignment_cap_exceeded" if space else "no_assignment", projected_assignments=0)
            rows.append(row)
            continue
        sizes, tokens = [], []
        failures = Counter()
        for selected in itertools.product(ids, repeat=len(roles)):
            try:
                messages, star, _ = projected_role_answer_messages(record, dict(zip(roles, selected)), plan)
                if any(star[k] != graph[k] for k in graph if k != "V"):
                    raise ValueError("Projection unexpectedly changed graph fields other than V")
                sizes.append(len(star["V"]))
                tokens.append(token_counter(messages))
            except Exception as error:
                failures[type(error).__name__] += 1
        row.update(projected_assignments=len(tokens), projection_failures=dict(failures),
                   status="enumerated" if len(tokens) == space else "partial_domain")
        if tokens:
            row.update(
                selected_edges_observed_range=[min(sizes), max(sizes)],
                second_prompt_tokens_observed_range=[min(tokens), max(tokens)],
                second_prompt_context_overflows=sum(t + options["answer_max_tokens"] > options["max_model_len"] for t in tokens),
                two_request_prompt_tokens_observed_range=[plan["first_prompt_tokens"] + min(tokens), plan["first_prompt_tokens"] + max(tokens)],
            )
        rows.append(row)
    return rows


def summarize_plan(plans, bounds=None):
    ready = [p for p in plans if p.get("status") == "ready"]
    result = {
        "samples": len(plans), "planned_routes": dict(Counter(p["route"] for p in plans)),
        "plan_status_counts": dict(Counter(p.get("status", "missing") for p in plans)),
        "ready_first_requests": len(ready),
        "planned_success_path_requests": sum(2 if p["route"] in LANDMARK_ROUTES else 1 for p in ready),
        "full_prompt_tokens_total": sum(p["full_prompt_tokens"] for p in plans)
            if all(isinstance(p.get("full_prompt_tokens"), int) for p in plans) else None,
        "ready_first_prompt_tokens_total": sum(p["first_prompt_tokens"] for p in ready),
        "first_prompt_context_overflows": sum(p.get("first_request_context_fits") is False for p in plans),
    }
    if bounds is not None:
        exact = [b for b in bounds if b["status"] == "enumerated"]
        result["stage2_structural_bounds"] = {
            "landmark_plans": len(bounds), "status_counts": dict(Counter(b["status"] for b in bounds)),
            "hypothetical_projections": sum(b["projected_assignments"] for b in bounds),
            "observed_context_overflows": sum(b.get("second_prompt_context_overflows", 0) for b in bounds),
            "all_ready_success_path_prompt_tokens_bounds": [
                sum(p["first_prompt_tokens"] for p in ready if p["route"] == "direct")
                + sum(b["two_request_prompt_tokens_observed_range"][i] for b in exact)
                for i in range(2)
            ] if len(exact) == len(bounds) and all(b["projected_assignments"] for b in exact) else None,
            "note": "Hypothetical known-ID projections only; not actual landmark selections or model outcomes. Incomplete assignment domains do not produce aggregate exact bounds.",
        }
    return result


def perform_live(records, plans, token_counter, options, common, client, out):
    outcomes = []
    for index, (record, plan) in enumerate(zip(records, plans), 1):
        folder = out / "samples" / record["id"]
        save(folder / "input_record.json", record)
        save(folder / "plan.json", plan)
        attempts = []

        def complete(messages, max_tokens, stage):
            expected_stages = ["landmark", "answer"] if plan["route"] in LANDMARK_ROUTES else ["answer"]
            if (plan.get("status") != "ready" or len(attempts) >= len(expected_stages)
                    or stage != expected_stages[len(attempts)]):
                raise ValueError("Unexpected/unsupported completion stage")
            if not attempts and message_fingerprint(messages) != plan["first_request_messages_sha256"]:
                raise ValueError("Actual first request differs from preflight fingerprint")
            expected_budget = options["landmark_max_tokens"] if stage == "landmark" else options["answer_max_tokens"]
            prompt_tokens = token_counter(messages)
            if max_tokens != expected_budget or prompt_tokens + max_tokens > options["max_model_len"]:
                raise ValueError("Actual request does not fit preflighted stage budget")
            stage_folder = folder / f"{len(attempts) + 1:02d}_{stage}"
            request = {
                "model": common["model"], "messages": messages,
                "temperature": common["temperature"], "top_p": common["top_p"],
                "seed": common["seed"], "max_tokens": max_tokens,
                "extra_body": {"top_k": 20, "min_p": 0, "chat_template_kwargs": {"enable_thinking": common["thinking"]}},
            }
            save(stage_folder / "request.json", request)
            attempt = {
                "stage": stage, "status": "request_started", "started_at_utc": now(),
                "prompt_tokens_local": prompt_tokens,
                "request_sha256": sha256(stage_folder / "request.json"),
                "messages_sha256": message_fingerprint(messages),
                "system_prompt_sha256": system_prompt_fingerprint(messages),
            }
            attempts.append(attempt)
            save(stage_folder / "attempt.json", attempt)
            started = time.monotonic()
            try:
                response = client.chat.completions.create(**request).model_dump(mode="json")
                save(stage_folder / "response.json", response)
                attempt.update(status="completed", usage=response.get("usage"),
                               finish_reason=response["choices"][0].get("finish_reason") if response.get("choices") else None)
                return response
            except Exception as error:
                attempt.update(status="api_error", error=f"{type(error).__name__}: {error}")
                raise
            finally:
                attempt.update(elapsed_seconds=round(time.monotonic() - started, 3), finished_at_utc=now())
                save(stage_folder / "attempt.json", attempt)

        try:
            result = run_roles_pipeline(record, complete, token_counter=token_counter, **options)
            if result.get("route") != plan["route"]:
                raise ValueError("Pipeline route differs from preflight")
        except Exception as error:
            result = {"route": plan["route"], "status": "pipeline_error", "target_ids": None,
                      "landmark_ids": {}, "error": f"{type(error).__name__}: {error}"}
        result.update(sample_id=record["id"], actual_completion_attempts=attempts)
        save(folder / "result.json", result)
        if result.get("TEXT_star") is not None:
            save(folder / "TEXT_star.json", result["TEXT_star"])
        if result.get("audit") is not None:
            save(folder / "audit.json", result["audit"])
        with (out / "outcomes.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n")
        outcomes.append(result)
        print(f"[{index}/{len(records)}] {record['id']}: {result['route']} / {result['status']}", flush=True)
    return outcomes


def summarize_attempts(attempts):
    result = {
        "requests": len(attempts), "request_status_counts": dict(Counter(a["status"] for a in attempts)),
        "finish_reason_counts": dict(Counter(str(a.get("finish_reason")) for a in attempts)),
        "api_elapsed_seconds": round(sum(a.get("elapsed_seconds", 0) for a in attempts), 3),
    }
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        measured = [a["usage"][key] for a in attempts if isinstance(a.get("usage"), dict) and type(a["usage"].get(key)) is int]
        result[key] = sum(measured) if measured else None
        result[key + "_covered_requests"] = len(measured)
    return result


def summarize_live(outcomes, records):
    all_attempts = [a for result in outcomes for a in result["actual_completion_attempts"]]
    projected = [(result, read_record(record)["TEXT"]) for result, record in zip(outcomes, records)
                 if isinstance(result.get("TEXT_star"), dict)]
    before = sum(len(graph["V"]) for _, graph in projected)
    after = sum(len(result["TEXT_star"]["V"]) for result, _ in projected)
    return {
        "terminal_samples": len(outcomes), "actual_routes": dict(Counter(r["route"] for r in outcomes)),
        "statuses": dict(Counter(r["status"] for r in outcomes)),
        "actual_completion_attempt_count": len(all_attempts),
        "model_inference_performed": any(a["status"] == "completed" for a in all_attempts),
        "actual_usage": summarize_attempts(all_attempts),
        "stage_api_usage": {stage: summarize_attempts([a for a in all_attempts if a["stage"] == stage]) for stage in ("landmark", "answer")},
        "route_api_usage": {route: summarize_attempts([a for result in outcomes if result["route"] == route for a in result["actual_completion_attempts"]]) for route in sorted({r["route"] for r in outcomes})},
        "projected_samples": len(projected), "projected_original_edges": before,
        "projected_selected_edges": after, "projected_edge_reduction_fraction": 1 - after / before if before else None,
    }


def evaluate_after_live(outcomes, records, path, out):
    """Score verified object GT by category and bbox, never by cross-graph IDs.

    The native evaluator is used only after inference. Boolean/numerical
    questions require their own reviewed answers; don't misuse object scoring.
    """
    from rs_agent.evaluation import evaluate_predictions
    selected = {r["id"] for r in records}
    gold = [row for row in read_rows(path) if row.get("sample_id") in selected]
    if {row["sample_id"] for row in gold} != selected:
        raise ValueError("Verified object-set GT is required for every selected sample")
    predictions = []
    for result in outcomes:
        answer = result.get("answer") or {}
        ok = answer.get("status") == "answered" and answer.get("answer_type") == "objects"
        predictions.append({"sample_id": result["sample_id"],
                            "status": "valid" if ok else "abstained" if answer.get("status") == "needs_evidence" else "invalid_response",
                            "target_ids": answer.get("target_ids") if ok else None,
                            "extracted_objects": answer.get("objects", []) if ok else []})
    rows, summary = evaluate_predictions(records, predictions, gold)
    save(out / "offline_evaluation.json", rows)
    return {**summary, "gold_source": str(path), "gold_source_sha256": sha256(path),
            "gold_read_after_all_live_results": True,
            "score_definition": "Category and bbox-IoU matching, not annotation-ID equality"}


def main(argv=None):
    args = parse_args(argv)
    common, experiment = read_json(COMMON), read_json(EXPERIMENT)
    source = args.input.resolve(strict=True)
    records = select_records(source, args.sample_id, args.limit)
    run_id = args.run_id or ("preflight_" if args.dry_run else "live_") + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    out = (RESULTS / run_id).resolve()
    if out.parent != RESULTS.resolve():
        raise ValueError("Run artifacts must stay under the experiment result directory")
    # Exclusive creation prevents overwriting prior outputs, including another concurrent launch.
    out.mkdir(parents=True, exist_ok=False)
    options = {
        "max_nodes": args.max_nodes if args.max_nodes is not None else experiment["max_nodes"],
        "max_edges": args.max_edges if args.max_edges is not None else experiment["max_edges"],
        "max_model_len": common["max_model_len"], "landmark_max_tokens": common["landmark_max_tokens"],
        "answer_max_tokens": common["answer_max_tokens"], "route_policy": args.route_policy,
    }
    sources = [Path(__file__), Path(__file__).with_name("landmark_roles_pipeline.py"),
               Path(__file__).with_name("landmark_roles_query.py"), Path(__file__).with_name("landmark_pipeline.py"),
               Path(__file__).with_name("run_landmark_experiment.py"), ROOT / "src/rs_agent/query_graph.py",
               ROOT / "src/rs_agent/spatial_graph.py", ROOT / "src/rs_agent/spatial_downstream.py",
               ROOT / "prompts/downstream_spatial_system.txt", COMMON, EXPERIMENT, EXPERIMENT.with_name("run.py")]
    config = {"created_at_utc": now(), "run_id": run_id, "experiment": experiment, "common_config": common,
              "input_graph": str(source), "input_graph_sha256": sha256(source), "selected_samples": len(records),
              "options": options.copy(), "dry_run": args.dry_run, "gold_read_before_inference": False,
              "code_and_config_sha256": {p.relative_to(ROOT).as_posix(): sha256(p) for p in sources}}
    save(out / "config.json", config)
    summary = {"status": "initializing", "dry_run": args.dry_run, "model_inference_performed": False,
               "actual_completion_attempt_count": 0, "service_preflight": {"attempted": False}}
    exit_code = 0
    try:
        token_counter = load_token_counter(Path(common["tokenizer_path"]), common["thinking"])
        summary["token_check"] = {"available": True, "counting": "local Qwen chat template"}
    except Exception as error:
        summary.update(status="tokenizer_unavailable", token_check={"available": False, "error": f"{type(error).__name__}: {error}"})
        exit_code = 1
    else:
        client = None
        if not args.dry_run:
            service = {"attempted": True}
            try:
                from openai import OpenAI
                client = OpenAI(base_url=common["base_url"], api_key=os.environ.get("OPENAI_API_KEY", "EMPTY"), timeout=common["timeout"], max_retries=0)
                models = client.with_options(timeout=10).models.list().model_dump(mode="json")
                save(out / "service_models.json", models)
                selected = next((m for m in models["data"] if m["id"] == common["model"]), None)
                if selected is None:
                    raise ValueError(f"Service does not expose {common['model']!r}")
                available_len = selected.get("max_model_len")
                if type(available_len) is int and available_len > 0:
                    options["max_model_len"] = min(options["max_model_len"], available_len)
                service.update(available=True, model_max_len_reported_by_service=available_len)
            except Exception as error:
                service.update(available=False, error=f"{type(error).__name__}: {error}")
            summary["service_preflight"] = service
        try:
            plans = preflight(records, token_counter, options)
            save(out / "plan.json", plans)
            summary["effective_max_model_len"] = options["max_model_len"]
            config["effective_options"] = options.copy()
            save(out / "config.json", config)
            if args.dry_run:
                bounds = structural_bounds(records, plans, token_counter, options)
                save(out / "structural_bounds.json", bounds)
                summary.update(summarize_plan(plans, bounds), status="dry_run_completed",
                               note="No LLM calls, predicted landmarks, gold reads, or inference accuracy. Second-stage ranges describe hypothetical projections only.")
            else:
                summary.update(summarize_plan(plans))
                if not summary["service_preflight"].get("available"):
                    summary.update(status="service_unavailable")
                    exit_code = 1
                else:
                    outcomes = perform_live(records, plans, token_counter, options, common, client, out)
                    summary.update(summarize_live(outcomes, records), status="live_completed")
                    # Gold is not resolved/read/hashed until all selected records have terminal artifacts.
                    if len(outcomes) != len(records):
                        raise RuntimeError("Incomplete terminal records: refuse gold scoring")
                    gold_path = None if args.no_gold else args.gold
                    if gold_path is not None:
                        try:
                            summary["offline_evaluation"] = evaluate_after_live(outcomes, records, gold_path.resolve(), out)
                        except Exception as error:
                            summary["offline_evaluation_error"] = f"{type(error).__name__}: {error}"
                            exit_code = 1
        except Exception as error:
            summary.update(status="experiment_error", error=f"{type(error).__name__}: {error}")
            exit_code = 1
    save(out / "summary.json", summary)
    save(out / "experiment_manifest.json", {"run_id": run_id, "experiment": experiment, "common_config": common,
         "status": summary["status"], "returncode": exit_code, "summary_sha256": sha256(out / "summary.json")})
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print(f"Artifacts: {out}", flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
