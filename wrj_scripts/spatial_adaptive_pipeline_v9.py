"""Exp9: isolated role-scoped locators, verified bindings, task evidence views.

Independent iteration of Exp8; never changes upstream graphs, never repairs
predicted landmarks or answers. Code-only preparation; real runs are explicit.
"""
from __future__ import annotations

import copy
from pathlib import Path
import sys
import time

SRC=str(Path(__file__).resolve().parents[1]/"src")
if SRC not in sys.path:sys.path.insert(0,SRC)
from rs_agent.spatial_graph import center_distance_view, validate_spatial_graph
from rs_agent.spatial_operators import OperatorEvidenceError

if __package__:
    from .exp8_runtime import compact,_tokens,_response_content
    from .spatial_adaptive_pipeline import CONDITIONS,ANSWER_REASONING_SYSTEM,_query_fields,answer_value
    from .spatial_query_roles_v9 import parse_spatial_query_v9
    from .spatial_locator_v9 import prepare_locator_v9,validate_locator_v9
    from .spatial_projection_v9 import project_attribute_graph_v9,project_landmark_graph_v9,project_operator_graph_v9
    from .spatial_answer_v9 import (INDEXED_EVIDENCE_GUIDANCE, answer_guidance_v9,
                                    edge_citation_index, inherited_landmark_fields,
                                    parse_answer_v9, resolve_citations_v9)
    from .spatial_subgraph_projection import encode_spatial_edges,decode_spatial_edges,SPATIAL_EDGE_CODEC_INSTRUCTIONS
else:
    from exp8_runtime import compact,_tokens,_response_content
    from spatial_adaptive_pipeline import CONDITIONS,ANSWER_REASONING_SYSTEM,_query_fields,answer_value
    from spatial_query_roles_v9 import parse_spatial_query_v9
    from spatial_locator_v9 import prepare_locator_v9,validate_locator_v9
    from spatial_projection_v9 import project_attribute_graph_v9,project_landmark_graph_v9,project_operator_graph_v9
    from spatial_answer_v9 import (INDEXED_EVIDENCE_GUIDANCE, answer_guidance_v9,
                                   edge_citation_index, inherited_landmark_fields,
                                   parse_answer_v9, resolve_citations_v9)
    from spatial_subgraph_projection import encode_spatial_edges,decode_spatial_edges,SPATIAL_EDGE_CODEC_INSTRUCTIONS


def _pair(system,body):
    return [{"role":"system","content":system},{"role":"user","content":compact(body)}]


