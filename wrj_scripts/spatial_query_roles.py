"""Conservative query-only role/constraint planner for Exp8 Spatial_v2.

Pilot support is an explicitly enumerated set of *public question text forms*;
this is not a learned or general natural-language parser. The exact public forms
contain no object IDs, coordinates, image identifiers, private plans or answer
values. Matching only normalizes whitespace and terminal punctuation. Unknown
forms fail closed, except the existing strict legacy single/multi-direction
parser is accepted for compatible object-selection queries. In particular, an
axis is not a directed heading, and bbox areas/overlap are not mask evidence.

The plan says which evidence to retain, never which candidate satisfies a
constraint. Stage1 sees only independent/dependent reference descriptions and
E; Stage2 sees the original query and projected evidence. The candidate-pair
flag is deliberately false for these supported star/multi-star tasks; queries
requiring other pairs must not silently be treated as star queries.
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from rs_agent.categories import canonical_category

if __package__:
    from .landmark_roles_query import parse_landmark_roles
else:
    from landmark_roles_query import parse_landmark_roles

# Preserve both signs of every requested axis. The downstream model, not
# Python, determines which direction/sign actually satisfies the question.
X = ("left", "right")
Y = ("above", "below")
XY = X + Y
DIST = ("dist_center_px",)
AXIS = ("axis_angle_difference",)
AREA = ("area_greater_than", "area_less_than")
# Mask topology claims require observed areas and intersection evidence; a
# missing positive edge is not a negative/topological observation.
INSIDE = ("mask_inside", "mask_contains", "intersection_area_px2", "mask_coverage_fraction")
OUTSIDE = ("mask_disjoint", "intersection_area_px2", "mask_coverage_fraction")
OVERLAP = ("mask_partial_overlap", "mask_intersects", "mask_disjoint", "intersection_area_px2", "mask_coverage_fraction")
SUPPORTED_ANSWER_KINDS = {
    "bboxes", "ordered_bboxes", "count", "direction", "distance_px",
    "area_px2", "area_difference_px2", "boolean",
}


def _normalize(query):
    if not isinstance(query, str):
        return ""
    # Terminal punctuation is cosmetic; punctuation inside a query can be
    # semantically relevant (e.g. multiple clauses), so leave it untouched.
    return re.sub(r"\s+", "", query).rstrip("。？！?!")


def _role(role_id, category, description, required=("center",), depends=()):
    label = canonical_category(category)
    if label.startswith("unmapped:"):
        raise ValueError(f"Noncanonical role category {category!r}")
    return {
        "role_id": role_id,
        "description": description,
        "category": label,
        "depends_on": list(depends),
        "required_attributes": list(dict.fromkeys(("id", "category", *required))),
    }


def _constraint(role_id, relations):
    return {"role_id": role_id, "relations": list(dict.fromkeys(relations))}


def _pair(source_role, target_role, relations):
    return {"roles": [source_role, target_role], "source_role": source_role,
            "target_role": target_role, "relations": list(dict.fromkeys(relations))}


def _plan(answer_kind, roles, target=None, constraints=(), pairs=(), *,
          target_attrs=(), rank=None, top_k=None, selection="all_matching",
          candidate_pair_required=False, source="pilot_public_template_v1"):
    if answer_kind not in SUPPORTED_ANSWER_KINDS:
        raise ValueError(f"Unsupported answer kind {answer_kind!r}")
    label = canonical_category(target) if target is not None else None
    if label and label.startswith("unmapped:"):
        raise ValueError(f"Noncanonical target category {target!r}")
    return {
        "status": "ready",
        "reason": None,
        "parser_source": source,
        "roles": list(roles),
        "target_category": label,
        "target_required_attributes": list(dict.fromkeys(("id", "category", *target_attrs))) if label else [],
        "constraints": list(constraints),
        "reference_pairs": list(pairs),
        "candidate_pair_required": candidate_pair_required,
        "answer_kind": answer_kind,
        "typed_answer_kind": answer_kind,
        "selection": selection,
        "rank": rank,
        "top_k": top_k,
        "landmark_count": len(roles),
    }


def _unsupported(answer_kind, reason, error_code="unsupported_query"):
    return {
        "status": "unsupported_query", "reason": reason, "error_code": error_code,
        "parser_source": "none", "roles": [], "target_category": None,
        "target_required_attributes": [], "constraints": [], "reference_pairs": [],
        "candidate_pair_required": False, "answer_kind": answer_kind,
        "typed_answer_kind": answer_kind, "selection": None, "rank": None,
        "top_k": None, "landmark_count": 0,
    }


def _single(kind, reference_category, description, target_category, relations,
            *, rank=None, k=None, target_attrs=(), selection="all_matching", ref_attrs=("center",)):
    return _plan(kind, [_role("L1", reference_category, description, ref_attrs)], target_category,
                 [_constraint("L1", relations)], target_attrs=target_attrs,
                 rank=rank, top_k=k, selection=selection)


# Exact public-question forms from the active Pilot revision. Explicit rules
# document each role and relation family. No task IDs, dataset paths, gold or
# private plans are needed by parse_spatial_query().
_TEMPLATES = {}


def _register(query, plan):
    key = _normalize(query)
    if not key or key in _TEMPLATES:
        raise ValueError("Invalid or duplicate public question template")
    _TEMPLATES[key] = plan


_register("图中位于下方的那个储罐的面积比上方那个储罐的面积大多少平方像素？", _plan(
    "area_difference_px2", [
        _role("L1", "storagetank", "仅在恰有两座储罐且中心纵坐标不相同时，定位纵坐标较大（下方）者"),
        _role("L2", "storagetank", "仅在恰有两座储罐且中心纵坐标不相同时，定位纵坐标较小（上方）者"),
    ], pairs=[_pair("L1", "L2", AREA)], selection="reference_pair_measurement"))

_register("面积较大的储罐中心位于另一座储罐的哪个方向？", _plan(
    "direction", [
        _role("L1", "storagetank", "仅在恰有两座可确认类别的储罐且都有真实掩膜面积时，定位面积较大者；不要使用框面积", ("area_px2",)),
        _role("L2", "storagetank", "定位这两座储罐中的另一座（不是 L1）", (), ("L1",)),
    ], pairs=[_pair("L1", "L2", XY)], selection="reference_pair_direction"))

_register("位于立交桥右上方的服务区是哪一个？", _single(
    "bboxes", "overpass", "图中唯一立交桥", "expressway-service-area", XY,
    selection="unique_matching", target_attrs=("center", "bbox")))

# The two river-area tasks describe the region by its center-relative position.
# If the above-dam region or bridge is not unique, the locator must not guess.
_dam = lambda: _role("L1", "dam", "图中唯一水坝")
_above_river = lambda: _role("L2", "river_corridor", "位于 L1 水坝中心上方的唯一河道区域", ("center",), ("L1",))
_bridge = lambda: _role("L3", "bridge", "图中唯一桥梁", ())
_register("图中的桥梁是否横跨了水坝上方的河道区域？", _plan(
    "boolean", [_dam(), _above_river(), _bridge()], pairs=[
        _pair("L2", "L1", Y),
        _pair("L3", "L2", ("bridge_spans_corridor", *OVERLAP)),
    ], selection="reference_pair_boolean"))
_register("水坝上方的河道范围与桥梁重叠的区域，面积是多少平方像素？", _plan(
    "area_px2", [_dam(), _above_river(), _bridge()], pairs=[
        _pair("L2", "L1", Y), _pair("L3", "L2", ("intersection_area_px2",)),
    ], selection="reference_pair_measurement"))
_register("位于水坝右下方的那座桥梁，是否与水坝右下方的河道范围部分重叠？", _plan(
    "boolean", [_dam(),
        _role("L2", "bridge", "定位 L1 水坝中心右下方唯一桥梁", ("center",), ("L1",)),
        _role("L3", "river_corridor", "定位 L1 水坝中心右下方唯一河道区域", ("center",), ("L1",)),
    ], pairs=[_pair("L2", "L1", XY), _pair("L3", "L1", XY),
              _pair("L2", "L3", OVERLAP)], selection="reference_pair_boolean"))
_register("图中的两座桥梁是平行关系么？", _plan(
    "boolean", [
        _role("L1", "bridge", "仅当图中恰有两座桥梁时，按对象 ID 字符串顺序为两桥命名，L1 为第一座；顺序仅用于对称关系绑定", ()),
        _role("L2", "bridge", "这两座桥梁中的另一座（与 L1 不同）", (), ("L1",)),
    ], pairs=[_pair("L1", "L2", AXIS)], selection="reference_pair_boolean"))

_register("找到距离田径场左上方、中心距离它最近的一块棒球场", _single(
    "bboxes", "groundtrackfield", "图中唯一田径场", "baseballfield", XY + DIST,
    rank="nearest", k=1, selection="top_k", target_attrs=("center", "bbox")))
_register("找到田径场左上方，面积最大的一块棒球场。", _single(
    "bboxes", "groundtrackfield", "图中唯一田径场", "baseballfield", XY,
    rank="largest_area", k=1, selection="top_k", target_attrs=("area_px2", "bbox")))
_register("找到距离篮球场最近的一辆车。", _single(
    "bboxes", "basketballcourt", "图中唯一篮球场", "vehicle", DIST,
    rank="nearest", k=1, selection="top_k", target_attrs=("center", "bbox")))
_register("找出与图中最右侧网球场长轴方向一致的车辆？", _single(
    "bboxes", "tenniscourt", "图中中心横坐标最大的网球场", "vehicle", AXIS,
    target_attrs=("axis_status", "axis_orientation_deg", "bbox")))

_register("找出图中最大的一艘船。", _unsupported(
    "bboxes", "这是没有独立地标的全局面积排序任务；不得把待选目标当作 Step1 地标。", "no_fixed_landmark"))
_register("找到与图中最右侧那艘船朝向一致的船", _unsupported(
    "bboxes", "Spatial_v2 的无向长轴不能证明船首的有向朝向；未明确约定时不能把朝向一致悄悄改成轴平行。", "directed_heading_not_supported"))

_register("找到与图中篮球场长轴方向一致的车辆", _single(
    "bboxes", "basketballcourt", "图中唯一篮球场", "vehicle", AXIS,
    target_attrs=("axis_status", "axis_orientation_deg", "bbox")))
_register("图中最下方车辆的右上方有几个篮球场？", _single(
    "count", "vehicle", "图中中心纵坐标最大的车辆", "basketballcourt", XY,
    target_attrs=("center",)))
_register("最右侧储罐左上方、中心距离它最远的储罐是哪一座？", _single(
    "bboxes", "storagetank", "图中中心横坐标最大的储罐", "storagetank", XY + DIST,
    rank="farthest", k=1, selection="top_k", target_attrs=("bbox", "center")))
_register("在最右侧储罐左下方的储罐中，面积较大的一座到最右侧储罐中心的距离是多少像素？", _single(
    "distance_px", "storagetank", "图中中心横坐标最大的储罐", "storagetank", XY + DIST,
    rank="largest_area", k=1, selection="top_k_then_measure", target_attrs=("area_px2", "center")))
_register("找到最下方飞机右上方、中心距离它最近的另一架飞机。", _single(
    "bboxes", "airplane", "图中中心纵坐标最大的飞机", "airplane", XY + DIST,
    rank="nearest", k=1, selection="top_k", target_attrs=("bbox", "center")))
_register("中心距离最上方飞机最近的另一架飞机位于其哪个方向？", _single(
    "direction", "airplane", "图中中心纵坐标最小的飞机", "airplane", XY + DIST,
    rank="nearest", k=1, selection="top_k_then_direction", target_attrs=("center",)))
_register("找到篮球场左下方、中心距离它最远的两块网球场，按从远到近输出边界框。", _single(
    "ordered_bboxes", "basketballcourt", "图中唯一篮球场", "tenniscourt", XY + DIST,
    rank="farthest", k=2, selection="ordered_top_k", target_attrs=("bbox", "center")))
_register("篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？", _plan(
    "count", [_role("L1", "basketballcourt", "图中唯一篮球场"),
        _role("L2", "tenniscourt", "L1 篮球场中心左下方的网球场中，按中心欧氏距离定位距 L1 最近的一块；只完成参照物定位", ("center",), ("L1",))],
    "tenniscourt", [_constraint("L1", Y), _constraint("L2", AXIS)],
    [_pair("L2", "L1", XY + DIST)], target_attrs=("center", "axis_status", "axis_orientation_deg")))
_register("找到最左侧风力发电机右上方、中心距离它最近的两台风力发电机，按从近到远输出边界框。", _single(
    "ordered_bboxes", "windmill", "图中中心横坐标最小的风力发电机", "windmill", XY + DIST,
    rank="nearest", k=2, selection="ordered_top_k", target_attrs=("bbox", "center")))
_register("最左侧的风车右上方的风车有多少个", _single(
    "count", "windmill", "图中中心横坐标最小的风车", "windmill", XY, target_attrs=("center",)))
_register("找到最右侧那艘船上方、中心距离它最近的两辆车，按从近到远输出边界框。", _single(
    "ordered_bboxes", "ship", "图中中心横坐标最大的船", "vehicle", Y + DIST,
    rank="nearest", k=2, selection="ordered_top_k", target_attrs=("bbox", "center")))
_register("长轴与最右侧那艘船平行、且中心位于它下方的车辆有几辆？", _single(
    "count", "ship", "图中中心横坐标最大的船", "vehicle", Y + AXIS,
    target_attrs=("center", "axis_status", "axis_orientation_deg")))
_register("完整位于上方服务区内的车辆中，中心距离下方服务区最近的一辆车是哪辆？", _plan(
    "bboxes", [_role("L1", "expressway-service-area", "若恰有两个服务区且中心纵坐标不同，定位其中上方（纵坐标较小）者"),
               _role("L2", "expressway-service-area", "若恰有两个服务区且中心纵坐标不同，定位其中下方（纵坐标较大）者")],
    "vehicle", [_constraint("L1", INSIDE), _constraint("L2", DIST)],
    target_attrs=("area_px2", "center", "bbox"), rank="nearest", top_k=1, selection="top_k"))
_register("位于下方服务区之外的车辆中，面积较大的一辆车是哪辆？给出边界框。", _single(
    "bboxes", "expressway-service-area", "若恰有两个服务区且中心纵坐标不同，定位其中下方（纵坐标较大）者", "vehicle", OUTSIDE,
    rank="largest_area", k=1, selection="top_k", target_attrs=("area_px2", "bbox")))

# Former public SR26 was a useful independent-reference direction example. Keep
# it as an explicit, query-only compatible form, not a stale replacement for the
# current SR26 counting question.
_register("中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个方向？", _plan(
    "direction", [_role("L1", "windmill", "图中最左侧风力发电机"),
                  _role("L2", "windmill", "图中最右侧风力发电机")], "windmill",
    [_constraint("L1", DIST), _constraint("L2", XY)], target_attrs=("center",),
    rank="nearest", top_k=1, selection="top_k_then_direction"))


def _legacy_plan(query, answer_kind):
    """Reuse the validated legacy grammar only for compatible bbox outputs."""
    if answer_kind not in (None, "bboxes", "ordered_bboxes"):
        return _unsupported(answer_kind, "该公开题型尚无可验证的任务角色分解。")
    old = parse_landmark_roles(query)
    if old.get("status") != "ready":
        return _unsupported(answer_kind, old.get("error", "无法解析固定地标及必要关系。"))
    if not old.get("roles"):
        return _unsupported(answer_kind, "没有固定地标。", "no_fixed_landmark")
    rank, k = old.get("rank"), old.get("top_k")
    inferred_kind = answer_kind or "bboxes"
    if inferred_kind == "ordered_bboxes" and not rank:
        return _unsupported(answer_kind, "有序输出必须具有明确距离排序规则。")
    roles = [_role(r["role_id"], r["reference_category"], r["reference_expression"]) for r in old["roles"]]
    constraints = []
    for c in old.get("constraints", []):
        parts = set(c["direction"].split("_"))
        if not parts or not parts.issubset(set(XY)):
            return _unsupported(answer_kind, "不支持的方位轴。")
        relations = (() if not parts.intersection(X) else X) + (() if not parts.intersection(Y) else Y)
        if rank:
            relations += DIST
        constraints.append(_constraint(c["role_id"], relations))
    return _plan(inferred_kind, roles, old["target_category"], constraints,
                 target_attrs=("bbox", "center"), rank=rank, top_k=k,
                 selection="ordered_top_k" if inferred_kind == "ordered_bboxes" else "top_k" if rank else "all_matching",
                 source="validated_legacy_direction_grammar")


def parse_spatial_query(query, answer_kind=None):
    """Return a query-only plan; never look up scene/answer data.

    ``answer_kind`` is the public answer schema, not an answer. If it disagrees
    with a known text template, reject the projection rather than applying an
    inappropriate output schema. All results are newly copied objects.
    """
    key = _normalize(query)
    if not key:
        return _unsupported(answer_kind, "问题必须为非空字符串。", "invalid_query")
    if answer_kind is not None and answer_kind not in SUPPORTED_ANSWER_KINDS:
        return _unsupported(answer_kind, "未支持的公开答案类型。", "unsupported_answer_kind")
    if key in _TEMPLATES:
        plan = copy.deepcopy(_TEMPLATES[key])
        if answer_kind is not None and plan["answer_kind"] != answer_kind:
            return _unsupported(answer_kind, "已知问句与公开答案类型不一致。", "answer_kind_mismatch")
        return plan
    return _legacy_plan(query, answer_kind)
