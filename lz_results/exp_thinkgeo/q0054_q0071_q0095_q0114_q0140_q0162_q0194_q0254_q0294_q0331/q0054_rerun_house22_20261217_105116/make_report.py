"""Publish one fresh normal upstream run at the user-requested report path."""
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

BASE = Path(__file__).resolve().parent
ROOT = Path("/data/lz/pythonProjects/RS_Agent_MVP")
PARENT = BASE.parent
TARGET = PARENT / "report.md"
SID = "thinkgeo_q0054"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    run = BASE/"run_001"
    upstream = run/"samples"/SID/"upstream"
    status = read(run/"report.json")["cases"][0]
    validation = read(run/"validation.json")
    facts = read(upstream/("extraction_results.json" if status["status"] == "completed" else "extraction_results.partial.json"))
    rounds = read(upstream/"trace.json")["rounds"]
    question = read(BASE/"question.json")
    image = BASE/"inputs/images/q0054.png"
    counts = dict(Counter(o["category"] for o in facts["objects"]))
    vehicles = [o for o in facts["objects"] if o["category"] == "vehicle"]
    color_count = sum(o["attribute_status"].get("color") == "available" for o in vehicles)
    figures = BASE/"figures"
    figures.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(13, 8))
    ax.imshow(Image.open(image))
    for obj in facts["objects"]:
        x1, y1, x2, y2 = obj["bbox"]
        color = "#00ff99" if obj["category"] == "vehicle" else "#ff6633"
        ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.2))
        label = obj["id"]+" "+obj["category"]+" "+str(obj["attributes"].get("color", ""))
        ax.text(x1, y1, label, color="white", fontsize=7, bbox={"facecolor": "black", "alpha": .75, "pad": 1})
    ax.set_title("q0054 | fresh normal upstream | "+status["status"])
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(figures/"extraction.png", dpi=145)
    plt.close(fig)
    crops = sorted(upstream.glob("round_*/perception/*/crop.png"))
    if crops:
        fig, axes = plt.subplots(math.ceil(len(crops)/4), 4, figsize=(14, 3*math.ceil(len(crops)/4)), squeeze=False)
        for ax in axes.flat:
            ax.axis("off")
        for ax, path in zip(axes.flat, crops):
            ax.imshow(Image.open(path))
            obsfile = path.parent/"observation.json"
            attrs = read(obsfile).get("attributes", {}) if obsfile.exists() else {"status": "rejected"}
            ax.set_title(path.parents[2].name+"/"+path.parent.name+" "+str(attrs), fontsize=8, wrap=True)
        fig.suptitle("Actual Planner-requested appearance crops")
        fig.tight_layout(rect=(0, 0, 1, .94))
        fig.savefig(figures/"appearance_crops.png", dpi=145)
        plt.close(fig)
    hbb_calls, vlm_detections, trajectory = [], [], []
    for event in rounds:
        folder = upstream/f"round_{event['round']:02d}"
        decision = event.get("decision", {})
        arguments = decision.get("arguments", {})
        action = ("invalid_output" if event.get("error") else "finish_failed" if event.get("failed_finish_accepted")
                  else decision.get("name", decision.get("action", "invalid_output")))
        mode = arguments.get("mode")
        entry = {"round": event["round"], "read_only": event["read_only"], "action": action,
                 "mode": mode, "arguments": arguments, "evidence_sufficient": decision.get("evidence_sufficient"),
                 "reason": decision.get("reason"), "error": event.get("error"),
                 "perception_results": event.get("perception_results")}
        trajectory.append(entry)
        p = folder/"observation.json"
        if p.exists():
            obs = read(p)
            if obs.get("tool") == "hbb_detect":
                raw = read(obs["raw_predictions_file"])
                label_ids = {int(k) for k, name in obs["raw_names"].items() if name == "house"}
                scores = [s for label, s in zip(raw["predictions"]["labels"], raw["predictions"]["scores"]) if label in label_ids]
                hbb_calls.append({"round": event["round"], "parameters": obs["parameters"],
                    "vocabulary_version": obs["vocabulary_version"], "class_count": len(obs["parameters"]["categories"]),
                    "house_in_prompt": "house" in obs["parameters"]["categories"],
                    "counts": dict(Counter(d["category"] for d in obs["detections"])),
                    "raw_house_max_score": max(scores) if scores else None,
                    "observation": str(p.relative_to(BASE))})
        p = folder/"perception/observation.json"
        if p.exists():
            obs = read(p)
            if "detections" in obs:
                vlm_detections.append({"round": event["round"], "counts": dict(Counter(d["category"] for d in obs["detections"])),
                    "visual_evidence": obs.get("visual_evidence"), "observation": str(p.relative_to(BASE))})
    summary = {"sample_id": SID, "status": status, "object_counts": counts,
               "vehicle_colors_available": color_count, "vehicle_candidates": len(vehicles),
               "invalid_output_count": sum(bool(e["error"]) for e in trajectory),
               "normal_failed_finish_accepted": bool(rounds[-1].get("failed_finish_accepted")),
               "trajectory": trajectory, "hbb_calls": hbb_calls, "vlm_detection_calls": vlm_detections,
               "native_validation": validation, "downstream_model_called": False}
    save(BASE/"summary.json", summary)

    def render(prefix=""):
        def asset(path):
            return prefix+str(path)
        lines = ["# q0054：house 加入全词表后的正常上游复测", "",
                 "本次单题真实复测日期：2026-12-17。上游状态：**"+status["status"]+"**；原生审计校验：**"+str(validation["passed"])+"**。审计通过表示执行预算与原始证据等记录合规，不代表上游完成或整题 QA 正确。", "",
                 "本轮 invalid_output 次数："+str(summary["invalid_output_count"])+"；预算耗尽后的正常失败出口接受："+str(summary["normal_failed_finish_accepted"])+"。", "",
                 "原题："+question["question"], "",
                 "中文：使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？", "",
                 "![原图]("+asset("inputs/images/q0054.png")+")", "",
                 "参考答案（仅报告阶段读取，未输入模型）："+json.dumps(question["reference"], ensure_ascii=False), "",
                 "本轮使用正常 react_extraction 流程，由 Qwen4-35B-A3B 自行声明需求、选择工具/Observe、检查证据并结束。使用原图，无 GT 裁剪，无历史响应回放，无预设动作轨迹。", "",
                 "HBB 词表为当前22类（含 house）；默认 conf=0.2，实际每次调用参数见下表。未强制采用之前诊断用的0.02阈值。car/truck/bus 仍归并为 vehicle，颜色只按题意取证。", "",
                 "最多3次取证机会、最后只读检查；decision/perception_tokens 均为1024，决策预览长边1024。GPU 3/6/2/1/7/4。沿用 spatial_v2 / spatial_answers_v2；本轮未修改生产代码、未调用下游模型。", "",
                 "实际轨迹：`"+" → ".join(e["action"]+(":"+e["mode"] if e["mode"] else "") for e in trajectory)+"`。", "",
                 "| 轮次 | 动作 | 实际参数/结果 |", "|---|---|---|"]
        for e in trajectory:
            detail = json.dumps(e["arguments"], ensure_ascii=False) if e["arguments"] else "evidence_sufficient="+str(e["evidence_sufficient"])
            if e["perception_results"]:
                detail += "；"+json.dumps(e["perception_results"], ensure_ascii=False)
            if e["error"]:
                detail += "；错误："+e["error"]
            lines.append(f"| {e['round']} | {e['action']}"+(":"+e["mode"] if e["mode"] else "")+f" | {detail} |")
        lines += ["", "本轮交付候选：`"+json.dumps(counts, ensure_ascii=False)+"`；车辆颜色可用 "+str(color_count)+"/"+str(len(vehicles))+"。", "",
                  "![本轮真实候选]("+asset("figures/extraction.png")+")", ""]
        if crops:
            lines += ["![本轮实际外观取证裁剪]("+asset("figures/appearance_crops.png")+")", ""]
        lines += ["## HBB 与 MLLM 的本轮实际输出", "",
                  "| HBB轮次 | 完整词表类别数 | house已进入提示 | conf | 接收候选计数 | house最高原始分数 |", "|---|---|---|---|---|---|"]
        for e in hbb_calls:
            lines.append(f"| {e['round']} | {e['class_count']} | {e['house_in_prompt']} | {e['parameters']['conf']} | {e['counts']} | {e['raw_house_max_score']} |")
        for e in vlm_detections:
            lines += ["", "MLLM Observe 第 "+str(e["round"])+" 轮返回：`"+json.dumps(e["counts"], ensure_ascii=False)+"`。", "",
                      "原始可见依据："+str(e["visual_evidence"]), "",
                      "[该轮真实观察]("+asset(e["observation"])+")"]
        lines += ["", "## 当前缺失证据与结论", "", "```json",
                  json.dumps({"failure": status["failure"], "missing_evidence": status["missing_evidence"]}, ensure_ascii=False, indent=2), "```", ""]
        if status["status"] == "failed":
            lines += ["本题本轮未通过上游，不将未检测到 house 解释为图中没有房屋，也不当作原题答案“No”。部分证据保留，未进入正常图转换或下游。", ""]
        else:
            lines += ["本题通过已声明对象属性检查和现有图转换校验；没有运行下游距离判断或最终 QA，因此尚无本轮整题答案评分。", ""]
        lines += ["## 可复核记录", "",
                  "- [本轮摘要]("+asset("summary.json")+")、[原生状态]("+asset("run_001/samples/"+SID+"/upstream/status.json")+")、[原始执行轨迹]("+asset("run_001/samples/"+SID+"/upstream/trace.json")+")。",
                  "- [本轮原生校验]("+asset("run_001/validation.json")+")、[实际运行配置]("+asset("run_001/config.json")+")、[真实推理日志]("+asset("inference_run_001.log")+")。",
                  "- [生产源码与历史保留检查]("+asset("provenance/preservation.json")+")、[覆盖前原报告原文备份]("+asset("provenance/batch_report_before.md")+")。", "",
                  "调用与成本：", "", "```json", json.dumps(status["counters"], indent=2), "```", ""]
        return "\n".join(lines)

    # Save the new single-case report before replacing the user-selected index.
    (BASE/"report.md").write_text(render())
    old_report = (BASE/"provenance/batch_report_before.md").read_text()
    new_report = render(BASE.name+"/")
    new_report += ("\n## 原十题批次历史记录\n\n本轮只重新测试 q0054；其余9题未重跑。以下为原始21类版本的历史报告，保留原统计与原始链接，不与本轮单题结果混合计分。历史 q0054 记录以本报告上方的新复测为最新版本。\n\n"
                   "<details>\n<summary>展开覆盖前的十题历史报告</summary>\n\n"+old_report+"\n</details>\n")
    TARGET.write_text(new_report)
    before = read(BASE/"provenance/source_before.json")
    history = read(BASE/"provenance/history_before.json")
    native_sources = read(run/"source_sha256.json")
    allowed = {str(TARGET.relative_to(ROOT))}
    changed_history = [p for p, digest in history.items() if not (ROOT/p).exists() or sha(ROOT/p) != digest]
    preservation = {"production_files_changed": [p for p, digest in before.items() if sha(ROOT/p) != digest],
                    "source_changed_during_run": [p for p, digest in native_sources.items() if sha(ROOT/p) != digest],
                    "authorized_report_overwrites": [p for p in changed_history if p in allowed],
                    "unexpected_historical_files_changed": [p for p in changed_history if p not in allowed],
                    "historical_files_checked": len(history),
                    "report_before_backup_matches": sha(BASE/"provenance/batch_report_before.md") == history[str(TARGET.relative_to(ROOT))],
                    "other_nine_cases_rerun": False}
    save(BASE/"provenance/preservation.json", preservation)
    missing = []
    for p in [BASE/"report.md", TARGET]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", p.read_text()):
            if not target.startswith(("https:", "http:", "#")) and not (p.parent/target).exists():
                missing.append({"report": str(p), "target": target})
    save(BASE/"report_checks.json", {"missing_assets": missing, "preservation": preservation,
                                     "native_validation": validation})
    print("TARGET_REPORT_UPDATED", str(TARGET))
    print("CURRENT_STATUS", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
