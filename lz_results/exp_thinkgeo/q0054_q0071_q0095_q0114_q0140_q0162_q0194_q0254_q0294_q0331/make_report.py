"""Render this batch's new real model evidence and native statuses."""
import hashlib,json,math
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
from PIL import Image
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
def read(p):return json.loads(Path(p).read_text())
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def overlay(facts,requirements,out):
    need={r["category"] for r in requirements};fig,ax=plt.subplots(figsize=(12,9));ax.imshow(Image.open(facts["image"]["path"]))
    for i,obj in enumerate(facts["objects"]):
        x1,y1,x2,y2=obj["bbox"];c=obj["category"];coarse=c=="vehicle" and "car" in need
        color="#ffcc33" if c in need else "#00d5ff" if coarse else "#cc77ff"
        corners=obj["attributes"].get("obb_corners")
        ax.add_patch(Polygon(corners,fill=False,edgecolor=color,linewidth=1.2) if corners else Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.1))
        if i<80:
            label=obj["id"]+" "+c
            for attr in ["color","fuselage_color","visible_condition"]:
                if obj["attributes"].get(attr):label+=" "+obj["attributes"][attr]
            ax.text(x1,y1,label,fontsize=6,color="white",bbox={"facecolor":"black","alpha":.65,"pad":1})
    ax.set_title("Actual extracted candidates | yellow: required; cyan: coarse vehicle; purple: additional\nAll boxes retained; labels shown for first 80 objects");ax.axis("off");fig.tight_layout();fig.savefig(out,dpi=135);plt.close(fig)

