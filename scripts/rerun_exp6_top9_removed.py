"""Run exp6 thinking once on its edited seven-node graph, without rebuilding it."""
import argparse
import copy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.trace import save_json, sha256
from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions

EXP = ROOT / "results/exp_downstream/exp6"
SOURCE = EXP / "graph.jsonl"
OUT = EXP / "rerun_top9_removed"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def now():
    return datetime.now(timezone.utc).isoformat()


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    record = json.loads(SOURCE.read_bytes())
    payload = json.loads(record["messages"][1]["content"])
    graph = payload["TEXT"]
    assert len(graph["E"]) == 7 and len(graph["V"]) == 152
    original = read(EXP / "graph.jsonl.before_remove_above_ships.bak")
    original_graph = json.loads(original["messages"][1]["content"])["TEXT"]
    removed = {n["id"] for n in original_graph["E"]} - {n["id"] for n in graph["E"]}
    assert removed == {"o003", "o005", "o006", "o007", "o009", "o010", "o012", "o013", "o017"}
    assert graph["E"] == [n for n in original_graph["E"] if n["id"] not in removed]
    assert graph["V"] == [e for e in original_graph["V"] if e[0] not in removed and e[2] not in removed]
    restored = copy.deepcopy(record)
    restored_payload = json.loads(restored["messages"][1]["content"])
    restored_payload["TEXT"] = original_graph
    assert restored_payload == json.loads(original["messages"][1]["content"])
    assert record["messages"][0] == original["messages"][0]
    assert record["id"] == original["id"]
    previous_settings = read(EXP / "config.json")["generation"]
    request = copy.deepcopy(previous_settings)
    request["messages"] = copy.deepcopy(record["messages"])
    assert request["extra_body"]["chat_template_kwargs"]["enable_thinking"] is True
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    input_tokens = len(tokenizer.apply_chat_template(record["messages"], tokenize=True,
        add_generation_prompt=True, enable_thinking=True))
    assert input_tokens + request["max_tokens"] <= 40960
    snapshot = OUT / "graph.jsonl"
    if snapshot.exists():
        assert snapshot.read_bytes() == SOURCE.read_bytes(), "Input changed after preparation"
    snapshot.write_bytes(SOURCE.read_bytes())
    save_json(OUT / "input_record.json", record)
    save_json(OUT / "request.json", request)
    save_json(OUT / "config.json", {
        "sample_id": record["id"], "model_path": "/data/lz/models/Qwen3-32B",
        "base_url": "http://127.0.0.1:18000/v1", "input_tokens": input_tokens,
        "max_model_len": 40960, "reasoning_parser": "deepseek_r1", "generation": previous_settings,
        "generation_settings_equal_original_exp6": True, "gold_supplied_to_model": False,
        "graph_source": str(SOURCE), "graph_source_sha256": sha256(SOURCE),
        "removed_ids": sorted(removed), "retained_nearby_above_ship_ids": ["o014", "o015"],
        "nodes": len(graph["E"]), "edges": len(graph["V"]),
        "messages_policy": "Use edited graph messages exactly; no question rewriting or answer hints",
        "automatic_retries": 0, "request_attempts_planned": 1,
        "script_sha256": sha256(__file__), "created_at_utc": now(),
    })
    print(f"Prepared exact edited graph: {input_tokens} input tokens; 7 nodes, 152 edges", flush=True)
    return record, request


