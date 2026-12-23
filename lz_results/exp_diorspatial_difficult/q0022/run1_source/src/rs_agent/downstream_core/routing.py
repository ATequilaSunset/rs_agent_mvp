"""Select an inference route without choosing objects or dropping constraints."""
from .templates import SUPPORTED_ANSWER_KINDS

BOARD_CONDITION = "D_graph_board"
CONDITIONS = ("A_full", "B_landmark", "C_optimized", BOARD_CONDITION)


def choose_route(graph, task, config, full_tokens):
    reasons = []
    if len(graph["E"]) > config.max_nodes:
        reasons.append("nodes")
    if len(graph["V"]) > config.max_edges:
        reasons.append("edges")
    if full_tokens + config.max_tokens > config.max_model_len:
        reasons.append("context")
    roles = task.get("roles", [])
    # A measurement between two independent references has no second set of
    # targets to filter. Avoid sending the complete nodes twice on small graphs.
    simple_pair = (len(roles) == 2 and task.get("selection") == "reference_pair_measurement"
                   and not task.get("constraints") and not any(r["depends_on"] for r in roles))
    if (len(roles) > 1 and not simple_pair) or task.get("target_groups"):
        reasons.append("multiple_roles")
    if task.get("candidate_pair_required") or task.get("rank") or len(task.get("constraints", [])) > 1:
        reasons.append("compound_selection")
    if config.force_subgraph:
        reasons.append("forced")
    supported = task["status"] == "ready"
    if (task.get("answer_kind") and task["answer_kind"] not in SUPPORTED_ANSWER_KINDS
            or task.get("error_code") in {"boundary_distance_not_supported", "directed_heading_not_supported",
                                          "answer_kind_mismatch", "unsupported_answer_kind"}):
        return "unsupported", reasons
    if config.condition == "A_full" or not reasons:
        return "full", reasons
    if not supported:
        return ("unsupported" if config.force_subgraph else "full_fallback"), reasons
    if not task["roles"]:
        return task["route_kind"], reasons
    if any(role["depends_on"] for role in task["roles"]):
        return "dependent_landmark", reasons
    return ("multi_landmark" if len(task["roles"]) > 1 else "single_landmark"), reasons
