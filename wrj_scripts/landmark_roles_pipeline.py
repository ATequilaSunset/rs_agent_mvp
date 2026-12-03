"""Adaptive landmark inference over native spatial_v2 graphs.

Only independent positional-reference queries are eligible for landmark
projection. Other questions retain the full graph and native answer validator.
"""
from __future__ import annotations

import copy
import time

if __package__:
    from .landmark_pipeline import (
        decode_answer, _landmark, _response_content, _tokens, compact,
        prepare_answer_messages, project_graph, read_record, route_for_counts,
    )
    from .landmark_roles_query import parse_landmark_roles
else:
    from landmark_pipeline import (
        decode_answer, _landmark, _response_content, _tokens, compact,
        prepare_answer_messages, project_graph, read_record, route_for_counts,
    )
    from landmark_roles_query import parse_landmark_roles

from rs_agent.query_graph import canonical_category

REFERENCE_ONLY_SYSTEM = """你是实体定位助手。landmark_query 只是一条独立的参照物定位子任务；请在 TEXT.E 中找到它对应的对象，而不是猜测任何后续任务。
先按描述的类别定位。图像左上角为原点，x 向右、y 向下，使用 center=[cx,cy]（缺失时使用 bbox 中点）：最上方取最小 cy，最下方取最大 cy，最左侧取最小 cx，最右侧取最大 cx；若描述给出并列优先规则则遵守。无极值描述时，类别内必须能唯一定位。
一旦定位唯一参照物，立即结束并输出 found；只有参照物本身无法唯一确定时才返回 ambiguous。不要进行任何其他对象的筛选、数量判断、距离计算或排序。
仅返回严格 JSON，且恰好两个字段：
{"status":"found","landmark_ids":["实际ID"]}
{"status":"ambiguous","landmark_ids":[]}
{"status":"no_landmark","landmark_ids":[]}
ID 必须来自当前 E，不输出 Markdown 或解释。"""


MULTI_LOCATOR_SYSTEM = """你是多个参照物的实体定位助手。landmark_queries 是独立的定位子任务列表，每个 role_id 对应一个参照描述。只在 TEXT.E 中分别确定每个角色的对象，不回答后续任务。
对每个角色先按参照描述的类别定位；以左上角为原点，x 向右、y 向下，按 center=[cx,cy]（缺失时用 bbox 中点）判断极值：最上/下取最小/最大 cy，最左/右取最小/最大 cx；遵守明示的并列规则。无极值描述时，类别内必须能唯一定位。按角色分别绑定 ID，不要将一个角色的描述或结果套用到另一角色。只有所有角色都唯一确定才返回 found，否则返回 ambiguous。不要筛选最终目标、计算目标距离或排序。
仅输出严格 JSON，恰好两个字段。found 的 landmarks 必须逐一键入输入中所有 role_id（例如 L1、L2），值为 E 中实际 ID：
{"status":"found","landmarks":{"L1":"实际ID","L2":"实际ID"}}
{"status":"ambiguous","landmarks":{}}
不输出 Markdown 或解释。"""

# The common final answer prompt is loaded from prompts/downstream_spatial_system.txt.
# This suffix affects reasoning scope only; it does not define another graph or
# answer protocol.
PROJECTION_GUIDANCE = (
    "\n本次 TEXT 仍是 spatial_v2：E、schema_version 和 metadata 完整保留，"
    "V 为与已定位地标和任务候选相关的原始边子集；省略的边不代表关系不存在。"
    "landmarks 提供独立定位阶段的候选参照，按原 query 核对各角色；"
    "若参照或必要证据不足，按原 spatial_answers_v2 格式报告 null。"
    "使用真实图中的证据，不编造关系或数值。"
)

