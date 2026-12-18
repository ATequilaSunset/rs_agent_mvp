"""Review the new adapter run; reads only fresh observations for scoring."""
import hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")

def main():
    run=read(BASE/"execution.json")
    run["cases"] += read(BASE/"full_control_execution.json")["cases"]
    before=read(BASE/"provenance/source_before.json");history=read(BASE/"provenance/history_before.json")
    changed=[p for p,v in before.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    hist_changed=[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    protected=["src/rs_agent/spatial_graph.py","src/rs_agent/spatial_downstream.py","src/rs_agent/downstream.py","src/rs_agent/semantic_categories.py","src/rs_agent/openrsd.py"]
    preservation={"changed_source_files":changed,"historical_files_checked":len(history),"historical_files_changed":hist_changed,
        "shared_validators_downstream_and_global_semantics_unchanged":all(p not in changed for p in protected),
        "downstream_model_calls":0,"scope":"Fresh real HBB adapter checks, no full Planner/QA run, offline fixtures or replay"}
    save(BASE/"provenance/preservation.json",preservation)
    for case in run["cases"]:
        folder=BASE/case["case"];obs=read(folder/"observation.json");fig,ax=plt.subplots(figsize=(10,11));ax.imshow(Image.open(BASE/"inputs/q0129.png"))
        for i,d in enumerate(obs["detections"]):
            x1,y1,x2,y2=d["bbox"];color="#ffcc33" if d["category"]=="vehicle" else "#00e5ff"
            ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.3));ax.text(x1,y1,str(i+1),fontsize=7,color="black",bbox={"facecolor":color,"pad":1})
        ax.set_title(str(case["requested"])+" -> "+str(case["resolved"])+"\nActual labels: "+str(case["category_counts"]));ax.axis("off");fig.tight_layout();fig.savefig(folder/"detections.png",dpi=155);plt.close(fig)
    q=read(BASE/"inputs/question.json")
    lines=["# HBB car→vehicle 查询适配", "", "已将映射放在 LAE-DINO/HBB 查询适配层。Planner 传 car 时实际提示 vehicle；car 与 vehicle 同时请求时去重。truck、bus 及全局语义规范化保持独立，避免把粗类检测结果直接登记为 car。", "", "## 实现", "", "- `lae_dino.resolve_hbb_query` 统一生成 requested_parameters、resolved_parameters 和 query_category_mapping。只有 car 及其真实同义名映射为 vehicle。", "- 底层模型接收实际类别，返回仍保留 vehicle 和原始 raw_class_name。请求词、实际提示、映射、置信度和类别来源一起保存在审计记录中。", "- 上游执行器按实际查询类别接收 observation，不再因请求 car、返回 vehicle 发生未声明类别异常。", "- car 的搜索记录为 coarse_candidates，表示检测到了粗类候选，允许后续 MLLM 补取 car 细类证据；car 的必需证据仍不会被粗类自动满足。", "- Planner 工具摘要和系统提示已更新。图继续使用 spatial_v2；共享校验器和下游未修改。", "", "## 本轮真实验证", "", "> "+q["question"], "", "中文："+q["question_zh"], "", "![原图](inputs/q0129.png)", "", "仅在 q0129 原图进行三个代表性真实 HBB 调用，并补一组当前版本全词表对照，默认 conf=0.2，无切片、无阈值调整。通过真实 `_call_tool` 接收、ExtractionState 归一化及现有共享校验器验证。未运行完整 Qwen4 Planner 或下游 QA。", "", "| 请求类别 | 实际类别 | 模型输出 | 观测/图结构校验 |", "|---|---|---|---|"]
    for c in run["cases"]:lines.append(f"| {c['requested']} | {c['resolved']} | {c['category_counts']} | {c['observation_and_spatial_v2_validation']} |")
    for c in run["cases"]:lines += ["", "### "+c["case"], "", "实际文本提示：`"+c["text_prompt"]+"`。", "", "![真实检测框]("+c["case"]+"/detections.png)", "", "[请求与结果]("+c["case"]+"/result.json) · [类别适配审计]("+c["case"]+"/category_resolution.json)"]
    lines += ["", "## 检测结果解释", "", "单独请求 car 和 car+vehicle 均实际只提示 vehicle，均为 0 个有效框；最高原始得分 0.158232，低于 conf=0.2。car+truck 实际提示 vehicle+truck，检出 2 个 vehicle、0 个 truck。补跑全词表+car 后，car 与已有 vehicle 去重，实际仍为原 21 类全词表，结果见上表。", "", "这说明该图存在明显的文本词表上下文效应：指定映射已生效，但仅把 car 换成 vehicle 并不能复现此前的全词表检出表现。架构仍按 Planner 明确请求的类别查询；本轮全词表作为真实对照单独执行。", ""]
    lines += ["", "## 语义边界", "", "本修改实现 car→vehicle 提示适配，并按真实返回登记 vehicle 候选。只提示 vehicle 在本图仍可能低于默认检测阈值，不能把映射成功等同于检测成功。候选可能包含轿车、厢式车和其他车辆，不能当作已经完成 car 细类判定。若 question 严格要求 car，仍需继续取细类证据；本次状态记录中 car 仍为缺失。单独的诊断图只展示实际观测候选，并不表示完整上游已接受 finish。", "", "[代码差异](provenance/implementation.patch) · [真实执行记录](execution.json) · [历史与源码保留审计](provenance/preservation.json)", ""]
    (BASE/"report.md").write_text("\n".join(lines));print("REPORT",BASE/"report.md");print("PRESERVATION",preservation)

if __name__=="__main__":main()
