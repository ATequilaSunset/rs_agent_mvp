#!/usr/bin/env python3
"""Exp9 runner; execute only on a complete frozen benchmark77 dataset.

By default B/C reuse the same actual Step1 request/response within a question,
where their locator message and budget are identical. This isolates Step2
changes; physical calls and standalone/composed usage are separately reported.
No models or upstream tools start automatically.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import re
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"src"))
from wrj_scripts.exp8_runtime import load_token_counter,message_fingerprint,save,sha256,now
from wrj_scripts.run_exp8_unified import load_frozen_dataset
from wrj_scripts.exp8_benchmark_scoring import score_benchmark_after_all
from wrj_scripts.spatial_adaptive_pipeline_v9 import CONDITIONS,prepare_spatial_plan_v9,run_spatial_pipeline_v9

EXP=ROOT/"wrj_experiments/exp9_spatial_roles"
RESULTS=ROOT/"wrj_results/exp9_spatial_roles"
LANDMARK_ROUTES={"single_landmark","multi_landmark","dependent_landmark"}


def read(path):return json.loads(Path(path).read_text(encoding="utf-8"))


def _fingerprint_request(request):return message_fingerprint([request])


def execute_case(query,graph,condition,plan,folder,common,counter,options,client,locator_cache):
    """Persist actual transport; a reused locator never triggers an API call."""
    folder.mkdir(parents=True,exist_ok=False)
    save(folder/"input_record.json",{"query":query,"TEXT":graph});save(folder/"plan.json",plan)
    attempts=[]
    def complete(messages,budget,stage):
        wanted=["landmark","answer"] if plan["route"] in LANDMARK_ROUTES else ["answer"]
        if len(attempts)>=len(wanted) or wanted[len(attempts)]!=stage:raise ValueError("Unexpected repeated or out-of-order stage")
        if not attempts and (message_fingerprint(messages)!=message_fingerprint(plan["messages"]) or budget!=plan["first_max_tokens"]):
            raise ValueError("Actual first request changed from plan")
        sf=folder/f"{len(attempts)+1:02d}_{stage}"
        request={"model":common["model"],"messages":messages,"temperature":common["temperature"],"top_p":common["top_p"],"seed":common["seed"],"max_tokens":budget,
                 "extra_body":{"top_k":20,"min_p":0,"chat_template_kwargs":{"enable_thinking":common["thinking"]}}}
        key=_fingerprint_request(request)
        save(sf/"request.json",request)
        cached=locator_cache.get(key) if locator_cache is not None and stage=="landmark" else None
        attempt={"stage":stage,"actual_api_call":cached is None,"request_origin":"actual" if cached is None else "shared_locator",
                 "status":"request_started","started_at_utc":now(),"prompt_tokens_local":counter(messages),
                 "request_sha256":sha256(sf/"request.json"),"messages_sha256":message_fingerprint(messages)}
        attempts.append(attempt);save(sf/"attempt.json",attempt);started=time.monotonic()
        if cached is not None:
            source=cached["attempt"]
            attempt.update(reused_from=cached["path"],source_request_sha256=source["request_sha256"],source_response_sha256=source.get("response_sha256"),
                           source_usage=copy.deepcopy(source.get("usage")),source_elapsed_seconds=source.get("elapsed_seconds",0),finish_reason=source.get("finish_reason"))
            try:
                if cached.get("error") is not None:
                    attempt.update(status="reused_api_error",error=cached["error"])
                    raise RuntimeError("Shared locator failed: "+cached["error"])
                response=copy.deepcopy(cached["response"]);save(sf/"response.json",response)
                if sha256(sf/"response.json")!=source["response_sha256"]:raise ValueError("Shared response hash mismatch")
                attempt.update(status="completed",response_sha256=sha256(sf/"response.json"));return response
            finally:
                attempt.update(elapsed_seconds=round(time.monotonic()-started,3),finished_at_utc=now());save(sf/"attempt.json",attempt)
        response=None;error=None
        try:
            response=client.chat.completions.create(**request).model_dump(mode="json")
            save(sf/"response.json",response)
            attempt.update(status="completed",response_sha256=sha256(sf/"response.json"),usage=response.get("usage"),
                           finish_reason=response["choices"][0].get("finish_reason") if response.get("choices") else None)
            return response
        except Exception as exc:
            error=f"{type(exc).__name__}: {exc}";attempt.update(status="api_error",error=error);raise
        finally:
            attempt.update(elapsed_seconds=round(time.monotonic()-started,3),finished_at_utc=now());save(sf/"attempt.json",attempt)
            if locator_cache is not None and stage=="landmark":
                locator_cache[key]={"path":str(sf),"attempt":copy.deepcopy(attempt),"response":copy.deepcopy(response),"error":error}
    try:result=run_spatial_pipeline_v9(query,graph,condition,complete,token_counter=counter,**options)
    except Exception as exc:
        result={"sample_id":query["sample_id"],"image_id":query["image_id"],"condition":condition,"route":plan["route"],"status":"pipeline_error",
                "answer_kind":query["answer_kind"],"answer":None,"error":f"{type(exc).__name__}: {exc}"}
    result.update(source_dataset=query["source_dataset"],actual_completion_attempts=attempts)
    save(folder/"result.json",result)
    if result.get("TEXT_star") is not None:save(folder/"TEXT_star.json",result["TEXT_star"])
    for field in ("locator_input_audit","locator_validation","projection_audit","answer_validation"):
        if result.get(field) is not None:save(folder/(field+".json"),result[field])
    return result


def usage(attempts,*,logical=False):
    included=attempts if logical else [a for a in attempts if a["actual_api_call"]]
    result={"requests":len(included),"api_seconds":round(sum(a.get("source_elapsed_seconds",0) if not a["actual_api_call"] else a.get("elapsed_seconds",0) for a in included),3),
            "finish_reasons":dict(Counter(str(a.get("finish_reason")) for a in included))}
    for key in ("prompt_tokens","completion_tokens","total_tokens"):
        values=[]
        for a in included:
            u=a.get("usage") if a["actual_api_call"] else a.get("source_usage")
            if isinstance(u,dict) and type(u.get(key))is int:values.append(u[key])
        result[key]=sum(values) if values else None;result[key+"_coverage"]=len(values)
    return result


def summarize(rows):
    attempts=[a for r in rows for a in r["actual_completion_attempts"]]
    return {"terminal_samples":len(rows),"routes":dict(Counter(r["route"] for r in rows)),"statuses":dict(Counter(r["status"] for r in rows)),
            "reused_locator_requests":sum(not a["actual_api_call"] for a in attempts),
            "physical_usage":usage(attempts),"standalone_composed_usage":usage(attempts,logical=True),
            "note":"Standalone usage includes actual shared source locator cost for each logical condition; not session physical total."}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--version-id",required=True);p.add_argument("--run-id",required=True);p.add_argument("--dry-run",action="store_true");p.add_argument("--condition",choices=CONDITIONS,action="append");p.add_argument("--limit",type=int);p.add_argument("--independent-locators",action="store_true",help="Optional explicitly independent B/C locator replay instead of shared comparison")
    args=p.parse_args(argv)
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",v) for v in (args.version_id,args.run_id)) or (args.limit is not None and args.limit<1):p.error("Invalid ID/limit")
    try:queries,graphs,source=load_frozen_dataset(args.version_id)
    except (ValueError,FileNotFoundError,KeyError) as exc:print(str(exc),file=sys.stderr);return 2
    if args.limit is not None:queries=queries[:args.limit]
    conditions=list(dict.fromkeys(args.condition or CONDITIONS));experiment=read(EXP/"experiment.json");common=read(EXP/"model_config.json")
    options={**experiment["inference_options"],"max_model_len":common["max_model_len"],"answer_max_tokens":common["answer_max_tokens"]}
    out=RESULTS/args.run_id;out.mkdir(parents=True,exist_ok=False)
    code=[Path(__file__),*[ROOT/"wrj_scripts"/name for name in ("exp8_runtime.py","run_exp8_unified.py","exp8_benchmark_scoring.py","spatial_adaptive_pipeline.py","spatial_query_roles.py","spatial_subgraph_projection.py","spatial_query_roles_v9.py","spatial_locator_v9.py","spatial_projection_v9.py","spatial_answer_v9.py","spatial_adaptive_pipeline_v9.py")],ROOT/"src/rs_agent/spatial_graph.py",ROOT/"src/rs_agent/spatial_downstream.py",EXP/"experiment.json",EXP/"model_config.json"]
    save(out/"config.json",{"run_id":args.run_id,"source":source,"conditions":conditions,"shared_locator":not args.independent_locators,"options":options,"common":common,"experiment":experiment,"dry_run":args.dry_run,"code_hashes":{str(x.relative_to(ROOT)):sha256(x) for x in code}})
    summary={"status":"initializing","dry_run":args.dry_run,"model_inference_performed":False,"gold_read":False,"selected_questions":len(queries),"selected_images":len({q["image_id"] for q in queries})}
    try:
        counter=load_token_counter(Path(common["tokenizer_path"]),common["thinking"])
        plans={c:[prepare_spatial_plan_v9(q,graphs[q["image_id"]]["TEXT"],c,token_counter=counter,**options) for q in queries] for c in conditions}
        save(out/"plan.json",plans)
        summary["conditions"]={c:{"planned_samples":len(rows),"planned_routes":dict(Counter(r["route"] for r in rows)),"planned_statuses":dict(Counter(r["status"] for r in rows))} for c,rows in plans.items()}
        if args.dry_run:summary["status"]="dry_run_completed"
        else:
            from openai import OpenAI
            client=OpenAI(base_url=common["base_url"],api_key="EMPTY",timeout=common["timeout"],max_retries=0)
            models=client.models.list().model_dump(mode="json");save(out/"service_models.json",models)
            model=next((m for m in models["data"] if m["id"]==common["model"]),None)
            if not model or (type(model.get("max_model_len"))is int and model["max_model_len"]<options["max_model_len"]):raise ValueError("Service model/context mismatch")
            all_results={c:[] for c in conditions}
            for index,q in enumerate(queries):
                cache=None if args.independent_locators else {}
                for c in conditions:
                    result=execute_case(q,graphs[q["image_id"]]["TEXT"],c,plans[c][index],out/c/"samples"/q["sample_id"],common,counter,options,client,cache)
                    all_results[c].append(result)
                    with (out/c/"outcomes.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps(result,ensure_ascii=False,allow_nan=False)+"\n")
                    print(f"{index+1}/{len(queries)} {c} {q['sample_id']} {result['route']} {result['status']}",flush=True)
            combined=[]
            for c,rows in all_results.items():
                summary["conditions"][c].update(summarize(rows))
                summary["conditions"][c]["by_source"]={src:summarize([r for r in rows if r["source_dataset"]==src]) for src in sorted({r["source_dataset"] for r in rows})}
                combined.extend(rows)
            summary["session_physical_usage"]=usage([a for r in combined for a in r["actual_completion_attempts"]])
            summary["model_inference_performed"]=summary["session_physical_usage"]["requests"]>0
            evaluation=score_benchmark_after_all(queries,graphs,all_results,experiment);save(out/"benchmark_evaluation.json",evaluation)
            summary["gold_read"]=True;summary["benchmark_scores"]={k:{kk:vv for kk,vv in v.items() if kk!="rows"} for k,v in evaluation["groups"].items()};summary["status"]="live_completed"
        save(out/"summary.json",summary);print(json.dumps(summary,ensure_ascii=False,indent=2));return 0
    except (Exception,KeyboardInterrupt) as exc:
        summary.update(status="error",error=f"{type(exc).__name__}: {exc}");save(out/"summary.json",summary);print(summary["error"],file=sys.stderr);return 1


if __name__=="__main__":sys.exit(main())
