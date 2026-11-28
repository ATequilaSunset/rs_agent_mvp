"""Decode unchanged text graphs with Qwen, then score separately against gold."""
import argparse
import copy
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from openai import OpenAI

from .trace import save_json, save_jsonl, sha256


ROOT = Path(__file__).resolve().parents[2]


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def parse_target_ids(content, nodes):
    """Strictly extract model-selected IDs without repairing or inventing answers."""
    def unique_fields(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    try:
        answer = json.loads(content, object_pairs_hook=unique_fields)
    except (ValueError, TypeError) as error:
        return {"status": "invalid_response", "target_ids": None, "extracted_objects": [], "error": str(error)}
    ids = answer.get("target_ids") if isinstance(answer, dict) else None
    if not isinstance(answer, dict) or set(answer) != {"target_ids"}:
        return {"status": "invalid_response", "target_ids": ids, "extracted_objects": [],
                "error": "Expected exactly the target_ids field"}
    if ids is None:
        return {"status": "abstained", "target_ids": None, "extracted_objects": [], "error": None}
    by_id = {node["id"]: node for node in nodes}
    if not isinstance(ids, list) or any(not isinstance(value, str) for value in ids):
        return {"status": "invalid_response", "target_ids": ids, "extracted_objects": [],
                "error": "target_ids must be null or a list of strings"}
    if len(set(ids)) != len(ids) or any(value not in by_id for value in ids):
        return {"status": "invalid_response", "target_ids": ids, "extracted_objects": [],
                "error": "Duplicate or nonexistent graph node IDs"}
    return {"status": "valid", "target_ids": ids, "extracted_objects": [copy.deepcopy(by_id[value]) for value in ids], "error": None}


def write_comparisons_csv(output_dir, comparisons):
    fields = ["sample_id", "question", "status", "pred_target_ids", "predicted_count", "gold_count",
              "predicted_objects", "gold_objects", "gold_text", "answer_set_correct", "count_correct",
              "tp", "fp", "fn", "precision", "recall", "f1", "matches", "reason"]
    with (Path(output_dir) / "comparisons.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for comparison in comparisons:
            row = {name: comparison.get(name) for name in fields}
            row["gold_objects"] = comparison["gold_answer"]["objects"]
            row["gold_text"] = comparison["gold_answer"]["text"]
            for name in ["pred_target_ids", "predicted_objects", "gold_objects", "matches"]:
                row[name] = json.dumps(row[name], ensure_ascii=False)
            writer.writerow(row)


def score(graphs, output_dir, gold_path, threshold):
    # Gold is opened only by this scoring stage, never added to an LLM request.
    from .evaluation import evaluate_predictions
    predictions = read_jsonl(output_dir / "predictions.jsonl")
    comparisons, summary = evaluate_predictions(graphs, predictions, read_jsonl(gold_path), iou_threshold=threshold)
    save_jsonl(output_dir / "comparisons.jsonl", comparisons)
    write_comparisons_csv(output_dir, comparisons)
    save_json(output_dir / "summary.json", summary)
    save_json(output_dir / "score_config.json", {
        "gold_path": str(gold_path), "gold_sha256": sha256(gold_path),
        "iou_threshold": threshold, "matching": "same category; maximum cardinality first, summed IoU second",
        "answer_order": "unordered for these 39 questions", "all_samples_in_denominator": True,
    })
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph", type=Path, default=ROOT / "output/runs/dior39_001/graph.jsonl")
    parser.add_argument("--gold", type=Path, default=ROOT / "dataset/DIOR_650/ground_truth.jsonl")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output/qa/dior39_qwen3_001")
    parser.add_argument("--base-url", default="http://127.0.0.1:18000/v1")
    parser.add_argument("--model", default="qwen3-32b")
    parser.add_argument("--max-model-len", type=int, default=30720)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--wait-seconds", type=int, default=600)
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    args.graph, args.gold, args.output_dir = args.graph.resolve(), args.gold.resolve(), args.output_dir.resolve()
    graphs = read_jsonl(args.graph)
    if len({row["id"] for row in graphs}) != len(graphs):
        raise ValueError("Graph IDs must be unique")
    if args.score_only:
        print(json.dumps(score(graphs, args.output_dir, args.gold, args.iou_threshold), ensure_ascii=False, indent=2), flush=True)
        return 0
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {args.output_dir}; use --score-only or a new directory")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    token_counts = {row["id"]: len(tokenizer.apply_chat_template(row["messages"], tokenize=True,
                                                              add_generation_prompt=True, enable_thinking=False)) for row in graphs}
    config = {
        "graph_path": str(args.graph), "graph_sha256": sha256(args.graph), "gold_path": str(args.gold),
        "model": args.model, "model_path": "/data/lz/models/Qwen3-32B", "base_url": args.base_url,
        "sample_ids": [row["id"] for row in graphs], "input_token_counts": token_counts,
        "max_model_len": args.max_model_len, "max_tokens": args.max_tokens,
        "temperature": 0, "top_p": 1, "top_k": 20, "seed": 42, "enable_thinking": False,
        "messages_policy": "exactly the original graph messages; no pruning, rewriting, GT or image supplied",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    save_json(args.output_dir / "run_config.json", config)
    client = OpenAI(base_url=args.base_url, api_key="EMPTY", timeout=300, max_retries=1)
    deadline = time.monotonic() + args.wait_seconds
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
            matching_models = [model for model in models["data"] if model["id"] == args.model]
            if not matching_models:
                raise RuntimeError("Requested model is absent from /v1/models")
            actual_len = matching_models[0].get("max_model_len", args.max_model_len)
            effective_len = min(args.max_model_len, actual_len)
            save_json(args.output_dir / "service_models.json", models)
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)
    started = time.monotonic()
    predictions = []
    for index, row in enumerate(graphs, 1):
        payload = json.loads(row["messages"][1]["content"])
        nodes = payload["TEXT"]["E"]
        prediction = {"sample_id": row["id"], "question": payload["query"], "input_tokens": token_counts[row["id"]]}
        request = {
            "model": args.model, "messages": copy.deepcopy(row["messages"]),
            "temperature": 0, "top_p": 1, "seed": 42, "max_tokens": args.max_tokens,
            "response_format": {"type": "json_object"},
            "extra_body": {"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}},
        }
        trace = {"sample_id": row["id"], "request": request, "request_messages_equal_input": request["messages"] == row["messages"]}
        sample_started = time.monotonic()
        try:
            if token_counts[row["id"]] + args.max_tokens > effective_len:
                prediction.update(status="context_error", target_ids=None, extracted_objects=[],
                                  error=f"Input + output budget exceeds {effective_len}; input was not truncated")
            else:
                response = client.chat.completions.create(**request)
                raw = response.model_dump(mode="json")
                trace["response"] = raw
                choice = raw["choices"][0]
                content = choice["message"].get("content") or ""
                prediction.update(response_id=raw["id"], raw_content=content, usage=raw.get("usage"))
                prediction.update(parse_target_ids(content, nodes))
                if choice["finish_reason"] != "stop":
                    prediction.update(status="invalid_response", extracted_objects=[],
                                      error=f"Unexpected finish_reason: {choice['finish_reason']}")
        except Exception as error:
            prediction.update(status="api_error", target_ids=None, extracted_objects=[], error=f"{type(error).__name__}: {error}")
            trace["error"] = prediction["error"]
        prediction["elapsed_seconds"] = round(time.monotonic() - sample_started, 3)
        trace["prediction"] = prediction
        save_json(args.output_dir / "traces" / f"{row['id']}.json", trace)
        predictions.append(prediction)
        save_jsonl(args.output_dir / "predictions.jsonl", predictions)
        print(json.dumps({"progress": f"{index}/{len(graphs)}", "sample_id": row["id"], "status": prediction["status"],
                          "target_ids": prediction["target_ids"], "input_tokens": token_counts[row["id"]],
                          "seconds": prediction["elapsed_seconds"]}, ensure_ascii=False), flush=True)
    summary = score(graphs, args.output_dir, args.gold, args.iou_threshold)
    summary["inference_and_scoring_seconds"] = round(time.monotonic() - started, 3)
    save_json(args.output_dir / "summary.json", summary)
    assert sha256(args.graph) == config["graph_sha256"], "Input graph file changed during evaluation"
    print(json.dumps({"output_dir": str(args.output_dir), "summary": summary}, ensure_ascii=False, indent=2), flush=True)
    return 0 if all(p["status"] in {"valid", "abstained"} for p in predictions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
