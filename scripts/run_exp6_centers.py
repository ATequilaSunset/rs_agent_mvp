"""Add centers to DIOR 23416 in-place and run one real thinking experiment."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.evaluation import evaluate_predictions
from rs_agent.graph_qa import parse_target_ids
from rs_agent.trace import save_json, save_jsonl, sha256

OUT = ROOT / "results/exp6"
PREVIOUS = ROOT / "results/exp5"
SOURCE = ROOT / "output/runs/dior39_001/graph.jsonl"
SAMPLE = "dior-23416-distance_top_k"
BASELINE = ROOT / "output/qa/dior39_qwen3_001/traces" / (SAMPLE + ".json")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    baseline = read(BASELINE)
    original = {"id": SAMPLE, "messages": copy.deepcopy(baseline["request"]["messages"])}
    payload = json.loads(original["messages"][1]["content"])
    assert original["messages"][1]["content"] == compact(payload)
    updated = copy.deepcopy(original)
    new_payload = copy.deepcopy(payload)
    centers = []
    for node in new_payload["TEXT"]["E"]:
        if "center" in node:
            raise ValueError("Baseline already contains a center field")
        x1, y1, x2, y2 = node["bbox"]
        node["center"] = [(x1+x2)/2, (y1+y2)/2]
        centers.append({"id": node["id"], "bbox": node["bbox"], "center": node["center"]})
    updated["messages"][1]["content"] = compact(new_payload)
    removed = copy.deepcopy(new_payload)
    for node in removed["TEXT"]["E"]:
        del node["center"]
    assert compact(removed) == original["messages"][1]["content"]

    backup = OUT / "graph_before_centers_39.jsonl"
    if not backup.exists():
        source_bytes = SOURCE.read_bytes()
        matching = [json.loads(line) for line in source_bytes.splitlines() if line.strip() and json.loads(line)["id"] == SAMPLE]
        if matching != [original]:
            raise ValueError("23416 source differs from its original QA trace; refusing to overwrite another edit")
        with backup.open("xb") as stream:
            stream.write(source_bytes)
    before = backup.read_bytes()
    lines = before.splitlines(keepends=True)
    indices = [i for i, line in enumerate(lines) if line.strip() and json.loads(line)["id"] == SAMPLE]
    if len(indices) != 1:
        raise ValueError("Expected exactly one target sample in the source graph")
    index = indices[0]
    assert json.loads(lines[index]) == original
    changed_lines = lines.copy()
    newline = b"\n" if lines[index].endswith(b"\n") else b""
    changed_lines[index] = json.dumps(updated, ensure_ascii=False, allow_nan=False).encode("utf-8") + newline
    after = b"".join(changed_lines)
    current = SOURCE.read_bytes()
    if current not in (before, after):
        raise ValueError("Current source differs from both the backup and expected center-only edit")
    if current != after:
        temporary = SOURCE.with_name("graph.jsonl.exp6.tmp")
        temporary.write_bytes(after)
        temporary.replace(SOURCE)
    assert [i for i, (a, b) in enumerate(zip(lines, changed_lines)) if a != b] == [index]
    assert all(a == b for i, (a, b) in enumerate(zip(lines, changed_lines)) if i != index)
    save_jsonl(OUT / "graph.jsonl", [updated])
    save_jsonl(OUT / "original_graph.jsonl", [original])
    save_json(OUT / "input_record.json", updated)
    save_json(OUT / "node_centers.json", centers)
    save_json(OUT / "baseline_no_think_trace.json", baseline)
    save_json(OUT / "baseline_no_think_prediction.json", baseline["prediction"])
    settings = {key: value for key, value in read(PREVIOUS / "request.json").items() if key != "messages"}
    save_json(OUT / "sampling_reference_exp5_settings.json", settings)
    save_json(OUT / "input_integrity.json", {
        "passed": True, "sample_id": SAMPLE, "source_modified_in_place": str(SOURCE),
        "source_rows": len(lines), "changed_rows": 1, "other_rows_byte_identical": len(lines)-1,
        "before_sha256": hashlib.sha256(before).hexdigest(), "after_sha256": hashlib.sha256(after).hexdigest(),
        "source_backup": str(backup), "sample_graph_snapshot": str(OUT / "graph.jsonl"),
        "added_field": "center", "format": "[cx,cy] in original image pixels",
        "formula": "[(xmin+xmax)/2,(ymin+ymax)/2] without rounding",
        "nodes_with_center": len(centers), "edges": len(new_payload["TEXT"]["V"]),
        "removing_centers_restores_exact_original_user_content": True,
        "system_and_question_and_bbox_and_edges_unchanged": True,
        "previous_experiment_manifest_sha256": {name: sha256(ROOT / "results" / name / "manifest.json") for name in ["exp2", "exp3", "exp4", "exp5"]},
    })
    write_graph_markdown(updated)
    print(f"Prepared center-only edit: {len(centers)} nodes, {len(new_payload['TEXT']['V'])} edges; other {len(lines)-1} records unchanged.", flush=True)
    return updated


def write_graph_markdown(record):
    payload = json.loads(record["messages"][1]["content"])
    nodes, edges = payload["TEXT"]["E"], payload["TEXT"]["V"]
    lines = ["# exp6：23416实际输入graph（新增中心点）", "", "问题：" + payload["query"], "",
             "center=[cx,cy]是此次实际新增给LLM的原图像素坐标，按bbox中点计算，不做取整。表格显示6位小数，完整精度见graph.jsonl和request.json。", "",
             "## 实际system指令（与该样本原始graph一致）", "", "```text", record["messages"][0]["content"], "```", "",
             "## 节点E（全部实际输入字段）", "",
             "| ID | 类别 | xmin | ymin | xmax | ymax | center_x | center_y |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for node in nodes:
        lines.append("| " + " | ".join([node["id"], node["category"], *[f"{x:.6f}" for x in node["bbox"]+node["center"]]]) + " |")
    lines += ["", "## 边类型汇总", "", "| 类型 | 数量 |", "|---|---:|"]
    for relation, count in Counter(edge[1] for edge in edges).items():
        lines.append(f"| {relation} | {count} |")
    lines += ["", f"## 完整V（保持原始{len(edges)}条边及其顺序）", "",
              "| 序号 | 主体 | 关系 | 参照物 | 距离（px） |", "|---:|---|---|---|---:|"]
    for index, edge in enumerate(edges, 1):
        distance = f"{edge[3]:.6f}" if len(edge) == 4 else "—"
        lines.append(f"| {index} | {edge[0]} | {edge[1]} | {edge[2]} | {distance} |")
    (OUT / "input_graph.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


def generate(record, wait_seconds):
    from openai import OpenAI
    from transformers import AutoTokenizer
    previous_settings = read(OUT / "sampling_reference_exp5_settings.json")
    request = copy.deepcopy(previous_settings)
    request["messages"] = copy.deepcopy(record["messages"])
    assert request["extra_body"]["chat_template_kwargs"]["enable_thinking"] is True
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    input_tokens = len(tokenizer.apply_chat_template(record["messages"], tokenize=True,
        add_generation_prompt=True, enable_thinking=True))
    model_config = read("/data/lz/models/Qwen3-32B/config.json")
    max_model_len = model_config["max_position_embeddings"]
    request["max_tokens"] = min(previous_settings["max_tokens"], max_model_len-input_tokens)
    if request["max_tokens"] <= 0:
        raise ValueError("Complete graph does not fit the native model context")
    config = {"sample_id": SAMPLE, "model_path": "/data/lz/models/Qwen3-32B", "base_url": "http://127.0.0.1:18000/v1",
        "input_tokens": input_tokens, "max_model_len": max_model_len, "reasoning_parser": "deepseek_r1",
        "generation": {key:value for key,value in request.items() if key != "messages"},
        "sampling_parameters_equal_exp5": all(request[k] == v for k,v in previous_settings.items() if k != "max_tokens"),
        "generation_settings_equal_exp5": all(request[k] == v for k,v in previous_settings.items()),
        "output_budget_exp5": previous_settings["max_tokens"], "output_budget_exp6": request["max_tokens"],
        "output_budget_reason": "Retain exp5 output budget, bounded by the native context after preserving the complete graph",
        "input_change_from_original_sample": "Added center=[cx,cy] to every node; no other message changes",
        "gold_supplied_to_model": False, "request_attempts_planned": 1,
        "graph_source": str(SOURCE), "graph_source_sha256": sha256(SOURCE),
        "input_graph_sha256": sha256(OUT / "graph.jsonl"),
        "interpretation": "Single center-enriched thinking run; historical no-think comparison changes multiple settings",
        "source_sha256": {str(Path(__file__).relative_to(ROOT)): sha256(__file__),
                          "src/rs_agent/evaluation.py": sha256(ROOT / "src/rs_agent/evaluation.py")}}
    if input_tokens + request["max_tokens"] > config["max_model_len"]:
        raise ValueError("Input plus thinking budget exceeds the context window")
    save_json(OUT / "request.json", request)
    save_json(OUT / "config.json", config)
    packages = ["torch", "vllm", "transformers", "openai", "numpy", "scipy", "Pillow", "matplotlib"]
    save_json(OUT / "runtime_versions.json", {"python": sys.version.split()[0],
        "packages": {p: importlib.metadata.version(p) for p in packages}})
    client = OpenAI(base_url=config["base_url"], api_key="EMPTY", timeout=1800, max_retries=0)
    deadline = time.monotonic()+wait_seconds
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)
            continue
        model = next(m for m in models["data"] if m["id"] == request["model"])
        if model.get("max_model_len", 0) < input_tokens+request["max_tokens"]:
            raise ValueError("Running server has insufficient context length")
        save_json(OUT / "service_models.json", models)
        shutil.copy2(ROOT / "output/planner/launch.json", OUT / "service_launch.json")
        break
    print(f"Generating exactly one response: input={input_tokens}, max_output={request['max_tokens']}", flush=True)
    attempt = {"started_at_utc": utc_now(), "attempt": 1, "status": "request_in_progress", "automatic_retries": 0}
    save_json(OUT / "request_attempt.json", attempt)
    started = time.monotonic()
    try:
        response = client.chat.completions.create(**request).model_dump(mode="json")
        save_json(OUT / "response.json", response)
        generation = {"elapsed_seconds": round(time.monotonic()-started, 3), "completed_at_utc": utc_now(),
            "response_id": response["id"], "usage": response.get("usage"),
            "finish_reason": response["choices"][0]["finish_reason"]}
        save_json(OUT / "generation.json", generation)
        attempt.update(status="completed", completed_at_utc=utc_now(), response_id=response["id"])
        save_json(OUT / "request_attempt.json", attempt)
        return response
    except Exception as error:
        attempt.update(status="failed", error=f"{type(error).__name__}: {error}", ended_at_utc=utc_now())
        save_json(OUT / "request_attempt.json", attempt)
        raise


def analyze(record, response):
    choice = response["choices"][0]
    reasoning = choice["message"].get("reasoning_content") or ""
    final = choice["message"].get("content") or ""
    (OUT / "llm_thinking.txt").write_text(reasoning, encoding="utf-8")
    (OUT / "llm_final_answer.txt").write_text(final, encoding="utf-8")
    payload = json.loads(record["messages"][1]["content"])
    nodes = payload["TEXT"]["E"]
    strict = parse_target_ids(final, nodes)
    parsed = copy.deepcopy(strict)
    method = "strict final-content JSON"
    fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", final, re.DOTALL)
    if parsed["status"] == "invalid_response" and fence:
        parsed = parse_target_ids(fence.group(1), nodes)
        method = "Removed sole Markdown code fence; raw final preserved"
    if choice["finish_reason"] != "stop":
        parsed.update(status="invalid_response", extracted_objects=[], error="Unexpected finish_reason: "+choice["finish_reason"])
    prediction = {"sample_id": SAMPLE, **parsed}
    save_json(OUT / "prediction.json", prediction)
    # Read gold only after the complete raw model response has been persisted.
    with (ROOT / "dataset/DIOR_650/ground_truth.jsonl").open() as stream:
        gold = next(row for row in map(json.loads, stream) if row["sample_id"] == SAMPLE)
    save_json(OUT / "gold_record.json", gold)
    comparisons, metrics = evaluate_predictions([record], [prediction], [gold], iou_threshold=0.5)
    baseline = read(OUT / "baseline_no_think_prediction.json")
    previous_comparisons, _ = evaluate_predictions([record], [baseline], [gold], iou_threshold=0.5)
    vehicles = [node for node in nodes if node["category"] == "车"]
    if len(vehicles) != 1:
        raise ValueError("This question requires a unique vehicle in the graph")
    reference = vehicles[0]
    eligible = [node for node in nodes if node["category"] == "船" and node["id"] != reference["id"] and
                node["center"][0] < reference["bbox"][0] and node["center"][1] > reference["bbox"][3]]
    distances = {edge[0]: edge[3] for edge in payload["TEXT"]["V"] if edge[1] == "dist_box_px" and edge[2] == reference["id"]}
    eligible.sort(key=lambda node: distances[node["id"]])
    expected = [node["id"] for node in eligible[:3]]
    rule_prediction = {"sample_id":SAMPLE, **parse_target_ids(json.dumps({"target_ids":expected}), nodes)}
    rule_comparison, _ = evaluate_predictions([record], [rule_prediction], [gold], iou_threshold=0.5)
    save_json(OUT / "graph_rule_audit.json", {"scope": "Post-generation audit, not input to LLM",
        "question":payload["query"], "reference_rule":"unique vehicle",
        "vehicle_candidates":[{"id":n["id"],"center":n["center"],"bbox":n["bbox"]} for n in vehicles],
        "reference_id": reference["id"], "reference_center": reference["center"], "reference_bbox": reference["bbox"],
        "spatial_filter":"ship center x < reference xmin AND ship center y > reference ymax",
        "sort":"candidate-to-reference dist_box_px, ascending; top 3",
        "eligible_candidates": [{"id": n["id"], "center": n["center"], "dist_box_px": distances[n["id"]]} for n in eligible],
        "expected_target_ids": expected, "graph_rule_matches_gold":rule_comparison[0]["answer_set_correct"],
        "rule_comparison":rule_comparison[0]})
    summary = {"sample_id": SAMPLE, "thinking_enabled": True, "reasoning_present": bool(reasoning.strip()),
        "reasoning_characters": len(reasoning), "finish_reason": choice["finish_reason"],
        "strict_final_json_valid": strict["status"] in {"valid", "abstained"}, "answer_parse_method": method,
        "thinking_target_ids": parsed["target_ids"], "thinking_answer_set_correct": comparisons[0]["answer_set_correct"],
        "expected_graph_target_ids": expected, "comparison": comparisons[0], "metrics": metrics,
        "baseline_no_think_target_ids": baseline["target_ids"], "baseline_no_think_comparison": previous_comparisons[0],
        "usage": response.get("usage"), "sampling_parameters_equal_exp5": True,
        "graph_rule_matches_gold":rule_comparison[0]["answer_set_correct"],
        "caveat": "One sampled center-enriched thinking run; historical baseline used no-think and different budgets/sampling"}
    save_json(OUT / "summary.json", summary)
    return summary, nodes, gold


def visualize(summary, nodes, gold):
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patches, font_manager
    from matplotlib.lines import Line2D
    from PIL import Image
    font = next((font for font in font_manager.fontManager.ttflist if "CJK" in font.name), None)
    props = font_manager.FontProperties(fname=font.fname) if font else font_manager.FontProperties()
    original = Image.open(ROOT / "dataset/DIOR_650/images/multiple_objects_multiple_classes/23416.jpg").convert("RGB")
    by_id = {node["id"]: node for node in nodes}
    reference = next(n for n in nodes if n["category"] == "车")
    figure, axes = plt.subplots(1,3,figsize=(18,7.5),dpi=180)

    def box(axis, bbox, color, label=None, style="-", width=1.5):
        x1,y1,x2,y2 = bbox
        axis.add_patch(patches.Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=width,linestyle=style))
        if label:
            axis.annotate(label,(x1,y1),xytext=(1,-3 if y1<15 else 3),textcoords="offset points",
                          va="top" if y1<15 else "bottom",fontsize=8,color="white",
                          bbox={"facecolor":"#111827","alpha":0.8,"edgecolor":"none","pad":1.2})

    for index,axis in enumerate(axes):
        axis.imshow(original,extent=(0,800,800,0),interpolation="nearest")
        for node in nodes:
            box(axis,node["bbox"],"#06b6d4" if index==0 else "#cbd5e1",node["id"] if index==0 else None,width=1.2 if index==0 else .8)
            axis.plot(*node["center"],marker="+",color="#06b6d4" if index==0 else "#475569",markersize=4,markeredgewidth=1)
        box(axis,reference["bbox"],"#f59e0b",reference["id"]+" (ref)",style="--",width=2)
        if index:
            for target in gold["answer"]["objects"]:
                box(axis,target["bbox"],"#16a34a",style="--",width=2.5)
            selected = summary["baseline_no_think_target_ids"] if index==1 else summary["thinking_target_ids"]
            for node_id in selected or []:
                if node_id in by_id:
                    box(axis,by_id[node_id]["bbox"],"#ef4444" if index==1 else "#2563eb",node_id,width=2)
        axis.set(xlim=(10,800),ylim=(740,80))
        axis.set(xlabel="x (px)",ylabel="y (px)")
    correct = summary["thinking_answer_set_correct"]
    titles = [f"exp6输入：{len(nodes)}个节点及中心点","历史no-think：未添加center",f"exp6 thinking：{'正确' if correct else '未正确作答'}"] if font else ["exp6 input: nodes and centers","Historical no-think: bbox only",f"exp6 thinking: correct={correct}"]
    for axis,title in zip(axes,titles):
        axis.set_title(title,fontproperties=props,fontsize=12,pad=12)
    figure.suptitle("DIOR 23416 | Explicit centers → Thinking LLM | exp6",fontsize=18,y=.97)
    figure.legend(handles=[Line2D([0],[0],color="#f59e0b",linestyle="--",label="Reference "+reference["id"]),
        Line2D([0],[0],color="#16a34a",linestyle="--",label="Gold bbox"),
        Line2D([0],[0],color="#ef4444",label="Historical no-think bbox"),Line2D([0],[0],color="#2563eb",label="exp6 selected bbox")],
        loc="lower center",ncol=4,fontsize=10,frameon=False,bbox_to_anchor=(.5,.025))
    figure.subplots_adjust(left=.05,right=.98,wspace=.18,top=.90,bottom=.12)
    for suffix in ["png","svg"]:
        figure.savefig(OUT / ("23416_center_think_comparison."+suffix),dpi=180,facecolor="white")
    plt.close(figure)


def write_report(summary):
    generation = read(OUT / "generation.json")
    config = read(OUT / "config.json")
    comparison = summary["comparison"]
    lines = ["# exp6：为23416显式补充中心点，再调用thinking LLM", "",
        "## 输入修改", "",
        "已直接更新 `output/runs/dior39_001/graph.jsonl` 中的本样本：16个节点新增 `center=[cx,cy]`（原图像素，完整浮点精度）。",
        "中心点按 `[(xmin+xmax)/2,(ymin+ymax)/2]` 计算。其余38条源记录字节保持一致；原文件完整备份为 graph_before_centers_39.jsonl。",
        "问题、system指令、节点ID/类别/bbox、全部861条边及其顺序均与本样本原始graph一致。12995、15114、18001此前添加的center保持不变，exp2–exp5产物保持原样。", "",
        "## 实验结果", "", "| 项目 | 结果 |", "|---|---|",
        f"| 本题历史no-think（无显式center） | `{json.dumps(summary['baseline_no_think_target_ids'])}` |",
        f"| exp6 thinking（显式center） | `{json.dumps(summary['thinking_target_ids'])}` |",
        f"| 按图规则正确目标（最近3个，近到远） | `{json.dumps(summary['expected_graph_target_ids'])}` |",
        f"| 图规则答案与gold匹配 | {summary['graph_rule_matches_gold']} |",
        f"| exp6与gold集合匹配 | {summary['thinking_answer_set_correct']} |",
        f"| TP / FP / FN | {comparison['tp']} / {comparison['fp']} / {comparison['fn']} |",
        f"| Precision / Recall / F1 | {comparison['precision']} / {comparison['recall']} / {comparison['f1']} |",
        f"| 实际思考文本 | {summary['reasoning_characters']}字符 |",
        f"| finish_reason | {summary['finish_reason']} |",
        f"| 严格最终JSON格式通过 | {summary['strict_final_json_valid']} |",
        f"| 输入tokens / 输出tokens | {config['input_tokens']} / {summary['usage']['completion_tokens']} |",
        f"| 本次生成耗时 | {generation['elapsed_seconds']}秒 |", "",
        "输出tokens包含思考与最终答案；服务未单列思考token数。评分沿用同类别、连续坐标IoU≥0.5的最大一对一匹配，按答案集合比较。gold只在完整响应保存后读取，未输入LLM。", "",
        "## 控制设置", "",
        "沿用exp5的Qwen3-32B、thinking=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42，未指定response_format。",
        f"本题完整输入为{config['input_tokens']} tokens，max_tokens={config['generation']['max_tokens']}，与exp5输出预算一致。总预算小于模型原生上下文上限40960；保留所有节点、边和浮点精度，没有裁剪graph、提供答案提示或启用RoPE扩展。",
        "服务沿用BF16、TP=2及deepseek_r1思考解析器，使用GPU 2、3，max_model_len=40960、显存利用率0.95。自动请求重试为0，完成一次采样后不依据正确性重采样。",
        "本样本此前仅有历史no-think结果；本次同时增加center并开启thinking，不能把结果差异单独归因于center。之前其他样本的实验结果不作为本题准确率基线。", "",
        "## 产物", "",
        "- [graph.jsonl](graph.jsonl)：此次实际送入LLM的单样本graph。",
        "- [graph_before_centers_39.jsonl](graph_before_centers_39.jsonl)：修改前完整39条graph备份。",
        "- [input_graph.md](input_graph.md)：包含center的16节点及861条边的Markdown表格。",
        "- [llm_thinking.txt](llm_thinking.txt)：外部Qwen实际返回的思考原文。",
        "- [llm_final_answer.txt](llm_final_answer.txt)：最终答案原文。",
        "- [response.json](response.json)：完整API响应。",
        "- [23416_center_think_comparison.png](23416_center_think_comparison.png)：输入节点、历史no-think与exp6选择框对照。",
        "- [summary.json](summary.json)：提取结果、IoU匹配和评分。",
        "- [input_integrity.json](input_integrity.json)：新增字段和源文件修改范围核验。", "",
        "## 复现与恢复分析", "", "```bash", "conda activate rs_agent",
        "python scripts/start_planner.py --gpus 2,3 --max-model-len 40960 --gpu-memory-utilization 0.95 --reasoning-parser deepseek_r1",
        "python scripts/run_exp6_centers.py --detach", "python scripts/stop_planner.py", "```", "",
        "已有response.json时脚本拒绝再次采样；`--render-only`仅基于已保存响应恢复分析和可视化。", ""]
    (OUT / "README.md").write_text("\n".join(lines),encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only",action="store_true")
    parser.add_argument("--render-only",action="store_true")
    parser.add_argument("--detach",action="store_true")
    parser.add_argument("--wait-seconds",type=int,default=600)
    args = parser.parse_args()
    if (OUT / "response.json").exists() and not (args.render_only or args.prepare_only):
        raise FileExistsError("exp6 response exists; use --render-only without another LLM request")
    if args.detach:
        if args.render_only or args.prepare_only:
            raise ValueError("Use --detach on its own")
        OUT.mkdir(parents=True,exist_ok=True)
        launch_path = OUT / "runner_launch.json"
        if launch_path.exists():
            pid = read(launch_path)["pid"]
            try:
                stat = (Path('/proc') / str(pid) / 'stat').read_text()
                if stat[stat.rfind(')')+2:].split()[0] != 'Z':
                    raise RuntimeError(f"Experiment runner still alive: {pid}")
            except FileNotFoundError:
                pass
        with (OUT / "run.log").open('ab',buffering=0) as log:
            process = subprocess.Popen([sys.executable,str(Path(__file__).resolve()),"--wait-seconds",str(args.wait_seconds)],
                cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        launch = {"pid":process.pid,"started_at_utc":utc_now(),"detached":True,"log_path":str(OUT / "run.log")}
        save_json(launch_path,launch)
        print(json.dumps(launch,indent=2),flush=True)
        return
    record = prepare()
    if args.prepare_only:
        return
    response = read(OUT / "response.json") if args.render_only else generate(record,args.wait_seconds)
    summary,nodes,gold = analyze(record,response)
    visualize(summary,nodes,gold)
    write_report(summary)
    print(json.dumps({"output":str(OUT),"thinking_target_ids":summary['thinking_target_ids'],
        "correct":summary['thinking_answer_set_correct'],"reasoning_present":summary['reasoning_present'],
        "finish_reason":summary['finish_reason']},ensure_ascii=False,indent=2),flush=True)


if __name__ == "__main__":
    main()
