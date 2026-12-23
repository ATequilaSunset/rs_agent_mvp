"""Question-scoped tools that preserve the original nodes and relations."""
from __future__ import annotations

import math
import re

from ..spatial_graph import number
from . import board_aggregates, board_selectors

READ_PATHS = {"category", "center", "bbox", "attributes.heading", "attributes.color",
              "attributes.axis_length_px", "attributes.axis_orientation_deg", "attributes.area_px2",
              "attributes.infield_shape", "attributes.green_infield_visible", "attributes.bridge_side"}
LENGTH = "attributes.axis_length_px"
SHIFTS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
POSITIONS = {"leftmost", "rightmost", "topmost", "bottommost"}
READ_MODES = {"values", "max", "min"}


def semantic_plan(call):
    """Expand one model tool call to the existing selector and Gate machinery."""
    category = call.get("category")
    if not isinstance(category, str) or not category.strip():
        raise ValueError("Missing tool category")
    target = dict(category=category, description="全部同类候选", operator="all")
    if call["tool"] == "aggregate":
        return board_aggregates.semantic_plan(call, target)
    relations = []
    if call["tool"] == "read":
        if (set(call) != {"tool", "category", "attribute", "mode"}
                or call["attribute"] not in READ_PATHS or call["mode"] not in READ_MODES
                or (call["mode"] != "values" and call["attribute"] != LENGTH)):
            raise ValueError("Invalid read path or reduction")
    elif call["tool"] == "edit":
        if (set(call) != {"tool", "category", "selector", "direction", "pixels", "radius_px"}
                or call["selector"] not in POSITIONS or call["direction"] not in SHIFTS
                or not number(call["pixels"]) or call["pixels"] <= 0
                or not number(call["radius_px"]) or call["radius_px"] < 0):
            raise ValueError("Expected one cardinal translation and an inclusive radius")
        # A changed object is a member of the pair domain, not a fixed reference.
        relations.append(dict(board="metric", subject="target", reference="target",
                              description="平移后同类对象两两比较中心距离，含移动对象"))
    else:
        raise ValueError("Unknown node tool")
    return dict(target=target, references=[], relations=relations)


def _read(call, nodes):
    path = call["attribute"]
    values = {}
    for n in nodes:
        value = n
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"Missing {path} on {n['id']}")
        if path in {LENGTH, "attributes.axis_orientation_deg"}:
            if n["attributes"].get("axis_status") != "valid" or not number(value):
                raise ValueError(f"Unreliable axis on {n['id']}")
        values[n["id"]] = value
    return {"attribute": path, "values": values}


def _edit(call, query, nodes, gates):
    ids = [n["id"] for n in nodes]
    if (len(gates) != 1 or gates[0]["board"] != "metric" or gates[0]["layers"] != ["dist_center_px"]
            or gates[0]["mode"] not in {"candidate_pair", "global"}
            or gates[0]["rows"] != ids or gates[0]["columns"] != ids or len(ids) < 2):
        raise ValueError("Translation requires the complete within-category distance Gate")
    # Do not let a generated argument invent a displacement or a threshold.
    amounts = [float(x) for x in re.findall(r"(?<![-\d.])(\d+(?:\.\d+)?)\s*(?:pixels?|px|像素)", query, re.I)]
    for value in (call["pixels"], call["radius_px"]):
        if value not in amounts:
            raise ValueError("Translation and radius must both be explicit pixel quantities")
        amounts.remove(value)
    if amounts or not re.search(r"\b(?:move|moves|moved|shift|translate)\b|移动|平移", query, re.I):
        raise ValueError("Only one explicit translation with one radius is supported")
    if re.search(r"\b(?:strictly|less than|more than|exclusive|at least two)\b|严格|小于(?!等于)|大于(?!等于)", query, re.I):
        raise ValueError("Only inclusive nearest-neighbor upper bounds are supported")
    directions = dict(left="左", right="右", up="上", down="下")
    direction = call["direction"]
    if not re.search(rf"\b{direction}(?:wards?)?\b|[向往朝]{directions[direction]}", query, re.I):
        raise ValueError("The shift direction is not supported by the question")
    # Reject a swapped radius and shift when the threshold is explicit.
    threshold = re.search(r"(?:within|at most|不超过|≤|<=)\s*(\d+(?:\.\d+)?)\s*(?:pixels?|px|像素)", query, re.I)
    if threshold and float(threshold[1]) != call["radius_px"]:
        raise ValueError("The radius disagrees with the stated upper bound")
    extremes = set(re.findall(r"\b(leftmost|rightmost|topmost|bottommost)\b", query.lower()))
    if extremes and extremes != {call["selector"]}:
        raise ValueError("Moving selector disagrees with the question")
    role = dict(category=call["category"], operator=call["selector"])
    selection = board_selectors.resolve({"target": role, "references": []}, nodes)["target"]
    if selection.get("error"):
        raise ValueError("Moving object is not unique: " + selection["error"])
    moved, = selection["ids"]
    centers = {n["id"]: n["center"] for n in nodes}
    before = centers[moved]
    after = [v + sign * call["pixels"] for v, sign in zip(before, SHIFTS[call["direction"]])]
    centers[moved] = after
    # Only a per-row aggregate leaves this temporary view. No synthetic edges.
    nearest = {i: min(math.dist(p, q) for j, q in centers.items() if j != i)
               for i, p in centers.items()}
    if not all(map(math.isfinite, nearest.values())):
        raise ValueError("Non-finite translated distance")
    return dict(moved_id=moved, original_center=before, translated_center=after,
                nearest_dist_center_px=nearest)


def execute(call, query, graph, gates):
    semantic = semantic_plan(call)
    resolution = board_selectors.resolve(semantic, graph["E"])
    if resolution["errors"]:
        raise ValueError(str(resolution["errors"]))
    ids = set(resolution["target"]["ids"])
    nodes = [n for n in graph["E"] if n["id"] in ids]
    if call["tool"] == "aggregate":
        return board_aggregates.execute(call, query, graph, gates, nodes, resolution)
    if call["tool"] == "read":
        return _read(call, nodes)
    return _edit(call, query, nodes, gates)


def answer_instructions(call):
    if call["tool"] == "aggregate":
        return board_aggregates.answer_instructions(call)
    if call["tool"] == "edit":
        return """工具已在本题临时视图内完成一次平移。E 中保留原始观测，原图距离不用于平移后判定。
nearest_dist_center_px 是每个候选到最近其他对象的平移后 HBB 中心欧氏距离。按题目半径逐行比较，每个合格对象只选一次，包括移动对象。
计数按 objects 提交全部合格 ID，relation 为 null，reference_ids 为空。reason 写出数量。evidence 逐一引用所有候选在原图 E 中的 center，使用原始坐标，包括移动前的中心。不要把临时计算结果作为图中边或节点证据。"""
    if call["attribute"] == LENGTH and call["mode"] in {"min", "max"}:
        return """比较 read 返回的所有长轴长度。提交 answer_type="number"，answer 为题定精度的长度，unit="pixel"，relation=null。
必须填写 calculation={"operation":"axis_length_px","operand_ids":["所选对象ID"]}，仅一个操作数。evidence 至少引用所选对象的 attributes.axis_length_px 原始值，不得用中心距离代替。"""
    return "引用 read 结果时，节点证据的 attribute 必须完整复制工具返回的 attribute 路径。"
