"""Offline evaluation. Verify completeness and replay evidence checks before opening labels."""
import json
from collections import Counter
from pathlib import Path
from run import (ARCHIVE, FIXED, OUT, ROOT, load, public_inputs, read_record, read_rows, save, sha256)
from rs_agent.downstream import run_query
from wrj_scripts.landmark_pipeline import decode_answer
from wrj_scripts.exp8_benchmark_scoring import (score_benchmark_after_all, _category, _perfect_match, iou,
                                              match_center_objects)

THINK = Path("/data/lz/Bench/ThinkGeo/RGB_non_disaster")
FIELDS = ("status", "answer_type", "target_ids", "object_ids", "value", "relation", "unit",
          "raw_answer", "evidence", "reference_ids", "calculation", "direction_evidence_audit")


def locked_outputs(out):
    meta = load(out / "manifest.json")
    rows = meta["samples"]
    expected = [q["sample_id"] for q in rows]
    final = sorted((out / "samples").glob("*/terminal.json"))
    if not expected or len(set(expected)) != len(expected) or sorted(expected) != [p.parent.name for p in final]:
        raise RuntimeError(f"Refuse to open references before completion: {len(final)}/{len(expected)}")
    for name, digest in meta["source_hashes"].items():
        if sha256(ROOT/name) != digest:
            raise ValueError("Source drift: " + name)
    selected = meta["selection"]
    tasks=public_inputs(None if selected == "full" else selected)
    if [q for q,_ in tasks]!=rows:
        raise ValueError("Manifest does not match frozen questions")
    results=[]
    for q,record in tasks:
        sid=q["sample_id"]
        folder=out/"samples"/sid
        result=load(folder/"terminal.json")
        if result["sample_id"] != sid or load(out/"inputs"/(sid+".json")) != record:
            raise ValueError("Mismatch for "+sid)
        payload=read_record(record)
        graph=payload["TEXT"]
        attempts=result["actual_completion_attempts"]
        if meta["execution"] == "replay_run_001":
            archived = ARCHIVE/"samples"/sid
            for name in ("request.json", "response.json"):
                paths = sorted(archived.glob("0*_*/"+name))
                if len(paths) != len(attempts) or any(load(p) != load(folder/p.relative_to(archived)) for p in paths):
                    raise ValueError("Replay does not match archive: "+sid)
        if any(a["status"]=="request_started" for a in attempts):
            raise ValueError("Unfinished request for "+sid)
        if result["status"] in ("pipeline_error","generation_error","api_error","configuration_error"):
            raise ValueError("Inspect infrastructure before scoring "+sid)
        if result.get("answer") is not None:
            if q["source_dataset"]=="thinkgeo":
                response=load(folder/"response.json")
                request=load(folder/"request.json")
                if json.loads(request["messages"][1]["content"]) != payload:
                    raise ValueError("Full graph payload differs: "+sid)
                verify=run_query(q["query"],graph,response=response,replay=True)["answer"]
            else:
                step=load(folder/"result.json")["steps"][-1]
                data=json.loads(step["messages"][1]["content"])
                visible=load(folder/"TEXT_star.json") if (folder/"TEXT_star.json").exists() else graph
                if data["query"]!=q["query"] or data["TEXT"]!=visible or any(
                    visible[k]!=graph[k] for k in graph if k!="V"):
                    raise ValueError("Projection mismatch: "+sid)
                full_edges=iter(graph["V"])
                if not all(edge in full_edges for edge in visible["V"]):
                    raise ValueError("Projection changed edge dictionary or order: "+sid)
                response=load(folder/(f"{len(attempts):02d}_answer")/"response.json")
                if response != step["response"]:
                    raise ValueError("Saved response mismatch: "+sid)
                verify=decode_answer(response,q["query"],visible)
            if verify["status"] != result["status"] or any(verify.get(key)!=result["answer"].get(key) for key in FIELDS):
                raise ValueError("Replay differs: "+sid)
        elif result["status"]=="answered":
            raise ValueError("Absent validated output: "+sid)
        for a in attempts:
            usage=a.get("usage") or {}
            if usage.get("prompt_tokens",0)+usage.get("completion_tokens",0)>meta["model_config"]["max_model_len"]:
                raise ValueError("Generation outside context: "+sid)
        results.append(result)
    return meta, results


def normalized(q,r):
    """Map only validated answers to the existing offline metric, never infer from prose."""
    a=r.get("answer") or {}
    if r["status"]!="answered" or a.get("status")!="answered":
        return None
    kind=q["answer_kind"]
    t=a.get("answer_type")
    ids=a.get("target_ids")
    if t=="objects" and isinstance(ids,list):
        if kind in {"bboxes","ordered_bboxes"}:
            return ids
        if kind=="count":
            return len(ids)
    if kind=="boolean" and t=="boolean" and type(a.get("value")) is bool:
        return a["value"]
    if t=="number" and a["unit"]=="pixel^2":
        op=a["calculation"]["operation"]
        if (kind,op) in {("area_difference_px2","subtract"),("area_px2","intersection")}:
            return a["value"]
    return None