def prepare_plan(record, *, token_counter=None, max_nodes=15, max_edges=200,
                 max_model_len=40960, answer_max_tokens=4096,
                 landmark_max_tokens=1024, route_policy="adaptive"):
    """Route graph size first, then parse only complex queries into roles."""
    for name, n, minimum in (("max_nodes", max_nodes, 0), ("max_edges", max_edges, 0),
                             ("max_model_len", max_model_len, 1),
                             ("answer_max_tokens", answer_max_tokens, 1),
                             ("landmark_max_tokens", landmark_max_tokens, 1)):
        if type(n) is not int or n < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
    payload = read_record(record)
    query, graph = payload["query"], payload["TEXT"]
    full = prepare_answer_messages(record["messages"])
    full_tokens = _tokens(token_counter, full)
    size_route = route_for_counts(len(graph["E"]), len(graph["V"]),
                                 max_nodes=max_nodes, max_edges=max_edges,
                                 full_prompt_tokens=full_tokens,
                                 answer_max_tokens=answer_max_tokens,
                                 max_model_len=max_model_len, route_policy=route_policy)
    plan = {"sample_id": record["id"], "route": "direct", "status": "ready",
            "nodes": len(graph["E"]), "edges": len(graph["V"]),
            "full_prompt_tokens": full_tokens, "first_prompt_tokens": None,
            "roles": [], "constraints": [], "target_category": None,
            "messages": None, "size_route": size_route}
    if size_route == "direct":
        plan.update(messages=full, first_prompt_tokens=full_tokens)
        if full_tokens is not None and full_tokens + answer_max_tokens > max_model_len:
            plan.update(status="context_overflow", error="full graph exceeds context budget")
        return plan

    spec = parse_landmark_roles(query)
    if spec["status"] != "ready" or not spec["roles"]:
        # A geometry/area/topology/global/dependent question must not lose
        # candidate-to-candidate edges just to satisfy the size threshold.
        # Retain the original graph when it fits; report overflow otherwise.
        plan.update(route="direct", messages=full, first_prompt_tokens=full_tokens,
                    query_parse=spec, projection_skipped="query_not_safe_for_landmark_projection")
        if full_tokens is not None and full_tokens + answer_max_tokens > max_model_len:
            plan.update(status="context_overflow",
                        error="query requires full graph; prompt plus answer exceeds context")
        return plan
    plan.update(roles=spec["roles"], constraints=spec.get("constraints", []),
                target_category=spec["target_category"], query_parse=spec)
    if len(spec["roles"]) == 1:
        plan["route"] = "single_landmark"
        system = REFERENCE_ONLY_SYSTEM
        user = {"landmark_query": spec["roles"][0]["reference_expression"],
                "TEXT": project_graph(graph, lambda e: False)}
    else:
        plan["route"] = "multi_landmark"
        system = MULTI_LOCATOR_SYSTEM
        user = {"landmark_queries": [{"role_id": role["role_id"],
                                     "description": role["reference_expression"]}
                                    for role in spec["roles"]],
                "TEXT": project_graph(graph, lambda e: False)}
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": compact(user)}]
    count = _tokens(token_counter, messages)
    plan.update(messages=messages, first_prompt_tokens=count)
    if count is not None and count + landmark_max_tokens > max_model_len:
        plan.update(status="context_overflow", error="landmark request exceeds context budget")
    return plan


def _bindings(response, plan, node_ids):
    """Structural protocol validation only, never repair a predicted ID."""
    expected = [role["role_id"] for role in plan["roles"]]
    if plan["route"] == "single_landmark":
        status, landmark = _landmark(response, node_ids)
        return status, {expected[0]: landmark} if status == "found" else {}
    parsed = _response_content(response)
    if not isinstance(parsed, dict) or set(parsed) != {"status", "landmarks"}:
        raise ValueError("multi-landmark response needs exactly status and landmarks")
    status, bindings = parsed["status"], parsed["landmarks"]
    if not isinstance(bindings, dict):
        raise ValueError("landmarks must be a role-to-ID object")
    if status == "found" and set(bindings) == set(expected) and all(
            isinstance(i, str) and i in node_ids for i in bindings.values()):
        # Do not silently assume all roles necessarily denote different entities.
        return status, {role: bindings[role] for role in expected}
    if status in ("ambiguous", "no_landmark") and not bindings:
        return status, {}
    raise ValueError("invalid, missing or unknown landmark role/ID")


