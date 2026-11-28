"""Controlled E-only / V-only permutations of the edited exp6 graph."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.trace import save_json, save_jsonl, sha256
from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions

EXP = ROOT / "results/exp_downstream/exp6"
BASE = EXP / "rerun_top9_removed"
OUT = EXP / "order_experiment"
CASES = [
    ("baseline_repeat", "原顺序复跑", "none"),
    ("e_o016_first", "仅 E：o016 移至最前", "E"),
    ("e_reverse", "仅 E：反转节点列表", "E"),
    ("v_o016_first", "仅 V：o016 出边组移至最前", "V"),
    ("v_reverse", "仅 V：反转关系边列表", "V"),
]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def protected_files():
    paths = [p for p in EXP.iterdir() if p.is_file()]
    paths += [p for p in BASE.iterdir() if p.is_file()]
    paths += [ROOT / "output/runs/dior39_001/graph.jsonl"]
    return {str(p): sha256(p) for p in paths}


def prepare():
    from transformers import AutoTokenizer
    OUT.mkdir(parents=True, exist_ok=True)
    original_request = read(BASE / "request.json")
    record = read(BASE / "input_record.json")
    assert record == read(EXP / "graph.jsonl")
    assert original_request["messages"] == record["messages"]
    payload = json.loads(record["messages"][1]["content"])
    original_graph = payload["TEXT"]
    assert compact(payload) == record["messages"][1]["content"]
    assert len(original_graph["E"]) == 7 and len(original_graph["V"]) == 152
    settings = {k: v for k, v in original_request.items() if k != "messages"}
    assert settings["extra_body"]["chat_template_kwargs"]["enable_thinking"] is True
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    baseline_tokens = read(BASE / "config.json")["input_tokens"]
    plan = []
    for name, label, changed in CASES:
        case = OUT / name
        if (case / "request_attempt.json").exists() or (case / "response.json").exists():
            raise FileExistsError(f"Refusing to overwrite an existing request: {case}")
        variant = copy.deepcopy(payload)
        graph = variant["TEXT"]
        if name == "e_o016_first":
            graph["E"] = sorted(graph["E"], key=lambda n: n["id"] != "o016")
        elif name == "e_reverse":
            graph["E"].reverse()
        elif name == "v_o016_first":
            graph["V"] = sorted(graph["V"], key=lambda e: e[0] != "o016")
        elif name == "v_reverse":
            graph["V"].reverse()
        assert Counter(map(compact, graph["E"])) == Counter(map(compact, original_graph["E"]))
        assert Counter(map(compact, graph["V"])) == Counter(map(compact, original_graph["V"]))
        if changed == "E":
            assert graph["V"] == original_graph["V"] and graph["E"] != original_graph["E"]
        elif changed == "V":
            assert graph["E"] == original_graph["E"] and graph["V"] != original_graph["V"]
        else:
            assert variant == payload
        restored = copy.deepcopy(variant)
        restored["TEXT"] = copy.deepcopy(original_graph)
        assert restored == payload
        updated = copy.deepcopy(record)
        updated["messages"][1]["content"] = compact(variant)
        assert updated["messages"][0] == record["messages"][0]
        request = {**copy.deepcopy(settings), "messages": copy.deepcopy(updated["messages"])}
        if changed == "none":
            assert request == original_request
        input_tokens = len(tokenizer.apply_chat_template(updated["messages"], tokenize=True,
            add_generation_prompt=True, enable_thinking=True))
        assert input_tokens + request["max_tokens"] <= 40960
        save_jsonl(case / "graph.jsonl", [updated])
        save_json(case / "input_record.json", updated)
        save_json(case / "request.json", request)
        info = {
            "name": name, "label": label, "changed_order": changed,
            "node_order": [n["id"] for n in graph["E"]], "input_tokens": input_tokens,
            "baseline_input_tokens": baseline_tokens, "input_tokens_unchanged": input_tokens == baseline_tokens,
            "o016_outgoing_edge_positions_1based": [i+1 for i, e in enumerate(graph["V"]) if e[0] == "o016"],
            "o016_to_car_edge_positions_1based": [i+1 for i, e in enumerate(graph["V"]) if e[0] == "o016" and e[2] == "o022"],
            "node_and_edge_multisets_unchanged": True, "other_list_order_unchanged": True,
            "question_and_system_unchanged": True, "generation_settings_unchanged": True,
            "nodes": len(graph["E"]), "edges": len(graph["V"]),
            "request_sha256": sha256(case / "request.json"), "created_at_utc": now(),
        }
        save_json(case / "input_integrity.json", info)
        plan.append(info)
    save_json(OUT / "plan.json", {
        "sample_id": record["id"], "base_request": str(BASE / "request.json"),
        "base_request_sha256": sha256(BASE / "request.json"), "generation": settings,
        "model_path": "/data/lz/models/Qwen3-32B", "base_url": "http://127.0.0.1:18000/v1",
        "request_attempts_planned": len(CASES), "automatic_retries": 0,
        "sampling_policy": "One sample per predefined permutation; no correctness-based resampling",
        "cases": plan, "script_sha256": sha256(__file__), "created_at_utc": now(),
        "caveat": "Single seed per permutation; token sequence changes while graph semantics stay fixed",
    })
    save_json(OUT / "protected_files.json", protected_files())
    print("Prepared 5 exact requests; facts and generation settings verified", flush=True)


def generate_all():
    from openai import OpenAI
    plan = read(OUT / "plan.json")
    assert not any((OUT / n / "request_attempt.json").exists() for n, _, _ in CASES)
    client = OpenAI(base_url=plan["base_url"], api_key="EMPTY", timeout=1800, max_retries=0)
    deadline = time.monotonic() + 600
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
            model = next(m for m in models["data"] if m["id"] == plan["generation"]["model"])
            assert model["max_model_len"] >= 40960
            break
        except Exception:
            if time.monotonic() > deadline:
                raise
            time.sleep(5)
    save_json(OUT / "service_models.json", models)
    save_json(OUT / "service_launch.json", read(ROOT / "output/planner/launch.json"))
    for info in plan["cases"]:
        case = OUT / info["name"]
        request = read(case / "request.json")
        assert sha256(case / "request.json") == info["request_sha256"]
        assert {k: v for k, v in request.items() if k != "messages"} == plan["generation"]
        attempt = {"attempt": 1, "status": "in_progress", "started_at_utc": now(), "automatic_retries": 0}
        save_json(case / "request_attempt.json", attempt)
        print(f"REQUEST {info['name']} ({info['input_tokens']} input tokens)", flush=True)
        started = time.monotonic()
        try:
            response = client.chat.completions.create(**request).model_dump(mode="json")
            save_json(case / "response.json", response)
            save_json(case / "generation.json", {
                "elapsed_seconds": round(time.monotonic()-started, 3), "response_id": response["id"],
                "usage": response.get("usage"), "finish_reason": response["choices"][0]["finish_reason"],
                "completed_at_utc": now(),
            })
            message = response["choices"][0]["message"]
            (case / "llm_thinking.txt").write_text(message.get("reasoning_content") or "", encoding="utf-8")
            (case / "llm_final_answer.txt").write_text(message.get("content") or "", encoding="utf-8")
            attempt.update(status="completed", response_id=response["id"], completed_at_utc=now())
            save_json(case / "request_attempt.json", attempt)
            print(f"DONE {info['name']}: {compact(message.get('content'))}", flush=True)
        except Exception as error:
            attempt.update(status="failed", error=f"{type(error).__name__}: {error}", ended_at_utc=now())
            save_json(case / "request_attempt.json", attempt)
            raise


def parse_response(response, nodes):
    final = response["choices"][0]["message"].get("content") or ""
    parsed = parse_target_ids(final, nodes)
    strict_status = parsed["status"]
    fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", final, re.DOTALL)
    if parsed["status"] == "invalid_response" and fence:
        parsed = parse_target_ids(fence.group(1), nodes)
    if response["choices"][0]["finish_reason"] != "stop":
        parsed.update(status="invalid_response", extracted_objects=[], error="Unexpected finish reason")
    return parsed, strict_status


def analyze():
    # No scoring data is opened until all five responses have been persisted.
    assert all((OUT / n / "response.json").exists() for n, _, _ in CASES)
    base_record = read(BASE / "input_record.json")
    base_payload = json.loads(base_record["messages"][1]["content"])
    graph = base_payload["TEXT"]
    ref = next(n for n in graph["E"] if n["category"] == "车")
    eligible = [n for n in graph["E"] if n["category"] == "船" and n["center"][0] < ref["bbox"][0] and n["center"][1] > ref["bbox"][3]]
    distances = {e[0]: e[3] for e in graph["V"] if e[1] == "dist_box_px" and e[2] == ref["id"]}
    expected = [n["id"] for n in sorted(eligible, key=lambda n: distances[n["id"]])[:3]]
    with (ROOT / "dataset/DIOR_650/ground_truth.jsonl").open() as f:
        gold = next(r for r in map(json.loads, f) if r["sample_id"] == base_record["id"])
    save_json(OUT / "gold_record.json", gold)
    results = []
    response_ids = []
    for name, label, changed in CASES:
        case = OUT / name
        record = read(case / "input_record.json")
        response = read(case / "response.json")
        response_ids.append(response["id"])
        payload = json.loads(record["messages"][1]["content"])
        parsed, strict_status = parse_response(response, payload["TEXT"]["E"])
        prediction = {"sample_id": record["id"], **parsed}
        save_json(case / "prediction.json", prediction)
        comparisons, metrics = evaluate_predictions([record], [prediction], [gold], iou_threshold=0.5)
        comparison = comparisons[0]
        selected = set(parsed["target_ids"] or [])
        first_eligible = [n["id"] for n in payload["TEXT"]["E"] if n["id"] in {n["id"] for n in eligible}][:3]
        info = read(case / "input_integrity.json")
        result = {
            "name": name, "label": label, "changed_order": changed, "target_ids": parsed["target_ids"],
            "prediction_status": parsed["status"], "strict_final_status": strict_status,
            "expected_target_ids": expected, "correct_graph_set": parsed["status"] == "valid" and selected == set(expected),
            "correct_gold_set": comparison["answer_set_correct"], "tp": comparison["tp"],
            "fp": comparison["fp"], "fn": comparison["fn"], "f1": comparison["f1"],
            "o016_selected": "o016" in selected, "matches_first_three_eligible_in_E": selected == set(first_eligible),
            "first_three_eligible_in_E": first_eligible, "node_order": info["node_order"],
            "o016_to_car_edge_positions_1based": info["o016_to_car_edge_positions_1based"],
            "reasoning_present": bool((response["choices"][0]["message"].get("reasoning_content") or "").strip()),
            "finish_reason": response["choices"][0]["finish_reason"],
            "generation": read(case / "generation.json"), "input_tokens": info["input_tokens"],
            "response_id": response["id"],
        }
        save_json(case / "summary.json", {**result, "comparison": comparison, "metrics": metrics})
        results.append(result)
    assert len(set(response_ids)) == len(CASES)
    historical, _ = parse_response(read(BASE / "response.json"), graph["E"])
    summary = {
        "query": base_payload["query"], "expected_target_ids": expected,
        "historical_original_order_target_ids": historical["target_ids"], "results": results,
        "fresh_baseline_matches_historical_set": set(results[0]["target_ids"] or []) == set(historical["target_ids"] or []),
        "all_requests_same_generation_settings": True,
        "all_inputs_preserve_graph_facts_question_and_system": True,
        "fixed_seed": 42, "samples_per_condition": 1,
        "interpretation_limit": "One seed per permutation does not establish frequency or a unique internal mechanism",
    }
    save_json(OUT / "summary.json", summary)
    checks = {path: sha256(path) == digest for path, digest in read(OUT / "protected_files.json").items()}
    assert all(checks.values()), "Historical files were modified"
    save_json(OUT / "validation.json", {"passed": True, "historical_file_hashes_unchanged": checks,
        "all_cases_integrity_verified": True, "all_generation_parameters_equal": True,
        "distinct_completed_response_count": len(response_ids), "all_responses_have_reasoning": all(r["reasoning_present"] for r in results)})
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
    labels = ["Original order (fresh control)", "E only: o016 first", "E only: reversed", "V only: o016 outgoing block first", "V only: reversed"]
    fig, axes = plt.subplots(2, 3, figsize=(16, 11), dpi=160)

    def box(ax, bbox, color, width=1.5, style="-", label=None):
        x1, y1, x2, y2 = bbox
        ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=width,linestyle=style))
        if label:
            ax.text(x1, y1-6, label, color="white", fontsize=8,
                bbox={"facecolor":color,"edgecolor":"none","pad":1})

    expected = set(summary["expected_target_ids"])
    for i, ax in enumerate(axes.flat):
        ax.imshow(image)
        ax.set(xlim=(0,800),ylim=(750,300),xlabel="x (px)",ylabel="y (px)")
        ref = next(n for n in graph["E"] if n["category"] == "车")
        ax.axhline(ref["bbox"][3],color="#f59e0b",linestyle=":",linewidth=.8)
        selected = set(summary["results"][i]["target_ids"] or []) if i < 5 else expected
        for n in graph["E"]:
            if n["category"] == "车":
                box(ax,n["bbox"],"#f59e0b",2,label=n["id"])
            else:
                box(ax,n["bbox"],"#94a3b8",.8,label=n["id"] if n["id"] not in selected else None)
        for n in gold["answer"]["objects"]:
            box(ax,n["bbox"],"#16a34a",3,"--")
        for n in graph["E"]:
            if n["id"] in selected:
                box(ax,n["bbox"],"#2563eb",1.8,label=n["id"])
        title = f"{labels[i]}\n{', '.join(summary['results'][i]['target_ids'] or [])} | TP={summary['results'][i]['tp']}/3" if i < 5 else "Expected targets (graph rule + gold)\no016, o011, o008"
        ax.set_title(title,fontsize=11,pad=9)
    fig.suptitle("exp6 ordering experiment | Same graph facts, query and thinking generation settings", fontsize=15)
    fig.legend(handles=[Line2D([0],[0],color="#2563eb",label="Selected IDs"),
        Line2D([0],[0],color="#16a34a",linestyle="--",label="Gold boxes"),
        Line2D([0],[0],color="#f59e0b",label="Reference vehicle")], loc="lower center",ncol=3,frameon=False)
    fig.subplots_adjust(left=.045,right=.99,top=.89,bottom=.065,wspace=.18,hspace=.35)
    for suffix in ("png","svg"):
        fig.savefig(OUT / ("order_comparison."+suffix),facecolor="white",dpi=160)
    plt.close(fig)

    from matplotlib.colors import ListedColormap
    ships = [n["id"] for n in graph["E"] if n["category"] == "船"]
    values = []
    for result in summary["results"]:
        selected = set(result["target_ids"] or [])
        values.append([1 if s in selected and s in expected else 2 if s in selected else 3 if s in expected else 0 for s in ships])
    fig, ax = plt.subplots(figsize=(10,4.5),dpi=180)
    ax.imshow(values,cmap=ListedColormap(["#e2e8f0","#86efac","#fca5a5","#fdba74"]),vmin=0,vmax=3,aspect="auto")
    ax.set_xticks(range(len(ships)),ships)
    ax.set_yticks(range(len(labels)),labels)
    for row in range(len(values)):
        for col in range(len(ships)):
            ax.text(col,row,["--","TP","FP","FN"][values[row][col]],ha="center",va="center",fontsize=12)
    ax.set_title("Selection changes with E / V ordering (one sample per condition)")
    fig.tight_layout()
    for suffix in ("png","svg"):
        fig.savefig(OUT / ("selection_matrix."+suffix),facecolor="white",dpi=180)
    plt.close(fig)


def report(summary):
    results = summary["results"]
    original = set(results[0]["target_ids"] or [])
    changed = [r["label"] for r in results[1:] if set(r["target_ids"] or []) != original]
    lines = ["# exp6：E / V 顺序对照实验", "",
        "使用 rerun_top9_removed 的完整 7 节点、152 条边图；仅修改单个列表的排列，不删除或增加图事实。",
        "固定问题、系统提示、节点 ID、坐标和关系距离。四个变体与一个原顺序复跑均在本次同一服务中依次请求。", "",
        "Qwen3-32B BF16 / TP=2 / deepseek_r1，think=true，temperature=0.6，top_p=0.95，top_k=20，min_p=0，seed=42，max_tokens=11487。",
        "参数与上一轮 exp6 完全一致。每个条件只采样一次，无自动重试，无按正确性重采样；全部请求完成后才读取 gold 评分。", "",
        f"问题：{summary['query']}", "",
        f"图规则正确集合：`{summary['expected_target_ids']}`。顺序不参与评分。", "",
        "| 条件 | 模型答案 | TP/3 | o016 入选 | 输入/输出 tokens |", "|---|---|---:|---|---|",
    ]
    for r in results:
        lines.append(f"| {r['label']} | `{r['target_ids']}` | {r['tp']}/3 | {r['o016_selected']} | {r['input_tokens']}/{r['generation']['usage']['completion_tokens']} |")
    lines += ["", f"上一轮原顺序答案：`{summary['historical_original_order_target_ids']}`。",
        f"本次原顺序复跑与历史集合一致：{summary['fresh_baseline_matches_historical_set']}。",
        f"相对本次原顺序，答案集合发生变化的变体：{'、'.join(changed) if changed else '无'}。", "",
        "o016 移至 E 最前：仅移动该节点，其余节点保持相对顺序，V 完全不变。",
        "E 反转：整个 E 反序，V 完全不变。",
        "o016 出边组移至 V 最前：稳定移动所有主体为 o016 的边，组内次序和其余边相对次序不变，E 完全不变。",
        "V 反转：整个 V 反序，不交换边的主体和参照，不改变任何关系及数值，E 完全不变。", "",
        "固定 seed 保持采样设置一致；不同排列产生不同 token 序列。单次排列对照能观察顺序敏感性，不能证明模型内部必然采用某种扫描算法，也不能估计多次采样的稳定成功率。", "",
        "- [选择矩阵](selection_matrix.png)", "- [图像框对照](order_comparison.png)",
        "- [实验汇总](summary.json)", "- [预先定义的实验方案](plan.json)", "- [完整性验证](validation.json)", "",
        "各条件子目录均包含 graph.jsonl、request.json、input_integrity.json、response.json、llm_thinking.txt、llm_final_answer.txt、prediction.json、summary.json。", "",
        "复现：先以相同配置启动本地服务，再运行 `python scripts/run_exp6_order_experiment.py`。已有请求时拒绝重复采样。",
        "恢复分析/重绘：`python scripts/run_exp6_order_experiment.py --render-only`。", ""]
    (OUT / "README.md").write_text("\n".join(lines),encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only",action="store_true")
    parser.add_argument("--render-only",action="store_true")
    args = parser.parse_args()
    if not args.render_only:
        if not (OUT / "plan.json").exists():
            prepare()
        if args.prepare_only:
            return
        generate_all()
    summary, graph, gold = analyze()
    visualize(summary, graph, gold)
    report(summary)
    print(json.dumps({"output":str(OUT),"results":[{"name":r['name'],"target_ids":r['target_ids'],"tp":r['tp']} for r in summary['results']]},ensure_ascii=False,indent=2),flush=True)


if __name__ == "__main__":
    main()
