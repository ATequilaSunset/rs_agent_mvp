"""Visualize the newly generated upstream evidence; no model-response replay."""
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
ROOT = BASE.parents[2]
TRANSLATIONS = {
    "54": "使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？",
    "202": "卡车周围 20 米内有多少辆汽车（GSD=0.3 米/像素）？",
    "294": "估计桥上向东北和西南方向行驶的汽车数量。",
}


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def appearance_options(schema):
    result = []
    for branch in schema.get("anyOf", []):
        arguments = branch.get("properties", {}).get("arguments", {}).get("properties", {})
        if arguments.get("mode", {}).get("const") == "attributes":
            result.extend(arguments["attributes"]["items"]["enum"])
    return sorted(set(result))


def main():
    run = BASE / "run_001"
    native = read(run / "report.json")
    questions = read(BASE / "questions.json")
    summaries = []
    for status in native["cases"]:
        sid = status["sample_id"]
        key = str(int(sid.rsplit("q", 1)[1]))
        question = questions[key]
        upstream = run / "samples" / sid / "upstream"
        out = BASE / "analysis" / sid
        out.mkdir(parents=True, exist_ok=True)
        facts = read(upstream / ("extraction_results.json" if status["status"] == "completed"
                                 else "extraction_results.partial.json"))
        rounds = read(upstream / "trace.json")["rounds"]
        trajectory = []
        for event in rounds:
            decision = event.get("decision", {})
            mode = decision.get("arguments", {}).get("mode")
            action = ("invalid_output" if event.get("error") else "finish_failed"
                      if event.get("failed_finish_accepted") else decision.get("name", decision.get("action")))
            trajectory.append({"round": event["round"], "action": action, "mode": mode,
                               "error": event.get("error"), "failed_finish_accepted": event.get("failed_finish_accepted", False)})
        options = []
        for p in sorted(upstream.glob("round_*/decision/request.json")):
            options.append({"round": p.parents[1].name, "appearance_options": appearance_options(read(p).get("output_schema", {}))})
        vehicles = [o for o in facts["objects"] if o["category"] == "vehicle"]
        counts = dict(Counter(o["category"] for o in facts["objects"]))
        entry = {"sample_id": sid, "status": status, "counts": counts, "trajectory": trajectory,
                 "appearance_options": options, "vehicle_axes_available": sum(
                     o["attribute_status"].get("axis_orientation_deg") == "available" for o in vehicles),
                 "vehicle_colors_available": sum(o["attribute_status"].get("color") == "available" for o in vehicles),
                 "vehicle_objects": vehicles}
        summaries.append(entry)
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.imshow(Image.open(facts["image"]["path"]))
        for obj in facts["objects"]:
            x1, y1, x2, y2 = obj["bbox"]
            color = "#00ff99" if obj["category"] == "vehicle" else "#ffe44d"
            ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.2))
            corners = obj["attributes"].get("obb_corners")
            if corners:
                ax.add_patch(Polygon(corners, closed=True, fill=False, edgecolor="#ff6600", linewidth=1.1))
            label = obj["id"] + " " + obj["category"]
            if obj["attribute_status"].get("axis_orientation_deg") == "available":
                label += f" axis={obj['attributes']['axis_orientation_deg']:.1f}"
            if "color" in obj["attributes"]:
                label += " " + obj["attributes"]["color"]
            ax.text(x1, y1, label, fontsize=6, color="white", bbox={"facecolor": "black", "alpha": .7, "pad": 1})
        ax.set_title(sid + " | fresh evidence | " + status["status"] + " | orange: actual OBB")
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out / "evidence.png", dpi=145)
        plt.close(fig)
        crops = sorted(upstream.glob("round_*/perception/*/crop.png"))
        if crops:
            fig, axes = plt.subplots(math.ceil(len(crops)/4), 4, figsize=(14, 3*math.ceil(len(crops)/4)), squeeze=False)
            for ax in axes.flat:
                ax.axis("off")
            for ax, path in zip(axes.flat, crops):
                ax.imshow(Image.open(path))
                observation = path.parent / "observation.json"
                attrs = read(observation).get("attributes", {}) if observation.exists() else {"result": "rejected"}
                ax.set_title(path.parents[2].name + "/" + path.parent.name + " " + str(attrs), fontsize=8, wrap=True)
            fig.suptitle("Actual appearance crops; no vehicle subtype classification")
            fig.tight_layout(rect=(0, 0, 1, .94))
            fig.savefig(out / "appearance_crops.png", dpi=145)
            plt.close(fig)
        lines = ["# " + sid, "", "> " + question["question"], "", "中文：" + TRANSLATIONS[key], "",
                 "![原图](../../inputs/" + question["image"] + ")", "",
                 "参考答案（仅报告阶段读取，未输入模型）：" + json.dumps(question["reference"], ensure_ascii=False), "",
                 "本轮上游状态：**" + status["status"] + "**。", "",
                 "实际轨迹：`" + " → ".join(str(e["action"]) + (":"+e["mode"] if e["mode"] else "") for e in trajectory) + "`。", "",
                 "规范化需求：`" + json.dumps(status["requirements"], ensure_ascii=False) + "`。", "",
                 "![实际证据](evidence.png)", "", "| ID | 类别 | 颜色 | 轴向状态 | 无向轴角度 |", "|---|---|---|---|---|"]
        for obj in facts["objects"]:
            lines.append(f"| {obj['id']} | {obj['category']} | {obj['attributes'].get('color', '—')} | {obj['attribute_status'].get('axis_orientation_deg')} | {obj['attributes'].get('axis_orientation_deg', '—')} |")
        if crops:
            lines += ["", "![实际外观裁剪](appearance_crops.png)"]
        if key == "294":
            lines += ["", "本题检查重点是：不再进行车型细化，不提取题目未要求的颜色，原 vehicle 节点保留真实 OBB 测量。当前可用轴向的车辆候选数为 " + str(entry["vehicle_axes_available"]) + "。", "",
                      "本轮 planner 仅声明 vehicle.bbox 与 axis_orientation_deg，未声明或检测 bridge，实际 bridge 候选数为 " + str(counts.get("bridge", 0)) + "。上游 completed 是相对于其声明需求而言，不能据此认定原题所有参照证据都已齐全。", "",
                      "OBB 角度仍是 0–180° 无向长轴，不能单凭它区分东北行驶与西南行驶。即使上游完成，也不等于原题的有向计数答案已验证；本轮没有调用下游。桥梁参照取证与有向航向不在本轮车辆归并修复范围内。"]
        elif key == "54":
            lines += ["", "本题包含 red，因此 vehicle 仍需要颜色；house 只需 bbox。取消车型识别不取消必要的颜色取证。当前颜色已知的 vehicle 候选数为 " + str(entry["vehicle_colors_available"]) + "。未知颜色或 house 缺失仍需如实记录，不能为 finish 放宽证据要求。"]
            if entry["vehicle_colors_available"] == len(vehicles):
                lines += ["", "本轮全部 " + str(len(vehicles)) + " 个 vehicle 的颜色均可用，包括 red。没有车型未知或颜色未知阻塞；实际仍缺失的证据见下方 missing_evidence，本轮 house 补检为空。"]
        else:
            lines += ["", "原题要求区分 car 与 truck；按用户本轮选择，两者都归并为 vehicle。此用例只检查粗粒度需求与事实能否正常交付，不评定原题答案。归并后缺少可识别 truck 参照的细类语义；两个整车/局部检测候选也可能属于同一物体，不能把候选数量当作物理车辆真值。"]
            lines += ["", "本轮第 2、3 轮 finish 的 requirements 均为空列表，被现有需求校验器拒绝，分别消耗一次机会。第 4 轮在只读约束下完整保留 vehicle.bbox 需求，才成功 finish。实际只执行一次 HBB，没有重跑检测。这是另一个结束动作输出可靠性问题，不能将本题描述为全程无 invalid_output。"]
        for event in trajectory:
            if event["error"]:
                lines += ["", f"第 {event['round']} 轮错误：`{event['error']}`。"]
        lines += ["", "缺失证据与失败原因：", "", "```json", json.dumps({"failure": status["failure"], "missing_evidence": status["missing_evidence"]}, ensure_ascii=False, indent=2), "```", "",
                  "动作约束中实际开放的外观属性：", "", "```json", json.dumps(options, ensure_ascii=False, indent=2), "```", "",
                  "调用计数：", "", "```json", json.dumps(status["counters"], indent=2), "```", "",
                  "[原始轨迹](../../run_001/samples/" + sid + "/upstream/trace.json)", ""]
        (out / "report.md").write_text("\n".join(lines))
    by_id = {e["sample_id"]: e for e in summaries}
    q294 = by_id["thinkgeo_q0294"]
    acceptance = {
        "all_requirements_use_no_car_truck_bus": all(r["category"] not in {"car", "truck", "bus"} for e in summaries for r in e["status"]["requirements"]),
        "all_extractions_use_no_car_truck_bus": all(not ({"car", "truck", "bus"} & set(e["counts"])) for e in summaries),
        "no_refine_vehicle_action": all(r["mode"] != "refine_vehicle" for e in summaries for r in e["trajectory"]),
        "q0294_no_color_option": all("color" not in o["appearance_options"] for o in q294["appearance_options"]),
        "q0294_no_visual_generation": q294["status"]["counters"]["vision_generation_requests"] == 0,
        "q0294_axes_available": q294["vehicle_axes_available"],
        "q0294_completed": q294["status"]["status"] == "completed",
        "q0294_bridge_detected": q294["counts"].get("bridge", 0) > 0,
        "q0294_original_question_direction_validated": False,
        "q0054_all_vehicle_colors_available": by_id["thinkgeo_q0054"]["vehicle_colors_available"] == by_id["thinkgeo_q0054"]["counts"].get("vehicle", 0) > 0,
        "q0202_vehicle_requirement_count": sum(r["category"] == "vehicle" for r in by_id["thinkgeo_q0202"]["status"]["requirements"]),
        "invalid_action_counts": {e["sample_id"]: sum(bool(r["error"]) for r in e["trajectory"]) for e in summaries},
        "native_validation": read(run / "validation.json"),
        "scope": "fresh upstream only; intentional category coarsening; not original-question QA accuracy",
        "downstream_model_calls": 0,
    }
    save(BASE / "case_summary.json", summaries)
    save(BASE / "acceptance.json", acceptance)
    before = read(BASE / "provenance/source_before.json")
    native_sources = read(run / "source_sha256.json")
    history = read(BASE / "provenance/history_before.json")
    protected = [p for p in before if "downstream" in p or p == "src/rs_agent/spatial_graph.py"]
    preservation = {
        "source_changed_during_run": [p for p, digest in native_sources.items() if sha(ROOT/p) != digest],
        "historical_files_changed": [p for p, digest in history.items() if not (ROOT/p).exists() or sha(ROOT/p) != digest],
        "historical_files_checked": len(history),
        "downstream_and_shared_validators_unchanged": all(sha(ROOT/p) == before[p] for p in protected),
        "production_snapshot_mismatches": [p for p in read(BASE/"provenance/changed_files.json") if sha(ROOT/p) != sha(BASE/"provenance/after"/p)],
    }
    save(BASE / "provenance/preservation.json", preservation)
    lines = ["# 车辆类别统一为 vehicle：真实上游验收", "",
             "按用户选择，car/truck/bus 及已有同义词/复数统一为 vehicle；多个同类需求的属性取并集。原始检测标签和测量来源保留，不再触发车型细化或创建细类子节点。", "",
             "颜色、形状等仅按题意取证，动作生成只开放当前对象尚缺的已声明外观属性。上游三次取证预算、正常失败出口保留。原 vehicle 的实际 OBB 测量继续可用。", "",
             "使用原始图片与原题重新进行三道真实 Qwen4/工具推理；未按 GT 裁剪，未输入参考答案，未回放历史响应。沿用 decision/perception_tokens=1024，GPU 3/6/2/1/7/4。", "",
             "| 用例 | 上游状态 | 对象候选计数 | 视觉取证生成次数 | 报告 |", "|---|---|---|---|---|"]
    for e in summaries:
        lines.append(f"| {e['sample_id']} | {e['status']['status']} | {e['counts']} | {e['status']['counters']['vision_generation_requests']} | [原题、中译与可视化](analysis/{e['sample_id']}/report.md) |")
    lines += ["", "q0294 现为 OBB(vehicle) → finish，使用 1 次取证机会，5 个 vehicle 的原 OBB 轴向保留，没有车型/颜色取证。q0054 的 7 个 vehicle 颜色均已取得，仍因 house 零检出而正常失败。q0202 最终完成粗粒度提取，但中间有两次 finish 清空 requirements 的参数错误，最后一轮才成功；它也不能证明原题中的 car/truck 区分已得到解决。"]
    lines += ["", "q0294 的东北/西南属于有向行驶方向；无向 OBB 轴不能单独证明它们。本轮 planner 也未声明或检测 bridge，缺少参照对象证据。q0202 的 car/truck 区别按本轮选择主动丢弃。因此这里只评价上游执行与证据协议，不提供原题答题正确率。", "",
              "沿用 spatial_v2 / spatial_answers_v2，共享图/答案校验器和下游不变。仅在现有图 metadata.category_normalization 中记录此次类别策略。", "",
              "组件验收：", "", "```json", json.dumps(acceptance, ensure_ascii=False, indent=2), "```", "",
              "[设计说明](design.md) · [源码改动](provenance/implementation.patch) · [原生校验](run_001/validation.json) · [历史和源码保留检查](provenance/preservation.json)", "",
              "首次启动脚本的项目根路径有误，未加载模型、未生成样本；修正后完成本轮运行。失败启动日志保存在 launch_attempt_001，未作为模型实验计分。", ""]
    (BASE / "report.md").write_text("\n".join(lines))
    missing = []
    for p in [BASE/"report.md", *sorted((BASE/"analysis").glob("*/report.md"))]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", p.read_text()):
            if not target.startswith(("https:", "http:", "#")) and not (p.parent/target).exists():
                missing.append({"report": str(p), "target": target})
    save(BASE / "report_checks.json", {"missing_assets": missing, "preservation": preservation})
    print("REPORT_SAVED", json.dumps(acceptance, ensure_ascii=False))


if __name__ == "__main__":
    main()
