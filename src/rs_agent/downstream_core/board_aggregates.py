"""Model-selected reductions over complete observed sets and existing Board edges."""
from __future__ import annotations

import math
import re

from . import board_masks, board_selectors

# Fields beyond tool, operation and category. These also constrain the local
# planner, with the same runtime checks for clients without constrained decoding.
PARAMETERS = {
    "count_difference": {"other_category": None},
    "group_count": {"attribute": {"attributes.bridge_side", "attributes.color", "attributes.heading"}},
    "half_share": {"side": {"left", "right", "upper", "lower"}},
    "quadrant_max": {},
    "visible_shape": {},
    "axis_length_difference_px": {},
    "coverage": {"other_category": None, "color": None},
    "compact_groups": {},
    "connected": {},
}
UNITS = {"count_difference": "count", "half_share": "fraction", "axis_length_difference_px": "pixel",
         "coverage": "fraction"}
LAYERS = {"compact_groups": {"dist_center_px", "axis_angle_difference"}, "coverage": {"mask_coverage_fraction"}}


def schemas(record, choices):
    for op, args in PARAMETERS.items():
        fields = dict(tool=choices(["aggregate"]), operation=choices([op]), category={"type": "string"})
        if op == "group_count":
            # Bridge side is a lane attribute. Select the grouping field before the class.
            category = fields.pop("category")
            yield record(dict(**fields, attribute=choices(["attributes.bridge_side"]), category=choices(["traffic_lane"])))
            yield record(dict(**fields, attribute=choices(args["attribute"] - {"attributes.bridge_side"}), category=category))
            continue
        fields.update({k: choices(v) if v else {"type": "string"} for k, v in args.items()})
        yield record(fields)


def semantic_plan(call, target):
    op = call.get("operation")
    if op not in PARAMETERS or set(call) != {"tool", "operation", "category", *PARAMETERS[op]}:
        raise ValueError("Invalid aggregation arguments")
    for key, allowed in PARAMETERS[op].items():
        arg = call[key]
        if (not isinstance(arg, str) or (key != "color" and not arg.strip()) or (allowed and arg not in allowed)):
            raise ValueError(f"Invalid aggregation parameter: {key}")
    refs, relations = [], []
    if op == "group_count" and call["attribute"] == "attributes.bridge_side" and call["category"] != "traffic_lane":
        raise ValueError("Bridge-side lane counts require traffic_lane nodes")
    if op == "coverage":
        target["operator"] = "unique"
        ref = dict(role_id="R1", category=call["other_category"], description="覆盖物", operator="unique")
        if call["color"].strip():
            ref["filters"] = {"color": call["color"].strip()}
        refs.append(ref)
        relations.append(dict(board="topology", subject="target", reference="R1", description="主体被覆盖的面积比例"))
    elif op == "compact_groups":
        relations.append(dict(board="metric", subject="target", reference="target", description="连续平行排分组"))
    return dict(target=target, references=refs, relations=relations)


def _point_partition(query, graph, nodes, side=None):
    size = graph["metadata"].get("image_size") or {}
    if not size.get("width") or not size.get("height"):
        raise ValueError("Missing original image size")
    w, h = size["width"], size["height"]
    pts = board_masks.point_pairs(query)
    if len(pts) > 1 or (pts and side):
        raise ValueError("Ambiguous image partition")
    x, y = pts[0] if pts else (w / 2, h / 2)
    if not (0 < x < w and 0 < y < h):
        raise ValueError("Partition outside the original image")
    groups = {k: [] for k in ("upper_left", "upper_right", "lower_left", "lower_right")}
    if side:
        names = ("left", "right") if side in ("left", "right") else ("upper", "lower")
        groups = {k: [] for k in names}
        explicit = set(re.findall(r"\b(upper|lower|left|right)\s+half\b", query.lower()))
        if explicit and explicit != {side}:
            raise ValueError("Requested image half conflicts with the tool call")
    for n in nodes:
        cx, cy = n["center"]
        hor, ver = ("right" if cx >= x else "left"), ("lower" if cy >= y else "upper")
        key = (hor if hor in groups else ver) if side else ver + "_" + hor
        groups[key].append(n["id"])
    counts = {k: len(v) for k, v in groups.items()}
    if not side and list(counts.values()).count(max(counts.values())) > 1:
        raise ValueError("No unique most populated quadrant")
    return dict(split_xy=[x, y], groups=groups, counts=counts, total=len(nodes))


