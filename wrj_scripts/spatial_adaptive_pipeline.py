"""Exp8 downstream-only inference over a frozen Spatial_v2 graph.

A: complete graph; B: adaptive reference-incident view; C: task-conditioned
view and lossless relation transport. All preserve the upstream measurements,
use the same typed answer protocol, and never select an answer in Python.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import sys
import time

SRC = str(Path(__file__).resolve().parents[1] / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from rs_agent.spatial_graph import center_distance_view, validate_spatial_graph
from rs_agent.spatial_operators import boundary_distance_requested
from rs_agent.spatial_downstream import _verify_evidence, decode_spatial_response

if __package__:
    from .exp8_runtime import compact, _response_content, _tokens
    from .spatial_query_roles import parse_spatial_query
    from .spatial_subgraph_projection import (
        project_spatial_graph, encode_spatial_edges, decode_spatial_edges,
        SPATIAL_EDGE_CODEC_INSTRUCTIONS,
    )
else:
    from exp8_runtime import compact, _response_content, _tokens
    from spatial_query_roles import parse_spatial_query
    from spatial_subgraph_projection import (
        project_spatial_graph, encode_spatial_edges, decode_spatial_edges,
        SPATIAL_EDGE_CODEC_INSTRUCTIONS,
    )

CONDITIONS = ("A_full", "B_landmark", "C_optimized")
ANSWER_KINDS = {"bboxes", "ordered_bboxes", "count", "direction", "boolean",
                "area_px2", "area_difference_px2", "distance_px", "category"}
DIRECTIONS = {"左上方", "右上方", "左下方", "右下方", "上方", "下方", "左侧", "右侧"}

ANSWER_REASONING_SYSTEM = """你是遥感场景图推理助手。只使用当前 query、TEXT 和已经给出的地标绑定，不编造对象或测量值。TEXT 是 Spatial_v2 场景图或明确标记的关系投影视图；E 含对象 ID/类别、bbox、center、attributes 及测量来源，V 中 source 是主体、target 是参照。metadata 定义上游几何语义、单位及阈值，必须遵守。缺失的测量或裁剪掉的关系不等于否定事实。
先按任务类别从 E 确定候选，再依据候选→参照的原始空间事实筛选；不要把地标邻居直接当成目标，也不要把反向边同向读取。图像 x 向右、y 向下，按 metadata 的中心/方向约定；位置、方位、定位框和距离使用 HBB/OBB 几何，长轴使用 OBB。所有距离数值、排名和邻接统一引用原图 HBB 中心欧氏距离 dist_center_px。掩码面积选出目标后，在同一对象的 bbox、center 或 OBB 测量上执行后续关系。单轴方位不约束另一轴。方向条件满足后才做距离/面积排序，根据 query 决定是否计数、比较、返回全部或排名。
OBB 的长轴无向、角度按180度取模，使用实际 axis_angle_difference 或有效的轴属性及 metadata.policy 阈值；没有可靠 OBB 不推断方向。分割的 area_px2 是前景像素数，不使用 bbox/OBB 面积代替。intersection_area_px2 是实际掩码交集，mask_inside 要求交集等于 source 面积，mask_contains 要求交集等于 target 面积，mask_coverage_fraction 是交集/source面积且有方向；不能互换。只有相应测量证据可判断包含/重叠/横跨。"""

ANSWER_SYSTEM = ANSWER_REASONING_SYSTEM + """
只输出一个严格 JSON 对象，包含 answer_type、answer、evidence、reason；可提供 reference_ids 和 relation。reason 简要说明依据或证据不足的原因。evidence 是引用本次可见事实的列表，元素为 {"kind":"node","object_id":"实际ID","attribute":"例如 attributes.area_px2","value":实际值} 或 {"kind":"edge","source":"实际ID","relation":"实际关系","target":"实际ID","value":实际值,"unit":"实际单位"}（无值/无单位的原始边省略相应字段；对称边可交换端点，不对称边不可）。对象答案须为每个目标提供支持证据。长轴平行/垂直填 relation=parallel/perpendicular 并引用角差；拓扑判断或筛选填对应 mask_* 关系并引用原始交集及面积证据；横跨引用实际 bridge_spans_corridor 测量。其他筛选 relation 可为 null。不编造引用。证据不足时 answer=null，可保留已知证据或空列表。不要输出 Markdown 或 JSON 之外的解释。"""

KIND_GUIDANCE = {
    "bboxes": "answer_type=objects；answer 为符合任务的对象ID列表（无序集合），而非自己生成边界框；随后程序仅映射现有 bbox。",
    "ordered_bboxes": "answer_type=objects；answer 为按题目顺序排列的对象ID列表，而非自己生成边界框；随后程序仅映射现有 bbox。",
    "count": "answer_type=count；answer 为非负整数，表示符合全部条件的对象个数。",
    "direction": "answer_type=direction；answer 为左上方、右上方、左下方、右下方、上方、下方、左侧、右侧之一，判断主体相对参照。",
    "boolean": "answer_type=boolean；answer 为 JSON boolean true/false，不是字符串；未知为 null。",
    "area_px2": "answer_type=number；answer 为非负整数平方像素，unit=pixel^2，calculation={\"operation\":\"intersection\",\"operand_ids\":[两个实际ID]}，引用真实交集边，证据不足可令 answer/calculation 为 null。",
    "area_difference_px2": "answer_type=number；answer 为题目指定顺序的两个面积之差（整数平方像素），unit=pixel^2，calculation={\"operation\":\"subtract\",\"operand_ids\":[被减面积对象ID,减面积对象ID]}，引用两对象真实掩膜面积，证据不足可令 answer/calculation 为 null。",
    "distance_px": "answer_type=distance；answer 为有限非负数，unit=pixel；使用原题要求的距离定义。",
    "category": "answer_type=objects；answer 为唯一选中实体的ID列表，程序从其观测category读取类别。引用该实体category及题目所需测量。",
}

EXPECTED_TYPES={"bboxes":"objects","ordered_bboxes":"objects","boolean":"boolean",
                "area_px2":"number","area_difference_px2":"number","count":"count",
                "direction":"direction","distance_px":"distance","category":"objects"}
NATIVE_KINDS={"bboxes","ordered_bboxes","boolean","area_px2","area_difference_px2","category"}

LOCATOR_SYSTEM = """你是地标实体定位助手，本步骤只负责 landmark_queries 中的参照物定位。每个 role_id 有独立参照描述及类别，必须先在 TEXT.E 核对该角色类别，再按描述选择对象；相同类别的不同角色不要混淆。左上为原点，x 向右、y 向下，中心极值按 center；面积必须来自真实 attributes.area_px2，OBB 长轴必须来自有效轴属性，不能用框面积或猜测替代。若有 depends_on，先定位所依赖角色，再仅执行定位当前参照所需的中心方位或距离比较；不要解答原始任务。
所有角色均明确定位时立刻输出严格 JSON {"status":"found","landmarks":{"L1":"实际ID"}}，landmarks 必须逐一包含本次输入的全部 role_id，ID 来自 E。任何角色无法定位或缺少必要证据返回 {"status":"ambiguous","landmarks":{}}。没有最终目标类别、最终查询条件或 V，不要推测并回答后续任务。"""


def _pair(system, body):
    return [{"role": "system", "content": system}, {"role": "user", "content": compact(body)}]


def _query_fields(query_row):
    query = query_row.get("query")
    kind = query_row.get("answer_kind")
    if not isinstance(query, str) or not query.strip() or kind not in ANSWER_KINDS:
        raise ValueError("Expected public query text and supported answer_kind")
    return query, kind


def direct_messages(query_row, graph):
    query, kind = _query_fields(query_row)
    return _pair(ANSWER_SYSTEM + "\n当前为完整图直接推理。\n" + KIND_GUIDANCE[kind],
                 {"query":query,"answer_kind":kind,"TEXT":graph})


def locator_messages(graph, task):
    # Do not transmit the plan's target, constraints, query, or answers. Only
    # send role-specific descriptors and observed E for localization.
    roles = []
    for role in task["roles"]:
        roles.append({k: copy.deepcopy(role[k]) for k in ("role_id","description","category","depends_on","required_attributes") if k in role})
    return _pair(LOCATOR_SYSTEM, {"landmark_queries":roles,"TEXT":{"E":graph["E"]}})


def prepare_spatial_plan(query_row, graph, condition, *, token_counter=None,
                         max_nodes=15, max_edges=200, max_model_len=40960,
                         answer_max_tokens=4096, landmark_max_tokens=1024,
                         multi_landmark_max_tokens=1536, dependent_landmark_max_tokens=2048):
    graph = center_distance_view(graph)
    if condition not in CONDITIONS:
        raise ValueError("Unknown Exp8 condition")
    query, kind = _query_fields(query_row)
    full = direct_messages(query_row, graph)
    count = _tokens(token_counter, full)
    full_fits = count is None or count + answer_max_tokens <= max_model_len
    complex_graph = len(graph["E"]) > max_nodes or len(graph["V"]) > max_edges or not full_fits
    result={"sample_id":query_row["sample_id"],"image_id":query_row["image_id"],"condition":condition,
            "answer_kind":kind,"route":"direct","status":"ready","nodes":len(graph["E"]),"edges":len(graph["V"]),
            "full_prompt_tokens":count,"first_prompt_tokens":count,"first_max_tokens":answer_max_tokens,
            "complex_graph":complex_graph,"messages":full,"task":None}
    if boundary_distance_requested(query):
        result.update(route="unsupported",status="unsupported_query",messages=None,first_prompt_tokens=None,error="所有距离统一采用 HBB 中心距离")
        return result
    if condition=="A_full" or not complex_graph:
        if not full_fits:
            result.update(status="context_overflow", error="full request exceeds context")
        return result
    task = parse_spatial_query(query, answer_kind=kind)
    result["task"] = task
    if task.get("status") != "ready" or not task.get("roles"):
        result.update(route="unsupported",status="unsupported_query",messages=None,first_prompt_tokens=None,
                      error=task.get("reason",task.get("error","no supported fixed landmark")))
        return result
    roles=task["roles"]
    dependent=any(role.get("depends_on") for role in roles)
    route="dependent_landmark" if dependent else "single_landmark" if len(roles)==1 else "multi_landmark"
    budget=dependent_landmark_max_tokens if dependent else landmark_max_tokens if len(roles)==1 else multi_landmark_max_tokens
    first=locator_messages(graph,task); n=_tokens(token_counter,first)
    result.update(route=route,messages=first,first_prompt_tokens=n,first_max_tokens=budget)
    if n is not None and n+budget>max_model_len:
        result.update(status="context_overflow",error="locator prompt exceeds context")
    return result


def parse_bindings(response, graph, task):
    obj=_response_content(response)
    if not isinstance(obj,dict) or set(obj)!={"status","landmarks"}:
        raise ValueError("Invalid landmark JSON contract")
    ids={n["id"] for n in graph["E"]}; roles={r["role_id"] for r in task["roles"]}
    mapping=obj["landmarks"]
    if obj["status"] in ("ambiguous","no_landmark") and mapping=={}:
        return obj["status"],{}
    if (obj["status"]!="found" or not isinstance(mapping,dict) or set(mapping)!=roles
            or any(not isinstance(i,str) or i not in ids for i in mapping.values())):
        raise ValueError("Missing or invalid role/ID")
    return "found",mapping


def step2_messages(query_row, graph, bindings, task, condition, *, token_counter=None):
    query,kind=_query_fields(query_row)
    view,audit=project_spatial_graph(graph,bindings,task,optimized=condition=="C_optimized")
    validate_spatial_graph(view)
    roles=[{**{k:copy.deepcopy(r[k]) for k in ("role_id","description","depends_on") if k in r},
            "id":bindings[r["role_id"]]} for r in task["roles"]]
    system=ANSWER_SYSTEM+"\n当前为地标关联目标推理。landmarks 明确绑定角色，不重新定位。先从 E 确定目标类别，再逐个候选对任务中的每个地标约束进行判断；必须满足全部必要条件。未提供的边不等于关系不存在；必要事实未测量时返回 null。\n"+KIND_GUIDANCE[kind]
    body={"query":query,"answer_kind":kind,"landmarks":roles,"TEXT":view,
          "task_scope":{k:copy.deepcopy(task[k]) for k in ("target_category","constraints","reference_pairs","target_required_attributes") if k in task},
          "projection_scope":audit.get("scope","partial_graph_view")}
    plain=_pair(system,body)
    audit=copy.deepcopy(audit)
    audit["transport"]={"status":"not_requested"}
    if condition!="C_optimized":return plain,view,audit
    # The compact payload is a transport encoding, not a new stored Spatial_v2
    # graph. Keep the real uncompressed view for validation and provenance.
    try:
        encoded=encode_spatial_edges(view["V"])
        decoded=decode_spatial_edges(encoded)
        if compact(decoded)!=compact(view["V"]):raise ValueError("Lossless edge roundtrip failed")
        compact_body=copy.deepcopy(body)
        compact_body["TEXT"]["V"]=encoded
        compact_body["relation_transport"]="spatial_edges_table_v1"
        packed=_pair(system+"\n"+SPATIAL_EDGE_CODEC_INSTRUCTIONS,compact_body)
        raw_count=_tokens(token_counter,plain);packed_count=_tokens(token_counter,packed)
        audit["transport"]={"status":"applied","roundtrip_exact":True,"plain_prompt_tokens":raw_count,"packed_prompt_tokens":packed_count}
        if raw_count is not None and packed_count is not None and packed_count>=raw_count:
            audit["transport"].update(status="fallback_no_token_savings")
            return plain,view,audit
        return packed,view,audit
    except (ValueError,TypeError,KeyError) as exc:
        audit["transport"]={"status":"fallback_codec_error","reason":str(exc)}
        return plain,view,audit


def answer_value(value, kind, graph):
    """Validate the reported value alone, without consulting evidence or gold."""
    if not isinstance(value, dict) or value.get("answer_type") != EXPECTED_TYPES[kind] or "answer" not in value:
        raise ValueError("Missing answer or wrong answer type")
    answer=value["answer"]
    if answer is not None:
        if kind in ("bboxes","ordered_bboxes","category"):
            ids={n["id"] for n in graph["E"]}
            if (not isinstance(answer,list) or any(not isinstance(i,str) or i not in ids for i in answer)
                    or len(answer)!=len(set(answer))):raise ValueError("Invalid target ID list")
            if kind == "category":
                if len(answer) != 1:raise ValueError("Category answer requires one observed object ID")
                return next(n["category"] for n in graph["E"] if n["id"] == answer[0])
        elif kind=="boolean":
            if type(answer) is not bool:raise ValueError("Boolean required")
        elif kind=="direction":
            if not isinstance(answer,str) or answer not in DIRECTIONS:raise ValueError("Invalid direction label")
        elif kind in ("count","area_px2","area_difference_px2"):
            if type(answer) is not int or (kind!="area_difference_px2" and answer<0):raise ValueError("Invalid integer answer")
        elif kind=="distance_px":
            if isinstance(answer,bool) or not isinstance(answer,(int,float)) or not math.isfinite(answer) or answer<0:
                raise ValueError("Invalid pixel distance")
        else:raise ValueError("Unsupported answer kind")
        if kind in ("area_px2","area_difference_px2") and value.get("unit") != "pixel^2":
            raise ValueError("Area unit mismatch")
        if kind == "distance_px" and value.get("unit") != "pixel":
            raise ValueError("Distance unit mismatch")
    return answer


def parse_typed_answer(response, kind, graph):
    value=_response_content(response)
    required={"answer_type","answer","evidence","reason"}
    allowed=required|{"reference_ids","relation"}
    if kind in ("area_px2","area_difference_px2"):required|={"unit","calculation"};allowed|={"unit","calculation"}
    elif kind=="distance_px":required.add("unit");allowed.add("unit")
    if (not isinstance(value,dict) or not required<=set(value) or set(value)-allowed or not isinstance(value["evidence"],list)
            or not isinstance(value["reason"],str) or not value["reason"].strip() or value["answer_type"]!=EXPECTED_TYPES[kind]):
        raise ValueError("Invalid typed spatial answer envelope")
    answer=answer_value(value, kind, graph)
    if kind in NATIVE_KINDS:
        # Reuse the current native answer decoder, including topology/axis and
        # arithmetic checks, on the *exposed* original evidence view.
        if kind in ("area_px2","area_difference_px2"):
            expected_op="intersection" if kind=="area_px2" else "subtract"
            calc=value["calculation"]
            if value["unit"]!="pixel^2" or (calc is not None and (not isinstance(calc,dict) or calc.get("operation")!=expected_op)):
                raise ValueError("Area calculation type mismatch")
        checked=decode_spatial_response(response,{"status":"ready","TEXT_star":graph})
        expected_status="needs_evidence" if answer is None else "answered"
        if checked["status"]!=expected_status or not checked.get("strict_json_valid"):
            raise ValueError("Native spatial answer verification failed: "+compact(checked.get("feedback",[])))
        # needs_evidence for missing/conflicting citations is not a valid model
        # abstention: accept only an explicit, verified null.
        if answer is None and not any(f.get("code")=="model_reported_insufficient_evidence" for f in checked.get("feedback",[])):
            raise ValueError("Native null lacks explicit evidence-abstention status")
    else:
        # Count, direction and ordinary pixel distance are the only new typed
        # extensions; retain the common native evidence and reason envelope.
        refs=value.get("reference_ids",[]);known={n["id"] for n in graph["E"]}
        if not isinstance(refs,list) or any(not isinstance(i,str) or i not in known for i in refs) or len(refs)!=len(set(refs)):
            raise ValueError("Invalid reference IDs")
        if kind=="distance_px" and value["unit"]!="pixel":raise ValueError("Distance unit mismatch")
        if value.get("relation") is not None and not isinstance(value["relation"],str):raise ValueError("Invalid relation")
        _verify_evidence(value["evidence"],graph)
    return value


def run_spatial_pipeline(query_row, graph, condition, complete, *, token_counter=None, **options):
    graph = center_distance_view(graph)
    plan=prepare_spatial_plan(query_row,graph,condition,token_counter=token_counter,**options)
    result={"sample_id":plan["sample_id"],"image_id":plan["image_id"],"condition":condition,"route":plan["route"],
            "status":None,"answer_kind":plan["answer_kind"],"answer":None,"evidence":[],"landmarks":{},"TEXT_star":None,"projection_audit":None,"steps":[]}
    if plan["status"]!="ready":
        result.update(status=plan["status"],error=plan.get("error"));return result
    model_len=options.get("max_model_len",40960);answer_budget=options.get("answer_max_tokens",4096)

    def request(messages,budget,stage):
        count=_tokens(token_counter,messages)
        step={"stage":stage,"messages":copy.deepcopy(messages),"prompt_tokens":count,"max_tokens":budget,"status":None,"response":None,"elapsed_seconds":0}
        result["steps"].append(step)
        if count is not None and count+budget>model_len:
            step.update(status="context_overflow",error="actual stage exceeds context")
            result.update(status=step["status"],error=step["error"]);return None
        started=time.monotonic()
        try:step["response"]=complete(copy.deepcopy(messages),budget,stage)
        except Exception as exc:
            step.update(status="api_error",error=f"{type(exc).__name__}: {exc}")
            result.update(status=step["status"],error=step["error"]);return None
        finally:step["elapsed_seconds"]=time.monotonic()-started
        return step

    messages=plan["messages"];exposed=graph
    if plan["route"]!="direct":
        step=request(messages,plan["first_max_tokens"],"landmark")
        if step is None:return result
        try:status,bindings=parse_bindings(step["response"],graph,plan["task"])
        except (ValueError,TypeError,KeyError) as exc:
            step.update(status="invalid_landmark_response",error=str(exc));result.update(status=step["status"],error=step["error"]);return result
        step.update(status="completed",parsed={"status":status,"landmarks":bindings})
        if status!="found":result.update(status="deferred_"+status);return result
        result["landmarks"]=bindings
        try:messages,exposed,audit=step2_messages(query_row,graph,bindings,plan["task"],condition,token_counter=token_counter)
        except (ValueError,TypeError,KeyError) as exc:
            result.update(status="projection_error",error=str(exc));return result
        result.update(TEXT_star=exposed,projection_audit=audit)
    step=request(messages,answer_budget,"answer")
    if step is None:return result
    try:
        answer=parse_typed_answer(step["response"],plan["answer_kind"],exposed)
        step.update(status="completed",parsed=answer)
        result.update(status="completed" if answer["answer"] is not None else "completed_null",answer=answer["answer"],evidence=answer["evidence"])
    except (ValueError,TypeError,KeyError) as exc:
        step.update(status="invalid_answer_response",error=str(exc));result.update(status=step["status"],error=step["error"])
    return result