def projected_role_answer_messages(record, bindings, plan):
    """Build the original bidirectional union star with Exp4 category scope.

    Preserve all E and each stored original edge once and in original order.
    Include landmark-to-landmark edges (important for role constraints), and
    all target-category candidates' incident edges to every landmark. Unknown
    categories trigger a conservative unfiltered union, not data deletion.
    """
    payload = read_record(record)
    graph = payload["TEXT"]
    by_id = {node["id"]: node for node in graph["E"]}
    expected = {role["role_id"] for role in plan["roles"]}
    if (set(bindings) != expected or not expected
            or any(not isinstance(i, str) or i not in by_id for i in bindings.values())):
        raise ValueError("incomplete or invalid landmark bindings")
    landmarks = set(bindings.values())
    incident = [edge for edge in graph["V"] if edge["source"] in landmarks or edge["target"] in landmarks]
    target = canonical_category(plan.get("target_category"))
    candidates = []
    unknown = []
    for node in graph["E"]:
        if node["id"] in landmarks:
            continue
        category = canonical_category(node.get("category"))
        if category is None:
            unknown.append(node["id"])
        elif category == target:
            candidates.append(node["id"])
    use_category = target is not None and not unknown and bool(candidates)
    allowed = landmarks | set(candidates)
    selected = ([edge for edge in incident if edge["source"] in allowed and edge["target"] in allowed]
                if use_category else incident)
    # Select complete endpoint pairs, retaining their original units and
    # symmetry flags, in particular intersection evidence for mask metrics.
    selected_ids = {id(edge) for edge in selected}
    star = project_graph(graph, lambda edge: id(edge) in selected_ids)
    audit = {"target_category": target, "candidate_ids": candidates,
             "unknown_category_ids": unknown, "category_filter_status": "applied" if use_category else "fallback",
             "category_filter_reason": ("target_category_resolved" if use_category else
                                        "unresolved_target_category" if target is None else
                                        "uncertain_entity_category" if unknown else "no_target_candidates"),
             "original_edges": len(graph["V"]), "incident_edges": len(incident),
             "selected_edges": len(selected), "landmark_count": len(landmarks),
             "role_count": len(expected), "observation": "candidate IDs audit-only; no answer filtering/repair"}
    roles = [{"role_id": r["role_id"], "description": r["reference_expression"],
              "id": bindings[r["role_id"]]} for r in plan["roles"]]
    body = {"query": payload["query"], "landmarks": roles, "TEXT": star}
    if plan["route"] == "multi_landmark":
        body["constraints"] = copy.deepcopy(plan["constraints"])
    messages = prepare_answer_messages([record["messages"][0],
                                        {"role": "user", "content": compact(body)}])
    messages[0]["content"] += PROJECTION_GUIDANCE
    if use_category:
        messages[0]["content"] += "\nV 已按目标类别与地标裁剪；必须核对实际类别。"
    if plan["route"] == "multi_landmark":
        messages[0]["content"] += "\n按角色分别核对所有必要条件，不能交换地标或将结果取并集。"
    return messages, star, audit


def run_roles_pipeline(record, complete, *, token_counter=None, max_nodes=15,
                       max_edges=200, max_model_len=40960, answer_max_tokens=4096,
                       landmark_max_tokens=1024, route_policy="adaptive"):
    """Execute at most two requests; complex unsupported tasks retain full evidence."""
    plan = prepare_plan(record, token_counter=token_counter, max_nodes=max_nodes,
                        max_edges=max_edges, max_model_len=max_model_len,
                        answer_max_tokens=answer_max_tokens,
                        landmark_max_tokens=landmark_max_tokens, route_policy=route_policy)
    payload = read_record(record)
    node_ids = {node["id"] for node in payload["TEXT"]["E"]}
    result = {"sample_id": record["id"], "route": plan["route"], "plan_status": plan["status"],
              "status": None, "roles": plan["roles"], "landmark_ids": {},
              "target_ids": None, "TEXT_star": None, "audit": None, "steps": []}
    if plan["status"] != "ready":
        result.update(status=plan["status"], error=plan.get("error"))
        return result

    def request(messages, budget, stage, known_count=None):
        count = known_count if known_count is not None else _tokens(token_counter, messages)
        step = {"stage": stage, "messages": copy.deepcopy(messages), "max_tokens": budget,
                "prompt_tokens": count, "response": None, "elapsed_seconds": 0.0, "status": None}
        result["steps"].append(step)
        if count is not None and count + budget > max_model_len:
            step.update(status="context_overflow", error="prompt plus generation budget exceeds context")
            result.update(status=step["status"], error=step["error"])
            return None
        t = time.monotonic()
        try:
            step["response"] = complete(copy.deepcopy(messages), budget, stage)
        except Exception as exc:
            step.update(status="api_error", error=f"{type(exc).__name__}: {exc}")
            result.update(status=step["status"], error=step["error"])
            return None
        finally:
            step["elapsed_seconds"] = time.monotonic() - t
        return step

    answer_messages = plan["messages"]
    if plan["route"] != "direct":
        step = request(plan["messages"], landmark_max_tokens, "landmark", plan["first_prompt_tokens"])
        if step is None:
            return result
        try:
            status, bindings = _bindings(step["response"], plan, node_ids)
        except ValueError as exc:
            step.update(status="invalid_landmark_response", error=str(exc))
            result.update(status=step["status"], error=step["error"])
            return result
        step.update(status="completed", parsed={"status": status, "landmarks": bindings})
        if status != "found":
            result.update(status="deferred_" + status)
            return result
        result["landmark_ids"] = bindings
        answer_messages, star, audit = projected_role_answer_messages(record, bindings, plan)
        result.update(TEXT_star=star, audit=audit)

    step = request(answer_messages, answer_max_tokens, "answer",
                   plan["first_prompt_tokens"] if plan["route"] == "direct" else None)
    if step is None:
        return result
    actual_graph = result["TEXT_star"] if result["TEXT_star"] is not None else payload["TEXT"]
    decoded = decode_answer(step["response"], payload["query"], actual_graph)
    result.update(answer=decoded, target_ids=decoded.get("target_ids"),
                  status=decoded["status"])
    step.update(status=decoded["status"], parsed=decoded)
    return result
