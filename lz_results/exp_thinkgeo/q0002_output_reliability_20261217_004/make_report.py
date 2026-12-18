"""Report this fresh single-case inference; never replay responses as model calls."""
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

BASE = Path(__file__).resolve().parent
ROOT = Path("/data/lz/pythonProjects/RS_Agent_MVP")


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def action(entry):
    if entry.get("error"):
        return entry.get("error_code", "invalid_output")
    decision = entry.get("decision", {})
    if entry.get("failed_finish_accepted"):
        return "finish_failed"
    arguments = decision.get("arguments", {})
    return decision.get("name", decision.get("action", "no_decision")) + (
        ":" + arguments["mode"] if arguments.get("mode") else "")


def main():
    run = BASE / "run_001"
    experiment = read(BASE / "experiment.json")
    q = read(BASE / "question_reference.json")
    status = read(run / "report.json")["cases"][0]
    u = run / "samples/thinkgeo_q0002/upstream"
    trace = read(u / "trace.json")["rounds"]
    facts_file = "extraction_results.json" if status["status"] == "completed" else "extraction_results.partial.json"
    facts = read(u / facts_file)
    counts = dict(Counter(obj["category"] for obj in facts["objects"]))
    observations = []
    for path in sorted(u.glob("round_*/observation.json")) + sorted(u.glob("round_*/perception/observation.json")):
        body = read(path)
        observations.append({"source": str(path.relative_to(BASE)), "tool": body.get("tool"),
            "detections": dict(Counter(d["category"] for d in body.get("detections", []))),
            "visual_evidence": body.get("visual_evidence")})
    baseline = Path(experiment["baseline"]) / "run_001/samples/thinkgeo_q0002/upstream"
    old_status = read(baseline / "status.json")
    old_trace = read(baseline / "trace.json")["rounds"]
    first = trace[0]
    acquisition_rounds = [e for e in trace if not e["read_only"]]
    validation = read(run / "validation.json")
    first_schema = read(u / "round_01/decision/request.json")["output_schema"]
    first_actions = [b["properties"]["action"]["const"] for b in first_schema["anyOf"]]
    first_context = read(u / "round_01/context.json")
    grammar_audits = [read(p) for p in sorted(u.glob("round_*/decision/structured_output.json"))]
    reliability = {
        "first_decision_accepted": bool(first.get("decision")) and not first.get("error"),
        "first_requirements_nonempty": bool(first.get("decision", {}).get("requirements")),
        "all_acquisition_requirements_nonempty": all(bool(e.get("decision", {}).get("requirements")) for e in acquisition_rounds),
        "first_schema_excludes_finish": "finish" not in first_actions,
        "first_requirements_have_structural_prefix": all(
            bool(b["properties"]["requirements"].get("prefixItems")) for b in first_schema["anyOf"]),
        "rejected_round_count": sum(bool(e.get("error")) for e in trace),
        "decision_grammar_terminated": bool(grammar_audits) and all(a.get("grammar_terminated") for a in grammar_audits),
        "decision_decoder_audits": grammar_audits,
        "native_validation": validation,
        "upstream_status": status["status"],
        "helicopter_count": counts.get("helicopter", 0),
        "downstream_calls": 0,
        "scope": "one fresh real case; decision reliability and perception outcomes reported separately"}
    reliability["decision_reliability_passed"] = all(reliability[k] for k in (
        "first_decision_accepted", "first_requirements_nonempty", "all_acquisition_requirements_nonempty",
        "first_schema_excludes_finish", "first_requirements_have_structural_prefix", "decision_grammar_terminated")) and reliability["rejected_round_count"] == 0
    reliability["targeted_first_round_fix_passed"] = all(reliability[k] for k in (
        "first_decision_accepted", "first_requirements_nonempty", "all_acquisition_requirements_nonempty",
        "first_schema_excludes_finish", "first_requirements_have_structural_prefix", "decision_grammar_terminated"))
    reliability["premature_finish_count"] = sum(e.get("error_code") == "premature_finish" for e in trace)
    reliability["empty_requirements_count"] = sum(e.get("error_code") == "empty_requirements" for e in trace)
    reliability["generation_truncated_count"] = sum(e.get("error_code") == "generation_truncated" for e in trace)
    save(BASE / "acceptance.json", reliability)
    save(BASE / "case_summary.json", {"status": status, "object_counts": counts,
        "trajectory": [{"round": e["round"], "action": action(e), "error": e.get("error")} for e in trace],
        "observations": observations, "reliability": reliability})
    before = read(BASE / "provenance/source_before.json")
    native = read(run / "source_sha256.json")
    history = read(BASE / "provenance/history_before.json")
    changed = [p for p, h in before.items() if sha(ROOT / p) != h]
    preservation = {"production_files_changed": changed,
        "source_changed_during_run": [p for p, h in native.items() if sha(ROOT / p) != h],
        "historical_files_checked": len(history),
        "historical_files_changed": [p for p, h in history.items() if not (ROOT / p).exists() or sha(ROOT / p) != h],
        "downstream_integrity": read(run / "downstream_integrity.json"),
        "shared_graph_validator_unchanged": sha(ROOT / "src/rs_agent/spatial_graph.py") == before["src/rs_agent/spatial_graph.py"]}
    save(BASE / "provenance/preservation.json", preservation)
    diff = []
    for path in changed:
        diff.extend(difflib.unified_diff((BASE / "provenance/before" / path).read_text().splitlines(True),
            (ROOT / path).read_text().splitlines(True), fromfile="before/" + path, tofile="after/" + path))
    (BASE / "provenance/upstream_changes.diff").write_text("".join(diff))

    fig, axes = plt.subplots(1, 2, figsize=(13, 9))
    image = Image.open(facts["image"]["path"])
    for ax in axes:
        ax.imshow(image)
        ax.axis("off")
    axes[0].set_title("Original image (no annotations supplied to model)")
    for obj in facts["objects"]:
        x1, y1, x2, y2 = obj["bbox"]
        color = "#00ee99" if obj["category"] == "helicopter" else "#ffd74a"
        axes[1].add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.5))
        axes[1].text(x1, y1, obj["id"] + " " + obj["category"], fontsize=6, color="white",
            bbox={"facecolor": "black", "alpha": .7, "pad": 1})
    axes[1].set_title("Fresh normalized candidates: " + json.dumps(counts))
    fig.tight_layout()
    fig.savefig(BASE / "evidence.png", dpi=150)
    plt.close(fig)

    lines = ["# q0002：上游输出可靠性修复与真实单题复测", "",
        "原题：" + q["question"], "",
        "中文：检测航拍图中的直升机，测量它们之间的像素距离，并使用 0.14153 米/像素的 GSD 将距离换算成米，结果取整数。", "",
        "![原图](inputs/images/q0002.png)", "",
        "参考答案（仅报告展示，未输入模型）：" + json.dumps(q["reference_answer"], ensure_ascii=False), "",
        "## 修改范围", "",
        "仅修改 structured_generation.py、upstream.py 和 planner_extraction.txt；下游、图转换和共享图校验器不变。首次声明需求仍与动作在同一次请求内完成，没有新增规划轮次或错误修复重试。三次取证预算及错误扣次规则不变。", "",
        "1. 按真实状态约束动作：需求未声明或证据缺失时不提供成功 finish；预算未耗尽时不提供失败 finish。预算耗尽后保留诚实失败，证据齐全时也允许模型报告覆盖疑虑。", 
        "2. XGrammar 0.1.18 不支持 minItems；对 Planner 必须非空的数组增加 prefixItems 显式首项，保留 minItems 供标准校验器使用。没有升级依赖。依据：[该版本官方转换器源码](https://github.com/mlc-ai/xgrammar/blob/v0.1.18/cpp/json_schema_converter.cc#L1762)。", 
        "3. 上下文区分整图 detect 与绑定已有对象裁剪的 attributes；首次空需求标为未初始化，明确词表外类别可直接自身检测。", 
        "4. 审计增加 error_code/error_stage，区分提前结束、空需求、JSON 解析错误和运行时问题，不新增图或答案协议。", "",
        "第一次修复后的真实测试未通过：前三轮均在属性数组中循环输出并耗尽 1024 tokens，零取证动作。该结果完整保留于[首次失败实验](../q0002_output_reliability_20261217_001/report.md)。本次在相同上游修复范围内继续处理解码兼容性，不用新结果覆盖该失败。", "",
        "最终兼容处理仅补全非空数组重复项的前瞻收尾：在可空的重复尾部之后显式保留闭合方括号，其他规则主体和前瞻保持原样。此前的广泛移除/空前瞻方案已撤回，失败输出保留于[兼容尝试失败记录](../q0002_output_reliability_20261217_003/report.md)。保留 Python 语义校验，不补写模型输出，未升级依赖；截断另记 generation_truncated。", "",
        "[中间启动记录](../q0002_output_reliability_20261217_002/report.md)：静态检查发现直接移除注解会被库重新加入，于权重加载阶段停止，尚未开始样本推理，不计入模型评分。", "",
        "## 实验配置与结果", "",
        "使用本轮真实 Qwen4 新输出，不回放历史响应。配置与原批次逐字一致：GPU 3/6/2/1/7/4，工具 GPU6；decision/perception_tokens=1024，决策预览长边1024。模型只收到原图、question 和正常架构上下文；没有 GT 框、参考答案或人工提示目标位置。", "",
        "| 指标 | 修复前历史记录（仅对照） | 本轮真实复测 |", "|---|---|---|",
        f"| 第一轮 | {action(old_trace[0])} | {action(first)} |",
        f"| 第一轮需求非空 | {bool(old_trace[0].get('decision', {}).get('requirements'))} | {reliability['first_requirements_nonempty']} |",
        f"| 被拒绝轮次 | {sum(bool(e.get('error')) for e in old_trace)} | {reliability['rejected_round_count']} |",
        f"| 上游状态 | {old_status['status']} | {status['status']} |",
        f"| 本轮 helicopter 候选 | — | {counts.get('helicopter', 0)} |", "",
        "本轮实际轨迹：`" + " → ".join(action(e) for e in trace) + "`。", "",
        "原首轮问题验证：**" + str(reliability["targeted_first_round_fix_passed"]) + "**；全部轮次决策合规：**" + str(reliability["decision_reliability_passed"]) + "**；上游状态：**" + status["status"] + "**。分别记录：首轮正常不代表后续动作都合法，也不代表原题已做对。未调用下游 QA。", "",
        "![本轮可视化](evidence.png)", "",
        "| 轮次 | 动作 | 参数 | 模型给出的简要理由 | 错误 |", "|---|---|---|---|---|"]
    for e in trace:
        d = e.get("decision", {})
        cells = [str(e["round"]), action(e), json.dumps(d.get("arguments", {}), ensure_ascii=False),
                 d.get("reason", ""), e.get("error", "—")]
        lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
    lines += ["", "首次程序预算与动作约束：", "", "```json",
        json.dumps({"budget": first_context["budget"], "decision_policy": first_context["decision_policy"]}, ensure_ascii=False, indent=2),
        "```", "", "首次模型实际决定：", "", "```json", json.dumps(first.get("decision"), ensure_ascii=False, indent=2), "```", "",
        "实际工具/自身观测：", "", "```json", json.dumps(observations, ensure_ascii=False, indent=2), "```", "",
        "最终需求、缺失证据和计数：", "", "```json", json.dumps(status, ensure_ascii=False, indent=2), "```", "",
        "## 结果边界", "",
        "人工查看原图下半部可见两架带旋翼的直升机。这是测试后人工核对，不作为本轮模型证据，也不回填框或修改实际评分。", ""]
    if first.get("decision", {}).get("name") == "hbb_detect":
        lines += ["首轮虽然已合法输出非空需求，Planner 仍把工具优先误解成必须先调用 HBB。helicopter 在 HBB 词表外，架构允许直接自身 detect；此次能力描述澄清尚未保证模型选到最省预算的路径。HBB 的其他类别框不自动改名为 helicopter，该调用不算直升机搜索成功。", ""]
    if any('Undeclared SAM3 category' in e.get('error', '') for e in trace):
        lines += ["第3轮另一个动作错误：Planner 从图像和已有候选中怀疑两个 airplane 框实际上是直升机，尝试对 airplane 调用 SAM3；但 requirements 只声明 helicopter，airplane 也不是可选辅助类别，调用被拒绝，SAM3 并未实际运行。分割本身也不会自动把 airplane 标签确认成 helicopter。此问题涉及候选类别复核/关联，不作为本轮首轮结束约束已修复的证据，也未扩大范围去改下游或隐式重标类别。", ""]
    if counts.get("helicopter", 0) < 2:
        lines += ["本轮交付的 helicopter 候选不足两个，仍不能交给下游计算直升机之间距离。即使首轮非法结束已经消失，也不能据此判定直升机检测能力已修复；后续感知改动应另开上游迭代。", ""]
    else:
        lines += ["本轮已取得至少两个 helicopter 候选；定位质量仍需核对，未将上游完成直接记成距离答案正确。", ""]
    lines += ["仅进行此一道真实样本复测，没有离线测试、历史响应回放或全量评测。", "",
        "[原生审计](run_001/validation.json) · [本轮验收](acceptance.json) · [完整轨迹](run_001/samples/thinkgeo_q0002/upstream/trace.json) · [规范化事实](run_001/samples/thinkgeo_q0002/upstream/" + facts_file + ")", "",
        "[本次兼容修正差异](provenance/upstream_changes.diff) · [方案 A 累计源码差异](provenance/cumulative_changes.diff) · [历史和下游保留检查](provenance/preservation.json) · [真实执行日志](inference_run_001.log)", ""]
    (BASE / "report.md").write_text("\n".join(lines))
    missing = [target for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", "\n".join(lines))
               if not target.startswith(("http:", "https:", "#")) and not (BASE / target).exists()]
    save(BASE / "report_checks.json", {"missing_assets": missing, "preservation": preservation})
    print(json.dumps(reliability, ensure_ascii=False))
    print("REPORT", BASE / "report.md")


if __name__ == "__main__":
    main()
