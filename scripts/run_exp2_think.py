"""One real thinking-mode generation for DIOR 12995, with auditable artifacts."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
OUTPUT = ROOT / "results/exp2"
SAMPLE_ID = "dior-12995-distance_top_k"
GRAPH_PATH = ROOT / "output/runs/dior39_001/graph.jsonl"
GOLD_PATH = ROOT / "dataset/DIOR_650/ground_truth.jsonl"
BASELINE_PATH = ROOT / "output/qa/dior39_qwen3_001/traces" / f"{SAMPLE_ID}.json"

from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions
from rs_agent.trace import save_json, sha256


def row_from(path, key, value):
    with path.open(encoding="utf-8") as stream:
        return next(row for row in map(json.loads, stream) if row[key] == value)


def display_number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") if isinstance(value, (float, int)) else str(value)


def write_graph_markdown(record):
    payload = json.loads(record["messages"][1]["content"])
    nodes, edges = payload["TEXT"]["E"], payload["TEXT"]["V"]
    counts = Counter(edge[1] for edge in edges)
    lines = ["# DIOR 12995：实际输入 graph 信息", "",
             f"问题：{payload['query']}", "",
             "以下表格整理原始输入，未增添答案提示。表格数值显示最多6位小数；完整精度和原始消息见 input_record.json、request.json。", "",
             "## 原始 system 指令", "", "```text", record["messages"][0]["content"], "```", "",
             "## 节点 E：实际输入字段", "",
             "| ID | 类别 | xmin | ymin | xmax | ymax |", "|---|---|---:|---:|---:|---:|"]
    for node in nodes:
        lines.append("| " + " | ".join([node["id"], node["category"], *map(display_number, node["bbox"])]) + " |")
    lines += ["", "输入 bbox 为原图像素坐标 [xmin,ymin,xmax,ymax]；本次模型输入没有θ，也没有图像像素。", "",
              "## 节点派生量（由输入bbox计算，非新增模型输入）", "",
              "| ID | 中心x | 中心y | 宽w | 高h |", "|---|---:|---:|---:|---:|"]
    for node in nodes:
        x1, y1, x2, y2 = node["bbox"]
        lines.append("| " + " | ".join([node["id"], *map(display_number, [(x1+x2)/2, (y1+y2)/2, x2-x1, y2-y1])]) + " |")
    meanings = {"left": "主体中心x < 参照框xmin", "right": "主体中心x > 参照框xmax",
                "above": "主体中心y < 参照框ymin", "below": "主体中心y > 参照框ymax",
                "dist_center_px": "主体框中心到参照框中心，像素", "dist_box_px": "主体框中心到参照HBB的最短距离，像素，有向"}
    lines += ["", "## 边类型汇总", "", "| 关系 | 数量 | 定义 |", "|---|---:|---|"]
    for relation, count in counts.items():
        lines.append(f"| {relation} | {count} | {meanings.get(relation, relation)} |")
    lines += [f"", f"共{len(nodes)}节点、{len(edges)}条边；无自身边，方向以主体→参照物解释。", "",
              "## 完整 V：保留原始顺序", "", "| 序号 | 主体 | 关系 | 参照物 | 数值（px） |", "|---:|---|---|---|---:|"]
    for index, edge in enumerate(edges, 1):
        value = display_number(edge[3]) if len(edge) == 4 else "—"
        lines.append(f"| {index} | {edge[0]} | {edge[1]} | {edge[2]} | {value} |")
    (OUTPUT / "input_graph.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    record = row_from(GRAPH_PATH, "id", SAMPLE_ID)
    baseline = json.loads(BASELINE_PATH.read_text())
    if record["messages"] != baseline["request"]["messages"]:
        raise ValueError("Current input messages differ from the original no-think test")
    save_json(OUTPUT / "input_record.json", record)
    save_json(OUTPUT / "baseline_no_think_trace.json", baseline)
    write_graph_markdown(record)
    previous_figure = ROOT / "output/visualizations/12995/12995_bbox_vs_obb.png"
    if previous_figure.exists():
        shutil.copy2(previous_figure, OUTPUT / "detection_bbox_vs_obb.png")
    return record


def generate(record, wait_seconds):
    from openai import OpenAI
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    input_tokens = len(tokenizer.apply_chat_template(record["messages"], tokenize=True,
                                                     add_generation_prompt=True, enable_thinking=True))
    request = {
        "model": "qwen3-32b", "messages": copy.deepcopy(record["messages"]),
        "temperature": 0.6, "top_p": 0.95, "seed": 42, "max_tokens": 16384,
        "extra_body": {"top_k": 20, "min_p": 0, "chat_template_kwargs": {"enable_thinking": True}},
    }
    # vLLM 0.8.5 V1 does not have reasoning-aware structured-output masking.
    # Unconstrained generation lets <think> tokens run; the final answer is
    # validated separately without altering the graph or giving gold hints.
    config = {
        "sample_id": SAMPLE_ID, "graph_source": str(GRAPH_PATH), "graph_sha256": sha256(GRAPH_PATH),
        "baseline_trace_sha256": sha256(BASELINE_PATH), "input_messages_equal_no_think": True,
        "input_tokens_think_template": input_tokens, "max_model_len": 30720,
        "generation": {key: value for key, value in request.items() if key != "messages"},
        "reasoning_parser": "deepseek_r1", "base_url": "http://127.0.0.1:18000/v1",
        "completed_generations_planned": 1, "gold_supplied_to_model": False,
        "prior_interrupted_attempt": "interrupted_attempt.json" if (OUTPUT / "interrupted_attempt.json").exists() else None,
        "configuration_differences_from_baseline": ["thinking enabled", "temperature 0 -> 0.6",
            "top_p 1 -> 0.95", "max_tokens 512 -> 16384", "reasoning parser enabled",
            "response_format constraint omitted to avoid constraining think tokens in this vLLM V1 version"],
        "interpretation": "Single thinking-mode capability retest, not a single-variable ablation or a reliability estimate.",
    }
    if input_tokens + request["max_tokens"] > config["max_model_len"]:
        raise ValueError("Thinking token budget exceeds context")
    save_json(OUTPUT / "config.json", config)
    save_json(OUTPUT / "request.json", request)
    client = OpenAI(base_url=config["base_url"], api_key="EMPTY", timeout=1800, max_retries=0)
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
            model = next(model for model in models["data"] if model["id"] == "qwen3-32b")
            if model.get("max_model_len", 30720) < input_tokens + request["max_tokens"]:
                raise RuntimeError("Running server has an insufficient context length")
            save_json(OUTPUT / "service_models.json", models)
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)
    started = time.monotonic()
    print(f"Generating one thinking response: input={input_tokens}, max_output=16384", flush=True)
    response = client.chat.completions.create(**request).model_dump(mode="json")
    save_json(OUTPUT / "response.json", response)
    save_json(OUTPUT / "generation.json", {"elapsed_seconds": round(time.monotonic()-started, 3),
        "completed_at_utc": datetime.now(timezone.utc).isoformat(), "response_id": response["id"],
        "usage": response.get("usage"), "finish_reason": response["choices"][0]["finish_reason"]})
    return response


def analyze(record, response):
    message = response["choices"][0]["message"]
    reasoning = message.get("reasoning_content") or ""
    final = message.get("content") or ""
    extraction = "response.message.reasoning_content"
    if not reasoning and "</think>" in final:
        before, _, final = final.partition("</think>")
        reasoning = before.split("<think>", 1)[-1]
        extraction = "think tags in raw content"
    (OUTPUT / "llm_thinking.txt").write_text(reasoning, encoding="utf-8")
    (OUTPUT / "llm_final_answer.txt").write_text(final, encoding="utf-8")
    nodes = json.loads(record["messages"][1]["content"])["TEXT"]["E"]
    strict = parse_target_ids(final, nodes)
    parsed = copy.deepcopy(strict)
    parse_method = "strict final-content JSON"
    fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", final, re.DOTALL)
    if parsed["status"] == "invalid_response" and fence:
        parsed = parse_target_ids(fence.group(1), nodes)
        parse_method = "removed a sole Markdown code fence; raw final content preserved"
    finish = response["choices"][0]["finish_reason"]
    if finish != "stop":
        parsed.update(status="invalid_response", extracted_objects=[], error=f"finish_reason={finish}")
    prediction = {"sample_id": SAMPLE_ID, **parsed}
    save_json(OUTPUT / "prediction.json", prediction)
    # Gold is only read after generation and raw output persistence.
    gold = row_from(GOLD_PATH, "sample_id", SAMPLE_ID)
    save_json(OUTPUT / "gold_record.json", gold)
    comparisons, metrics = evaluate_predictions([record], [prediction], [gold], iou_threshold=0.5)
    baseline = json.loads((OUTPUT / "baseline_no_think_trace.json").read_text())
    baseline_comparison, _ = evaluate_predictions([record], [baseline["prediction"]], [gold], iou_threshold=0.5)
    summary = {
        "sample_id": SAMPLE_ID, "thinking_enabled": True, "reasoning_present": bool(reasoning.strip()),
        "reasoning_source": extraction, "reasoning_characters": len(reasoning), "finish_reason": finish,
        "strict_final_json_valid": strict["status"] in {"valid", "abstained"}, "answer_parse_method": parse_method,
        "thinking_target_ids": parsed["target_ids"], "thinking_answer_set_correct": comparisons[0]["answer_set_correct"],
        "baseline_target_ids": baseline["prediction"]["target_ids"],
        "baseline_answer_set_correct": baseline_comparison[0]["answer_set_correct"],
        "usage": response.get("usage"), "comparison": comparisons[0], "metrics": metrics,
        "input_graph_unchanged": sha256(GRAPH_PATH) == json.loads((OUTPUT / "config.json").read_text())["graph_sha256"],
        "caveat": "One sampled thinking generation; sampling, output budget and formatting constraint differ from the previous no-think run.",
    }
    save_json(OUTPUT / "summary.json", summary)
    return summary, gold, nodes


def audit_and_visualize_relations(record, summary, nodes):
    """Post-generation audit and a small question-relevant view of the original graph."""
    import matplotlib.pyplot as plt
    from matplotlib import patches
    payload = json.loads(record["messages"][1]["content"])
    reference = min(nodes, key=lambda node: (node["bbox"][1] + node["bbox"][3]) / 2)
    reference_id = reference["id"]
    x1, y1, x2, y2 = reference["bbox"]
    rows = []
    for node in nodes:
        bbox = node["bbox"]
        cx, cy = (bbox[0]+bbox[2])/2, (bbox[1]+bbox[3])/2
        edges = [edge for edge in payload["TEXT"]["V"] if edge[0] == node["id"] and edge[2] == reference_id]
        relations = {edge[1] for edge in edges}
        edge_distance = next((edge[3] for edge in edges if edge[1] == "dist_box_px"), None)
        calculated = math.hypot(max(x1-cx, 0, cx-x2), max(y1-cy, 0, cy-y2))
        is_reference = node["id"] == reference_id
        left, below = cx < x1, cy > y2
        if not is_reference:
            assert left == ("left" in relations) and below == ("below" in relations)
            assert edge_distance is not None and abs(edge_distance-calculated) < 1e-5
        rows.append({"id": node["id"], "cx": cx, "cy": cy, "left": left, "below": below,
                     "is_reference": is_reference, "eligible": not is_reference and left and below,
                     "dist_box_px": edge_distance, "bbox": bbox})
    ranked = sorted((row for row in rows if row["eligible"]), key=lambda row: row["dist_box_px"])
    expected = [row["id"] for row in ranked[:2]]
    audit = {"scope": "Post-generation analysis; not supplied to LLM", "reference_id": reference_id,
             "reference_bbox": reference["bbox"], "nodes": rows,
             "eligible_ids_by_distance": [row["id"] for row in ranked], "expected_target_ids": expected,
             "all_relevant_edges_agree_with_bbox": True,
             "model_answer_matches_graph_rule": isinstance(summary["thinking_target_ids"], list)
                and len(summary["thinking_target_ids"]) == 2 and set(summary["thinking_target_ids"]) == set(expected)}
    save_json(OUTPUT / "graph_rule_audit.json", audit)
    lines = ["# 问题相关几何关系核验（生成后分析，未输入LLM）", "",
             f"地标为最上方中心的 `{reference_id}`；要求候选中心 x < {x1:.6f} 且 y > {y2:.6f}。",
             "", "按原始dist_box_px边排序的合格候选：" + "、".join(f"{row['id']} ({row['dist_box_px']:.6f}px)" for row in ranked) + "。",
             "", f"图规则答案：`{json.dumps(expected)}`。", "",
             "| ID | 中心x | 中心y | left边 | below边 | dist_box_px | 合格候选 |",
             "|---|---:|---:|---|---|---:|---|"]
    for row in rows:
        distance = f"{row['dist_box_px']:.6f}" if row["dist_box_px"] is not None else "—"
        lines.append(f"| {row['id']} | {row['cx']:.6f} | {row['cy']:.6f} | {row['left']} | {row['below']} | {distance} | {row['eligible']} |")
    lines += ["", "上表方位与距离已逐项核对原始V；全部一致。最终评分仍使用gold bbox的一对一IoU匹配，见summary.json。", ""]
    (OUTPUT / "question_geometry.md").write_text("\n".join(lines), encoding="utf-8")

    figure, (axis, table_axis) = plt.subplots(1, 2, figsize=(14, 7.5), gridspec_kw={"width_ratios": [1.15, 1]})
    figure.suptitle("DIOR 12995 | Question-relevant graph slice (post-generation audit)", fontsize=16, y=0.97)
    axis.axvspan(0, x1, ymin=0, ymax=1, color="#e0f2fe", alpha=0.45)
    axis.axhline(y2, color="#94a3b8", linestyle=":", linewidth=1)
    axis.axvline(x1, color="#94a3b8", linestyle=":", linewidth=1)
    for row in rows:
        if row["cy"] > 200 or row["cx"] > 360:
            continue
        is_ref = row["is_reference"]
        color = "#d97706" if is_ref else "#16a34a" if row["id"] in expected else "#94a3b8"
        a, b, c, d = row["bbox"]
        axis.add_patch(patches.Rectangle((a,b), c-a, d-b, fill=False, edgecolor=color, linewidth=2 if is_ref or row["eligible"] else 1))
        axis.scatter([row["cx"]], [row["cy"]], s=25, color=color, zorder=4)
        axis.annotate(row["id"] + (" ref" if is_ref else ""), (a,b), xytext=(0,-6),
                      textcoords="offset points", color=color, fontsize=10, fontweight="bold")
    for index, row in enumerate(ranked, 1):
        # These segments visualize dist_box_px exactly, ending on the reference bbox.
        nearest = (min(max(row["cx"], x1), x2), min(max(row["cy"], y1), y2))
        color = "#16a34a" if index <= 2 else "#64748b"
        axis.annotate("", xy=nearest, xytext=(row["cx"],row["cy"]),
                      arrowprops={"arrowstyle":"->", "color":color, "linewidth":1.6, "alpha":0.8})
    axis.set(xlim=(35,360), ylim=(205,-25), xlabel="x (px)", ylabel="y (px)",
             title="Center left of reference xmin AND below reference ymax")
    axis.set_aspect("equal")
    axis.text(0, -0.13, "Arrows: candidate center to nearest point of reference bbox.\nOnly the question-relevant slice is shown; full graph has 11 nodes / 400 edges.",
              transform=axis.transAxes, fontsize=9, va="top", color="#475569")
    table_axis.axis("off")
    table_data = [[row["id"], "yes" if row["left"] else "no", "yes" if row["below"] else "no",
                   f"{row['dist_box_px']:.3f}" if row["dist_box_px"] is not None else "ref",
                   "yes" if row["eligible"] else "no"] for row in rows]
    table = table_axis.table(cellText=table_data, colLabels=["ID", "left", "below", "distance(px)", "eligible"],
                             cellLoc="center", colLoc="center", bbox=[0,0.22,1,0.72], colWidths=[.18,.14,.16,.30,.22])
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    for (i,j), cell in table.get_celld().items():
        cell.set_edgecolor("#e2e8f0")
        if i == 0:
            cell.set_facecolor("#e2e8f0")
        elif rows[i-1]["id"] in expected:
            cell.set_facecolor("#dcfce7")
        elif rows[i-1]["is_reference"]:
            cell.set_facecolor("#fef3c7")
    selected = summary["thinking_target_ids"]
    table_axis.text(0,0.15,"Expected: " + ", ".join(expected) + "\nThinking selected: " + str(selected) +
                    "\nGold match: " + str(summary["thinking_answer_set_correct"]),
                    transform=table_axis.transAxes, fontsize=11, va="top", linespacing=1.7)
    figure.subplots_adjust(left=0.06,right=0.98,top=0.88,bottom=0.15,wspace=0.23)
    figure.savefig(OUTPUT / "12995_graph_relations.png",dpi=180,facecolor="white")
    figure.savefig(OUTPUT / "12995_graph_relations.svg",facecolor="white")
    plt.close(figure)


def visualize(summary, gold, nodes):
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
    os.environ.setdefault("MPLBACKEND", "Agg")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patches, font_manager
    from matplotlib.lines import Line2D
    from PIL import Image
    image = ROOT / "dataset/DIOR_650/images/multiple_objects_multiple_classes/12995.jpg"
    with Image.open(image) as source:
        original = source.convert("RGB")
    font = next((f for f in font_manager.fontManager.ttflist if "CJK" in f.name), None)
    props = font_manager.FontProperties(fname=font.fname) if font else font_manager.FontProperties()
    by_id = {node["id"]: node for node in nodes}
    reference = min(nodes, key=lambda n: (n["bbox"][1] + n["bbox"][3]) / 2)["id"]
    figure = plt.figure(figsize=(14, 10), dpi=180)
    grid = figure.add_gridspec(2, 2, width_ratios=[1.2, 1], hspace=0.25, wspace=0.15)
    axes = [figure.add_subplot(grid[:, 0]), figure.add_subplot(grid[0, 1]), figure.add_subplot(grid[1, 1])]

    def box(axis, bbox, color, label=None, linestyle="-", linewidth=1.5):
        x1, y1, x2, y2 = bbox
        axis.add_patch(patches.Rectangle((x1,y1), x2-x1, y2-y1, fill=False, edgecolor=color,
                                         linewidth=linewidth, linestyle=linestyle))
        if label:
            axis.annotate(label, (x1, y1), xytext=(1, -3 if y1 < 15 else 3), textcoords="offset points",
                          va="top" if y1 < 15 else "bottom", fontsize=8, color="white",
                          bbox={"facecolor": "#111827", "alpha":0.8, "edgecolor":"none", "pad":1.2})

    for index, axis in enumerate(axes):
        axis.imshow(original, extent=(0,800,800,0), interpolation="nearest")
        for node in nodes:
            box(axis, node["bbox"], "#06b6d4" if index == 0 else "#cbd5e1", node["id"] if index == 0 else None,
                linewidth=1.3 if index == 0 else 0.8)
        box(axis, by_id[reference]["bbox"], "#f59e0b", reference+" (ref)", linestyle="--", linewidth=2)
        if index:
            for target in gold["answer"]["objects"]:
                box(axis, target["bbox"], "#16a34a", linestyle="--", linewidth=2.5)
            ids = summary["baseline_target_ids"] if index == 1 else summary["thinking_target_ids"]
            color = "#ef4444" if index == 1 else "#2563eb"
            for target_id in ids or []:
                if target_id in by_id:
                    box(axis, by_id[target_id]["bbox"], color, target_id, linewidth=2)
            axis.set_xlim(40, 365)
            axis.set_ylim(195, 0)
        else:
            axis.set_xlim(0,800)
            axis.set_ylim(800,0)
        axis.set_xlabel("x (px)")
        axis.set_ylabel("y (px)")
        axis.tick_params(labelsize=8)
    correct = summary["thinking_answer_set_correct"]
    titles = ["输入检测：11个飞机节点", "上次 no-think：错误（o005、o006）", f"本次 thinking：{'正确' if correct else '未正确作答'}"]
    if not font:
        titles = ["Input: 11 graph nodes", "No-think baseline: incorrect", f"Thinking: {'correct' if correct else 'incorrect'}"]
    for axis, title in zip(axes, titles):
        axis.set_title(title, fontproperties=props, fontsize=12, pad=12)
    figure.suptitle("DIOR 12995 | Graph → Answer | exp2", fontsize=19, y=0.98)
    handles = [Line2D([0],[0],color="#f59e0b",linestyle="--",label="Reference o006"),
               Line2D([0],[0],color="#16a34a",linestyle="--",label="Gold bbox"),
               Line2D([0],[0],color="#ef4444",label="No-think selected bbox"),
               Line2D([0],[0],color="#2563eb",label="Thinking selected bbox")]
    figure.legend(handles=handles,loc="lower center",ncol=2,fontsize=10,frameon=False,bbox_to_anchor=(0.5,0.005))
    figure.subplots_adjust(top=0.92,bottom=0.10)
    figure.savefig(OUTPUT / "12995_think_comparison.png", dpi=180, facecolor="white")
    figure.savefig(OUTPUT / "12995_think_comparison.svg", facecolor="white")
    plt.close(figure)


def write_report(summary):
    config = json.loads((OUTPUT / "config.json").read_text())
    generation = json.loads((OUTPUT / "generation.json").read_text())
    comparison = summary["comparison"]
    lines = ["# exp2：12995 的 Qwen3-32B thinking 重测", "",
             "## 实验结果", "", "| 项目 | 结果 |", "|---|---|",
             f"| 输入 | 同一份 graph，11节点、400边；原system/user消息保持一致 |",
             f"| 本次 thinking target_ids | `{json.dumps(summary['thinking_target_ids'])}` |",
             "| 图规则正确target_ids（近到远） | `[\"o002\", \"o001\"]` |",
             f"| 答案集合与gold匹配 | {summary['thinking_answer_set_correct']} |",
             f"| 上次 no-think target_ids | `{json.dumps(summary['baseline_target_ids'])}` |",
             f"| 上次答案集合与gold匹配 | {summary['baseline_answer_set_correct']} |",
             f"| 实际思考输出 | {summary['reasoning_characters']}字符；reasoning_content原文单独保存 |",
             f"| 结束原因 | {summary['finish_reason']} |",
             f"| 严格最终JSON格式通过 | {summary['strict_final_json_valid']} |",
             f"| TP / FP / FN | {comparison['tp']} / {comparison['fp']} / {comparison['fn']} |",
             f"| 生成耗时 | {generation['elapsed_seconds']}秒 |", "",
             "评分口径：同类别、连续坐标IoU≥0.5、最大一对一匹配；问题不要求输出顺序，按集合比较。gold只用于生成结束后的评分和可视化，不进入模型请求。", "",
             "## 配置与可比性", "",
             "thinking采用模型本地README推荐的temperature=0.6、top_p=0.95、top_k=20、min_p=0，seed=42，输出预算16384 tokens。输入与输出总预算不超过30720。", "",
             "本次未使用response_format，以免当前vLLM 0.8.5 V1的结构化输出约束阻断思考token；最终content单独做严格JSON/节点ID校验，任何仅去除代码围栏的解析都会明确记录。", "",
             f"实际解析方式：{summary['answer_parse_method']}。", "",
             "本次是单次thinking模式能力重测，不是只改变thinking开关的严格单因素消融；采样参数、输出预算和格式约束也与上次不同，不能据此估计稳定正确率。", "",
             "## 文件索引", "",
             "- [input_graph.md](input_graph.md)：节点、派生量、边类型及全部400条边的Markdown表格。",
             "- [input_record.json](input_record.json)：原始输入graph记录；request.json是实际API请求。",
             "- [llm_thinking.txt](llm_thinking.txt)：Qwen实际输出的思考字段原文，未由助手重写。",
             "- [llm_final_answer.txt](llm_final_answer.txt)：最终content原文。",
             "- [response.json](response.json)：完整API响应（含reasoning_content、content及usage）。",
             "- [summary.json](summary.json)：答案提取、IoU匹配和评估指标。",
             "- [think_error_analysis.md](think_error_analysis.md)：本次思考中的有向边、方位阈值和距离口径错误分析。",
             "- [12995_think_comparison.png](12995_think_comparison.png)：原图检测及两次答案与gold的对照。",
             "- [12995_graph_relations.png](12995_graph_relations.png)：问题相关graph子图、方向筛选与距离排序。",
             "- [question_geometry.md](question_geometry.md)：生成后独立核验的候选节点与几何规则，不属于模型输入。",
             "- [detection_bbox_vs_obb.png](detection_bbox_vs_obb.png)：原始水平bbox/OBB对照。", "",
             "## 复现", "", "```bash", "conda activate rs_agent",
             "python scripts/start_planner.py --gpus 0,1 --max-model-len 30720 --reasoning-parser deepseek_r1",
             "python scripts/run_exp2_think.py", "python scripts/stop_planner.py", "```", "",
             "已有response.json时脚本拒绝重复采样；`--render-only`仅从已有响应恢复分析和图件。首次实验产物不会自动被新一轮采样覆盖。", ""]
    (OUTPUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    if (OUTPUT / "interrupted_attempt.json").exists():
        with (OUTPUT / "README.md").open("a", encoding="utf-8") as stream:
            stream.write("\n## 执行中断记录\n\n首次客户端推理进程以143退出，未收到或保存完整响应；随后以独立后台进程重新请求。中断记录见 [interrupted_attempt.json](interrupted_attempt.json)。本报告使用唯一一份完成的响应，没有按答案正确性筛选或重复采样。\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--detach", action="store_true", help="Run independently of the interactive command session")
    parser.add_argument("--wait-seconds", type=int, default=600)
    args = parser.parse_args()
    response_path = OUTPUT / "response.json"
    if response_path.exists() and not args.render_only:
        raise FileExistsError("exp2 already has a model response; use --render-only to analyze without resampling")
    if args.detach:
        if args.render_only:
            raise ValueError("--detach and --render-only cannot be combined")
        OUTPUT.mkdir(parents=True, exist_ok=True)
        launch_path = OUTPUT / "runner_launch.json"
        if launch_path.exists():
            previous = json.loads(launch_path.read_text())
            proc = Path("/proc") / str(previous["pid"])
            try:
                stat = (proc / "stat").read_text()
                if stat[stat.rfind(")") + 2:].split()[0] != "Z":
                    raise RuntimeError(f"Previous experiment runner is still alive: {previous['pid']}")
            except FileNotFoundError:
                pass
        with (OUTPUT / "run.log").open("ab", buffering=0) as log:
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--wait-seconds", str(args.wait_seconds)],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        launch = {"pid": process.pid, "started_at_utc": datetime.now(timezone.utc).isoformat(),
                  "log_path": str(OUTPUT / "run.log"), "detached": True}
        save_json(launch_path, launch)
        print(json.dumps(launch, indent=2), flush=True)
        return
    record = prepare()
    if args.render_only:
        response = json.loads(response_path.read_text())
    else:
        response = generate(record, args.wait_seconds)
    summary, gold, nodes = analyze(record, response)
    visualize(summary, gold, nodes)
    audit_and_visualize_relations(record, summary, nodes)
    write_report(summary)
    print(json.dumps({"output": str(OUTPUT), "reasoning_present": summary["reasoning_present"],
                      "thinking_target_ids": summary["thinking_target_ids"],
                      "correct": summary["thinking_answer_set_correct"], "finish_reason": summary["finish_reason"]}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