def generate(request):
    from openai import OpenAI
    client = OpenAI(base_url="http://127.0.0.1:18000/v1", api_key="EMPTY", timeout=1800, max_retries=0)
    deadline = time.monotonic() + 600
    print("Waiting for local thinking service", flush=True)
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
            model = next(m for m in models["data"] if m["id"] == request["model"])
            assert model["max_model_len"] >= 40960
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)
    save_json(OUT / "service_models.json", models)
    save_json(OUT / "service_launch.json", read(ROOT / "output/planner/launch.json"))
    assert not (OUT / "request_attempt.json").exists(), "Refusing a second model request"
    attempt = {"started_at_utc": now(), "status": "in_progress", "attempt": 1, "automatic_retries": 0}
    save_json(OUT / "request_attempt.json", attempt)
    print("Sending one actual Qwen3-32B request with enable_thinking=true", flush=True)
    started = time.monotonic()
    try:
        response = client.chat.completions.create(**request).model_dump(mode="json")
        save_json(OUT / "response.json", response)
        save_json(OUT / "generation.json", {
            "elapsed_seconds": round(time.monotonic() - started, 3), "completed_at_utc": now(),
            "response_id": response["id"], "usage": response.get("usage"),
            "finish_reason": response["choices"][0]["finish_reason"],
        })
        attempt.update(status="completed", completed_at_utc=now(), response_id=response["id"])
        save_json(OUT / "request_attempt.json", attempt)
        return response
    except Exception as error:
        attempt.update(status="failed", error=f"{type(error).__name__}: {error}", ended_at_utc=now())
        save_json(OUT / "request_attempt.json", attempt)
        raise


def analyze(record, response):
    message = response["choices"][0]["message"]
    final = message.get("content") or ""
    reasoning = message.get("reasoning_content") or ""
    (OUT / "llm_final_answer.txt").write_text(final, encoding="utf-8")
    (OUT / "llm_thinking.txt").write_text(reasoning, encoding="utf-8")
    payload = json.loads(record["messages"][1]["content"])
    graph = payload["TEXT"]
    parsed = parse_target_ids(final, graph["E"])
    strict = parsed["status"]
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", final, re.DOTALL)
    if parsed["status"] == "invalid_response" and fenced:
        parsed = parse_target_ids(fenced.group(1), graph["E"])
    if response["choices"][0]["finish_reason"] != "stop":
        parsed.update(status="invalid_response", extracted_objects=[], error="Incomplete model generation")
    prediction = {"sample_id": record["id"], **parsed}
    save_json(OUT / "prediction.json", prediction)
    # Only evaluate after persisting the actual model response. Never send gold to the model.
    with (ROOT / "dataset/DIOR_650/ground_truth.jsonl").open() as f:
        gold = next(row for row in map(json.loads, f) if row["sample_id"] == record["id"])
    save_json(OUT / "gold_record.json", gold)
    comparisons, metrics = evaluate_predictions([record], [prediction], [gold], iou_threshold=0.5)
    reference = next(n for n in graph["E"] if n["category"] == "车")
    distances = {e[0]: e[3] for e in graph["V"] if e[1] == "dist_box_px" and e[2] == reference["id"]}
    candidates = []
    for n in graph["E"]:
        if n["category"] != "船":
            continue
        cx, cy = n["center"]
        x1, y1, x2, y2 = reference["bbox"]
        if cx < x1 and cy > y2:
            calculated = math.hypot(max(x1-cx, 0, cx-x2), max(y1-cy, 0, cy-y2))
            assert abs(calculated - distances[n["id"]]) < 1e-5
            assert [n["id"], "left", reference["id"]] in graph["V"]
            assert [n["id"], "below", reference["id"]] in graph["V"]
            candidates.append({"id": n["id"], "center": n["center"], "dist_box_px": distances[n["id"]]})
    candidates.sort(key=lambda n: n["dist_box_px"])
    expected = [n["id"] for n in candidates[:3]]
    rule_prediction = {"sample_id": record["id"], **parse_target_ids(json.dumps({"target_ids": expected}), graph["E"])}
    rule_comparisons, _ = evaluate_predictions([record], [rule_prediction], [gold], iou_threshold=0.5)
    old_response = read(EXP / "response.json")
    old_final = old_response["choices"][0]["message"].get("content") or ""
    old_nodes = json.loads(read(EXP / "graph.jsonl.before_remove_above_ships.bak")["messages"][1]["content"])["TEXT"]["E"]
    old_parsed = parse_target_ids(old_final, old_nodes)
    old_fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", old_final, re.DOTALL)
    if old_parsed["status"] == "invalid_response" and old_fence:
        old_parsed = parse_target_ids(old_fence.group(1), old_nodes)
    summary = {
        "sample_id": record["id"], "query": payload["query"], "thinking_enabled": True,
        "reasoning_present": bool(reasoning.strip()), "reasoning_characters": len(reasoning),
        "finish_reason": response["choices"][0]["finish_reason"], "strict_final_parse_status": strict,
        "prediction_status": parsed["status"], "target_ids": parsed["target_ids"],
        "expected_graph_target_ids": expected, "graph_rule_matches_gold": rule_comparisons[0]["answer_set_correct"],
        "graph_answer_set_correct": parsed["status"] == "valid" and set(parsed["target_ids"]) == set(expected),
        "gold_answer_set_correct": comparisons[0]["answer_set_correct"], "comparison": comparisons[0],
        "metrics": metrics, "eligible_candidates_nearest_first": candidates,
        "previous_full_graph_thinking_target_ids": old_parsed["target_ids"],
        "input_tokens": read(OUT / "config.json")["input_tokens"], "usage": response.get("usage"),
        "generation": read(OUT / "generation.json"), "nodes": len(graph["E"]), "edges": len(graph["V"]),
        "interpretation": "Single sampled rerun after removing nine topmost ships; insufficient to establish causality",
    }
    save_json(OUT / "summary.json", summary)
    save_json(OUT / "graph_rule_audit.json", {"reference": reference, "candidates": candidates,
        "expected_target_ids": expected, "scope": "Post-generation audit only"})
    return summary, graph, gold