def execute(call, query, graph, gates, nodes, resolution):
    op = call["operation"]
    ids = [n["id"] for n in nodes]
    if op in LAYERS:
        cols = [resolution["bindings"]["R1"]] if op == "coverage" else ids
        if (len(gates) != 1 or set(gates[0]["layers"]) != LAYERS[op]
                or gates[0]["rows"] != ids or gates[0]["columns"] != cols):
            raise ValueError("Incomplete or incorrect aggregation Gate")
    if op == "compact_groups":
        return board_masks.compact_groups(query, graph, nodes)
    if op == "connected":
        return board_masks.connected(query, graph, nodes)
    if op == "coverage":
        src, dst = ids[0], cols[0]
        if src == dst:
            raise ValueError("Coverage requires distinct objects")
        value = next((e["value"] for e in graph["V"] if e["source"] == src and e["target"] == dst
                      and e["relation"] == "mask_coverage_fraction"), None)
        if value is None:
            raise ValueError("Missing directed mask coverage")
        return dict(denominator_id=src, covering_id=dst, mask_coverage_fraction=value, unit="fraction")
    if op in {"half_share", "quadrant_max"}:
        return _point_partition(query, graph, nodes, call.get("side"))
    if op == "count_difference":
        other = dict(category=call["other_category"], operator="all")
        resolved = board_selectors.resolve(dict(target=other, references=[]), graph["E"])["target"]
        if resolved.get("error") or set(ids).intersection(resolved["ids"]):
            raise ValueError("Count difference requires two disjoint observed classes")
        return dict(first_ids=ids, second_ids=resolved["ids"], first_count=len(ids), second_count=len(resolved["ids"]))
    if op == "group_count":
        key = call["attribute"].split(".")[1]
        groups = {}
        for n in nodes:
            v = n["attributes"].get(key)
            if not isinstance(v, str) or not v.strip() or v == "total":
                raise ValueError("Missing or invalid grouping attribute: " + key)
            groups.setdefault(v, []).append(n["id"])
        return dict(groups=groups, counts={k: len(v) for k, v in groups.items()}, total=len(ids))
    if op == "visible_shape":
        values = {}
        for n in nodes:
            attrs = n["attributes"]
            if type(attrs.get("green_infield_visible")) is not bool:
                raise ValueError("Missing green infield visibility")
            if attrs["green_infield_visible"]:
                if not attrs.get("infield_shape"):
                    raise ValueError("Missing visible infield shape")
                values[n["id"]] = attrs["infield_shape"]
        if len(values) != 1:
            raise ValueError("Require exactly one visible green infield")
        return dict(visible_shapes=values)
    if op == "axis_length_difference_px":
        if len(nodes) != 2 or any(n["attributes"].get("axis_status") != "valid" for n in nodes):
            raise ValueError("Require two reliable OBB axes")
        return dict(lengths_px={n["id"]: n["attributes"]["axis_length_px"] for n in nodes})
    raise ValueError("Unsupported aggregation")


def answer_instructions(call):
    op = call["operation"]
    guidance = {
        "count_difference": "用第一类数量减第二类数量。operand_ids 依次列出两类全部 ID，逐一引用 category。",
        "half_share": "用指定半图的数量除以总数。operand_ids 列出全部候选 ID，逐一引用 center。提交 0 到 1 的小数，不乘 100。",
        "axis_length_difference_px": "提交两条原始长轴长度差的绝对值，按题目精度舍入。operand_ids 为两个 ID，逐一引用 attributes.axis_length_px。",
        "coverage": "answer 和边证据的 value 必须原样复制 tool_result.mask_coverage_fraction 的完整小数，禁止截断或提前舍入，禁止乘 100。仅在 reason 中换算百分数并保留两位小数。operand_ids 顺序为分母对象、覆盖物。evidence 只引用一条有向边，source 为 denominator_id，target 为 covering_id，relation 为 mask_coverage_fraction，unit 必须写 fraction。",
        "group_count": "提交各组全部成员的 ID 并集，逐一引用 " + call.get("attribute", "") + "。reason 说明各组数量和总数。",
        "quadrant_max": "选取数量最多的象限，提交该象限内全部对象 ID，逐一引用 center。reason 说明象限名称和各分区数量。",
        "visible_shape": "提交绿色内场可见的对象 ID，引用 attributes.green_infield_visible 和 attributes.infield_shape。reason 写明形状。",
        "compact_groups": "threshold 已扣除题设百分点容差。qualifying_ids 是所有达到阈值的完整组的成员并集。answer 数组必须完整列出 qualifying_ids，不能只交最高一组。仅为这些成员逐一引用 attributes.area_px2。",
        "connected": "两个点的四连通分量编号相同且非零时才连通。提交布尔值。evidence 只写一条节点证据，object_id 为 region，attribute 为 attributes.area_px2，value 为整个区域的 area_px2。分量编号仅写入 reason，不复制分量对象。"
    }
    if op in UNITS:
        form = ('answer_type="number"，unit="' + UNITS[op] + '"，必须写 calculation={"operation":"' +
                op + '","operand_ids":["实际对象ID",...]}。')
    else:
        form = 'answer_type="boolean"。' if op == "connected" else 'answer_type="objects"，answer 为 ID 列表。'
    return "本次聚合沿用原答案协议，relation=null，reference_ids=[]。必须有 evidence 和 reason。" + form + guidance[op]


