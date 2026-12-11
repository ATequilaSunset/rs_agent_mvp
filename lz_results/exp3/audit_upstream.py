"""Offline post-run audit only. Never used by the Planner or perception tools."""
from __future__ import annotations
import copy
import csv
import json
import math
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
DATA = ROOT / "dataset/DIOR_spatial_reasoning_pilot"
RUN = EXP / "upstream"
AUDIT = EXP / "audit"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(DATA))
from rs_agent.categories import canonical_category
from rs_agent.spatial_graph import validate_spatial_graph, axis_difference
from reasoning import Evaluator, expressions

def rows(path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")

def cat(v):
    return canonical_category(v)

def iou(a, b):
    w = max(0., min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0., min(a[3], b[3]) - max(a[1], b[1]))
    ins = w*h
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])-ins
    return ins/union if union else 0.

def one_to_one(refs, preds):
    candidates=[]
    for g in refs:
        if not g.get("bbox"):
            continue
        for p in preds:
            if g["category"] != p["category"]:
                continue
            sources = p.get("provenance",{}).get("measurements",[])
            overlaps = [("graph", iou(g["bbox"],p["bbox"]))] + [(m["tool"],iou(g["bbox"],m["bbox"])) for m in sources]
            method, best=max(overlaps,key=lambda x: x[1])
            if best >= .5:
                candidates.append((best,g["id"],p["id"],method,iou(g["bbox"],p["bbox"])))
    matched_g=set();matched_p=set(); match=[]
    g_by={n["id"]:n for n in refs};p_by={n["id"]:n for n in preds}
    for score, gid, pid, method, graph_iou in sorted(candidates,key=lambda x:(-x[0],x[1],x[2])):
        if gid in matched_g or pid in matched_p:
            continue
        matched_g.add(gid);matched_p.add(pid)
        g,p = g_by[gid],p_by[pid]
        entry={"gt_id":gid,"pred_id":pid,"category":g["category"],"best_bbox_iou":round(score,4),"best_geometry_source":method,
               "graph_bbox_iou":round(graph_iou,4),"center_error_px":round(math.dist(g["center"],p["center"]),2),
               "mask_available":"area_px2" in p.get("attributes",{}),"axis_status":p.get("attributes",{}).get("axis_status")}
        if g.get("axis_orientation_usable") and p.get("attributes",{}).get("axis_status")=="valid":
            entry["long_axis_error_deg"]=round(axis_difference(g["axis_orientation_deg"],p["attributes"]["axis_orientation_deg"]),3)
        match.append(entry)
    missing=[n["id"] for n in refs if n.get("bbox") and n["id"] not in matched_g]
    extra=[n["id"] for n in preds if n["id"] not in matched_p and n["category"] in {g["category"] for g in refs if g.get("bbox")}]
    return match,missing,extra

def load_masks(preds):
    masks={};errors=[]
    for p in preds:
        attrs=p["attributes"]
        if "mask_path" not in attrs:
            continue
        try:
            with np.load(attrs["mask_path"],allow_pickle=False) as f:
                m=f["mask"]
            if m.shape!=(800,800) or not np.all((m==0)|(m==1)) or int(np.count_nonzero(m))!=attrs["area_px2"]:
                raise ValueError("mask shape/value/area inconsistent")
            masks[p["id"]]=m.astype(bool)
        except Exception as e:
            errors.append(f"{p['id']}: {type(e).__name__}: {e}")
    return masks,errors

def evaluate_graph(plan, preds, masks):
    transformed=[];native=[]
    for i,p in enumerate(preds,1):
        attrs=p["attributes"]
        n={"id":p["id"],"category":p["category"],"bbox":p["bbox"],"center":p["center"],
           "orientation_status":"source_matched" if attrs.get("axis_status")=="valid" else "unavailable"}
        for key in ("axis_orientation_deg","axis_aspect_ratio"):
            if key in attrs:n[key]=attrs[key]
        transformed.append(n)
        if attrs.get("axis_status")=="valid":
            native.append({**n,"source_obb_index_1based":i})
    expr=copy.deepcopy(plan["expression"])
    for item in expressions(expr):
        if "category" in item: item["category"]=cat(item["category"])
        if "comparison_category" in item: item["comparison_category"]=cat(item["comparison_category"])
    ev=Evaluator({"objects":transformed,"supplemental_regions":[],"native_obb_objects":native},masks)
    try:
        result=ev.evaluate(expr)
        return {"status":"computable_under_pilot_margins","result":result,"trace":ev.trace}
    except Exception as e:
        return {"status":"insufficient_or_unstable","reason":f"{type(e).__name__}: {e}","trace":ev.trace}

