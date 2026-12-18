"""Build a portable Chinese review page after checking every terminal record."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json
import shutil
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image
from run import ROOT, HERE, OUT, load, save, sha256, read_record
from score import score, THINK, raw_objects
from rs_agent.spatial_downstream import OPPOSITE

SOURCES={"center50":"Center50","pilot27":"Pilot27","thinkgeo":"ThinkGeo"}
TYPES={"bboxes":"目标集合","ordered_bboxes":"有序目标","count":"计数","area_px2":"交集面积",
       "area_difference_px2":"面积差","distance_px":"像素距离","boolean":"关系判断","direction":"方向",
       "directional_distance_top_k":"方向与距离排序","relative_position":"相对位置"}
TG={
    "q0051":("车道数量","确定图中各座桥梁的车道数。"),
    "q0059":("长度估算","地面采样距离为 0.2621 米/像素。假设船均平行于 x 轴，估算最长船舶的长度，单位为米，四舍五入到整数。"),
    "q0068":("长度估算","地面采样距离为 0.1405 米/像素。估算图像上方大型飞机的翼展，按米取最近整数。"),
    "q0087":("距离计算","地面采样距离为 0.6 米/像素，求图中两个储罐的距离。"),
    "q0151":("颜色属性","最小的汽车是什么颜色？"),
    "q0262":("分区比较","按 4592 × 3072 的分辨率，上半部分和下半部分哪一半的游泳池更多？"),
    "q0293":("跑道归属","定位跑道上的飞机，并判断它们是否在同一条跑道上。"),
    "q0306":("朝向判断","两架飞机的朝向是否一致？"),
    "q0329":("计数","图中目前在道路上的汽车有多少辆？"),
    "q0345":("颜色筛选","找出机身为蓝色的飞机。"),
    "q0386":("距离计算","定位飞机并估算它们之间的距离。原题给出的比例是 0.6 像素/米。"),
    "q0393":("形状识别","找出每个地上游泳池，判断形状为矩形、椭圆形还是圆形。"),
    "q0429":("活动判断","足球场上是否正在举行比赛？"),
    "q0432":("计数","有多少辆车正在向西北方向行驶？"),
}
STATUS={"answered":"已作答","context_overflow":"上下文超限","context_error":"上下文超限",
        "needs_evidence":"证据不足","excluded_ambiguous_axis":"长轴不明确",
        "deferred_ambiguous":"参照物有歧义","deferred_no_landmark":"未找到参照物",
        "invalid_landmark_response":"定位输出无效","invalid_response":"答案无效",
        "answer_conflict":"答案与证据冲突","abstained":"弃答","preview":"待推理"}
ROUTES={"workflow":"全图工作流","single_landmark":"单地标","multi_landmark":"多地标","direct":"直接问答"}
RULES=[
    "Center50 使用正式标注。预测与标注数量必须完全一致，按类别和框 IoU ≥ 0.5 一对一无序匹配。整题所有对象匹配才算正确。",
    "Pilot27 单列草稿比对。只使用问题版本相符且已有计算草稿的题目。框按 IoU ≥ 0.5 匹配，有序题保留顺序，像素距离容差 1 像素，其余按题型严格核对。草稿尚待人工确认。",
    "计数题只对通过证据校验的对象列表取长度。未通过校验的原始输出、解释中的候选和错误答案类型都不补算为正确。",
    "上下文超限、模型拒答、证据不足和输出无效都保留在有标注题的分母中。无适用标注的题目单列审核，不能据此计算全体准确率。",
    "ThinkGeo 采用原问题和已有的预测图。开放式题目及多种测量单位缺少统一判分规则，逐题人工复核，中文翻译只作辅助。原始问题和英文单位优先。",
    "图内一致性通过仅代表所引用事实通过校验。题意、目标完整性、类别精度及缺失条件仍可能有误。灰色为全部节点，编号与参考对象序号相互独立。"
]


def pct(n,d):
    return f"{n/d:.1%}" if d else "—"


def score_text(item):
    return f"{item['correct']}/{item['scored']} · {pct(item['correct'],item['scored'])}"


def short_value(v):
    if v is None:return "未提供"
    if isinstance(v,bool):return "是" if v else "否"
    if isinstance(v,list):return "、".join(map(str,v)) or "空集合"
    if isinstance(v,dict):return json.dumps(v,ensure_ascii=False)
    return str(v)


def predict(a,q,status):
    if status!="answered":
        return "无有效答案 · "+STATUS.get(status,status)
    if a.get("answer_type")=="objects":
        ids=a["target_ids"]
        value="、".join(ids) if ids else "空集合"
        if q.get("answer_kind")=="count" or q.get("image_id") in ("q0329","q0432"):
            return f"{len(ids)} 个 · {value}"
        return f"{len(ids)} 个对象 · {value}"
    return short_value(a.get("value"))+" "+(a.get("unit") or "")


def reference(d):
    if d["source_dataset"]=="center50" and d["correct"] is not None:
        objects=d["gold_objects"]
        return "正式标注",f"{len(objects)} 个对象　"+"、".join(f"G{i+1} {v['category']}" for i,v in enumerate(objects)),[v["bbox"] for v in objects],objects
    draft=d.get("draft_answer")
    if draft is not None and d["correct"] is not None:
        boxes=draft.get("bboxes",[])
        if "bboxes" in draft:
            text=f"{len(boxes)} 个参考框"+("（按顺序）" if d["answer_kind"]=="ordered_bboxes" else "")
        else:
            val=draft.get("value" if d["answer_kind"]=="boolean" else d["answer_kind"],draft)
            text=short_value(val)
        return "计算草稿 · 待确认",text,boxes,draft
    return "待人工核对","没有可直接评分的同版本参考答案",[],d.get("score_status")


def think_reference(q,records):
    hits=[(k,r) for k,r in records.items() if r.get("dialogs") and r["dialogs"][0].get("content")==q["query"]]
    unique=[(k,r) for k,r in hits if k.lstrip("q").lstrip("0")==q["image_id"][1:].lstrip("0")]
    if len(unique)==1:hits=unique
    if len(hits)!=1:
        return "待人工核对","请查看原题卡与原图",[],{"matches":len(hits)}
    key,obj=hits[0]
    gt=obj.get("gt_answer")
    src={"source_key":key,"gt_answer":gt,"evaluation":obj.get("evaluation")}
    return "数据集参考 · 待核对",short_value(gt) if gt is not None else "未提供独立 gt_answer，请核对参考题卡",[],src


def display_grade(tier,correct):
    if tier=="manual":return "待人工","wait"
    if tier=="draft":return ("草稿一致","good") if correct else ("草稿不符","wait")
    return ("正确","good") if correct else ("错误","bad")


def copy_asset(src,dest,digest=None):
    if digest is None:digest=sha256(src)
    if not dest.is_file() or sha256(dest)!=digest:
        if sha256(src)!=digest:
            raise ValueError("Source image mismatch: "+str(src))
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,dest)
    return dest.parent.name+"/"+dest.name




def reversed_edges(a,visible):
    """Read-only diagnostic for asymmetric direction claims on exactly the visible graph."""
    if not any(f.get("code") in ("relation_missing","direction_evidence_grounded") for f in a.get("feedback",[])):
        return []
    observed={(e["source"],e["relation"],e["target"]):e for e in visible["V"] if e["relation"] in OPPOSITE}
    clashes=[]
    for e in (a.get("raw_answer") or {}).get("evidence",[]):
        if not isinstance(e,dict) or e.get("kind")!="edge":
            continue
        s,p,t=(e.get(k) for k in ("source","relation","target"))
        if not all(isinstance(z,str) for z in (s,p,t)) or p not in OPPOSITE:continue
        if (s,p,t) not in observed and (s,OPPOSITE[p],t) in observed and (t,p,s) in observed:
            clashes.append({"model":e,"graph":observed[(s,OPPOSITE[p],t)]})
    return clashes


def why(d,r,clashes):
    status=r["status"]
    if status=="preview":return ""
    hints=[]
    for c in r["actual_completion_attempts"]:
        if c.get("finish_reason")=="length":
            stage="地标定位" if c["stage"]=="landmark" else "最终作答"
            hints.append(f"{stage}达到 {c['usage']['completion_tokens']:,} 个输出 tokens，生成被截断。")
    if d.get("all_gold_objects_available") is False:
        hints.append("按类别和 IoU 检查，固定图节点无法覆盖全部标注对象。请检查漏检、类别或框偏移。")
    if status in ("context_error","context_overflow"):
        hints.append("输入与输出预留合计超过上下文上限，未截断证据。")
    elif status in ("needs_evidence","excluded_ambiguous_axis","abstained"):
        feedback=(r.get("answer") or {}).get("feedback") or []
        hints.append(feedback[-1]["message"] if feedback else "请检查必要测量是否存在，以及模型是否遗漏了可用证据。")
    elif status.startswith("deferred_") or "landmark" in status:
        hints.append("参照物定位未成功，答案阶段未调用。")
    elif d.get("result_type_mismatch"):
        hints.append("模型输出与题目要求的答案类型不符。没有从解释文本补造数值或方向。")
    elif status=="answered" and d.get("correct") is False and d.get("all_gold_objects_available") is True:
        hints.append("图中存在一组可匹配的对象。请核对参照物、方向条件、排序和返回对象数量。")
    if clashes:
        ex=clashes[0]["model"]
        hints.append(f"有 {len(clashes)} 条方向引用与可见图相反。例如 {ex['source']} 相对于 {ex['target']}，模型引用 {ex['relation']}，图中记录 {OPPOSITE[ex['relation']]}。")
    if (r.get("answer") or {}).get("direction_evidence_audit"):
        hints.append("已按题意核对参照物、方位和目标集合，从可见图中重新取证。模型选择的 ID 未变。")
    if r["sample_id"]=="thinkgeo_q0329":
        hints.append("请分别核对车辆类别和道路归属，不能直接把所有检测到的车辆计入。")
    if d.get("raw_object_set_matches") and not d.get("correct"):
        hints.append("原始候选框与标注匹配，但未通过系统校验，主指标按未答对计。")
    return " ".join(hints)


def one(out,site,q,r,d,think=None,preview=False):
    sid=q["sample_id"]
    source=q["source_dataset"]
    folder=out/"samples"/sid
    record=load(out/"inputs"/(sid+".json"))
    g=read_record(record)["TEXT"]
    src=ROOT/q["image"]
    photo=copy_asset(src,site/"images"/(("t_" if source=="thinkgeo" else "d_")+q["image_id"]+src.suffix.lower()),q["image_sha256"])
    with Image.open(src) as im:
        width,height=im.size
    card=None
    kind=TYPES.get(q.get("task_type"),TYPES.get(q.get("answer_kind"),"其他"))
    zh=""
    if source=="thinkgeo":
        kind,zh=TG[q["image_id"]]
        if not preview:
            files=list((THINK/"vis").glob(q["image_id"][1:]+"_*.png"))
            if len(files)==1:card=copy_asset(files[0],site/"cards"/files[0].name)
    if preview:
        refTitle,refText,boxes,ref="预览","运行完成后统一核对",[],None
    elif source=="thinkgeo":
        refTitle,refText,boxes,ref=think_reference(q,think)
    else:
        refTitle,refText,boxes,ref=reference(d)
    correct=d.get("correct")
    tier=("manual" if correct is None else "gold" if source=="center50" else "draft")
    grade,style=display_grade(tier,correct)
    a=r.get("answer") or {}
    calls=r["actual_completion_attempts"]
    us=[c.get("usage") or {} for c in calls]
    tokens=lambda k:sum(x.get(k,0) for x in us)
    raw=""
    if calls:
        if source=="thinkgeo":
            f=folder/"llm_final_answer.txt"
            if f.exists():raw=f.read_text()
        else:
            resp=folder/f"{len(calls):02d}_{calls[-1]['stage']}"/"response.json"
            if resp.exists():
                raw=load(resp)["choices"][0]["message"].get("content") or ""
    refs=list(dict.fromkeys([*(r.get("landmark_ids") or {}).values(),*(a.get("reference_ids") or [])]))
    ids=(a.get("target_ids") if a.get("answer_type")=="objects" else a.get("object_ids")) or []
    status=r["status"]
    if status!="answered":ids=[]
    rejected=[] if status=="answered" else [n["id"] for n in raw_objects(a,g) or []]
    star=folder/"TEXT_star.json"
    clashes=reversed_edges(a,load(star) if star.exists() and a else g)
    prediction=predict(a,q,status).strip()
    selected=(r.get("audit") or {}).get("selected_edges")
    edge_info=f"{len(g['V'])} 条边" if selected is None else f"{len(g['V'])} → {selected} 条边"
    replay=r.get("execution")=="replay_run_001"
    stats=f"{len(g['E'])} 个节点 · {edge_info} · {len(calls)} 次{'回放' if replay else '生成'} · {tokens('total_tokens'):,} tokens"
    plan=load(folder/"plan.json") if (folder/"plan.json").exists() else {}
    brief=[{k:v for k,v in c.items() if k in ("stage","finish_reason","usage","elapsed_seconds","status")} for c in calls]
    run_info={"image":q["image_id"],"source":q["graph_source"],"status":status,
              "route":r["route"],"full_prompt_tokens":plan.get("full_prompt_tokens"),
              "error":r.get("error"),"landmark_ids":r.get("landmark_ids"),
              "calls":brief,"scoring":d.get("score_status"),"graph_covers_gt":d.get("all_gold_objects_available")}
    if "error" in plan:run_info["plan_error"]=plan["error"]
    return dict(sid=sid,source=source,kind=kind,image_id=q["image_id"],photo=photo,card=card,width=width,height=height,
                question=q["query"],zh=zh,grade=grade,style=style,tier=tier,correct=correct,
                route=r["route"],routeCN=ROUTES.get(r["route"],r["route"]),status=status,statusCN=STATUS.get(status,status),
                prediction=prediction,reason=a.get("reason") or r.get("error") or "",
                predIds=ids,rejected=rejected,rawMatch=d.get("raw_object_set_matches"),
                landmarks=refs,goldBoxes=boxes,refTitle=refTitle,refText=refText,reference=ref,
                advice=why(d,r,clashes),stats=stats,final=raw,runInfo=run_info,
                baselineCorrect=d.get("baseline_correct"),grounded=len(a.get("direction_evidence_audit",{}).get("changes",[])),
                reversedEdges=len(clashes),evidence={"direction_conflicts":clashes,"evidence":a.get("evidence",[]),
                "direction_evidence_audit":a.get("direction_evidence_audit"),
                "feedback":a.get("feedback",[]),"checks":a.get("checks",{})},
                nodes=[{k:n[k] for k in ("id","category","bbox","center","attributes") if k in n} for n in g["E"]],
                prompt=tokens("prompt_tokens"),completion=tokens("completion_tokens"),calls=len(calls),
                elapsed=r.get("elapsed_seconds",0),coverage=d.get("all_gold_objects_available"),
                mismatch=d.get("result_type_mismatch",False),fullTokens=plan.get("full_prompt_tokens"),
                originalEdges=len(g["V"]),selectedEdges=selected)


def render(site,data):
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    template=(HERE/"review.html").read_text()
    html=template.replace("__AUDIT_SCRIPT__",(HERE/"review.js").read_text()).replace("__AUDIT_DATA__",payload)
    tmp=site/"index.tmp"
    tmp.write_text(html,encoding="utf-8")
    tmp.replace(site/"index.html")
    save(site/"records.json",data)


def overview(rows,preview=False):
    stats=[]
    for src,title in (("center50","正式标注准确率"),("pilot27","草稿一致率")):
        rr=[r for r in rows if r["source"]==src]
        n=sum(r["correct"] is not None for r in rr)
        k=sum(r["correct"] is True for r in rr)
        stats.append([title,pct(k,n),f"{SOURCES[src]}　{k} / {n}　未评分 {len(rr)-n}"])
    stats.append(["通过图内校验",str(sum(r["status"]=="answered" for r in rows))+" / "+str(len(rows)),"仍需对照标注判断正确性"])
    if preview:stats[0]=["审核页预览","预览","不含参考答案，结果尚未完整"]
    return stats


def build(out=OUT):
    meta,results,ev=score(out)
    site=out/"review"
    site.mkdir(parents=True,exist_ok=True)
    tg_path=THINK/"ThinkGeoBench.json"
    has_think=any(q["source_dataset"]=="thinkgeo" for q in meta["samples"])
    if has_think and sha256(tg_path)!=load(THINK/"manifest.json")["annotation_sha256"]:
        raise ValueError("ThinkGeo source hash differs")
    think=load(tg_path) if has_think else None
    scores={r["sample_id"]:r for r in ev["groups"]["phase1"]["rows"]}
    rows=[one(out,site,q,r,scores.get(q["sample_id"],{}),think) for q,r in zip(meta["samples"],results)]
    assert len(rows)==len({r["sid"] for r in rows})==len(meta["samples"])
    data={"uid":sha256(out/"manifest.json"),"rows":rows,"stats":overview(rows),"rules":list(RULES),
          "execution":meta["execution"],"subset":meta["selection"]!="full"}
    if data["subset"]:
        data["rules"].insert(0,"仅统计本次抽取的回归样本，不代表完整数据集表现。")
    if data["execution"]=="replay_run_001":
        data["rules"].insert(0,"离线回放 run_001 已有响应，没有新模型调用。请求数与 token 数来自历史记录，耗时为本次回放时间。")
        if all(r["tier"]=="gold" for r in rows):
            n=len(rows)
            k=sum(r["baselineCorrect"] is True for r in rows)
            data["stats"][1]=["原流程同题准确率",pct(k,n),f"历史响应　{k} / {n}　未重新推理"]
            data["stats"][0][0]="小样本回放准确率"
    notes=out/"evaluation"/"review_notes.json"
    if notes.exists():
        audit=load(notes)
        if audit["terminal_index_sha256"]!=sha256(out/"evaluation"/"terminal_sha256.json"):
            raise ValueError("Notes refer to a different run")
        for row in rows:
            row["imageNote"]=audit["rows"].get(row["sid"],"")
            if row["imageNote"]:
                row["advice"]="原图复核意见　"+row["imageNote"]+" "+row["advice"]
    checks=out/"evaluation"/"thinkgeo_initial_review.json"
    if checks.exists():
        initial=load(checks)
        if (initial["terminal_index_sha256"]!=sha256(out/"evaluation"/"terminal_sha256.json")
                or initial["source_sha256"]!=sha256(tg_path)
                or set(initial["rows"])!={r["sid"] for r in rows if r["source"]=="thinkgeo"}):
            raise ValueError("Review was prepared for a different set of results or references")
        data["rules"].append(initial["scope"]+initial["method"])
        for row in rows:
            if row["source"]!="thinkgeo": continue
            check=initial["rows"][row["sid"]]
            if check["match"] and row["status"]!="answered":
                raise ValueError("A non-answer cannot be a successful match")
            row.update(initialMatch=check["match"],initialNote=check["note"],
                       goldBoxes=check.get("reference_boxes",[]),
                       grade="初核相符" if check["match"] else "初核未通过",style="wait")
        save(site/"ThinkGeo初核.json",initial)
    render(site,data)
    if has_think:
        save(out/"evaluation"/"thinkgeo_references.json",dict(source=str(tg_path),sha256=sha256(tg_path),
             samples={r["sid"]:r["reference"] for r in rows if r["source"]=="thinkgeo"}))
    print("Review",site/"index.html",data["stats"])
    return data


if __name__=="__main__":
    build()
