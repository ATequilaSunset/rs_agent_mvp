"""Report only newly generated vehicle-refinement evidence."""
import hashlib,json,math,re
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
def read(p):return json.loads(Path(p).read_text())
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
TRANSLATIONS={"54":"使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？","202":"卡车周围 20 米内有多少辆汽车（GSD=0.3 米/像素）？","294":"估计桥上向东北和西南方向行驶的汽车数量。"}
FINDINGS={
    "54":["本题原有的三类协议问题已修复：不再用 vehicle 的普通颜色动作满足 car.color；细类与颜色合为同一次取证；预算耗尽后的 finish=false 被正常接受。四轮没有 invalid_output。", "实际轨迹是 HBB 全词表 → refine_vehicle（7 个候选）→ MLLM 检测 house → 正常 failed 终止。6 个候选确认为 car 并取得颜色，其中 o005 为 red；o007 仍 unknown。house 补检返回空列表。", "因此本题仍未通过上游，不能把修复理解为本题已经做对。原图可见房屋，house 为空暴露的是当前全图 MLLM 定位能力/提示的限制。本轮没有扩大到房屋定位优化，没有使用 GT 框或答案引导取证。"],
    "202":["实际轨迹为 HBB 全词表 → refine_vehicle（6 个候选、attributes=[]）→ finish=true。确认了 4 个 car 和 2 个 truck 候选，car/truck 的类别、ID 与来源保持独立；通过共享 spatial_v2 图转换校验。", "2 个 truck 候选并不等于两辆物理卡车：o006 框覆盖整车，o007 框覆盖同一辆车的车头附近。二者分别衍生为 o012/o013，存在整车/局部重复候选。当前策略保留原始检测实例，不在细化阶段静默删除或合并这些候选。", "本轮只验证上游取证及图协议，没有调用下游，也没有对“20 米内有几辆车”的最终答案评分。重复实例与定位精度仍可能影响后续推理。"],
    "294":["本题第一轮实际调用 OBB，取得 bridge 和 vehicle 候选。第二轮联合细化后，2 个候选确认为 car，3 个候选仍 unknown。细化只复用原框，不跨类继承 vehicle 的 OBB 轴向，两个 car 节点的 axis_orientation_deg 因而仍缺失。", "第三轮 planner 的 reason 表示需要方向，实际参数却是 attributes=[color]；本题声明需要轴向而未声明颜色，校验器拒绝该动作：Perception must address declared evidence requirements。错误消耗第三次机会，不能称为全程无 invalid_output。", "第四轮 finish=false 被正常接受，无新增校验错误；保存部分证据且没有进入图转换或下游。因此“预算耗尽后正常失败出口”验收通过，而方向取证与第三轮动作参数选择仍存在问题。"]}