def compare_draft(pred, gold):
    if gold is None:
        return {"status":"no_final_reference"}
    if pred["status"]!="computable_under_pilot_margins":
        return {"status":"not_computable"}
    result=pred["result"]; expect=gold["answer"]
    if "bboxes" in expect:
        a,b=result.get("bboxes",[]),expect["bboxes"]
        if len(a)!=len(b): return {"status":"different","reason":"target count differs","pred_count":len(a),"draft_count":len(b)}
        # localization answer order only matters if the question requests ordered output
        from itertools import permutations
        overlaps=[iou(x,y) for x,y in zip(a,b)]
        if ordered[gold["sample_id"]]:
            best=overlaps
        else:
            best=max(([iou(x,y) for x,y in zip(a,perm)] for perm in permutations(b)),key=lambda z:sum(z),default=[])
        return {"status":"consistent" if best and min(best)>=.5 else "different","matched_bbox_ious":[round(x,4) for x in best]}
    if "distance_px" in expect:
        err=abs(result.get("distance_px",1e9)-expect["distance_px"])
        return {"status":"approx_consistent" if err<=max(10,.05*expect["distance_px"]) else "different","abs_error_px":round(err,2)}
    return {"status":"consistent" if result==expect else "different","predicted":result,"draft":expect}

COLORS = [(30,210,255),(255,125,40),(95,230,100),(255,90,200),(255,230,50),(180,120,255)]
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
SMALL = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
QUESTION_FONT = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 30, index=2)
SHORT={"expressway-service-area":"service","groundtrackfield":"track","baseballfield":"baseball",
       "basketballcourt":"basket","tenniscourt":"tennis","storagetank":"tank","river_corridor":"river","windmill":"windmill"}

