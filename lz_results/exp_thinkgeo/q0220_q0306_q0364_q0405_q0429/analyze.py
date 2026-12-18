"""Post-run five-question report; reference answers never enter inference."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
RUN = BASE / "run_002"


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(name, value):
    path = BASE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    execution = read(BASE / "execution_run_002.json")
    assert execution, "Wait for all native cases and process cleanup"
    selection = read(BASE / "selection.json")
    translations = read(BASE / "translations.json")
    native = read(RUN / "report.json", {"cases": []})
    validation = read(RUN / "validation.json", {})
    refs = read(BASE / "provenance/ThinkGeoBench.snapshot.json")
    manual = read(BASE / "manual_review.json", {})
    statuses = {s["sample_id"]: s for s in native["cases"]}
    summaries, sections, all_objects, reference_review = [], [], [], {}
    (BASE / "figures").mkdir(exist_ok=True)
    for sample in selection["samples"]:
        sid = sample["sample_id"]
        status = statuses.get(sid, {"sample_id": sid, "status": "not_started", "objects": 0, "counters": {},
                                   "failure": "native batch stopped before this case"})
        folder = RUN / "samples" / sid
        upstream = folder / "upstream"
        trace = read(upstream / "trace.json", {"rounds": []})
        extraction = read(upstream / "extraction_results.json") or read(upstream / "extraction_results.partial.json", {})
        trajectory, errors, step_details = [], [], []
        for r in trace["rounds"]:
            d = r.get("decision", {})
            action = d.get("name") if d.get("action") == "call_tool" else d.get("action", "invalid_output")
            trajectory.append(action)
            if r.get("error"):
                errors.append(r["error"])
            step_details.append({"round": r["round"], "action": action, "arguments": d.get("arguments"),
                                 "reason": d.get("reason"), "execution": r.get("execution"),
                                 "finish_accepted": r.get("finish_accepted", False), "error": r.get("error")})
        requests, preview_checks, tool_checks = [], [], []
        for p in sorted(upstream.glob("round_*/decision/request.json")):
            request = read(p)
            prep = request.get("image_preprocessing", {})
            assert max(request["image_size"]) <= 1024
            assert request["image_sha256"] == sample["image_sha256"]
            if prep.get("resize_applied"):
                assert sha(prep["preview_file"]) == prep["preview_sha256"]
            ids = request["input_token_ids"][0]
            requests.append({"round": p.parent.parent.name, "input_tokens": len(ids), "image_tokens": ids.count(248056),
                             "output_reserve": request["max_new_tokens"], "image_preprocessing": prep})
            preview_checks.append(True)
        for p in sorted(upstream.glob("round_*/tool/worker_request.json")):
            request = read(p)
            assert request.get("image_size") == sample["image_size"]
            assert sha(request["image"]) == sample["image_sha256"]
            tool_checks.append({"request": str(p.relative_to(BASE)), "original_image_size_verified": True})
        measurements = []
        for obj in extraction.get("objects", []):
            attrs = obj.get("attributes", {})
            item = {"sample_id": sid, "id": obj["id"], "category": obj["category"], "bbox": obj["bbox"],
                    "attribute_status": obj.get("attribute_status"), "attributes": attrs}
            measurements.append(item)
            all_objects.append(item)
        save("objects/"+sid+".json", measurements)
        overlay_link = None
        if measurements:
            with Image.open(BASE / "inputs" / sample["image"]) as image:
                image = image.convert("RGB")
            draw = ImageDraw.Draw(image)
            for obj in measurements:
                draw.rectangle(obj["bbox"], outline="#ff3838", width=3)
                x, y = obj["bbox"][:2]
                draw.text((x, max(0,y-12)), obj["id"]+" "+obj["category"], fill="#ff3838")
                corners = obj["attributes"].get("obb_corners")
                if corners:
                    pts = [tuple(p) for p in corners]
                    draw.line(pts+[pts[0]], fill="#00e597", width=3)
            overlay_link = "figures/"+sid+"_objects.png"
            image.save(BASE / overlay_link)
        ref = refs[sample["source_key"]]
        reference_review[sid] = {"gt_answer": ref.get("gt_answer"), "evaluation": ref.get("evaluation"),
                                 "postrun_review_only": True}
        cat_counts = dict(Counter(o["category"] for o in measurements))
        row = {"sample_id": sid, "question": sample["question"], "question_zh": translations[sid],
               "status": status["status"], "objects": status.get("objects", 0), "categories": cat_counts,
               "transition_passed": status.get("transition_passed", False), "trajectory": trajectory,
               "steps": step_details, "errors": errors, "failure": status.get("failure"),
               "requirements": status.get("requirements"), "missing_evidence": status.get("missing_evidence"),
               "counters": status.get("counters"), "elapsed_seconds": status.get("elapsed_seconds"),
               "decision_requests": requests, "tool_original_image_checks": tool_checks,
               "manual_review": manual.get(sid), "overlay": overlay_link}
        summaries.append(row)
        relative = "run_002/samples/"+sid
        step_rows = "\n".join(f'| {s["round"]} | {s["action"]} | {json.dumps(s["arguments"],ensure_ascii=False) if s["arguments"] else "—"} | {s["error"] or ("finish 接受" if s["finish_accepted"] else s["execution"]) } |' for s in step_details)
        error_text = "\n".join("- "+e for e in errors) if errors else "无执行错误记录。"
        semantic = manual.get(sid, {}).get("assessment", "程序完成状态不代表已完整验证原题语义及候选准确率。")
        section = f'''## {sid.removeprefix("thinkgeo_")}

**Question（原文）**

> {sample["question"]}

**中文翻译**

{translations[sid]}

**原图**（{sample["image_size"]["width"]}×{sample["image_size"]["height"]}）

![{sid} 原图](inputs/{sample["image"]})

上游状态：**{status["status"]}**；对象数：{status.get("objects",0)}；类别统计：`{json.dumps(cat_counts,ensure_ascii=False)}`；构图通过：{status.get("transition_passed",False)}。
实际轨迹：**{" → ".join(trajectory) if trajectory else "尚未进入逐题推理"}**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
{step_rows}

执行不足/错误：

{error_text}

语义与目视复核：{semantic}

题库参考（仅运行后复核，未传入推理）：`{json.dumps(ref.get("gt_answer"),ensure_ascii=False)}`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

''' + (f'![{sid} 上游全部候选；绿色 OBB 为无向几何框]({overlay_link})\n\n' if overlay_link else "本题未得到可交付的候选对象，保留原图与失败记录。\n\n") + f'''[状态]({relative}/upstream/status.json) · [完整轨迹]({relative}/upstream/trace.json) ·
[对象/属性](objects/{sid}.json)''' + (f' · [spatial_v2 图]({relative}/transition/graph.json)' if status.get("transition_passed") else "") + "\n"
        sections.append(section)
    save("reference_review.json", reference_review)
    save("objects.json", all_objects)
    before = read(BASE / "provenance/source_before.json")
    changed = [p for p,value in before.items() if sha(ROOT/p) != value]
    old = read(BASE / "provenance/historical_before.json")
    modified_history = [p for p,value in old.items() if sha(ROOT/p) != value]
    preserve = {"source_files_checked": len(before), "source_files_changed": changed,
                "historical_files_checked": len(old), "historical_files_changed": modified_history,
                "passed": not changed and not modified_history}
    assert preserve["passed"], preserve
    save("preservation_checks.json", preserve)
    summary = {"selected": len(summaries), "attempted": len(native["cases"]),
        "completed": sum(s["status"]=="completed" for s in summaries),
        "failed_or_not_started": sum(s["status"]!="completed" for s in summaries),
        "graph_count": sum(s["transition_passed"] for s in summaries), "native_validation": validation,
        "graph_protocol": "spatial_v2", "answer_protocol": "spatial_answers_v2", "downstream_model_calls": 0,
        "answer_accuracy_evaluated": False,
        "source_unchanged": preserve["passed"], "cases": summaries,
        "interrupted_first_attempt": read(BASE/"startup_interruption_run_001.json"), "final_attempt": "run_002"}
    save("summary.json", summary)
    table = "\n".join(f'| {s["sample_id"].removeprefix("thinkgeo_")} | {s["status"]} | {s["objects"]} | {" → ".join(s["trajectory"])} | {s["transition_passed"]} |' for s in summaries)
    report = f'''# ThinkGeo 新抽取五题：真实上游测试

**上游完成 {summary["completed"]}/5，生成 {summary["graph_count"]} 份 spatial_v2 图；原生校验通过：{validation.get("passed")}。**
本轮只运行真实 Qwen4 上游与既有 Python 构图，不调用下游模型。
完成表示模型声明的对象事实通过程序检查，不等同于原题全部取证需求或答案正确。

## 固定配置与抽样

物理 GPU3/6/2/1 承载主模型，GPU7/4 承载 n-gram 分片。Planner 决策图长边最多 1024 像素，小图不放大；
HBB、OpenRSD、SAM3 等继续读取原始图片。上下文预算 16,384，decision_tokens/perception_tokens 均为 1,024，最多三次取证机会。
本轮没有调整代码、工具类别、提示词、阈值、实例关联或下游。OBB 为 OpenRSD 的缓存类别模式；无向轴不能当作有向航向。

从当前 92 题中排除历史已测题号，在剩余 {selection["pool_size"]} 题里均匀无放回抽 5 题；
seed={selection["seed_decimal"]}，没有按类别、难度或结果重抽。
见 [selection.json](selection.json)、[实验配置](config.yaml)、[中文翻译](translations.json)。
推理输入只包含原题 question、原图、题号和尺寸；中文翻译、题库 GT 和参考轨迹只用于本报告，不传给模型。
q0429 原文的 “filed” 按原样保留，中文按语境译为“场”。

## 执行摘要

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 |
|---|---|---:|---|---|
{table}

首次 run_001 的启动会话在权重加载约 39% 时以 143（SIGTERM）结束，尚未开始任何题目，没有模型异常堆栈；终止发起方不明。
确认进程及显存释放后，以相同配置和同一组题启动独立进程组 run_002；没有更换题目或修改参数。
两次记录均保留：[首次中断](startup_interruption_run_001.json)、[最终执行](execution_run_002.json)。

''' + "\n\n".join(sections) + '''
## 完整记录

- [结构化摘要](summary.json)、[原生运行报告](run_002/report.json)、[原生验证](run_002/validation.json)。
- [全部对象及自身属性](objects.json)、[运行后参考核对](reference_review.json)、[人工复核](manual_review.json)。
- [推理日志](inference_run_002.log)、[显存时间序列](gpu_monitor_run_002.json)、[Qwen4 放置与分片](run_002/runtime/runtime.json)。
- [源码与历史产物保护检查](preservation_checks.json)：本轮仅新增实验目录，保持既有图/答案协议及共享校验器，未修改上下游或历史结果。
'''
    (BASE/"report.md").write_text(report)
    print(json.dumps({k:v for k,v in summary.items() if k!="cases"},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