def visualize(summary, graph, gold):
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from PIL import Image
    image = Image.open(ROOT / "dataset/DIOR_650/images/multiple_objects_multiple_classes/23416.jpg").convert("RGB")
    full_graph = json.loads(read(EXP / "graph.jsonl.before_remove_above_ships.bak")["messages"][1]["content"])["TEXT"]
    current_ids = {n["id"] for n in graph["E"]}
    selected = set(summary["target_ids"] or [])
    ref = next(n for n in graph["E"] if n["category"] == "车")
    fig, axes = plt.subplots(1, 3, figsize=(18, 7), dpi=170)

    def box(ax, n, color, label=True, style="-", width=1.5):
        x1, y1, x2, y2 = n["bbox"]
        ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=width, linestyle=style))
        if label:
            ax.text(x1, y1-5, n["id"], color="white", fontsize=8,
                    bbox={"facecolor": color, "alpha": .9, "edgecolor": "none", "pad": 1})

    for i, ax in enumerate(axes):
        ax.imshow(image)
        ax.set(xlim=(0, 800), ylim=(760, 75), xlabel="x (px)", ylabel="y (px)")
        if i == 0:
            for n in full_graph["E"]:
                box(ax, n, "#dc2626" if n["id"] not in current_ids else "#0891b2",
                    style="--" if n["id"] not in current_ids else "-")
        else:
            for n in graph["E"]:
                box(ax, n, "#0891b2" if i == 1 else "#94a3b8", label=i == 1)
            ax.axhline(ref["bbox"][3], color="#f59e0b", linestyle=":", linewidth=1)
            if i == 2:
                for target in gold["answer"]["objects"]:
                    box(ax, target, "#16a34a", label=False, style="--", width=3.5)
                for n in graph["E"]:
                    if n["id"] in selected:
                        box(ax, n, "#2563eb", width=2)
        box(ax, ref, "#f59e0b", width=2.5)
    axes[0].set_title("Before: 15 ships + 1 vehicle\nRed dashed = 9 removed nodes")
    axes[1].set_title("Actual LLM input: 6 ships + 1 vehicle\nKeep nearby above ships o014 and o015")
    axes[2].set_title(f"Qwen3-32B thinking prediction\nCorrect set: {summary['gold_answer_set_correct']}")
    fig.suptitle("exp6 rerun | Remove 9 topmost ships | Same question and generation settings", fontsize=15)
    fig.legend(handles=[Line2D([0],[0],color="#f59e0b",label="Vehicle reference"),
        Line2D([0],[0],color="#16a34a",linestyle="--",label="Gold boxes"),
        Line2D([0],[0],color="#2563eb",label="LLM prediction"),
        Line2D([0],[0],color="#dc2626",linestyle="--",label="Removed graph nodes")],
        loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(.5,.035))
    fig.text(.5,.015,"Image is unchanged; only graph nodes and incident edges were removed. The LLM receives text only.",ha="center",fontsize=9)
    fig.subplots_adjust(left=.04, right=.99, top=.85, bottom=.13, wspace=.17)
    for ext in ("png", "svg"):
        fig.savefig(OUT / ("23416_top9_removed_think." + ext), facecolor="white", dpi=170)
    plt.close(fig)


