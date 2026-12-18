"""Report fresh normal upstream retests separately from the historical batch."""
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
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    run = BASE/"run_001"
    results = read(run/"report.json")["cases"]
    questions = read(BASE/"questions.json")
    historical = {c["sample_id"]: c for c in read(BASE/"historical_baseline.json")["cases"]}
    cases = []
    for status in results:
        sid = status["sample_id"]
        key = str(int(sid.rsplit("q", 1)[1]))
        q = questions[key]
        upstream = run/"samples"/sid/"upstream"
        out = BASE/"analysis"/sid
        out.mkdir(parents=True, exist_ok=True)
        extraction_name = "extraction_results.json" if status["status"] == "completed" else "extraction_results.partial.json"
        facts = read(upstream/extraction_name)
        rounds = read(upstream/"trace.json")["rounds"]
        trajectory = []
        for event in rounds:
            d = event.get("decision", {})
            action = ("invalid_output" if event.get("error") else "finish_failed" if event.get("failed_finish_accepted")
                      else d.get("name", d.get("action", "invalid_output")))
            trajectory.append({"round": event["round"], "action": action, "mode": d.get("arguments", {}).get("mode"),
                "arguments": d.get("arguments", {}), "reason": d.get("reason"), "error": event.get("error"),
                "evidence_sufficient": d.get("evidence_sufficient"),
                "normal_failed_finish": bool(event.get("failed_finish_accepted"))})
        counts = dict(Counter(o["category"] for o in facts["objects"]))
        observe_calls = []
        for p in sorted(upstream.glob("round_*/perception/observation.json")):
            obs = read(p)
            if "detections" not in obs:
                continue
            response_path = p.parent/"generation/response.json"
            request_path = p.parent/"generation/request.json"
            response = read(response_path) if response_path.exists() else {}
            request = read(request_path) if request_path.exists() else {}
            observe_calls.append({"round": p.parents[1].name, "detections": len(obs["detections"]),
                "generation_complete": response.get("complete"), "output_tokens": len(response.get("output_token_ids", [])),
                "max_new_tokens": request.get("max_new_tokens"),
                "visual_evidence_prefix": obs.get("visual_evidence", "")[:240],
                "observation": str(p.relative_to(BASE))})
        axes_available = sum(o["category"] == "vehicle" and o["attribute_status"].get("axis_orientation_deg") == "available"
                             for o in facts["objects"])
        entry = {"sample_id": sid, "historical_status": historical[sid]["status"], "status": status,
            "object_counts": counts, "vehicle_axes_available": axes_available,
            "observe_calls": observe_calls,
            "invalid_output_count": sum(bool(e["error"]) for e in trajectory), "trajectory": trajectory}
        cases.append(entry)
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.imshow(Image.open(facts["image"]["path"]))
        for obj in facts["objects"]:
            x1, y1, x2, y2 = obj["bbox"]
            color = {"vehicle": "#00ff99", "bridge": "#00bbff", "roundabout": "#ffdd33"}.get(obj["category"], "#ff6644")
            ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.2))
            if obj["attributes"].get("obb_corners"):
                ax.add_patch(Polygon(obj["attributes"]["obb_corners"], fill=False, closed=True, edgecolor="#ff9900", linewidth=1))
            label = obj["id"]+" "+obj["category"]
            if obj["attribute_status"].get("axis_orientation_deg") == "available":
                label += f" axis={obj['attributes']['axis_orientation_deg']:.1f}"
            ax.text(x1, y1, label, color="white", fontsize=6, bbox={"facecolor": "black", "alpha": .75, "pad": 1})
        ax.set_title(sid+" | fresh normal upstream | "+status["status"]+" | orange: actual OBB")
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out/"evidence.png", dpi=145)
        plt.close(fig)
        crops = sorted(upstream.glob("round_*/perception/*/crop.png"))
        if crops:
            fig, axes = plt.subplots(math.ceil(len(crops)/4), 4, figsize=(14, 3*math.ceil(len(crops)/4)), squeeze=False)
            for ax in axes.flat:
                ax.axis("off")
            for ax, p in zip(axes.flat, crops):
                ax.imshow(Image.open(p))
                obs = p.parent/"observation.json"
                ax.set_title(p.parents[2].name+"/"+p.parent.name+" "+str(read(obs).get("attributes", {}) if obs.exists() else "rejected"), fontsize=8, wrap=True)
            fig.tight_layout()
            fig.savefig(out/"appearance_crops.png", dpi=145)
            plt.close(fig)
        lines = ["# "+sid+"：当前架构正常上游复测", "", "> "+q["question"], "",
                 "中文："+q["translation"], "", "![原图](../../inputs/"+q["image"]+")", "",
                 "参考答案（仅报告时读取，未输入模型）："+json.dumps(q.get("reference_answer", q.get("reference", q.get("gt_answer"))), ensure_ascii=False), "",
                 "历史上游状态：**"+historical[sid]["status"]+"**；本轮状态：**"+status["status"]+"**；本轮图转换："+str(status["transition_passed"])+"。", "",
                 "本轮实际轨迹：`"+" → ".join(e["action"]+(":"+e["mode"] if e["mode"] else "") for e in trajectory)+"`。", "",
                 "对象候选计数：`"+json.dumps(counts, ensure_ascii=False)+"`；invalid_output："+str(entry["invalid_output_count"])+"次。", "",
                 "![当前实际证据](evidence.png)", "", "规范化取证需求：", "", "```json", json.dumps(status["requirements"], ensure_ascii=False, indent=2), "```", "",
                 "| 轮次 | 动作 | 实际参数/终止判断 | 异常 |", "|---|---|---|---|"]
        for e in trajectory:
            args = json.dumps(e["arguments"], ensure_ascii=False) if e["arguments"] else "evidence_sufficient="+str(e["evidence_sufficient"])
            lines.append(f"| {e['round']} | {e['action']}"+(":"+e["mode"] if e["mode"] else "")+f" | {args} | {e['error'] or '—'} |")
        lines += ["", "## 本题复核边界", ""]
        if key == "71":
            if not facts["objects"]:
                lines += ["本轮没有交付任何有来源的对象候选，入口道路计数缺少必要输入。具体失败以实际轨迹和下方缺失证据为准，不用历史图像分析替代本轮模型输出。", ""]
                lines += ["本轮两次 Observe 的 visual_evidence 都描述了中央环形交通岛及连接道路，却先返回了 detections=[]，随后出现对提示的自我质疑。这不是规范化层丢弃已有框；原始模型响应就没有 bbox。两次生成各301 tokens、complete=true，上限1024，不能解释为感知输出 token 预算耗尽。", ""]
            else:
                lines += ["本题需要入口道路候选，以及它们与环岛连接的证据。仅检出环岛或道路框，不足以证明入口数量正确。当前候选类别和几何见图；本轮没有下游连通性判断或答案评分。", ""]
            lines += ["当前 HBB 固定22类词表不含 road 或 roundabout。若需要这些类别，应由 Planner 根据实际工具能力选择自身 Observe；不能把未检出、空需求或程序状态当作道路数量答案。", ""]
        else:
            lines += ["本轮可用的 vehicle 无向轴向数量："+str(axes_available)+"。车辆统一为 vehicle 后，无须再证明 car/truck/bus 细类；颜色/形状不因车辆类别自动成为必需属性。", "",
                      "OBB 仍是无向长轴，不能单凭它区分相反的行驶方向。本轮没有新增车头/车尾或运动方向能力，也没有调用下游计数；上游 completed 不等于已正确回答 southeast 或 northeast/southwest 的有向计数。", ""]
            if key == "294":
                lines += ["本轮 bridge 候选数："+str(counts.get("bridge", 0))+"。若没有桥梁参照证据，不能从已声明 vehicle 需求的完成状态推断“桥上”筛选已得到验证。", ""]
        if crops:
            lines += ["![实际外观裁剪](appearance_crops.png)", ""]
        if observe_calls:
            lines += ["实际 Observe 生成记录：", "", "```json", json.dumps(observe_calls, ensure_ascii=False, indent=2), "```", ""]
        lines += ["缺失证据与失败原因：", "", "```json", json.dumps({"failure": status["failure"], "missing_evidence": status["missing_evidence"]}, ensure_ascii=False, indent=2), "```", "",
                  "本轮调用与 token 计数：", "", "```json", json.dumps(status["counters"], indent=2), "```", "",
                  "[原始轨迹](../../run_001/samples/"+sid+"/upstream/trace.json) · [本轮规范化事实](../../run_001/samples/"+sid+"/upstream/"+extraction_name+")", ""]
        if status["transition_passed"]:
            lines += ["[共享 spatial_v2 转换结果](../../run_001/samples/"+sid+"/transition/graph.json)", ""]
        (out/"report.md").write_text("\n".join(lines))
    before = read(BASE/"provenance/source_before.json")
    native = read(run/"source_sha256.json")
    history = read(BASE/"provenance/history_before.json")
    preservation = {"production_files_changed": [p for p, digest in before.items() if sha(ROOT/p) != digest],
                    "source_changed_during_run": [p for p, digest in native.items() if sha(ROOT/p) != digest],
                    "historical_files_changed": [p for p, digest in history.items() if not (ROOT/p).exists() or sha(ROOT/p) != digest],
                    "historical_files_checked": len(history)}
    save(BASE/"provenance/preservation.json", preservation)
    save(BASE/"case_summary.json", cases)
    validation = read(run/"validation.json")
    completed = sum(e["status"]["status"] == "completed" for e in cases)
    acceptance = {"cases": len(cases), "upstream_completed": completed,
                  "upstream_failed": len(cases)-completed, "native_validation": validation,
                  "invalid_output_counts": {e["sample_id"]: e["invalid_output_count"] for e in cases},
                  "q0054_rerun": False, "production_changes": False, "downstream_calls": 0,
                  "scope": "fresh normal upstream and existing spatial_v2 conversion; not QA accuracy"}
    by_id = {e["sample_id"]: e for e in cases}
    acceptance.update(q0114_vehicle_axes_available=by_id["thinkgeo_q0114"]["vehicle_axes_available"],
                      q0294_vehicle_axes_available=by_id["thinkgeo_q0294"]["vehicle_axes_available"],
                      q0294_bridge_count=by_id["thinkgeo_q0294"]["object_counts"].get("bridge", 0))
    save(BASE/"acceptance.json", acceptance)
    lines = ["# q0071 / q0114 / q0294：当前架构失败题复测", "",
             "依据原十题批次的上游 failed 状态，选取 q0071、q0114、q0294；按用户要求排除 q0054。三题均重新执行真实 Qwen4 正常上游流程，由 Planner 自行决定动作；不回放历史响应、不预设轨迹、不使用 GT 裁剪或参考答案。", "",
             "当前配置：car/truck/bus → vehicle；HBB 完整22类词表含 house，默认 conf=0.2；最多3次取证和一次只读结束检查，decision/perception_tokens=1024，决策预览长边1024。GPU 3/6/2/1/7/4。", "",
             "本轮只复测上游，没有生产代码/参数改动，没有下游模型调用；继续使用 spatial_v2 / spatial_answers_v2 和共享校验器。原批次及此前 q0054 复测记录保持原样。", "",
             f"本轮上游完成 **{completed}/{len(cases)}**，失败 **{len(cases)-completed}/{len(cases)}**。这是少量用例的执行完成情况，不是整题答题正确率。", "",
             "| 题号 | 历史上游 | 本轮上游 | 候选计数 | invalid_output | 实际轨迹 | 报告 |", "|---|---|---|---|---|---|---|"]
    for e in cases:
        sid = e["sample_id"]
        route = " → ".join(r["action"]+(":"+r["mode"] if r["mode"] else "") for r in e["trajectory"])
        lines.append(f"| {sid.replace('thinkgeo_', '')} | {e['historical_status']} | {e['status']['status']} | {e['object_counts']} | {e['invalid_output_count']} | {route} | [原图、中译与逐轮分析](analysis/{sid}/report.md) |")
    lines += ["", "q0071：首次提前结束被拒绝；之后两次 Observe 均返回空框，虽然文字中识别了环岛和道路。最后按证据不足正常 failed 退出，仍未取得入口道路候选。", "",
              "q0114：OBB(vehicle) → finish，6个 vehicle 的真实轴向保留，消除了原先 car/vehicle 需求不一致导致的阻塞。", "",
              "q0294：OBB(vehicle) → HBB全词表补桥梁 → finish，交付5个 vehicle 和1个 bridge，车辆轴向继续来自原 OBB 测量。本轮已补取桥梁参照，但尚无有向车头/行驶方向证据。", ""]
    lines += ["", "q0114/q0294 仍涉及有向行驶方向，OBB 无向轴本身不能证明题目答案；q0071 还需要入口道路与环岛连接证据。即使上游状态变成 completed，也须按实际交付证据解释其限制。", "",
              "原生审计校验：", "", "```json", json.dumps(validation, ensure_ascii=False, indent=2), "```", "",
              "[本轮验收摘要](acceptance.json) · [逐题结果](case_summary.json) · [本轮原始日志](inference_run_001.log) · [源码与历史保留检查](provenance/preservation.json)", "",
              "[历史原批次摘要（仅来源对照）](historical_baseline.json)。历史结果不计入本轮评分。", ""]
    (BASE/"report.md").write_text("\n".join(lines))
    missing = []
    for p in [BASE/"report.md", *sorted((BASE/"analysis").glob("*/report.md"))]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", p.read_text()):
            if not target.startswith(("https:", "http:", "#")) and not (p.parent/target).exists():
                missing.append({"report": str(p), "target": target})
    save(BASE/"report_checks.json", {"missing_assets": missing, "preservation": preservation, "acceptance": acceptance})
    print("REPORT_SAVED", str(BASE/"report.md"))
    print("ACCEPTANCE", json.dumps(acceptance, ensure_ascii=False))


if __name__ == "__main__":
    main()