def main():
    questions=read(BASE/"questions.json");translations=read(BASE/"translations.json")
    report_path=BASE/"run_001/report.json";cases=read(report_path)["cases"] if report_path.exists() else [];byid={c["sample_id"]:c for c in cases}
    entries=[];full=[];analysis=BASE/"analysis";analysis.mkdir(exist_ok=True)
    for key,question in questions.items():
        sid=question["sample_id"];folder=BASE/"run_001/samples"/sid;out=analysis/sid;out.mkdir(exist_ok=True)
        status=byid.get(sid);tracepath=folder/"upstream/trace.json";trace=read(tracepath) if tracepath.exists() else {"rounds":[]}
        trajectory=[]
        for e in trace["rounds"]:
            d=e.get("decision",{});trajectory.append({"round":e["round"],"action":"invalid_output" if e.get("error") else d.get("name",d.get("action","invalid_output")),"arguments":d.get("arguments"),"error":e.get("error"),"accepted_finish":e.get("finish_accepted",False)})
        hbb=[]
        for p in sorted((folder/"upstream").glob('round_*/raw_tool_observation.json')):
            obs=read(p)
            if obs.get("tool")!="hbb_detect":continue
            item={"sample_id":sid,"round":p.parent.name,"requested_parameters":obs.get("requested_parameters"),"actual_categories":obs["parameters"]["categories"],"conf":obs["parameters"]["conf"],"counts":dict(Counter(d["category"] for d in obs["detections"])),"vocabulary_mode":obs.get("vocabulary_mode"),"source":str(p.relative_to(BASE))};hbb.append(item);full.append(item)
        file=folder/"upstream"/("extraction_results.json" if status and status["status"]=="completed" else "extraction_results.partial.json")
        facts=read(file) if file.exists() else None
        counts=dict(Counter(o["category"] for o in facts["objects"])) if facts else {}
        if facts:overlay(facts,status["requirements"] if status else [],out/"evidence.png")
        crop_obs=sorted((folder/"upstream").glob("round_*/perception/*/observation.json"))
        crop_items=[(p,read(p)) for p in crop_obs if (p.parent/"crop.png").exists()]
        if crop_items:
            cols=5;rows=math.ceil(len(crop_items)/cols);fig,axes=plt.subplots(rows,cols,figsize=(14,2.7*rows),squeeze=False)
            for ax in axes.flat:ax.axis("off")
            for ax,(p,obs) in zip(axes.flat,crop_items):
                ax.imshow(Image.open(p.parent/"crop.png"));ax.set_title(obs["object_id"]+" "+str(obs.get("attributes",{})),fontsize=8,wrap=True)
            fig.suptitle("Actual bound VLM crops and original model attribute claims");fig.tight_layout(rect=(0,0,1,.97));fig.savefig(out/"vlm_crops.png",dpi=130);plt.close(fig)

        entry={"sample_id":sid,"question_id":key,"status":status["status"] if status else "pending","object_counts":counts,"trajectory":trajectory,"hbb_calls":hbb,"failure":status.get("failure") if status else None,"missing_evidence":status.get("missing_evidence",[]) if status else [],"transition_passed":status.get("transition_passed",False) if status else False};entries.append(entry)
        qlines=["# "+sid,"","> "+question["question"],"","中文："+translations[key],"",f"![原图](../../inputs/{question['image']})","","参考答案（仅报告分析时读取）："+json.dumps(question.get("reference_answer"),ensure_ascii=False),"","本轮上游状态：**"+entry["status"]+"**；图转换通过："+str(entry["transition_passed"]),"","实际轨迹：`"+" → ".join(x["action"] for x in trajectory)+"`。","","对象计数：`"+json.dumps(counts,ensure_ascii=False)+"`。"]
        if facts:qlines += ["","![实际候选与属性](evidence.png)"]
        if crop_items:qlines += ["","![实际送入 MLLM 的裁剪及属性输出](vlm_crops.png)"]
        if status:qlines += ["","取证 requirements：","","```json",json.dumps(status["requirements"],ensure_ascii=False,indent=2),"```","","缺失/异常：","","```json",json.dumps({"failure":entry["failure"],"missing_evidence":entry["missing_evidence"]},ensure_ascii=False,indent=2),"```","","实际 token/调用成本：","","```json",json.dumps(status["counters"],indent=2),"```"]
        if (BASE/"analysis_notes.json").exists():
            note=read(BASE/"analysis_notes.json").get(key)
            if note:qlines += ["","本轮观察："+note]
        qlines += ["","HBB 实际输出：","","```json",json.dumps(hbb,ensure_ascii=False,indent=2),"```","","[每轮决策与执行审计](../../run_001/samples/"+sid+"/upstream/trace.json)",""]
        (out/"report.md").write_text("\n".join(qlines))
    save(BASE/"case_summary.json",entries);save(BASE/"hbb_full_vocabulary_audit.json",full)
    completed=sum(e["status"]=="completed" for e in entries);failed=sum(e["status"]=="failed" for e in entries);pending=len(entries)-completed-failed
    fig,ax=plt.subplots(figsize=(12,4));values=[len(e["trajectory"]) for e in entries];ax.bar([e["sample_id"].replace("thinkgeo_","") for e in entries],values,color=["#00a878" if e["status"]=="completed" else "#e76f51" if e["status"]=="failed" else "#aaaaaa" for e in entries]);ax.set(ylabel="Main decisions",title=f"Real upstream run: {completed} completed, {failed} failed, {pending} pending",ylim=(0,4.5));ax.tick_params(axis="x",rotation=25);fig.tight_layout();fig.savefig(BASE/"overview.png",dpi=150);plt.close(fig)
    lines=["# 固定全词表 HBB：随机十题真实上游测试","","HBB 改为固定检测项目词表中的全部 21 类，Planner 调用不传 categories；只保留 conf/max_det 参数。全词表之外的类别允许 MLLM 补检，car 仍先用 HBB vehicle 粗类候选再补细类。全部真实检出对象保留，额外类别不成为必需证据。","","本轮只改上游，图继续使用 spatial_v2、答案协议沿用 spatial_answers_v2；下游模型未调用，共享校验器未修改。","",f"当前结果：**{completed}/10 上游完成，{failed}/10 失败，{pending}/10 尚未结束**。完成表示要求的对象属性和图转换通过现有校验，并非整题 QA 正确率。","","![本轮总览](overview.png)","","随机抽样记录：[selection.json](selection.json)。随机种子 "+str(read(BASE/"selection.json")["seed"])+"；从此前未测的 45 题中一次抽取十题，未根据结果重抽。原题/中译/参考答案与本轮可视化均见逐题报告。","","| 题号 | 上游状态 | 对象数 | 轨迹 | 报告 |","|---|---|---:|---|---|"]
    for e in entries:lines.append(f"| q{e['question_id'].zfill(4)} | {e['status']} | {sum(e['object_counts'].values())} | {' → '.join(x['action'] for x in e['trajectory'])} | [原图与中译](analysis/{e['sample_id']}/report.md) |")
    lines += ["","本批含航向、道路取证和细类识别等能力边界，需按真实输出检查；不能只凭状态 completed 判断题目做对。保留全部失败及其原始响应。","","[固定全词表审计](hbb_full_vocabulary_audit.json) · [逐题摘要](case_summary.json) · [代码差异](provenance/implementation.patch)",""]
    if (BASE/"analysis_notes.json").exists():
        lines += ["本轮逐题观察：",""]
        for key,note in read(BASE/"analysis_notes.json").items():lines += ["- q"+key.zfill(4)+"："+note]
        lines += [""]
    if (BASE/"execution_run_001.json").exists():
        before=read(BASE/"provenance/source_before.json");history=read(BASE/"provenance/history_before.json");native=read(BASE/"run_001/source_sha256.json")
        preservation={"changed_files":[p for p,v in before.items() if sha(ROOT/p)!=v],"historical_files_changed":[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v],"historical_files_checked":len(history),"source_changed_during_run":[p for p,v in native.items() if sha(ROOT/p)!=v]};save(BASE/"provenance/preservation.json",preservation)
        if (BASE/"run_001/validation.json").exists():lines += ["原生真实输出校验：`"+json.dumps(read(BASE/"run_001/validation.json"),ensure_ascii=False)+"`。",""]
        lines += ["[原生运行验证](run_001/validation.json) · [源码与历史保留检查](provenance/preservation.json)",""]
    (BASE/"report.md").write_text("\n".join(lines));print(json.dumps({"completed":completed,"failed":failed,"pending":pending,"hbb_calls":len(full),"report":str(BASE/"report.md")},ensure_ascii=False))

if __name__=="__main__":main()