def _answer_message(query_row,view,task,*,bindings=None,audit=None,optimized=False,counter=None):
    query,kind=_query_fields(query_row)
    inherited=inherited_landmark_fields(kind,task,bindings)
    system="\n".join((ANSWER_REASONING_SYSTEM, INDEXED_EVIDENCE_GUIDANCE,
                       answer_guidance_v9(kind,task,inherited=inherited)))
    body={"query":query,"answer_kind":kind,"TEXT":view}
    if bindings is not None:
        system+="\n当前仅负责最终目标任务，地标角色已经核验绑定。不要重新定位或交换角色；按目标类别、角色对应的方位与关系证据分别筛选，再完成原题要求。"
        body["landmarks"]=[{"role_id":r["role_id"],"description":r["description"],"id":bindings[r["role_id"]]} for r in task["roles"]]
        body["task_scope"]={k:copy.deepcopy(task[k]) for k in ("target_category","constraints","reference_pairs","target_required_attributes","target_groups","semantic_intent") if k in task}
    elif task.get("operator"):
        body["task_scope"] = copy.deepcopy(task["operator"])
        system += "\n对全部可见任务类别候选运用同一空间算子，缺少必要测量时返回 null。"
    elif audit is not None:
        system+="\n本题仅依赖节点类别及已测量属性，不需要关系边。所有候选仍需由你判断，不把缺少面积、方向等属性当作0或否定事实。"
        body["task_scope"]={k:copy.deepcopy(task[k]) for k in ("target_category","attribute_rule","target_required_attributes") if k in task}
    else:
        system+="\n当前为完整图直接推理。"
        if task.get("roles"):
            body["task_scope"] = {k: copy.deepcopy(task[k]) for k in ("roles", "target_category", "constraints", "reference_pairs", "target_groups", "semantic_intent") if k in task}
    if task.get("error_code")=="directed_heading_not_supported":
        system+="\n本题涉及有向朝向；当前原生 OBB 无向轴只表示模180度的长轴，不能证明船首朝向。缺少实际有向测量必须返回 null。"
    if audit is not None:body["projection_scope"]=audit.get("scope","partial_graph_view")
    # Display indices outside spatial_v2. The codec below preserves V row order.
    body["edge_index"]=edge_citation_index(view)
    plain=_pair(system,body)
    if audit is None:return plain,None
    audit=copy.deepcopy(audit);audit["transport"]={"status":"not_requested"}
    if not optimized or not view["V"]:return plain,audit
    if counter is None:
        audit["transport"]={"status":"skipped_no_token_counter"};return plain,audit
    try:
        encoded=encode_spatial_edges(view["V"])
        if compact(decode_spatial_edges(encoded))!=compact(view["V"]):raise ValueError("non-exact edge roundtrip")
        packed_body=copy.deepcopy(body);packed_body["TEXT"]["V"]=encoded;packed_body["relation_transport"]="spatial_edges_table_v1"
        packed=_pair(system+"\n"+SPATIAL_EDGE_CODEC_INSTRUCTIONS,packed_body)
        raw_tokens=_tokens(counter,plain);packed_tokens=_tokens(counter,packed)
        audit["transport"]={"status":"applied" if packed_tokens<raw_tokens else "fallback_no_token_savings","roundtrip_exact":True,
                            "plain_prompt_tokens":raw_tokens,"packed_prompt_tokens":packed_tokens}
        return (packed if packed_tokens<raw_tokens else plain),audit
    except (ValueError,TypeError,KeyError) as exc:
        audit["transport"]={"status":"fallback_codec_error","reason":str(exc)};return plain,audit