def report(summary):
    c = summary["comparison"]
    lines = ["# exp6 重跑：删除最上方九艘船，开启 thinking", "",
        "直接使用父目录已编辑的 graph.jsonl：7 个节点、152 条边，保留车上方靠近车的 o014、o015。",
        "问题与系统提示不变；模型为 Qwen3-32B，enable_thinking=true，采样参数及输出预算与原 exp6 完全一致。",
        "temperature=0.6, top_p=0.95, top_k=20, min_p=0, seed=42, max_tokens=11487；没有 response_format 约束。", "",
        f"问题：{summary['query']}", "", "| 项目 | 结果 |", "|---|---|",
        f"| 原完整图 thinking 答案 | `{summary['previous_full_graph_thinking_target_ids']}` |",
        f"| 本次 LLM 答案 | `{summary['target_ids']}` |",
        f"| 图规则期望（近到远） | `{summary['expected_graph_target_ids']}` |",
        f"| 与 gold 集合匹配 | {summary['gold_answer_set_correct']} |",
        f"| TP / FP / FN | {c['tp']} / {c['fp']} / {c['fn']} |",
        f"| Precision / Recall / F1 | {c['precision']} / {c['recall']} / {c['f1']} |",
        f"| 返回思考内容 | {summary['reasoning_present']}（{summary['reasoning_characters']} 字符） |",
        f"| finish_reason | {summary['finish_reason']} |",
        f"| 输入 / 输出 tokens | {summary['input_tokens']} / {summary['usage']['completion_tokens']} |",
        f"| 生成耗时 | {summary['generation']['elapsed_seconds']} 秒 |", "",
        "本次只采样一次且不按正确性重试。单次实验不能确定目标数量是否是错误的原因。",
        "Gold 和规则核验只在模型响应保存后读取，没有发送给 LLM。原图像未修改，仅文字图删除节点和关联边。", "",
        "- [可视化](23416_top9_removed_think.png)",
        "- [模型最终答案](llm_final_answer.txt)", "- [完整 API 响应](response.json)",
        "- [结果与评分](summary.json)", "- [实际输入](graph.jsonl)", "- [请求参数](request.json)", "",
        "复现：`python scripts/rerun_exp6_top9_removed.py`；已有请求记录时拒绝重复采样。",
        "重绘：`python scripts/rerun_exp6_top9_removed.py --render-only`。", ""]
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    if args.render_only:
        record = read(OUT / "input_record.json")
        response = read(OUT / "response.json")
    else:
        if (OUT / "response.json").exists() or (OUT / "request_attempt.json").exists():
            raise FileExistsError("A request already exists; use --render-only")
        record, request = prepare()
        if args.prepare_only:
            return
        response = generate(request)
    summary, graph, gold = analyze(record, response)
    visualize(summary, graph, gold)
    report(summary)
    assert sha256(SOURCE) == read(OUT / "config.json")["graph_source_sha256"]
    print(json.dumps({"output": str(OUT), "target_ids": summary["target_ids"],
        "gold_answer_set_correct": summary["gold_answer_set_correct"],
        "thinking_present": summary["reasoning_present"]}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
