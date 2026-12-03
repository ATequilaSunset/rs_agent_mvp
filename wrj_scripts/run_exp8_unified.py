#!/usr/bin/env python3
"""Run the three Exp8 conditions on identical frozen image-level Spatial_v2 graphs.

`--preview-existing --dry-run` is a deliberately nonformal structural check of
existing query-dependent graphs. Formal inference requires a complete, hashed
three-source dataset version; this runner never invokes upstream tools.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import itertools
import json
from pathlib import Path
import re
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"src"))
from rs_agent.spatial_graph import validate_spatial_graph
from wrj_scripts.exp8_runtime import load_token_counter, message_fingerprint, read_rows, save, sha256, now
from wrj_scripts.spatial_adaptive_pipeline import CONDITIONS, prepare_spatial_plan, step2_messages, run_spatial_pipeline
from wrj_scripts.exp8_benchmark_scoring import score_benchmark_after_all, match_boxes

EXPERIMENT=ROOT/"wrj_experiments/exp8_unified_spatial/experiment.json"
COMMON=ROOT/"wrj_experiments/exp8_unified_spatial/model_config.json"
DATA=ROOT/"dataset/DIOR_unified_spatial/benchmark_77"
RESULTS=ROOT/"wrj_results/exp8_unified_spatial"
TOOL_SET={"hbb_detect","obb_detect","segment_objects"}


def read(path):return json.loads(Path(path).read_text(encoding="utf-8"))


def index(rows, key):
    result={}
    for row in rows:
        val=row[key]
        if not isinstance(val,str) or not val or val in result:raise ValueError(f"Invalid/duplicate {key}: {val!r}")
        result[val]=row
    return result


def load_frozen_dataset(version):
    path=DATA/"versions"/version
    if not (path/"manifest.json").exists():
        raise FileNotFoundError(f"Frozen unified graph version missing: {path}; collect and build it first")
    manifest=read(path/"manifest.json")
    if manifest.get("status")!="frozen" or manifest.get("version_id")!=version:
        raise ValueError("Dataset must be a completed frozen version")
    for file,key in [("graphs.jsonl","graphs_sha256"),("queries.jsonl","queries_sha256"),("images.jsonl","images_sha256"),("collection_manifest.json","collection_manifest_sha256")]:
        if sha256(path/file)!=manifest.get(key):raise ValueError(f"Frozen dataset hash mismatch: {file}")
    graphs=index(read_rows(path/"graphs.jsonl"),"image_id")
    images=index(read_rows(path/"images.jsonl"),"image_id")
    queries=list(index(read_rows(path/"queries.jsonl"),"sample_id").values())
    if len(graphs)!=manifest.get("graph_count") or len(queries)!=manifest.get("query_count") or set(graphs)!=set(images):
        raise ValueError("Frozen dataset count/coverage mismatch")
    if (len(graphs)!=55 or len(queries)!=77 or {q["image_id"] for q in queries}!=set(graphs)
            or Counter(q.get("source_dataset") for q in queries)!={"center50":50,"pilot27":27}):
        raise ValueError("Expected frozen Center50 + latest Pilot27 (77 queries, 55 unique images)")
    for row in graphs.values():
        graph=row["TEXT"];validate_spatial_graph(graph)
        if set(graph["metadata"].get("measurement_sources",[]))!=TOOL_SET:
            raise ValueError(f"Incomplete three-source graph: {row['image_id']}")
    return queries,graphs,{"kind":"frozen_three_tool_dataset","version_id":version,"manifest_sha256":sha256(path/"manifest.json"),"path":str(path)}


def preview_dataset():
    """Choose ONE historical graph per image for offline structural debugging.

    Never merge those records or label them a complete all-tool dataset. Public
    latest question snapshot is used even when the old graph's question differs.
    """
    queries=read_rows(DATA/"queries.jsonl")
    q_by_id=index(queries,"sample_id")
    choices={};provenance={}
    for run in ("exp1","exp2","exp2/refinement_01","exp3","exp4"):
        file=ROOT/"lz_results"/run/"upstream/graph.jsonl"
        if not file.exists():continue
        for row in read_rows(file):
            if row.get("id") not in q_by_id:continue
            image=q_by_id[row["id"]]["image_id"]
            graph=json.loads(row["messages"][1]["content"])["TEXT"]
            try:validate_spatial_graph(graph)
            except (ValueError,TypeError,KeyError):continue
            rank=(len(graph["metadata"].get("measurement_sources",[])),len(graph["E"]),len(graph["V"]))
            if image not in choices or rank>choices[image][0]:
                choices[image]=(rank,graph)
                provenance[image]={"path":str(file),"source_sample_id":row["id"],"graph_sha256":message_fingerprint([{"graph":graph}]),"measurement_sources":graph["metadata"].get("measurement_sources",[])}
    covered=[q for q in queries if q["image_id"] in choices]
    skipped=[q for q in queries if q["image_id"] not in choices]
    if not covered:raise ValueError("No genuine historical Spatial_v2 preview graphs available")
    return covered,{i:{"image_id":i,"TEXT":g} for i,(_,g) in choices.items()}, {"kind":"nonformal_existing_graph_preview","note":"Partial historical graph coverage only; not all-three frozen data and no real inference permitted. Missing images not replaced with annotation/legacy graphs.","selected_provenance":provenance,
           "benchmark_total_queries":len(queries),"benchmark_unique_images":len({q["image_id"] for q in queries}),"covered_queries_by_source":dict(Counter(q["source_dataset"] for q in covered)),"uncovered_query_ids":[q["sample_id"] for q in skipped],"preview_images":len(choices)}


def structural_preview(query,graph,plan,condition,counter,options):
    if plan["status"]!="ready" or plan["route"]=="direct":return None
    roles=[r["role_id"] for r in plan["task"]["roles"]]
    ids=[n["id"] for n in graph["E"]]
    space=len(ids)**len(roles)
    cap=256
    if not space or space>cap:
        return {"status":"unknown_assignment_cap","hypothetical_assignments":space,"cap":cap}
    counts=[];edges=[];compression=Counter();failures=[]
    for assignment in itertools.product(ids,repeat=len(roles)):
        try:
            msgs,view,audit=step2_messages(query,graph,dict(zip(roles,assignment)),plan["task"],condition,token_counter=counter)
            counts.append(counter(msgs));edges.append(len(view["V"]));compression[str(audit.get("transport",{}).get("status"))]+=1
        except (ValueError,TypeError,KeyError) as exc:
            failures.append(type(exc).__name__+": "+str(exc))
    return {"status":"enumerated" if not failures else "partial_domain","hypothetical_assignments":space,"checked":len(counts),"errors":dict(Counter(failures)),
            "selected_edges_range":[min(edges),max(edges)] if edges else None,
            "second_prompt_tokens_range":[min(counts),max(counts)] if counts else None,
            "second_context_overflows":sum(n+options["answer_max_tokens"]>options["max_model_len"] for n in counts),"transport_status_counts":dict(compression)}


def execute(query,graph,condition,plan,folder,common,counter,options,client):
    folder.mkdir(parents=True,exist_ok=False)
    save(folder/"input_record.json",{"query":query,"TEXT":graph}); save(folder/"plan.json",plan)
    attempts=[]
    def complete(messages,budget,stage):
        want=["answer"] if plan["route"]=="direct" else ["landmark","answer"]
        if len(attempts)>=len(want) or want[len(attempts)]!=stage:raise ValueError("Unexpected or repeated stage")
        if not attempts and message_fingerprint(messages)!=message_fingerprint(plan["messages"]):raise ValueError("First request changed")
        sf=folder/f"{len(attempts)+1:02d}_{stage}"
        request={"model":common["model"],"messages":messages,"temperature":common["temperature"],"top_p":common["top_p"],"seed":common["seed"],"max_tokens":budget,
                 "extra_body":{"top_k":20,"min_p":0,"chat_template_kwargs":{"enable_thinking":common["thinking"]}}}
        save(sf/"request.json",request)
        row={"stage":stage,"status":"request_started","request_sha256":sha256(sf/"request.json"),"messages_sha256":message_fingerprint(messages),"prompt_tokens_local":counter(messages),"started_at_utc":now()}
        attempts.append(row);save(sf/"attempt.json",row);t=time.monotonic()
        try:
            response=client.chat.completions.create(**request).model_dump(mode="json")
            save(sf/"response.json",response);row.update(status="completed",usage=response.get("usage"),finish_reason=response["choices"][0].get("finish_reason") if response.get("choices") else None)
            return response
        except Exception as exc:
            row.update(status="api_error",error=f"{type(exc).__name__}: {exc}");raise
        finally:
            row.update(elapsed_seconds=round(time.monotonic()-t,3),finished_at_utc=now());save(sf/"attempt.json",row)
    try:result=run_spatial_pipeline(query,graph,condition,complete,token_counter=counter,**options)
    except Exception as exc:
        result={"sample_id":query["sample_id"],"image_id":query["image_id"],"answer_kind":query["answer_kind"],"condition":condition,"route":plan["route"],"status":"pipeline_error","answer":None,"error":f"{type(exc).__name__}: {exc}"}
    result["actual_completion_attempts"]=attempts
    result["source_dataset"]=query["source_dataset"]
    save(folder/"result.json",result)
    if result.get("TEXT_star") is not None:save(folder/"TEXT_star.json",result["TEXT_star"])
    if result.get("projection_audit") is not None:save(folder/"projection_audit.json",result["projection_audit"])
    return result


def summary_live(results):
    attempts=[a for r in results for a in r["actual_completion_attempts"]]
    usage={"requests":len(attempts),"api_seconds":round(sum(a["elapsed_seconds"] for a in attempts),3),"finish_reasons":dict(Counter(str(a.get("finish_reason")) for a in attempts))}
    for key in ("prompt_tokens","completion_tokens","total_tokens"):
        measured=[a["usage"][key] for a in attempts if isinstance(a.get("usage"),dict) and type(a["usage"].get(key)) is int]
        usage[key]=sum(measured) if measured else None;usage[key+"_coverage"]=len(measured)
    return {"terminal_samples":len(results),"routes":dict(Counter(r["route"] for r in results)),"statuses":dict(Counter(r["status"] for r in results)),"usage":usage}


def bbox_match(pred,gold,ordered,threshold):
    return match_boxes(pred,gold,ordered=ordered,threshold=threshold)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--version-id");p.add_argument("--preview-existing",action="store_true");p.add_argument("--dry-run",action="store_true");p.add_argument("--run-id",required=True);p.add_argument("--condition",choices=CONDITIONS,action="append");p.add_argument("--limit",type=int)
    args=p.parse_args(argv)
    valid=lambda x: isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",x)
    if not valid(args.run_id) or (args.version_id is not None and not valid(args.version_id)):p.error("Invalid version/run ID")
    if bool(args.version_id)==args.preview_existing or (args.preview_existing and not args.dry_run):p.error("Choose frozen --version-id or offline --preview-existing --dry-run")
    if args.limit is not None and args.limit<1:p.error("Positive limit required")
    try:queries,graphs,source=preview_dataset() if args.preview_existing else load_frozen_dataset(args.version_id)
    except (ValueError,FileNotFoundError,KeyError) as exc:print(str(exc),file=sys.stderr);return 2
    if args.limit is not None:queries=queries[:args.limit]
    conditions=list(dict.fromkeys(args.condition or CONDITIONS));exp=read(EXPERIMENT);common=read(COMMON)
    options={**exp["inference_options"],"max_model_len":common["max_model_len"],"answer_max_tokens":common["answer_max_tokens"]}
    out=RESULTS/args.run_id;out.mkdir(parents=True,exist_ok=False)
    code=[Path(__file__),ROOT/"wrj_scripts/exp8_runtime.py",ROOT/"wrj_scripts/exp8_benchmark_scoring.py",ROOT/"wrj_scripts/spatial_adaptive_pipeline.py",ROOT/"wrj_scripts/spatial_query_roles.py",ROOT/"wrj_scripts/spatial_subgraph_projection.py",ROOT/"wrj_scripts/landmark_roles_query.py",ROOT/"src/rs_agent/query_graph.py",ROOT/"src/rs_agent/spatial_graph.py",ROOT/"src/rs_agent/spatial_downstream.py",EXPERIMENT,COMMON]
    save(out/"config.json",{"run_id":args.run_id,"source":source,"conditions":conditions,"samples":len(queries),"options":options,"common":common,"experiment":exp,"dry_run":args.dry_run,"code_hashes":{str(x.relative_to(ROOT)):sha256(x) for x in code}})
    summary={"status":"initializing","dry_run":args.dry_run,"model_inference_performed":False,"gold_read":False,"source_kind":source["kind"],
             "benchmark_questions":77,"benchmark_images":55,"selected_questions":len(queries),"selected_questions_by_source":dict(Counter(q["source_dataset"] for q in queries)),
             "selected_images":len({q["image_id"] for q in queries})}
    try:
        counter=load_token_counter(Path(common["tokenizer_path"]),common["thinking"])
        plans={};summary["conditions"]={}
        for condition in conditions:
            rows=[]
            for q in queries:
                graph=graphs[q["image_id"]]["TEXT"]
                row=prepare_spatial_plan(q,graph,condition,token_counter=counter,**options)
                row["source_dataset"]=q["source_dataset"]
                if args.dry_run:row["hypothetical_step2"]=structural_preview(q,graph,row,condition,counter,options)
                rows.append(row)
            plans[condition]=rows
            ready=[r for r in rows if r["status"]=="ready"]
            summary["conditions"][condition]={"samples":len(rows),"routes":dict(Counter(r["route"] for r in rows)),"plan_statuses":dict(Counter(r["status"] for r in rows)),"planned_success_path_calls":sum(1 if r["route"]=="direct" else 2 for r in ready),"first_prompt_tokens":sum(r["first_prompt_tokens"] for r in ready),"hypothetical_step2_overflows":sum((r.get("hypothetical_step2") or {}).get("second_context_overflows",0) for r in rows)}
            summary["conditions"][condition]["routes_by_source"]={src:dict(Counter(r["route"] for r in rows if r["source_dataset"]==src)) for src in sorted({r["source_dataset"] for r in rows})}
        save(out/"plan.json",plans)
        if args.dry_run:summary["status"]="dry_run_completed"
        else:
            from openai import OpenAI
            client=OpenAI(base_url=common["base_url"],api_key="EMPTY",timeout=common["timeout"],max_retries=0)
            models=client.models.list().model_dump(mode="json");save(out/"service_models.json",models)
            selected=next((x for x in models["data"] if x["id"]==common["model"]),None)
            if not selected or (type(selected.get("max_model_len")) is int and selected["max_model_len"]<options["max_model_len"]):raise ValueError("Service model/context mismatch")
            actual={}
            for condition in conditions:
                rows=[]
                for i,(q,plan) in enumerate(zip(queries,plans[condition]),1):
                    result=execute(q,graphs[q["image_id"]]["TEXT"],condition,plan,out/condition/"samples"/q["sample_id"],common,counter,options,client)
                    rows.append(result);print(f"{condition} {i}/{len(queries)} {q['sample_id']} {result['route']} {result['status']}",flush=True)
                    with (out/condition/"outcomes.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps(result,ensure_ascii=False,allow_nan=False)+"\n")
                actual[condition]=rows;summary["conditions"][condition].update(summary_live(rows))
                summary["conditions"][condition]["usage_by_source"]={src:summary_live([r for r in rows if r["source_dataset"]==src]) for src in sorted({r["source_dataset"] for r in rows})}
            summary["model_inference_performed"]=any(r["actual_completion_attempts"] for rows in actual.values() for r in rows)
            evaluation=score_benchmark_after_all(queries,graphs,actual,exp);save(out/"benchmark_evaluation.json",evaluation)
            summary["gold_read"]=True;summary["benchmark_scores"]={k:{kk:vv for kk,vv in v.items() if kk!="rows"} for k,v in evaluation["groups"].items()};summary["status"]="live_completed"
        save(out/"summary.json",summary);print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True);return 0
    except (Exception,KeyboardInterrupt) as exc:
        summary.update(status="error",error=f"{type(exc).__name__}: {exc}");save(out/"summary.json",summary);print(summary["error"],file=sys.stderr);return 1


if __name__=="__main__":sys.exit(main())