def render(image_path, refs, preds, cats, masks, review, gt_union=None):
    im=Image.open(image_path).convert("RGB")
    ref=im.copy(); pr=im.copy()
    colors={c:COLORS[i%len(COLORS)] for i,c in enumerate(sorted(cats))}
    d=ImageDraw.Draw(ref)
    for n in refs:
        if not n.get("bbox"): continue
        box=n["bbox"]; color=colors.get(n["category"],(220,220,220))
        d.rectangle(box,outline=color,width=2)
        if n.get("obb_corners"):
            pts=[tuple(p) for p in n["obb_corners"]]
            d.line(pts+pts[:1],fill=color,width=1)
        d.text((box[0],max(0,box[1]-13)),n["id"]+" "+SHORT.get(n["category"],n["category"]),font=SMALL,fill=color,stroke_width=1,stroke_fill=(0,0,0))
    # reference union shown separately from official XML; never treated as instance truth.
    if gt_union is not None:
        rgb=np.asarray(ref).copy()
        rgb[gt_union]=(rgb[gt_union].astype(float)*.8+np.array([255,255,255])*.2).astype("uint8")
        ref=Image.fromarray(rgb)
    pred_rgb=np.asarray(pr).copy()
    for p in preds:
        if p["id"] in masks and p["category"] in cats:
            m=masks[p["id"]];color=np.array(colors[p["category"]])
            pred_rgb[m]=(pred_rgb[m].astype(float)*.66+color*.34).astype("uint8")
    pr=Image.fromarray(pred_rgb)
    d=ImageDraw.Draw(pr)
    for p in preds:
        if p["category"] not in cats:continue
        box=p["bbox"]; color=colors[p["category"]];attrs=p["attributes"]
        d.rectangle(box,outline=color,width=2)
        if "obb_corners" in attrs:
            pts=[tuple(x) for x in attrs["obb_corners"]]
            d.line(pts+pts[:1],fill=color,width=2)
        source="".join({"hbb_detect":"H","obb_detect":"O","segment_objects":"S"}.get(m["tool"],"?") for m in p.get("provenance",{}).get("measurements",[]))
        text=p["id"]+" "+SHORT.get(p["category"],p["category"])+" "+source
        if "area_px2" in attrs:text+=f" {attrs['area_px2']}px"
        if attrs.get("axis_status")=="valid":text+=f" {attrs['axis_orientation_deg']:.0f}deg"
        d.text((box[0],max(0,box[1]-13)),text,font=SMALL,fill=color,stroke_width=1,stroke_fill=(0,0,0))
    out=Image.new("RGB",(1600,846),(22,28,36))
    out.paste(ref,(0,46));out.paste(pr,(800,46))
    d=ImageDraw.Draw(out)
    d.text((8,4),review["task_id"]+" / "+review["image_id"]+"   XML boxes / reference union (if available)",fill=(255,255,255),font=FONT)
    d.text((808,4),"PRED GRAPH: "+review["execution_status"]+"   "+",".join(review["tools"]),fill=(255,255,255),font=FONT)
    d.text((8,24),"categories: "+", ".join(sorted(cats)),fill=(200,220,235),font=SMALL)
    d.text((808,24),f"nodes: {review['graph_nodes']}  relevant: {review['relevant_graph_nodes']}  unmatched XML: {len(review['unmatched_reference_ids'])}",fill=(200,220,235),font=SMALL)
    # Add the actual experiment question above both panels without rescaling either image.
    lines, line = [], ""
    for ch in "Question: " + review["question"]:
        if ch == "\n":
            lines.append(line)
            line = ""
        elif line and d.textlength(line + ch, font=QUESTION_FONT) > out.width - 36:
            lines.append(line)
            line = ch
        else:
            line += ch
    if line:
        lines.append(line)
    header_height = ((24 + 40 * len(lines) + 15) // 16) * 16
    titled = Image.new("RGB", (out.width, out.height + header_height), (22, 28, 36))
    titled.paste(out, (0, header_height))
    header = ImageDraw.Draw(titled)
    for i, line in enumerate(lines):
        header.text((18, 12 + 40*i), line, font=QUESTION_FONT, fill=(245, 249, 255), anchor="lt")
    header.line((0, header_height - 1, out.width, header_height - 1), fill=(77, 99, 125), width=1)
    titled.save(AUDIT/"visuals"/(review["task_id"]+".jpg"),quality=92)

if __name__=="__main__":
    AUDIT.mkdir(exist_ok=True);(AUDIT/"visuals").mkdir(exist_ok=True)
    selected={r["sample_id"]:r["question"] for r in rows(EXP/"runtime_inputs/inputs.jsonl")}
    questions={r["sample_id"]:{**r,"question":selected[r["sample_id"]]} for r in rows(DATA/"questions_modified.jsonl") if r["sample_id"] in selected}
    plans={r["sample_id"]:r for r in rows(DATA/"private_plan.jsonl")}
    drafts={r["sample_id"]:r for r in rows(DATA/"ground_truth_draft.jsonl")}
    ordered={k:v.get("answer_kind")=="ordered_bboxes" for k,v in questions.items()}
    records={r["id"]:r for r in rows(RUN/"graph.jsonl")}
    statuses={r["sample_id"]:r for r in rows(RUN/"sample_status.jsonl")}
    validators=json.loads((RUN/"validation.json").read_text()) if (RUN/"validation.json").exists() else {}
    audit=[]
    for sid,q in questions.items():
        if sid not in records or sid not in statuses:continue
        plan=plans[sid]
        task=q["task_id"];iid=q["image_id"]
        scene=json.loads((DATA/"samples"/iid/"objects.json").read_text())
        refs=[{**n,"category":cat(n["category"])} for n in scene["objects"]+scene["supplemental_regions"]]
        cats={cat(e["category"]) for e in expressions(plan["expression"]) if "category" in e}
        cats|={cat(e["comparison_category"]) for e in expressions(plan["expression"]) if "comparison_category" in e}
        refs=[n for n in refs if n["category"] in cats]
        g=json.loads(records[sid]["messages"][1]["content"])["TEXT"];status=statuses[sid]
        preds=[n for n in g["E"] if n["category"] in cats]
        graph_error=None
        try:validate_spatial_graph(g,800,800)
        except Exception as e:graph_error=str(e)
        match,missing,extra=one_to_one(refs,preds)
        masks,mask_errors=load_masks(preds)
        mask_ids=set(plan.get("required_mask_ids",[]))
        required_mask_cats={n["category"] for n in refs if n["id"] in mask_ids}
        mask_union=None;union_metrics=None
        gt_file=DATA/"samples"/iid/"mask_gt.png"
        if mask_ids and gt_file.exists():
            mask_union=np.asarray(Image.open(gt_file).convert("L"))>=128
            pred_union=np.zeros_like(mask_union)
            for p in preds:
                if p["category"] in required_mask_cats and p["id"] in masks:
                    pred_union|=masks[p["id"]]
            ins=int(np.count_nonzero(mask_union&pred_union))
            gt_n=int(mask_union.sum());pred_n=int(pred_union.sum())
            union_metrics={"reference_type":"approximate merged preview, not independent instance truth",
                           "gt_foreground":gt_n,"pred_foreground":pred_n,"intersection":ins,
                           "union_iou":round(ins/(gt_n+pred_n-ins),4) if gt_n+pred_n-ins else None,
                           "precision":round(ins/pred_n,4) if pred_n else None,
                           "recall":round(ins/gt_n,4) if gt_n else None,
                           "compared_categories":sorted(required_mask_cats)}
        ev=evaluate_graph(plan,preds,masks)
        has_mask_by_gt={m["gt_id"]: m["mask_available"] for m in match}
        missing_mask_ids=sorted(x for x in mask_ids if not has_mask_by_gt.get(x,False) and x not in {n["id"] for n in refs if not n.get("bbox")})
        region_review=[]
        for n in refs:
            if not n.get("bbox"):
                region_review.append({"gt_id":n["id"],"category":n["category"],
                                      "predicted_masks":[p["id"] for p in preds if p["category"]==n["category"] and p["id"] in masks],
                                      "geometry_reference":"not independently annotated"})
        missing_cats=sorted(cats-{p["category"] for p in preds})
        rec={"task_id":task,"sample_id":sid,"image_id":iid,"question":q["question"],"branches":q["branches"],
             "execution_status":status["execution_status"],"error":status.get("error"),"tools":status["tool_calls"],
             "graph_nodes":len(g["E"]),"graph_edges":len(g["V"]),"relevant_graph_nodes":len(preds),
             "graph_structure_valid":graph_error is None,"graph_structure_error":graph_error,
             "run_validation_errors":[e for e in validators.get("errors",[]) if e.startswith(sid+":")],
             "reference_counts":dict(Counter(n["category"] for n in refs)),
             "prediction_counts":dict(Counter(n["category"] for n in preds)),
             "missing_categories":missing_cats,"matches":match,"unmatched_reference_ids":missing,
             "unmatched_prediction_ids":extra,"required_mask_ids":sorted(mask_ids),
             "matched_without_mask_ids":missing_mask_ids,"mask_errors":mask_errors,
             "reference_union_metrics":union_metrics,"supplemental_region_review":region_review,
             "offline_geometry_diagnostic":ev,"draft_comparison":compare_draft(ev,drafts.get(sid)),
             "review_visual":f"visuals/{task}.jpg"}
        audit.append(rec)
        render(DATA/"samples"/iid/"original.jpg",refs,preds,cats,masks,rec,mask_union)
    (AUDIT/"audit.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False,allow_nan=False)+"\n" for r in audit))
    columns=["task_id","image_id","execution_status","tools","graph_nodes","graph_edges","graph_structure_valid","reference_counts","prediction_counts",
             "missing_categories","unmatched_reference_ids","unmatched_prediction_ids","matched_without_mask_ids","offline_geometry_diagnostic","draft_comparison","reference_union_metrics","error","review_visual"]
    with (AUDIT/"audit.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
        for r in audit:
            record={k:r.get(k) for k in columns}
            record["offline_geometry_diagnostic"]=r["offline_geometry_diagnostic"].get("status")+": "+str(r["offline_geometry_diagnostic"].get("result",r["offline_geometry_diagnostic"].get("reason")))
            record["draft_comparison"]=r["draft_comparison"]["status"]
            for k,v in record.items():
                if isinstance(v,(list,dict)):record[k]=json.dumps(v,ensure_ascii=False)
            writer.writerow(record)
    dump(AUDIT/"summary.json",{"audited_count":len(audit),"expected_count":len(questions),
                               "execution":dict(Counter(r["execution_status"] for r in audit)),
                               "draft_comparison":dict(Counter(r["draft_comparison"]["status"] for r in audit)),
                               "offline_geometry":dict(Counter(r["offline_geometry_diagnostic"]["status"] for r in audit)),
                               "warning":"Only post-run diagnostics; XML/draft answers and approximate union masks are not certified final truth. No downstream LLM invoked."})
    print((AUDIT/"summary.json").read_text())
