"""Summarize this batch's fresh real upstream outputs without QA replay."""
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
from PIL import Image

BASE = Path(__file__).resolve().parent
ROOT = Path("/data/lz/pythonProjects/RS_Agent_MVP")


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    run = BASE/"run_001"
    results = read(run/"report.json")["cases"]
    questions = read(BASE/"questions.json")
    translations = read(BASE/"translations.json")
    cases = []
    for status in results:
        sid = status["sample_id"]
        key = str(int(sid.rsplit("q", 1)[1]))
        q = questions[key]
        u = run/"samples"/sid/"upstream"
        out = BASE/"analysis"/sid
        out.mkdir(parents=True, exist_ok=True)
        filename = "extraction_results.json" if status["status"] == "completed" else "extraction_results.partial.json"
        facts = read(u/filename)
        rounds = read(u/"trace.json")["rounds"]
        trajectory = []
        for event in rounds:
            d = event.get("decision", {})
            action = ("invalid_output" if event.get("error") else "finish_failed" if event.get("failed_finish_accepted")
                      else d.get("name", d.get("action", "invalid_output")))
            trajectory.append({"round": event["round"], "action": action,
                "mode": d.get("arguments", {}).get("mode"), "arguments": d.get("arguments", {}),
                "reason": d.get("reason"), "error": event.get("error"),
                "evidence_sufficient": d.get("evidence_sufficient")})
        counts = dict(Counter(o["category"] for o in facts["objects"]))
        requested = {r["category"]: r["attributes"] for r in status["requirements"]}
        observations = []
        for path in sorted(u.glob("round_*/observation.json")) + sorted(u.glob("round_*/perception/observation.json")):
            body = read(path)
            if "detections" in body:
                observations.append({"tool": body.get("tool"), "counts": dict(Counter(d["category"] for d in body["detections"])),
                    "parameters": body.get("parameters"), "visual_evidence_prefix": body.get("visual_evidence", "")[:240],
                    "source": str(path.relative_to(BASE))})
        notes = []
        if "context exceeds budget" in (status.get("failure") or "").lower():
            notes.append("本轮失败发生在完整多模态上下文的长度检查：候选保留后无法继续向 Planner 提交请求。该异常不是模型返回了非法 JSON，也不是规范化层删除了候选；已有所需字段不等于 Planner 已成功 finish。")
        if "out of memory" in (status.get("failure") or "").lower():
            notes.append("本轮失败原因为真实 CUDA 显存不足。日志 GPU 1 是当前进程的逻辑卡号，对应 CUDA_VISIBLE_DEVICES 中的物理 GPU6；日志显示该卡上已有任务与多个工具进程常驻。此结果不能当作目标检测或颜色/形状识别能力不足，本轮没有改部署参数或单独复跑来替换失败。")
        requirement_errors = sum("requirements must be a nonempty list" in (e["error"] or "") for e in trajectory)
        if requirement_errors:
            notes.append("本轮有 "+str(requirement_errors)+" 次空 requirements 被拒绝，错误同样消耗取证预算，后续可执行动作的机会随之减少。")
        if not facts["objects"]:
            notes.append("本轮没有交付有来源的对象候选；不能用参考答案或人工目测替代本轮模型输出。")
        if any(c in {"small_vehicle", "large_vehicle"} for c in requested):
            notes.append("当前明确归并的是 car/truck/bus；small_vehicle/large_vehicle 在规范化层仍是独立标签。应检查粗类 vehicle 观测是否真正满足本轮声明的类别，不能把二者默认为同义。")
        if key in {"169", "304"} and "vehicle" in requested:
            notes.append("原题限定 small vehicles，本轮实际声明的是粗类 vehicle；因此当前事实没有单独交付小型/大型车辆区分证据。")
        if key in {"2", "234"}:
            notes.append("本题后续需要基于全部相关候选的中心坐标进行距离计算及 GSD 换算。本轮只取对象事实和生成现有图，没有提交最近目标选择或米制最终答案。")
            if key == "2" and counts.get("helicopter", 0) < 2:
                notes.append("本轮 helicopter 候选少于2个，缺少直接计算直升机之间距离的成对输入；即使声明需求检查完成，也不能据此证明题目已解答。")
        if key == "34":
            notes.append("建筑垃圾、树木和可见状况属于取证输入；静态图像中的候选框或外观描述不能单独证明其对树木生长的因果影响与严重程度。本轮没有最终影响判断评分。")
        if key == "300":
            notes.append("泥土与草地比例需要明确区域及可复核的组成证据；material/外观文字、整块场地框或完成状态不能自动等同于已测得两类面积比例。")
        if key == "304":
            notes.append("环形车道内的车辆计数还需要环岛/车道区域及归属证据。没有相关区域取证时，不能把整图车辆数量当作题目答案。")
        if key == "353":
            notes.append("实测车辆轮廓面积需要真实分割 mask，HBB 框面积不能替代。面积相近也不能单独证明车辆属于同一车型；本轮没有车型真值或下游答案评分。")
            notes.append("当前题库仍包含这道车辆面积推断车型题，本轮按已固定的随机抽样保留，没有修改题库或替换样本。")
        if key == "356":
            notes.append("需分别取得伞的形状、颜色，以及泳池区域的归属输入。不能只检查看起来像答案的绿色伞，也不能把图中全部伞当成泳池范围内的伞。")
            if not any(c in requested for c in {"pool", "swimmingpool", "swimming_pool"}):
                notes.append("本轮实际 requirements 没有声明泳池区域；即使伞的外观齐全，也不能据此认为区域归属已验证。")
            if "out of memory" in (status.get("failure") or "").lower():
                notes.append("本轮 Observe 已交付14个 umbrella 候选，第三轮 Planner 决策因 OOM 中断，尚未执行伞的颜色/形状属性动作。")
        if key == "370":
            notes.append("OBB 提供无向长轴，不能单凭它区分相反行驶方向；本轮没有新增车头/车尾或运动方向证据，也未运行下游同向计数。")
        if key == "387":
            notes.append(f"原图实测尺寸为 {facts['image']['width']}×{facts['image']['height']}。本轮只交付候选和中心，四象限最大计数没有作为下游答案提交。")
            if (facts["image"]["width"], facts["image"]["height"]) != (1372, 941):
                notes.append("原图尺寸与题目所述1372×941不同，后续象限判断需要明确采用原图坐标还是题目假定坐标；本轮未改写原题。")
        axis_count = sum(o["attribute_status"].get("axis_orientation_deg") == "available" for o in facts["objects"])
        mask_count = sum(o["attribute_status"].get("mask") == "available" for o in facts["objects"])
        entry = {"sample_id": sid, "status": status, "object_counts": counts, "trajectory": trajectory,
            "invalid_output_count": sum(bool(e["error"]) for e in trajectory), "observations": observations,
            "available_axes": axis_count, "available_masks": mask_count, "notes": notes}
        failure = (status.get("failure") or "").lower()
        entry["failure_category"] = ("completed" if status["status"] == "completed" else "cuda_oom" if "out of memory" in failure
            else "context_overflow" if "context exceeds budget" in failure else "incomplete_evidence" if status.get("missing_evidence") else "other_execution_failure")
        cases.append(entry)
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.imshow(Image.open(facts["image"]["path"]))
        for obj in facts["objects"]:
            x1, y1, x2, y2 = obj["bbox"]
            color = "#00ff99" if obj["category"] in requested else "#ffd94a"
            ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1))
            if obj["attributes"].get("obb_corners"):
                ax.add_patch(Polygon(obj["attributes"]["obb_corners"], closed=True, fill=False, edgecolor="#ff9900", linewidth=.9))
            label = obj["id"]+" "+obj["category"]
            for name in ["color", "fuselage_color", "shape"]:
                if obj["attribute_status"].get(name) == "available": label += " "+str(obj["attributes"][name])
            ax.text(x1, y1, label, color="white", fontsize=5.5, bbox={"facecolor": "black", "alpha": .7, "pad": 1})
        ax.set_title(sid+" | fresh upstream | "+status["status"])
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out/"evidence.png", dpi=140)
        plt.close(fig)
        all_crops = sorted(u.glob("round_*/perception/*/crop.png"))
        shown = all_crops[:24]
        if shown:
            fig, axes = plt.subplots(math.ceil(len(shown)/4), 4, figsize=(14, 2.8*math.ceil(len(shown)/4)), squeeze=False)
            for ax in axes.flat: ax.axis("off")
            for ax, path in zip(axes.flat, shown):
                ax.imshow(Image.open(path));obs = path.parent/"observation.json"
                ax.set_title(path.parents[2].name+"/"+path.parent.name+" "+str(read(obs).get("attributes", {}) if obs.exists() else "rejected"), fontsize=7, wrap=True)
            fig.tight_layout();fig.savefig(out/"appearance_crops.png", dpi=140);plt.close(fig)
        lines = ["# "+sid, "", "> "+q["question"], "", "中文："+translations[key], "",
                 "![原图](../../inputs/"+q["image"]+")", "",
                 "参考答案（仅报告时读取，未输入模型）："+json.dumps(q["reference_answer"], ensure_ascii=False), "",
                 "本轮上游：**"+status["status"]+"**；图转换："+str(status["transition_passed"])+"；invalid_output："+str(entry["invalid_output_count"])+"次。", "",
                 "实际轨迹：`"+" → ".join(e["action"]+(":"+e["mode"] if e["mode"] else "") for e in trajectory)+"`。", "",
                 "候选计数：`"+json.dumps(counts, ensure_ascii=False)+"`。", "", "![实际候选及属性](evidence.png)", "",
                 "取证需求：", "", "```json", json.dumps(status["requirements"], ensure_ascii=False, indent=2), "```", "",
                 "| 轮次 | 动作 | 实际参数/结束判断 | 异常 |", "|---|---|---|---|"]
        for e in trajectory:
            detail = json.dumps(e["arguments"], ensure_ascii=False) if e["arguments"] else "evidence_sufficient="+str(e["evidence_sufficient"])
            lines.append(f"| {e['round']} | {e['action']}"+(":"+e["mode"] if e["mode"] else "")+f" | {detail} | {e['error'] or '—'} |")
        if shown:
            lines += ["", "![实际外观取证裁剪](appearance_crops.png)", "", f"展示 {len(shown)}/{len(all_crops)} 个裁剪；全部原始裁剪和响应保留在本轮 upstream 目录。"]
        lines += ["", "| 对象ID | 类别 | 本轮可用的关键属性 |", "|---|---|---|"]
        for obj in facts["objects"]:
            values = {name: value for name, value in obj["attributes"].items()
                      if name in {"color", "fuselage_color", "shape", "material", "visible_condition", "area_px2", "axis_orientation_deg", "axis_length_px"}
                      and obj["attribute_status"].get(name) == "available"}
            if "center" in requested.get(obj["category"], []): values["center"] = obj["center"]
            if obj["attribute_status"].get("mask") == "available": values["mask_available"] = True
            lines.append(f"| {obj['id']} | {obj['category']} | {json.dumps(values,ensure_ascii=False)} |")
        lines += ["", "## 证据边界", ""]
        for note in notes: lines += [note, ""]
        lines += ["可用轴向对象数："+str(axis_count)+"；可用 mask 对象数："+str(mask_count)+"。", "",
                  "缺失/失败：", "", "```json", json.dumps({"failure": status["failure"], "missing_evidence": status["missing_evidence"]}, ensure_ascii=False, indent=2), "```", "",
                  "真实工具/Observe摘要：", "", "```json", json.dumps(observations, ensure_ascii=False, indent=2), "```", "",
                  "调用及 token 计数：", "", "```json", json.dumps(status["counters"], indent=2), "```", "",
                  "[完整轨迹](../../run_001/samples/"+sid+"/upstream/trace.json) · [规范化事实](../../run_001/samples/"+sid+"/upstream/"+filename+")", ""]
        if status["transition_passed"]: lines += ["[现有 spatial_v2 图](../../run_001/samples/"+sid+"/transition/graph.json)", ""]
        (out/"report.md").write_text("\n".join(lines))
    selection = read(BASE/"selection.json")
    completed = sum(e["status"]["status"] == "completed" for e in cases)
    seen_ids = {e["sample_id"] for e in cases}
    pending = ["thinkgeo_q"+key.zfill(4) for key in selection["selected_ids"] if "thinkgeo_q"+key.zfill(4) not in seen_ids]
    validation = read(run/"validation.json") if (run/"validation.json").exists() else {"pending": True}
    acceptance = {"selected": 10, "finished": len(cases), "upstream_completed": completed, "upstream_failed": len(cases)-completed,
                  "pending_ids": pending, "native_validation": validation, "production_changes": False, "downstream_calls": 0,
                  "outcome_categories": dict(Counter(e["failure_category"] for e in cases)),
                  "scope": "fresh normal upstream and existing spatial_v2 transition; not QA accuracy"}
    save(BASE/"case_summary.json", cases);save(BASE/"acceptance.json", acceptance)
    fig, ax = plt.subplots(figsize=(11, 6))
    names = [e["sample_id"].replace("thinkgeo_", "") for e in cases]
    values = [e["status"]["objects"] for e in cases]
    ax.barh(names, values, color=["#2c9c75" if e["status"]["status"] == "completed" else "#ca625f" for e in cases])
    for index, (value, e) in enumerate(zip(values, cases)): ax.text(value+.1, index, e["status"]["status"], va="center", fontsize=9)
    ax.set_xlim(0, max(values, default=0)*1.2+4);ax.invert_yaxis();ax.set_xlabel("Actual extracted candidate count; not answer accuracy")
    ax.set_title(f"Fresh upstream: {completed}/{len(cases)} completed; {len(pending)} pending")
    fig.tight_layout();fig.savefig(BASE/"overview.png", dpi=145);plt.close(fig)
    before = read(BASE/"provenance/source_before.json");native = read(run/"source_sha256.json");history = read(BASE/"provenance/history_before.json")
    preservation = {"production_files_changed": [p for p,digest in before.items() if sha(ROOT/p) != digest],
                    "source_changed_during_run": [p for p,digest in native.items() if sha(ROOT/p) != digest],
                    "historical_files_changed": [p for p,digest in history.items() if not (ROOT/p).exists() or sha(ROOT/p) != digest],
                    "historical_files_checked": len(history)}
    save(BASE/"provenance/preservation.json", preservation)
    lines = ["# 当前架构：随机十道新题真实上游测试", "",
             "从当前87题题库中，排除已有历史路径记录的54题，在剩余33题中均匀无放回抽取10题；抽样固定在模型输出之前，不根据结果重抽。", "",
             "[抽样记录](selection.json)；随机种子："+str(selection["seed"])+"。原图来自题库 image，不使用 vis 标注图或 GT 裁剪。参考答案仅用于报告展示，未输入模型。", "",
             "当前配置：car/truck/bus → vehicle；HBB 固定完整22类词表（含 house），默认 conf=0.2；OBB 使用已有 OpenRSD 缓存类别；最多3次取证和一次只读结束判断；decision/perception_tokens=1024，决策预览长边1024。GPU 3/6/2/1/7/4。", "",
             "本轮没有修改生产代码、参数或下游；全部采用真实 Qwen4/工具新输出，使用现有 spatial_v2 / spatial_answers_v2，共享图校验器不变，没有下游 QA 推理。", "",
             f"本轮已结束 **{len(cases)}/10**：上游完成 **{completed}/10**，失败 **{len(cases)-completed}/10**，未结束 **{len(pending)}/10**。该统计是上游执行完成情况，不是原题答题正确率。", "",
             "![本轮概览](overview.png)", "",
             "| 题号 | 上游状态 | 候选计数 | invalid_output | 实际轨迹 | 报告 |", "|---|---|---|---|---|---|"]
    for e in cases:
        sid=e["sample_id"];route=" → ".join(r["action"]+(":"+r["mode"] if r["mode"] else "") for r in e["trajectory"])
        lines.append(f"| {sid.replace('thinkgeo_','')} | {e['status']['status']} | {e['object_counts']} | {e['invalid_output_count']} | {route} | [原图、中译与逐轮分析](analysis/{sid}/report.md) |")
    lines += ["", "本轮上游完成的是 q0234、q0353、q0370。失败分类为：4题缺少必要证据，q0304 完整上下文超过预算，q0356/q0387 在 Planner 请求时发生 CUDA OOM。两起 OOM 的日志逻辑 GPU1 对应物理 GPU6；这些资源故障不等于检测器未检出目标。", "",
              "q0356 已有14个 umbrella 候选，尚未取颜色/形状；q0387 已有车辆 bbox，但最后结束判断 OOM，不能记录为正常 completed。q0300 已取得棒球场 mask，仍缺 dirt/grass 分区证据；q0353 的车辆面积来自真实分割，不是 HBB 框面积。", ""]
    lines += ["", "方向、入口连通性、像素轮廓面积、区域组成或因果判断等题目，仍须检查所需语义证据是否齐全，不能只凭 completed 判断做对。逐题报告保留失败、原始响应和能力边界。", "",
              "原生审计：", "", "```json", json.dumps(validation, ensure_ascii=False, indent=2), "```", "",
              "[本轮验收](acceptance.json) · [逐题摘要](case_summary.json) · [真实日志](inference_run_001.log) · [历史及源码保留检查](provenance/preservation.json)", ""]
    (BASE/"report.md").write_text("\n".join(lines))
    missing=[]
    for p in [BASE/"report.md", *sorted((BASE/"analysis").glob("*/report.md"))]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)",p.read_text()):
            if not target.startswith(("https:","http:","#")) and not (p.parent/target).exists():missing.append({"report":str(p),"target":target})
    save(BASE/"report_checks.json", {"missing_assets":missing,"preservation":preservation,"acceptance":acceptance})
    print("REPORT_SAVED",str(BASE/"report.md"));print("ACCEPTANCE",json.dumps(acceptance,ensure_ascii=False))


if __name__ == "__main__":
    main()