def prepare_spatial_plan_v9(query_row,graph,condition,*,token_counter=None,
                            max_nodes=15,max_edges=200,max_model_len=40960,
                            answer_max_tokens=4096,landmark_max_tokens=1024,
                            multi_landmark_max_tokens=1536,dependent_landmark_max_tokens=2048):
    graph = center_distance_view(graph)
    if condition not in CONDITIONS:raise ValueError("Unknown Exp9 condition")
    for name,value,minimum in (("max_nodes",max_nodes,0),("max_edges",max_edges,0),("max_model_len",max_model_len,1),
                               ("answer_max_tokens",answer_max_tokens,1),("landmark_max_tokens",landmark_max_tokens,1),
                               ("multi_landmark_max_tokens",multi_landmark_max_tokens,1),("dependent_landmark_max_tokens",dependent_landmark_max_tokens,1)):
        if type(value)is not int or value<minimum:raise ValueError(f"Invalid {name}")
    query,kind=_query_fields(query_row);task=parse_spatial_query_v9(query,answer_kind=kind)
    full,_=_answer_message(query_row,graph,task)
    count=_tokens(token_counter,full);fits=count is None or count+answer_max_tokens<=max_model_len
    complex_graph=len(graph["E"])>max_nodes or len(graph["V"])>max_edges or not fits
    plan={"sample_id":query_row["sample_id"],"image_id":query_row["image_id"],"source_dataset":query_row.get("source_dataset"),
          "condition":condition,"answer_kind":kind,"task":task,"route":"direct","status":"ready","nodes":len(graph["E"]),"edges":len(graph["V"]),
          "complex_graph":complex_graph,"full_prompt_tokens":count,"first_prompt_tokens":count,"first_max_tokens":answer_max_tokens,
          "messages":full,"locator_input_audit":None,"answer_view":None,"projection_audit":None}
    if task.get("error_code") == "boundary_distance_not_supported":
        plan.update(route="unsupported",status="unsupported_query",messages=None,first_prompt_tokens=None,error=task.get("reason"))
        return plan
    if condition=="A_full" or not complex_graph:
        if not fits:plan.update(status="context_overflow",error="complete graph exceeds context")
        return plan
    route_kind=task.get("route_kind")
    if task.get("status")!="ready" or route_kind=="unsupported":
        plan.update(route="unsupported",status="unsupported_query",messages=None,first_prompt_tokens=None,error=task.get("reason"));return plan
    if route_kind=="attribute_only":
        view,audit=project_attribute_graph_v9(graph,task,optimized=condition=="C_optimized")
        messages,audit=_answer_message(query_row,view,task,audit=audit,optimized=False,counter=token_counter)
        n=_tokens(token_counter,messages)
        plan.update(route="attribute_only",messages=messages,first_prompt_tokens=n,answer_view=view,projection_audit=audit)
        if n is not None and n+answer_max_tokens>max_model_len:plan.update(status="context_overflow",error="attribute evidence exceeds context")
        return plan
    if route_kind=="spatial_operator":
        view,audit=project_operator_graph_v9(graph,task)
        messages,audit=_answer_message(query_row,view,task,audit=audit,optimized=condition=="C_optimized",counter=token_counter)
        n=_tokens(token_counter,messages)
        plan.update(route="spatial_operator",messages=messages,first_prompt_tokens=n,answer_view=view,projection_audit=audit)
        if n is not None and n+answer_max_tokens>max_model_len:plan.update(status="context_overflow",error="operator evidence exceeds context")
        return plan
    if route_kind!="landmarks" or not task.get("roles"):
        plan.update(route="unsupported",status="unsupported_query",messages=None,first_prompt_tokens=None,error="missing validated locator role plan");return plan
    roles=task["roles"];dependent=any(r.get("depends_on") for r in roles)
    route="dependent_landmark" if dependent else "multi_landmark" if len(roles)>1 else "single_landmark"
    budget=dependent_landmark_max_tokens if dependent else multi_landmark_max_tokens if len(roles)>1 else landmark_max_tokens
    messages,audit=prepare_locator_v9(graph,task)
    plan.update(route=route,locator_input_audit=audit,first_max_tokens=budget,messages=messages,first_prompt_tokens=None)
    if messages is None:
        plan.update(status="locator_preparation_failed",error=audit.get("reason","unsupported locator input"));return plan
    n=_tokens(token_counter,messages);plan["first_prompt_tokens"]=n
    if n is not None and n+budget>max_model_len:plan.update(status="context_overflow",error="locator evidence exceeds context")
    return plan


def step2_messages_v9(query_row,graph,bindings,task,condition,*,token_counter=None):
    graph = center_distance_view(graph)
    if condition not in ("B_landmark","C_optimized"):raise ValueError("Step2 requires landmark condition")
    view,audit=project_landmark_graph_v9(graph,bindings,task,optimized=condition=="C_optimized")
    validate_spatial_graph(view)
    messages,audit=_answer_message(query_row,view,task,bindings=bindings,audit=audit,optimized=condition=="C_optimized",counter=token_counter)
    return messages,view,audit