def main():
    results=read(BASE/"run_003/report.json")["cases"];questions=read(BASE/"questions.json");all_cases=[]
    for status in results:
        sid=status["sample_id"];key=str(int(sid.rsplit("q",1)[1]));question=questions[key];u=BASE/"run_003/samples"/sid/"upstream";out=BASE/"analysis"/sid;out.mkdir(parents=True,exist_ok=True)
        facts=read(u/("extraction_results.json" if status["status"]=="completed" else "extraction_results.partial.json"));trace=read(u/"trace.json")["rounds"];refinements=[]
        for oid,ref in facts["observations"].items():
            obs=read(ref["path"])
            if obs.get("kind")=="vehicle_refinement":
                children=[o for o in facts["objects"] if any(m["observation_id"]==oid for m in o["measurements"])]
                refinements.append({"parent_id":obs["parent_binding"]["object_id"],"vehicle_type":obs["vehicle_type"],"fine_ids":[o["id"] for o in children],"attributes":obs["refinement_attributes"],"visual_evidence":obs["visual_evidence"],"source":ref["path"],"crop":str(Path(ref["path"]).parent/"crop.png"),"bbox":obs["bound_bbox"],"crop_region":obs["crop_region_xyxy"]})
        trajectory=[{"round":e["round"],"action":"invalid_output" if e.get("error") else "finish_failed" if e.get("failed_finish_accepted") else e.get("decision",{}).get("name",e.get("decision",{}).get("action","invalid_output")),"mode":e.get("decision",{}).get("arguments",{}).get("mode"),"error":e.get("error"),"failed_finish_accepted":e.get("failed_finish_accepted",False)} for e in trace]
        counts=dict(Counter(o["category"] for o in facts["objects"]));entry={"sample_id":sid,"status":status,"counts":counts,"trajectory":trajectory,"refinements":refinements};all_cases.append(entry)
        fig,ax=plt.subplots(figsize=(11,8));ax.imshow(Image.open(facts["image"]["path"]))
        for o in facts["objects"]:
            x1,y1,x2,y2=o["bbox"];c=o["category"];color={"vehicle":"#bb88ff","car":"#00ff99","truck":"#00ccff","bus":"#ffaa33","house":"#ffff33"}.get(c,"#ffffff")
            ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.2));ax.text(x1,y1,o["id"]+" "+c+" "+str(o["attributes"].get("color","")),fontsize=6,color="white",bbox={"facecolor":"black","alpha":.7,"pad":1})
        ax.set_title(sid+" | actual current evidence | "+status["status"]);ax.axis("off");fig.tight_layout();fig.savefig(out/"evidence.png",dpi=140);plt.close(fig)
        if refinements:
            cols=4;rows=math.ceil(len(refinements)/cols);fig,axes=plt.subplots(rows,cols,figsize=(14,2.7*rows),squeeze=False)
            for ax in axes.flat:ax.axis("off")
            for ax,r in zip(axes.flat,refinements):
                ax.imshow(Image.open(r["crop"]));ax.set_title(r["parent_id"]+" -> "+str(r["vehicle_type"])+" "+str(r["attributes"]),fontsize=8,wrap=True)
                x1,y1,x2,y2=r["bbox"];cx,cy,_,_=r["crop_region"]
                ax.add_patch(Rectangle((x1-cx,y1-cy),x2-x1,y2-y1,fill=False,edgecolor="red",linewidth=1))
            fig.suptitle("Actual candidate crops + joint subtype/appearance claims");fig.tight_layout(rect=(0,0,1,.95));fig.savefig(out/"joint_crops.png",dpi=145);plt.close(fig)
        lines=["# "+sid,"","> "+question["question"],"","中文："+TRANSLATIONS[key],"",f"![原图](../../inputs/{question['image']})","","参考答案（仅报告阶段读取）："+json.dumps(question.get("reference"),ensure_ascii=False),"","本轮状态：**"+status["status"]+"**；失败原因：`"+str(status["failure"])+"`。","","实际轨迹：`"+" → ".join(e["action"]+(":"+e["mode"] if e["mode"] else "") for e in trajectory)+"`。","","![本轮实际证据](evidence.png)","","| 父 vehicle | 分类结果 | 细类节点 | 联合外观输出 |","|---|---|---|---|"]
        for r in refinements:lines.append(f"| {r['parent_id']} | {r['vehicle_type']} | {r['fine_ids']} | {r['attributes']} |")
        if refinements:lines += ["","![实际输入的裁剪](joint_crops.png)"]
        lines += ["","原始类型 vehicle 保留；细类节点使用同一实测框并记录 VLM 分类来源，不自动继承 OBB 轴向或置信度。","","缺失证据：","","```json",json.dumps(status["missing_evidence"],ensure_ascii=False,indent=2),"```","","调用与 token 成本：","","```json",json.dumps(status["counters"],indent=2),"```","","[原始轨迹](../../run_003/samples/"+sid+"/upstream/trace.json)",""]
        lines += ["本题分析：",""]
        for paragraph in FINDINGS[key]:lines += [paragraph,""]
        for event in trajectory:
            if event["error"]:lines += [f"第 {event['round']} 轮实际错误：`{event['error']}`。",""]
        lines += ["裁剪图红框为原始检测候选框，每边保留 25% 周边区域。未知细类不视为证据齐全。",""]
        (out/"report.md").write_text("\n".join(lines))
    byid={x["sample_id"]:x for x in all_cases};a=byid["thinkgeo_q0054"];c=byid["thinkgeo_q0202"];n=byid["thinkgeo_q0294"]
    acceptance={"q0054_completed":a["status"]["status"]=="completed","q0054_no_invalid_output":not any(e["error"] for e in a["trajectory"]),"q0054_three_legal_acquisitions":a["status"]["counters"]["acquisition_slots_used"]==3 and a["status"]["counters"]["actions_executed"]==3,"q0054_joint_color_evidence":any(r["vehicle_type"]=="car" and r["attributes"].get("color") for r in a["refinements"]),"q0054_normal_failure":a["status"]["status"]=="failed" and any(e["failed_finish_accepted"] and not e["error"] for e in a["trajectory"]),"q0202_distinct_car_and_truck":c["counts"].get("car",0)>0 and c["counts"].get("truck",0)>0,"q0202_physical_truck_count_validated":False,"q0294_normal_failure":n["status"]["status"]=="failed" and any(e["failed_finish_accepted"] and not e["error"] for e in n["trajectory"]),"q0294_no_invalid_output":not any(e["error"] for e in n["trajectory"]),"native_validation":read(BASE/"run_003/validation.json"),"scope":"fresh real upstream and existing spatial_v2 transition, not full QA accuracy","downstream_calls":0,"bus_positive_case_tested":False}
    save(BASE/"case_summary.json",all_cases);save(BASE/"acceptance.json",acceptance)
    before=read(BASE/"provenance/source_before.json");native=read(BASE/"run_003/source_sha256.json");history=read(BASE/"provenance/history_before.json")
    protected=["src/rs_agent/spatial_graph.py","src/rs_agent/spatial_downstream.py","src/rs_agent/downstream.py","src/rs_agent/extraction_graph.py","src/rs_agent/lae_dino.py"]
    preservation={"changed_files":[p for p,v in before.items() if sha(ROOT/p)!=v],"added_files":[p for p in native if p not in before],"source_changed_during_run":[p for p,v in native.items() if sha(ROOT/p)!=v],"historical_files_changed":[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v],"historical_files_checked":len(history),"downstream_shared_graph_and_hbb_unchanged":all(sha(ROOT/p)==before[p] for p in protected)};save(BASE/"provenance/preservation.json",preservation)
    lines=["# vehicle 候选联合取证与正常失败出口：真实验收","","按用户确认的三项方案实现：已有 vehicle 裁剪内联合确认 car/truck/bus 与所需颜色；保留三次取证预算；仅预算耗尽时允许 finish=false 正常 failed 退出。","","HBB 固定全词表、原始 vehicle 观测、共享图校验器和下游保持不变。细类节点使用已有框和真实分类输出，原始类别、置信度与来源均保留；不新增图/答案协议，不修改关系边编码，不跨类借用 OBB 轴向。","","一次 refine_vehicle 处理全部待确认候选，每个真实视觉生成分别计数。未知/冲突仍阻止成功 finish。正常失败保存 partial 证据且不进入图转换或下游。","","| 用例 | 本轮上游状态 | 对象类型计数 | 报告 |","|---|---|---|---|"]
    for entry in all_cases:lines.append(f"| {entry['sample_id']} | {entry['status']['status']} | {entry['counts']} | [原图、中译与裁剪](analysis/{entry['sample_id']}/report.md) |")
    lines += ["","组件验收：","","```json",json.dumps(acceptance,ensure_ascii=False,indent=2),"```","","q0054/q0202 是功能回归；q0294 用于核查缺少 car 轴向时的失败出口，合规 failed 可以是该组件的正确行为。上游完成率和组件验收不能当作下游 QA 正确率。","","[设计说明](design.md) · [代码差异](provenance/implementation.patch) · [本轮验收](acceptance.json) · [原生校验](run_003/validation.json) · [源码和历史保留检查](provenance/preservation.json)",""]
    lines += ["本轮原题上游完成 1/3。q0054 的原有协议错误消除，取得 6 个 car 的颜色（含 red），但仍因 1 个未知细类和 house 零检出而失败。q0202 完成且保留 car/truck 区分，但两个 truck 候选疑似同一辆整车与车头，不代表两辆物理货车。q0294 的正常失败出口生效，但第三轮仍有一次错误属性调用。", "", "bus 分支已接入，本轮没有 bus 正例，不能据此评价其识别准确率。三题均使用原始图像与 question，未按 GT 裁剪；参考答案仅报告阶段读取。decision/perception_tokens 均为 1024；启动器返回码 1 表示存在 failed 样本，原生审计校验 passed=true 不代表三题均完成。", "", "尝试记录：第一次接入在后端用途白名单处被拒绝，分类请求未进入生成；修复后第二次真实推理中分类器过于保守。这两次输出保留供审计，不混入最终评分。以上验收仅采用 run_003 的全新模型输出。[首次尝试中止原因](attempt_001_interruption.json)。", "", "最终运行前额外做了同一新检测裁剪的两次真实控制调用，仅改变旧 nullable 枚举是否显式声明 type，两次均返回 null，不能把该现象归因于缺少 type。最终实现同时改为字符串 unknown 枚举，并调整为俯视图分类提示、独立判断颜色；本轮不能分离两项修改各自的贡献。[控制调用结果](schema_probe_003/comparison.json)。", ""]
    (BASE/"report.md").write_text("\n".join(lines));print("REPORT_SAVED",json.dumps(acceptance,ensure_ascii=False))

if __name__=="__main__":main()
