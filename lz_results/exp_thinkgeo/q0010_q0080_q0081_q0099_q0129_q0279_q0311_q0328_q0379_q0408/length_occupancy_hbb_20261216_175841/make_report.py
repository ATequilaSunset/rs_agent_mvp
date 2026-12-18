"""Summarize this run's immutable real observations; never runs/replays a model."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
from PIL import Image

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]

def read(path):
    return json.loads(Path(path).read_text())

def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def hbb_diagnostic():
    folder=BASE / "q0129_hbb_car_only"
    obs=read(folder/"observation.json")
    raw=read(folder/"tool/raw_predictions.json")["predictions"]
    scores=raw["scores"]
    ranked=sorted(range(len(scores)),key=lambda i:scores[i],reverse=True)
    result={"accepted_detections":len(obs["detections"]),"raw_candidate_count":len(scores),
        "maximum_raw_score":max(scores,default=None),"confidence_threshold":obs["parameters"]["conf"],
        "parameters":obs["parameters"],"text_prompt":obs["text_prompt"],
        "resize_transforms":obs["worker_runtime"]["resize_transforms"],
        "top_candidates":[{"score":scores[i],"bbox":raw["bboxes"][i],"label":raw["labels"][i]} for i in ranked[:10]],
        "conclusion":"All current raw candidates are below the unchanged threshold; no category-remapping loss. No claim of general incapability."}
    save(folder/"diagnostic.json",result)
    fig,ax=plt.subplots(1,2,figsize=(15,9),gridspec_kw={"width_ratios":[1.4,1]})
    ax[0].imshow(Image.open(BASE/"inputs/images/q0129.png"))
    for k,i in enumerate(ranked[:3]):
        x1,y1,x2,y2=raw["bboxes"][i]
        ax[0].add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=["#ff4d4d","#ffd166","#00ccff"][k],linestyle="--",linewidth=2))
        ax[0].text(x1,y1,f"raw #{k+1}: {scores[i]:.4f}",color="white",fontsize=9,bbox={"facecolor":"black","alpha":.7,"pad":2})
    ax[0].set_title("q0129 original image + top 3 RAW candidates\nDashed boxes are rejected candidates, not accepted cars")
    ax[0].axis("off")
    ax[1].plot(range(1,len(scores)+1),[scores[i] for i in ranked],color="#0077b6",label="Actual raw car scores")
    ax[1].axhline(obs["parameters"]["conf"],color="red",linestyle="--",label="Acceptance threshold 0.20")
    ax[1].set(xlabel="Candidate rank",ylabel="Raw confidence",title=f"car-only: {len(obs['detections'])} accepted / {len(scores)} raw",ylim=(0,.22))
    ax[1].legend();ax[1].grid(alpha=.2)
    fig.tight_layout();fig.savefig(folder/"diagnostic.png",dpi=155);plt.close(fig)
    return result

def case_result(identifier):
    root=BASE/"run_001/samples"/identifier
    status=read(root/"upstream/status.json")
    trace=read(root/"upstream/trace.json")
    f="extraction_results.json" if status["status"]=="completed" else "extraction_results.partial.json"
    facts=read(root/"upstream"/f)
    sequence=[]
    for e in trace["rounds"]:
        d=e.get("decision",{})
        sequence.append({"round":e["round"],"action":"invalid_output" if e.get("error") else d.get("action","invalid_output"),"attempted_action":d.get("action"),"name":d.get("name"),
                         "arguments":d.get("arguments"),"error":e.get("error"),"finish_accepted":e.get("finish_accepted",False)})
    fig,ax=plt.subplots(figsize=(11,8))
    ax.imshow(Image.open(facts["image"]["path"]))
    for obj in facts["objects"]:
        x1,y1,x2,y2=obj["bbox"];attr=obj["attributes"]
        label=obj["id"]+" "+obj["category"]
        obb=next((m for m in obj["measurements"] if m["tool"]=="obb_detect"),None)
        if obb:
            corners=obb["detection"].get("obb_corners")
            if corners: ax.add_patch(Polygon(corners,fill=False,edgecolor="#00ffff",linewidth=2))
            else: ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor="#00ffff",linewidth=2))
            label+=f" L={attr.get('axis_length_px',0):.2f}px"
        else: ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor="#00ff99",linewidth=2))
        if attr.get("visible_condition"): label+=" "+attr["visible_condition"]
        ax.text(x1,max(0,y1-3),label,fontsize=9,color="white",bbox={"facecolor":"black","alpha":.75,"pad":2})
    ax.set_title(identifier+" | actual model claims; differs from reference" if identifier=="thinkgeo_q0311" else identifier+" | actual OBB measurements");ax.axis("off");fig.tight_layout()
    fig.savefig(BASE/(identifier+"_evidence.png"),dpi=155);plt.close(fig)
    return {"status":status,"trajectory":sequence,"facts":facts}

def main():
    hbb=hbb_diagnostic()
    if not (BASE/"execution_run_001.json").exists():
        print("HBB_DIAGNOSTIC_SAVED; real Qwen4 run pending")
        return
    cases={key:case_result("thinkgeo_q"+key) for key in ["0081","0311"]}
    before=read(BASE/"provenance/source_before.json")
    changed=[rel for rel,value in before.items() if not (ROOT/rel).exists() or digest(ROOT/rel)!=value]
    historical=read(BASE/"provenance/historical_before.json")
    history_changed=[rel for rel,value in historical.items() if not (ROOT/rel).exists() or digest(ROOT/rel)!=value]
    native_source=read(BASE/"run_001/source_sha256.json")
    runtime_source_changed=[rel for rel,value in native_source.items() if not (ROOT/rel).exists() or digest(ROOT/rel)!=value]
    preserved={"changed_existing_sources":changed,"added_sources":["src/rs_agent/task_evidence.py"],
        "historical_files_checked":len(historical),"historical_files_changed":history_changed,
        "sources_changed_during_real_run":runtime_source_changed,
        "shared_graph_validator_unchanged":all(rel not in changed for rel in ["src/rs_agent/spatial_graph.py","src/rs_agent/spatial_downstream.py"]),
        "downstream_model_called":False,"offline_tests":False,"historical_response_replay":False}
    save(BASE/"provenance/preservation_report.json",preserved)
    acceptance={}
    a=cases["0081"];planes=[o for o in a["facts"]["objects"] if o["category"]=="airplane"]
    obb_called=any(e.get("name")=="obb_detect" and not e["error"] for e in a["trajectory"])
    lengths=[{"id":o["id"],"length_px":o["attributes"].get("axis_length_px"),"status":o["attribute_status"].get("axis_length_px"),
              "sources":o["attribute_sources"].get("axis_length_px")} for o in planes]
    acceptance["q0081"]={"passed":a["status"]["status"]=="completed" and obb_called and bool(planes) and
        all(o["attribute_status"].get("axis_length_px")=="available" and any(m["tool"]=="obb_detect" for m in o["measurements"]) for o in planes),
        "real_obb_called":obb_called,"airplane_count":len(planes),"measurements":lengths}
    c=cases["0311"];hosts=[o for o in c["facts"]["objects"] if "court" in o["category"]]
    person_required=any(r["category"]=="person" for r in c["status"]["requirements"])
    conditions=[{"id":o["id"],"value":o["attributes"].get("visible_condition"),"status":o["attribute_status"].get("visible_condition")} for o in hosts]
    acceptance["q0311"]={"passed":c["status"]["status"]=="completed" and not person_required and bool(hosts) and
        all(o["attribute_status"].get("visible_condition")=="available" and o["attributes"].get("visible_condition") in {"occupied","unoccupied"} for o in hosts),
        "person_required":person_required,"court_candidates":conditions,
        "note":"This checks upstream evidence completion, not a downstream answer or benchmark accuracy."}
    acceptance["q0311"]["person_optional_real_branch_exercised"] = any(
        e.get("name")=="hbb_detect" and "person" in (e.get("arguments") or {}).get("categories",[]) and not e["error"]
        for e in c["trajectory"])
    person_hits=sum(o["category"]=="person" for o in c["facts"]["objects"])
    acceptance["q0311"]["person_detection_count"] = person_hits
    acceptance["q0311"]["reference_occupancy"] = "both unoccupied"
    acceptance["q0311"]["reference_consistent"] = bool(hosts) and all(o["attributes"].get("visible_condition")=="unoccupied" for o in hosts)
    validation=read(BASE/"run_001/validation.json")
    save(BASE/"acceptance.json",{"at":datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),"real_model_cases":2,
        "case_results":acceptance,"native_validation":validation,"hbb_car_only":hbb,"preservation":preserved})
    maintenance=read(ROOT/"output/current_requested_work.json")["maintenance"]
    deletion=read(Path(maintenance)/"deployment_report.json")
    lines=["# q0010 清理、长度取证与场地占用修复", "", "本轮仅修改上游；Qwen4 对 q0081、q0311 真实重新推理，q0129 单独真实调用 HBB 一次。下游、共享空间图校验器与历史实验保持不变。图协议继续使用 spatial_v2，答案协议维持 spatial_answers_v2；本轮未调用下游模型。", "", "## 题库清理", "",f"q0010 已同步从主题库、分类题库/索引、保留题号清单、vis 卡片、图集索引与 PDF 移除。当前 {deletion['validation']['questions']} 题、{deletion['validation']['vis_cards']} 张 vis、73 张原图。共享 P1492.png 仍供其他题使用，未删除。", "", f"完整原目录备份：`{deletion['complete_original_backup']}`。部署审计：[deployment_report.json]({maintenance}/deployment_report.json)。", "", "## 修改内容", "", "- 长度：新增可声明属性 axis_length_px；根据真实 OBB 四角经现有共用几何函数计算，逐对象记录属性状态与 OBB 来源。显式长度题若只声明 bbox，将在执行动作前拒绝，不可用 HBB 外包框或目测长度完成。Planner 仍自主选择工具和参数。", "- 占用：球场/泳池占用题要求宿主 bbox + visible_condition，person 为可选辅助查询；禁止把 person 设为必须有正检出的类别。逐宿主裁剪，由 MLLM 直接取证 occupied / unoccupied / null。空 person 检测不能证明无人；null/冲突仍不能 finish。显式问人数的题继续要求人数相关证据。", "- 无新增图或答案协议；规范化层继续输出对象自身属性，再进入现有 spatial_v2 过渡处理。", "", "## q0081：长度取证", "", "> Are all the planes of same length?", "", "中文：所有飞机的长度都相同吗？", "", "![q0081 原图](inputs/images/q0081.jpg)", "",f"本次状态：**{a['status']['status']}**；长度取证验收：**{acceptance['q0081']['passed']}**。", "", "实际动作：`"+" → ".join((e["action"] if e["error"] else e["name"] or e["action"]) for e in a["trajectory"])+"`。", "", "![q0081 本轮真实 OBB 证据](thinkgeo_q0081_evidence.png)", "", "| 对象 | OBB 长边（px） | 属性状态 |", "|---|---:|---|"]
    for x in lengths: lines.append(f"| {x['id']} | {x['length_px']:.2f} | {x['status']} |")
    lines += ["", "第一轮 Planner 的 requirements 为空，执行器拒绝该决策并消耗一次机会，没有实际调用工具；第二轮自主恢复为 airplane 的 bbox + axis_length_px 并执行 OBB，第三轮 finish。这个已有的输出问题本轮未扩展修改。", "", "这里交付的是图像平面的 OBB 长边，不保证等价于飞机机身长度，也没有在上游作等长判断。原题数据标注对长度的定义与 OBB 长边可能不同，应交由下游结合测量语义解释。", "", "## q0129：只检测 car", "", "> How many red cars are within 20 meters of the roundabout?", "", "中文：环岛周围 20 米内有多少辆红色汽车？", "", "![q0129 原图](inputs/images/q0129.png)", "", f"原图 1178×1232，单独传入 categories=[car]；真实文本提示为 `{hbb['text_prompt']}`，默认 conf={hbb['confidence_threshold']}、max_det=300，模型原有短边 800/长边上限 1333 缩放保持不变。只调用 HBB，不含 Planner/颜色取证/米制推理。耗时 {read(BASE/'q0129_hbb_car_only/execution.json')['elapsed_seconds']:.2f} 秒。", "", f"结果：**{hbb['accepted_detections']} 个有效 car 框**；原始 {hbb['raw_candidate_count']} 个候选的最高置信度仅 **{hbb['maximum_raw_score']:.6f}**，全部低于 0.2。原始类别与规范类别均为 car，不存在本次被 vehicle 合并或类别过滤丢失的情况。只请求 car 也未解除漏检；当前模型/原图尺度/文本提示/阈值组合下没有形成可靠 car 检测。开放词汇接受 car 并不保证这张图能检出。不能据此推断所有尺度/提示下都不具备 car 检测能力；本轮未降低阈值、切片或更换模型。", "", "![q0129 原始候选及分数](q0129_hbb_car_only/diagnostic.png)", "", "虚线为未通过阈值的原始候选，不能当作有效检测。最高分候选也不构成可靠 car 框；仅把阈值降低至 0.05 不等于问题得到解决。", "", "## q0311：场地占用", "", "> Is any of the basketball court occupied?", "", "中文：是否有篮球场被人使用？", "", "![q0311 原图](inputs/images/q0311.jpg)", "",f"本次状态：**{c['status']['status']}**；占用取证验收：**{acceptance['q0311']['passed']}**；person 是否必需：**{person_required}**。", "", "实际动作：`"+" → ".join((e["action"] if e["error"] else e["name"] or e["action"]) for e in c["trajectory"])+"`。", "", "![q0311 本轮状态证据](thinkgeo_q0311_evidence.png)", "", "| 场地 | visible_condition | 状态 |", "|---|---|---|"]
    for x in conditions:lines.append(f"| {x['id']} | {x['value']} | {x['status']} |")
    lines += ["", "**修复验收通过，参考答案一致性未通过。** 本次 HBB 请求了 basketballcourt + person，实际检出 2 个篮球场、0 个 person；person 不在 requirements 中，流程正常继续逐场地取证。两个场地分别被 Qwen4 判成 occupied 和 unoccupied。参考答案为两个篮球场均无人，因此本轮视觉事实与参考不一致，不能报告为这道题做对。", "", "错误定位：发生在 round_02 的 MLLM 属性取证，o001 原始回复声称看到 several small, dark human figures，规范化层原样登记为 occupied，未把空 person 检测改写为无人，也未把两个场地合并。实际 o001 裁剪仅 172×125 像素；从裁剪中无法确认模型所声称的多人站立/移动，描述缺乏可核实的人体定位，更符合小尺度纹理误判/视觉幻觉。场地检测框与参考框接近，主要残留问题是自身视觉取证可靠性。", "", "本轮修复了 person 必需性与逐场地取证，真实视觉误判及其来源完整保留，供后续独立迭代。"]
    for item in sorted((BASE/'run_001/samples/thinkgeo_q0311/upstream').glob('round_*/perception/*/observation.json')):
        o=read(item);crop=item.parent/'crop.png'
        if 'visible_condition' in o.get('attributes',{}):lines += ["",f"**{o['object_id']} 直接视觉依据：** {o['visual_evidence']}","",f"![{o['object_id']} 实际送入模型的绑定裁剪]({crop.relative_to(BASE)})"]
    lines += ["", "## 验收边界与审计", "", f"本轮真实小样本取证验收：{sum(x['passed'] for x in acceptance.values())}/2；原生运行校验 passed={validation.get('passed')}。这不是下游 QA 正确率或题库全量成绩。q0129 独立 HBB 的有效检测数为 0，按实际结果报告。", "", "机器审计：[acceptance.json](acceptance.json)、[原生验证](run_001/validation.json)、[源代码差异](provenance/implementation.patch)、[历史与下游保留检查](provenance/preservation_report.json)。", "", "执行参数、模型原始响应、每轮 context/decision/observation、真实工具输出及裁剪均保存在本目录。长度取证与占用取证的策略分支仅对显式题意匹配启用，未覆盖所有语言改写；本次 Planner 实际选择了可选 person 查询，零检出仍能完成的分支已真实覆盖；occupied/unoccupied 的图像判断正确性需另行评估。", ""]
    (BASE/"report.md").write_text("\n".join(lines))
    print("REPORT_SAVED",json.dumps(acceptance,ensure_ascii=False))

if __name__=="__main__":main()