def run_spatial_pipeline_v9(query_row,graph,condition,complete,*,token_counter=None,**options):
    graph = center_distance_view(graph)
    plan=prepare_spatial_plan_v9(query_row,graph,condition,token_counter=token_counter,**options)
    result={"sample_id":plan["sample_id"],"image_id":plan["image_id"],"source_dataset":query_row.get("source_dataset"),
            "condition":condition,"route":plan["route"],"status":None,"answer_kind":plan["answer_kind"],"answer":None,"evidence":[],
            "answer_prediction":None,"answer_status":"not_attempted","evidence_status":"not_evaluated",
            "landmarks":{},"locator_input_audit":plan["locator_input_audit"],"locator_validation":None,
            "answer_validation":None,"TEXT_star":plan["answer_view"],"projection_audit":plan["projection_audit"],"steps":[]}
    if plan["status"]!="ready":result.update(status=plan["status"],error=plan.get("error"));return result
    limit=options.get("max_model_len",40960);answer_budget=options.get("answer_max_tokens",4096)
    def request(messages,budget,stage):
        n=_tokens(token_counter,messages);step={"stage":stage,"messages":copy.deepcopy(messages),"max_tokens":budget,"prompt_tokens":n,"response":None,"status":None,"elapsed_seconds":0}
        result["steps"].append(step)
        if n is not None and n+budget>limit:
            step.update(status="context_overflow",error="real request exceeds context");result.update(status=step["status"],error=step["error"]);return None
        t=time.monotonic()
        try:step["response"]=complete(copy.deepcopy(messages),budget,stage)
        except Exception as exc:
            step.update(status="api_error",error=f"{type(exc).__name__}: {exc}");result.update(status=step["status"],error=step["error"]);return None
        finally:step["elapsed_seconds"]=time.monotonic()-t
        return step
    messages=plan["messages"];exposed=plan["answer_view"] if plan["answer_view"] is not None else graph
    if plan["route"] in ("single_landmark","multi_landmark","dependent_landmark"):
        step=request(messages,plan["first_max_tokens"],"landmark")
        if step is None:return result
        status,bindings,audit=validate_locator_v9(step["response"],graph,plan["task"])
        result["locator_validation"]=audit;step.update(status="completed" if status=="found" else status,parsed={"status":status,"landmarks":bindings})
        if status!="found":
            result.update(status="landmark_"+status,error=audit.get("reason"));return result
        result["landmarks"]=bindings
        try:messages,exposed,audit=step2_messages_v9(query_row,graph,bindings,plan["task"],condition,token_counter=token_counter)
        except (ValueError,TypeError,KeyError) as exc:
            result.update(status="projection_error",error=str(exc));return result
        result.update(TEXT_star=exposed,projection_audit=audit)
    step=request(messages,answer_budget,"answer")
    if step is None:return result
    # Score the exact final value separately. The strict answer below remains
    # unavailable to consumers unless all original Exp9 checks succeed.
    try:
        prediction=answer_value(_response_content(step["response"]),plan["answer_kind"],exposed)
        result.update(answer_prediction=prediction,answer_status="abstained" if prediction is None else "valid")
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        result.update(answer_status="invalid",answer_error=str(exc))
    citation_audit={"status":"resolving"}
    result["citation_audit"]=citation_audit
    try:
        inherited=inherited_landmark_fields(plan["answer_kind"],plan["task"],result["landmarks"])
        native,resolved=resolve_citations_v9(step["response"],exposed,inherited,citation_audit)
        result["resolved_answer"]=resolved
        citation_audit["status"]="resolved"
        parsed,audit=parse_answer_v9(native,plan["answer_kind"],exposed,task=plan["task"],
                                    bindings=result["landmarks"] or None,check_direct_citations=True)
        result.update(status="completed" if parsed["answer"] is not None else "completed_null",
                      answer=answer_value(parsed,plan["answer_kind"],exposed),evidence=parsed["evidence"],answer_validation=audit)
        step.update(status="completed",parsed=parsed)
    except OperatorEvidenceError as exc:
        step.update(status="needs_evidence",error=str(exc));result.update(status="needs_evidence",error=str(exc))
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        if citation_audit["status"]=="resolving":
            citation_audit.update(status="failed",error=str(exc))
        step.update(status="invalid_answer_response",error=str(exc));result.update(status=step["status"],error=step["error"])
    if result["answer_status"] == "valid":
        result["evidence_status"] = "passed" if result["status"] == "completed" else "failed"
        if result["evidence_status"] == "failed":
            result["evidence_error"] = result["error"]
    return result