def compatible_row(q,r):
    v=normalized(q,r)
    if v is not None:
        status="completed"
    elif r["status"]=="answered":
        status="invalid_answer_response"
    elif r["status"] in {"context_overflow","deferred_ambiguous","deferred_no_landmark","invalid_landmark_response"}:
        status=r["status"]
    elif r["status"] in {"needs_evidence","excluded_ambiguous_axis","abstained"}:
        status="completed_null"
    else:
        status="invalid_answer_response"
    return dict(sample_id=q["sample_id"],image_id=q["image_id"],answer_kind=q["answer_kind"],
                status=status,answer=v,actual_completion_attempts=r["actual_completion_attempts"])


def reachable(gold,graph,threshold):
    """Diagnostic upper bound on supplying the gold objects from fixed nodes, post-run only."""
    if gold is None:
        return None
    matches=[[j for j,node in enumerate(graph["E"])
              if _category(node["category"])==_category(g["category"]) and iou(node["bbox"],g["bbox"])>=threshold]
             for g in gold]
    return _perfect_match(matches,len(gold))


def raw_objects(a,graph):
    """Diagnostic only. Never rescue a rejected answer in the scored output."""
    ids=a.get("raw_target_ids")
    nodes={x["id"]:x for x in graph["E"]}
    if (a.get("answer_type")=="objects" and a.get("strict_json_valid") and a.get("finish_reason")=="stop"
            and isinstance(ids,list) and all(isinstance(k,str) and k in nodes for k in ids)
            and len(set(ids))==len(ids)):
        return [nodes[k] for k in ids]
    return None


def score_dior(meta,results):
    qs=[q for q in meta["samples"] if q["source_dataset"]!="thinkgeo"]
    if not qs:
        return {"groups":{"phase1":{"rows":[], "by_source":{}}}}
    graphs={g["image_id"]:g for g in read_rows(FIXED/"graphs.jsonl")}
    by_sid={r["sample_id"]:r for r in results}
    batch=[compatible_row(q,by_sid[q["sample_id"]]) for q in qs]
    raw=score_benchmark_after_all(qs,graphs,{"phase1":batch},meta["thresholds"])
    if meta.get("execution") == "replay_run_001":
        archived=[compatible_row(q,load(ARCHIVE/"samples"/q["sample_id"]/"terminal.json")) for q in qs]
        baseline=score_benchmark_after_all(qs,graphs,{"baseline":archived},meta["thresholds"])
        for current,old in zip(raw["groups"]["phase1"]["rows"],baseline["groups"]["baseline"]["rows"]):
            current["baseline_correct"]=old["correct"]
    for row in raw["groups"]["phase1"]["rows"]:
        r=by_sid[row["sample_id"]]
        row["native_status"]=r["status"]
        row["result_type_mismatch"]=r["status"]=="answered" and row["prediction"] is None
        row["all_gold_objects_available"]=reachable(row.get("gold_objects"),graphs[row["image_id"]]["TEXT"],
                                                   meta["thresholds"]["bbox_iou_threshold"])
        if row.get("gold_objects") is not None:
            raw_nodes=raw_objects(r.get("answer") or {},graphs[row["image_id"]]["TEXT"])
            row["raw_object_set_matches"]=raw_nodes is not None and match_center_objects(
                raw_nodes,row["gold_objects"],meta["thresholds"]["bbox_iou_threshold"])
            if row["correct"] and not row["raw_object_set_matches"]:
                raise ValueError("Validated prediction does not match raw IDs")
        if row["correct"] and row["all_gold_objects_available"] is False:
            raise ValueError("Inconsistent matching bound")
    return raw


def summarize(rows):
    valid=[r for r in rows if r["correct"] is not None]
    n=len(valid)
    k=sum(r["correct"] is True for r in valid)
    return {"total":len(rows), "scored":n, "correct":k, "accuracy":k/n if n else None,
            "unscored":len(rows)-n,"status_counts":dict(Counter(r["native_status"] for r in rows)),
            "type_mismatches":sum(r.get("result_type_mismatch",False) for r in rows)}


def score(out=OUT):
    meta,results=locked_outputs(out)
    evaluation=score_dior(meta,results)
    save(out/"evaluation"/"dior.json",evaluation)
    save(out/"evaluation"/"terminal_sha256.json",{r["sample_id"]:sha256(out/"samples"/r["sample_id"]/"terminal.json") for r in results})
    print("Scored after all selected tasks finished:",evaluation["groups"]["phase1"]["by_source"])
    return meta,results,evaluation


if __name__=="__main__":
    score()