def verify(call, obs, answer, participants, evidence, query):
    """Check model witnesses against reductions recomputed from the observed graph."""
    op = call["operation"]
    kind = "number" if op in UNITS else "boolean" if op == "connected" else "objects"
    if answer["answer_type"] != kind or answer["relation"] is not None or answer["reference_ids"]:
        raise ValueError("Answer type or role mismatch for " + op)
    if kind == "number" and (answer["calculation"]["operation"] != op or answer["unit"] != UNITS[op]):
        raise ValueError("Wrong calculation for " + op)
    cited = {(e["object_id"], e["attribute"]) for e in evidence if e["kind"] == "node"}
    value = answer["answer"]

    def require(ids, attribute):
        if set(ids) != set(participants):
            raise ValueError("Submitted IDs differ from the complete reduction scope")
        if any((oid, attribute) not in cited for oid in ids):
            raise ValueError("Missing witness for " + attribute)

    if op == "coverage":
        if participants != [obs["denominator_id"], obs["covering_id"]]:
            raise ValueError("Coverage numerator or denominator mismatch")
        # The shared edge check tolerates three fractional digits. Also check
        # that the submitted value preserves the two-decimal percentage.
        percentage = round(100 * value, 2)
        if percentage != round(100 * obs["mask_coverage_fraction"], 2):
            raise ValueError("Submitted coverage loses precision at two decimal percentage places")
        return {"percentage": percentage}
    if op == "count_difference":
        require(obs["first_ids"] + obs["second_ids"], "category")
        if value != obs["first_count"] - obs["second_count"]:
            raise ValueError("Incorrect signed count difference")
    elif op == "group_count":
        require([k for group in obs["groups"].values() for k in group], call["attribute"])
        return {"counts": dict(obs["counts"], total=obs["total"])}
    elif op == "half_share":
        require([k for group in obs["groups"].values() for k in group], "center")
        ratio = obs["counts"][call["side"]] / obs["total"]
        if not math.isclose(ratio, value, rel_tol=0, abs_tol=.00005):
            raise ValueError("Incorrect center fraction")
        return {"percentage": round(100 * value, 2)}
    elif op == "quadrant_max":
        key = max(obs["counts"], key=obs["counts"].get)
        require(obs["groups"][key], "center")
        return {"quadrant": key, "counts": obs["counts"]}
    elif op == "visible_shape":
        require(obs["visible_shapes"], "attributes.green_infield_visible")
        require(obs["visible_shapes"], "attributes.infield_shape")
        return {"attribute": obs["visible_shapes"][participants[0]]}
    elif op == "axis_length_difference_px":
        require(obs["lengths_px"], "attributes.axis_length_px")
        a, b = obs["lengths_px"].values()
        expected = abs(a - b)
        if re.search(r"(two|2)\s+decimal\s+places|[两二2]位小数", query, re.I):
            expected = round(expected, 2)
        if not math.isclose(expected, value, rel_tol=0, abs_tol=1e-6):
            raise ValueError("Incorrect absolute difference of two OBB lengths")
    elif op == "compact_groups":
        best = max(g["compactness"] for g in obs["groups"])
        picked = [g["ids"] for g in obs["groups"] if best - g["compactness"] <= obs["tolerance_pp"] / 100 + 1e-12]
        require([k for ids in picked for k in ids], "attributes.area_px2")
        return {"selected_groups": picked}
    elif op == "connected":
        a, b = obs["components"]
        if (obs["region"], "attributes.area_px2") not in cited or value != (a == b and a != 0):
            raise ValueError("Unverified four-neighbor connectivity claim")
    return {}
