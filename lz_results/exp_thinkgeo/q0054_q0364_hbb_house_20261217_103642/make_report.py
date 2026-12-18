"""Visualize only the fresh HBB results; historical records identify provenance."""
import hashlib
import json
import os
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def draw(ax, image, observation, house_only=False):
    ax.imshow(Image.open(image))
    houses = sorted([d for d in observation["detections"] if d["category"] == "house"], key=lambda d: -d["confidence"])
    shown = houses if house_only else observation["detections"]
    for idx, detection in enumerate(shown, 1):
        x1, y1, x2, y2 = detection["bbox"]
        color = "#ff5533" if detection["category"] == "house" else "#00ff99"
        ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.15))
        label = ("h" + str(idx) if house_only else detection["category"]) + f" {detection['confidence']:.3f}"
        ax.text(x1, max(0, y1-2), label, color="white", fontsize=6,
                bbox={"facecolor": "black", "alpha": .7, "pad": 1})
    ax.axis("off")


def main():
    default = read(BASE/"run_001/summary.json")["cases"]
    low = {row["sample_id"]: row for row in read(BASE/"run_002_low_conf/summary.json")["cases"]}
    questions = read(BASE/"questions.json")
    historical = read(BASE/"q0364_historical_diagnosis.json")
    figures = BASE/"figures"
    figures.mkdir(exist_ok=True)
    rows = []
    translations = {"54": "使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？",
                    "364": "假设图像中每栋房屋都有一个停车位，目前有多少个空闲停车位？"}
    for row in default:
        sid = row["sample_id"]
        qid = sid.replace("thinkgeo_", "")
        key = str(int(qid[1:]))
        low_row = low[sid]
        standard = read(BASE/"run_001"/qid/"observation.json")
        diagnostic = read(BASE/"run_002_low_conf"/qid/"observation.json")
        image = BASE/"inputs/images"/(qid+".png")
        fig, axes = plt.subplots(1, 2, figsize=(18, 6))
        draw(axes[0], image, standard)
        draw(axes[1], image, diagnostic, house_only=True)
        axes[0].set_title(qid+" | full22, conf > 0.2 | house=0, vehicle="+str(row["retained_counts"].get("vehicle", 0)))
        axes[1].set_title(qid+" | diagnostic conf > 0.02 | house proposals="+str(low_row["house_count"]))
        fig.suptitle("Fresh HBB inference: accepted default outputs vs low-score house proposals")
        fig.tight_layout()
        fig.savefig(figures/(qid+"_comparison.png"), dpi=150)
        plt.close(fig)
        rows.append({"sample_id": sid, "default": row, "diagnostic_low_conf": low_row})
        lines = ["# "+qid+"：新增 house 后的 HBB 单独测试", "", "> "+questions[key]["question"], "",
                 "中文："+translations[key], "", "![原图](inputs/images/"+qid+".png)", "",
                 "使用新增 house 的完整 22 类词表，原图无 GT 裁剪；只调用 HBB，未调用 Planner 或下游。", "",
                 "| 条件 | house 候选数 | vehicle 候选数 | house 最高原始分数 |", "|---|---|---|---|"]
        for label, result in [("默认阈值 0.2", row), ("诊断阈值 0.02", low_row)]:
            lines.append(f"| {label} | {result['house_count']} | {result['retained_counts'].get('vehicle',0)} | {result['raw_house_max_score']:.5f} |")
        lines += ["", "![默认输出与低分房屋候选](figures/"+qid+"_comparison.png)", "",
                  "默认阈值下所有 house 分数均未通过过滤。低阈值图仅画 house 候选；红框可能重复覆盖同一屋顶，候选数不能直接当作独立房屋数量。", "",
                  "低阈值的全部类别候选计数：`"+json.dumps(low_row["retained_counts"], ensure_ascii=False)+"`。", "",
                  "| 低阈值 house 候选 | score | bbox（原图 xyxy） |", "|---|---|---|"]
        for idx, detection in enumerate(sorted([d for d in diagnostic["detections"] if d["category"] == "house"], key=lambda d: -d["confidence"]), 1):
            lines.append(f"| h{idx} | {detection['confidence']:.5f} | {[round(v,1) for v in detection['bbox']]} |")
        if key == "54":
            lines += ["", "人工核查这轮新结果：h1/h2 重复覆盖顶部中间的同一屋顶，h4/h5 对左上房屋给出不同范围的重框；右下角及下方中部的明显房屋在 conf=0.02 下仍未得到覆盖。因此低阈值既有重复候选，也仍有漏检，不能只靠降低阈值完成可靠房屋检测。"]
        else:
            lines += ["", "人工核查这轮新结果：多个较高分框覆盖了真实屋顶，但 h8 将图像中央的回车道路区域框成 house；顶部边界也有重复、局部或范围过大的框。10 个候选不能解释为10栋房屋。"]
        lines += ["", "[默认实际观测](run_001/"+qid+"/observation.json) · [默认实际请求](run_001/"+qid+"/tool/worker_request.json) · [低阈值实际观测](run_002_low_conf/"+qid+"/observation.json)", ""]
        (BASE/(qid+"_report.md")).write_text("\n".join(lines))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, row in zip(axes, default):
        scores = row["raw_house_scores_descending"][:10]
        ax.bar(range(1, len(scores)+1), scores, color="#ed704b")
        ax.axhline(.2, color="#555555", linestyle="--", label="production conf=0.2")
        ax.axhline(.02, color="#4488cc", linestyle=":", label="diagnostic conf=0.02")
        ax.set_ylim(0, .22)
        ax.set_xlabel("Raw house proposal rank")
        ax.set_ylabel("Model score")
        ax.set_title(row["sample_id"]+f" | max={row['raw_house_max_score']:.5f}")
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(figures/"house_scores.png", dpi=150)
    plt.close(fig)
    before = read(BASE/"provenance/source_before.json")
    history = read(BASE/"provenance/history_before.json")
    source_drift = {}
    for run in ["run_001", "run_002_low_conf"]:
        sources = read(BASE/run/"source_sha256.json")
        source_drift[run] = [p for p, digest in sources.items() if sha(ROOT/p) != digest]
    protected = [p for p in before if "downstream" in p or p == "src/rs_agent/spatial_graph.py"]
    preservation = {"source_changed_during_run": source_drift,
                    "historical_files_changed": [p for p, digest in history.items() if not (ROOT/p).exists() or sha(ROOT/p) != digest],
                    "historical_files_checked": len(history),
                    "downstream_and_shared_validators_unchanged": all(sha(ROOT/p) == before[p] for p in protected),
                    "after_snapshot_mismatches": [p for p in read(BASE/"provenance/changed_files.json") if sha(ROOT/p) != sha(BASE/"provenance/after"/p)]}
    save(BASE/"provenance/preservation.json", preservation)
    save(BASE/"results.json", {"fresh_cases": rows, "historical_source_lookup": historical,
                              "production_conf": .2, "diagnostic_conf": .02, "planner_called": False, "downstream_called": False})
    old_report = os.path.relpath(historical["report"], BASE)
    old_hbb = os.path.relpath(historical["hbb_observation"], BASE)
    old_vlm = os.path.relpath(historical["vlm_observation"], BASE)
    lines = ["# house 加入 HBB 固定全词表：真实单独检测", "",
             "已将 house 追加到全词表末尾：21 类扩至 22 类，原有类别顺序与 ID 不变，house 的 raw class ID 为 21。版本为 dior20_plus_river_house_experimental_v2。默认阈值保持 0.2。", "",
             "Planner 提示同步改为读取实际 supported_categories，移除“house 在词表外”的旧假设；能力元数据按实际语义映射标记类别，不再把 house 错列为 unmapped。该提示改动本轮未做完整 Planner 推理验收。", "",
             "## 本轮真实 HBB 结果（2 张原图）", "",
             "两张图先以默认 conf=0.2 独立真实检测；默认均零检出后，再以 conf=0.02 重新真实调用作诊断。四次调用都使用完整 22 类词表、同一模型与图像，无 GT 裁剪、无历史响应回放、无 Planner/下游模型调用。使用 GPU6。", "",
             "| 用例 | conf=0.2 房屋候选 | house 最高原始分数 | conf=0.02 房屋候选 | 可视化 |", "|---|---|---|---|---|"]
    for entry in rows:
        qid = entry["sample_id"].replace("thinkgeo_", "")
        lines.append(f"| {qid} | {entry['default']['house_count']} | {entry['default']['raw_house_max_score']:.5f} | {entry['diagnostic_low_conf']['house_count']} | [原图、题目与检测框]({qid}_report.md) |")
    lines += ["", "![house 原始分数与阈值](figures/house_scores.png)", "",
              "新增词表后，模型已输出 house 类别的低分框，其中部分覆盖可见屋顶；但最高分仍显著低于默认阈值，因而全部过滤。低阈值结果存在重叠/局部框，同时其他类别候选明显增多，不能把 9/10 个候选解释为检出了 9/10 栋独立房屋。人工查看还发现 q0054 右下及下部中间的房屋仍漏检，q0364 的 h8 把中央道路框为 house。", "",
              "本轮结论：加入 house 使该类别真正进入检测提示，但尚未让当前模型在默认阈值下可靠交付房屋框。不能仅凭大目标可见，就推定其类别分数一定足够高；也不据此全局降低生产阈值。", "",
              "## q0364 的历史来源核查", "",
              "> Assuming each house has a parking spot in the image, how many free parking spots are available?", "",
              "中文：假设每栋房屋都有一个停车位，图中有多少空闲停车位？", "",
              "历史成功运行中，HBB 的实际类别提示是 house + vehicle，返回 **0 house、4 vehicle**；随后 **Qwen4 Observe 补检返回6个 house**，最终交付10个对象。你记得房屋曾被检出是对的，但这6个房屋框来自 MLLM，不能据此判断 HBB 当时成功检测了房屋。", "",
              "历史题目附带的 CountGivenObject 工具示例也不是本架构的 HBB 输出；这里的来源结论依据真实实验 observation/trace，而非题库参考计数。", "",
              f"[历史报告]({old_report}) · [历史 HBB 观测：房屋0]({old_hbb}) · [历史 MLLM 观测：房屋6]({old_vlm})", "",
              "历史数据仅用于只读来源核查，不作为本轮检测成绩，也没有输入本轮模型。", "",
              "[词表修改及提示改动](provenance/implementation.patch) · [本轮完整结果](results.json) · [历史保护检查](provenance/preservation.json)", ""]
    (BASE/"report.md").write_text("\n".join(lines))
    missing = []
    for p in [BASE/"report.md", *sorted(BASE.glob("q*_report.md"))]:
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", p.read_text()):
            if not target.startswith(("https:", "http:", "#")) and not (p.parent/target).exists():
                missing.append({"report": str(p), "target": target})
    save(BASE/"report_checks.json", {"missing_assets": missing, "preservation": preservation})
    print("REPORT_SAVED", json.dumps({"default_house_counts": [r["house_count"] for r in default],
          "low_conf_house_counts": [low[r["sample_id"]]["house_count"] for r in default], "preservation": preservation}, ensure_ascii=False))


if __name__ == "__main__":
    main()
