"""Question-scoped tools that preserve the original nodes and relations."""
from __future__ import annotations

import math
import re
from itertools import combinations

from ..spatial_graph import number
from . import board_aggregates, board_selectors

READ_PATHS = {"category", "center", "bbox", "attributes.heading", "attributes.color",
              "attributes.axis_length_px", "attributes.axis_orientation_deg", "attributes.area_px2",
              "attributes.infield_shape", "attributes.green_infield_visible", "attributes.bridge_side"}
LENGTH = "attributes.axis_length_px"
SHIFTS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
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
        # This is only an intent. The model has not seen any object IDs yet.
        if (set(call) != {"tool", "category", "description", "radius_px"}
                or not isinstance(call["description"], str) or not call["description"].strip()
                or not number(call["radius_px"]) or call["radius_px"] < 0):
            raise ValueError("Expected a moving object description and an inclusive radius")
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


def validate_translation(call, candidates, query, radius):
    """Check the model's binding and translation, without choosing a replacement ID."""
    if (not isinstance(call, dict) or set(call) != {"tool", "operation", "object_id", "delta_x", "delta_y"}
            or call["tool"] != "edit" or call["operation"] != "translate"
            or not isinstance(call["object_id"], str) or call["object_id"] not in candidates):
        raise ValueError("Translation requires a model-selected candidate ID")
    dx, dy = call["delta_x"], call["delta_y"]
    if not number(dx) or not number(dy) or bool(dx) == bool(dy):
        raise ValueError("Expected one nonzero cardinal displacement")
    pixels = abs(dx or dy)
    direction = next(k for k, (x, y) in SHIFTS.items() if (x * pixels, y * pixels) == (dx, dy))
    # Do not let a generated argument invent a displacement or a threshold.
    amounts = [float(x) for x in re.findall(r"(?<![-\d.])(\d+(?:\.\d+)?)\s*(?:pixels?|px|像素)", query, re.I)]
    for value in (pixels, radius):
        if value not in amounts:
            raise ValueError("Translation and radius must both be explicit pixel quantities")
        amounts.remove(value)
    if amounts or not re.search(r"\b(?:move|moves|moved|shift|translate)\b|移动|平移", query, re.I):
        raise ValueError("Only one explicit translation with one radius is supported")
    if re.search(r"\b(?:strictly|less than|more than|exclusive|at least two)\b|严格|小于(?!等于)|大于(?!等于)", query, re.I):
        raise ValueError("Only inclusive nearest-neighbor upper bounds are supported")
    directions = dict(left="左", right="右", up="上", down="下")
    # Strip compound positions before checking the direction of motion.
    motion = re.sub(r"\b(?:upper|lower|top|bottom)[ -](?:left|right)\b", "", query, flags=re.I)
    if not re.search(rf"\b{direction}(?:wards?)?\b|[向往朝]{directions[direction]}", motion, re.I):
        raise ValueError("The shift direction is not supported by the question")
    # Reject a swapped radius and shift when the threshold is explicit.
    threshold = re.search(r"(?:within|at most|不超过|≤|<=)\s*(\d+(?:\.\d+)?)\s*(?:pixels?|px|像素)", query, re.I)
    if threshold and float(threshold[1]) != radius:
        raise ValueError("The radius disagrees with the stated upper bound")
    suffix = re.search(r"(\d+(?:\.\d+)?)\s*(?:pixels?|px)\s+or less\b", query, re.I)
    if suffix and float(suffix[1]) != radius:
        raise ValueError("The radius disagrees with the stated upper bound")


def _edit(call, centers):
    """Apply a bound translation to a private HBB-center view. No search or ranking."""
    moved = call["object_id"]
    before = centers[moved]
    after = [before[0] + call["delta_x"], before[1] + call["delta_y"]]
    if not all(map(math.isfinite, after)):
        raise ValueError("Non-finite translated center")
    centers[moved] = after
    return dict(moved_id=moved, original_center=before, translated_center=after)


def _translated_distances(graph, gates, centers, moved):
    """Reuse projected measurements for untouched pairs and refresh incident pairs once."""
    ids = list(centers)
    if (len(gates) != 1 or gates[0]["board"] != "metric" or gates[0]["layers"] != ["dist_center_px"]
            or gates[0]["mode"] not in {"candidate_pair", "global"}
            or gates[0]["rows"] != ids or gates[0]["columns"] != ids or len(ids) < 2):
        raise ValueError("Translation requires the complete within-category distance Gate")
    original = {frozenset((e["source"], e["target"])): e["value"]
                for e in graph["V"] if e["relation"] == "dist_center_px"}
    nearest = dict.fromkeys(ids, math.inf)
    updated = {}
    for i, j in combinations(ids, 2):
        if moved in (i, j):
            d = math.dist(centers[i], centers[j])
            updated[j if i == moved else i] = d
        else:
            d = original.get(frozenset((i, j)))
        if not number(d):
            raise ValueError("Missing or invalid center distance")
        nearest[i] = min(nearest[i], d)
        nearest[j] = min(nearest[j], d)
    return dict(nearest_dist_center_px=nearest, updated_distances_from_moved_px=updated)


def execute(plan, query, graph):
    call, gates = plan["tool_call"], plan["gates"]
    intent = plan["edit_intent"] if call["tool"] == "edit" else call
    semantic = semantic_plan(intent)
    resolution = board_selectors.resolve(semantic, graph["E"])
    if resolution["errors"]:
        raise ValueError(str(resolution["errors"]))
    ids = set(resolution["target"]["ids"])
    nodes = [n for n in graph["E"] if n["id"] in ids]
    if call["tool"] == "aggregate":
        return board_aggregates.execute(call, query, graph, gates, nodes, resolution)
    if call["tool"] == "read":
        return _read(call, nodes)
    validate_translation(call, ids, query, intent["radius_px"])
    centers = {n["id"]: n["center"] for n in nodes}
    result = _edit(call, centers)
    result.update(_translated_distances(graph, gates, centers, result["moved_id"]))
    result["radius_px"] = intent["radius_px"]
    return result


def answer_instructions(call):
    if call["tool"] == "aggregate":
        return board_aggregates.answer_instructions(call)
    if call["tool"] == "edit":
        return """工具已在本题临时视图内完成一次平移。E 中保留原始观测，原图距离不用于平移后判定。
nearest_dist_center_px 是每个候选到最近其他对象的平移后 HBB 中心欧氏距离。按 radius_px 逐行比较，每个合格对象只选一次，包括移动对象。以 moved_id 为准，不重新定位。reason 列出合格 ID，answer 与之完全一致。
计数按 objects 提交全部合格 ID，relation 为 null，reference_ids 为空。reason 写出数量。evidence 逐一引用所有候选在原图 E 中的 center，使用原始坐标，包括移动前的中心。不要把临时计算结果作为图中边或节点证据。"""
    if call["attribute"] == LENGTH and call["mode"] in {"min", "max"}:
        return """比较 read 返回的所有长轴长度。提交 answer_type="number"，answer 为题定精度的长度，unit="pixel"，relation=null。
必须填写 calculation={"operation":"axis_length_px","operand_ids":["所选对象ID"]}，仅一个操作数。evidence 至少引用所选对象的 attributes.axis_length_px 原始值，不得用中心距离代替。"""
    return "引用 read 结果时，节点证据的 attribute 必须完整复制工具返回的 attribute 路径。"
