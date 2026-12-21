"""Exp9 query-only plans with executable, auditable landmark requirements.

Exp8's public-question templates and validated legacy direction grammar remain
unchanged. This adapter attaches structured localization rules and task-side
semantics. It also admits a bounded attribute-only branch and explicit unions
of independent target clauses. It neither reads scenes/labels nor binds IDs,
chooses target objects, generates new geometry, or repairs model predictions.
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from rs_agent.categories import canonical_category
from rs_agent.query_graph import ALIASES
from rs_agent.spatial_operators import boundary_distance_requested, operator_for_query

if __package__:
    from . import spatial_query_roles as base
    from .landmark_roles_query import parse_landmark_roles
else:
    import spatial_query_roles as base
    from landmark_roles_query import parse_landmark_roles


def _norm(query):
    return base._normalize(query)


def _unique():
    return {"kind": "unique", "category_count": 1}


def _extreme(attribute, order, count=None, tie_break=None):
    rule = {"kind": "extreme", "attribute": attribute, "order": order}
    if count is not None:
        rule["category_count"] = count
    if tie_break is not None:
        rule["tie_break"] = tie_break
    return rule


def _other(reference_role):
    return {"kind": "other_of", "reference_role": reference_role, "category_count": 2}


def _direction(reference_role, directions, nearest=False):
    return {"kind": "dependent_nearest_direction" if nearest else "dependent_unique_direction",
            "reference_role": reference_role, "directions": list(directions)}


# Exact role-description forms emitted by Exp8's reviewed public templates.
# Mapping full descriptions instead of parsing a phrase by a substring keeps
# the new validator aligned with the original plan, incl. exact two-object
# cardinality constraints. If Exp8 changes templates, new forms fail closed.
_PILOT_LOCATORS = {
    "仅在恰有两座储罐且中心纵坐标不相同时，定位纵坐标较大（下方）者": _extreme("center.1", "max", 2),
    "仅在恰有两座储罐且中心纵坐标不相同时，定位纵坐标较小（上方）者": _extreme("center.1", "min", 2),
    "仅在恰有两座可确认类别的储罐且都有真实掩膜面积时，定位面积较大者；不要使用框面积": _extreme("attributes.area_px2", "max", 2),
    "定位这两座储罐中的另一座（不是 L1）": _other("L1"),
    "图中唯一立交桥": _unique(),
    "图中唯一水坝": _unique(),
    "位于 L1 水坝中心上方的唯一河道区域": _direction("L1", ("above",)),
    "图中唯一桥梁": _unique(),
    "定位 L1 水坝中心右下方唯一桥梁": _direction("L1", ("right", "below")),
    "定位 L1 水坝中心右下方唯一河道区域": _direction("L1", ("right", "below")),
    "仅当图中恰有两座桥梁时，按对象 ID 字符串顺序为两桥命名，L1 为第一座；顺序仅用于对称关系绑定": {"kind": "id_order", "order": "min", "category_count": 2},
    "这两座桥梁中的另一座（与 L1 不同）": _other("L1"),
    "图中唯一田径场": _unique(),
    "图中唯一篮球场": _unique(),
    "图中中心横坐标最大的网球场": _extreme("center.0", "max"),
    "图中中心纵坐标最大的车辆": _extreme("center.1", "max"),
    "图中中心横坐标最大的储罐": _extreme("center.0", "max"),
    "图中中心纵坐标最大的飞机": _extreme("center.1", "max"),
    "图中中心纵坐标最小的飞机": _extreme("center.1", "min"),
    "L1 篮球场中心左下方的网球场中，按中心欧氏距离定位距 L1 最近的一块；只完成参照物定位": _direction("L1", ("left", "below"), True),
    "图中中心横坐标最小的风力发电机": _extreme("center.0", "min"),
    "图中中心横坐标最小的风车": _extreme("center.0", "min"),
    "图中中心横坐标最大的船": _extreme("center.0", "max"),
    "若恰有两个服务区且中心纵坐标不同，定位其中上方（纵坐标较小）者": _extreme("center.1", "min", 2),
    "若恰有两个服务区且中心纵坐标不同，定位其中下方（纵坐标较大）者": _extreme("center.1", "max", 2),
    "图中最左侧风力发电机": _extreme("center.0", "min"),
    "图中最右侧风力发电机": _extreme("center.0", "max"),
}

_MODES = {
    "top": ("center.1", "min"), "bottom": ("center.1", "max"),
    "leftmost": ("center.0", "min"), "rightmost": ("center.0", "max"),
}


def _legacy_locator(role):
    mode, tie = role.get("reference_mode"), role.get("reference_tie_break")
    if mode == "unique" and tie is None:
        return _unique()
    if mode == "unique" and tie in _MODES:
        # Legacy parser's exact semantics for an otherwise non-extremal role:
        # the explicit tie rule is only applied if several candidates exist.
        # An extremum over one or more candidates is equivalent in that case.
        return _extreme(*_MODES[tie])
    if mode not in _MODES or (tie is not None and tie not in _MODES):
        raise ValueError("unsupported_legacy_locator_mode")
    attr, order = _MODES[mode]
    tie_break = None if tie is None else {"attribute": _MODES[tie][0], "order": _MODES[tie][1]}
    return _extreme(attr, order, tie_break=tie_break)


def _minimal_attrs(rule):
    fields = ["id", "category"]
    for attribute in (rule.get("attribute"), (rule.get("tie_break") or {}).get("attribute")):
        if attribute in ("center.0", "center.1") and "center" not in fields:
            fields.append("center")
        elif attribute == "attributes.area_px2" and "area_px2" not in fields:
            fields.append("area_px2")
    if rule["kind"] in ("dependent_unique_direction", "dependent_nearest_direction"):
        if "center" not in fields:
            fields.append("center")
    return fields


# Each item: exact public text, role-specific target direction signs, optional
# required non-directional predicate. Exp8 relations are intentionally broad
# (both signs for evidence selection), while `directions` carries desired signs
# for checking *claimed* witnesses; it does not remove candidates.
_PILOT_CONSTRAINTS = {}


def _constraint_form(query, forms):
    _PILOT_CONSTRAINTS[_norm(query)] = forms


_constraint_form("位于立交桥右上方的服务区是哪一个？", {"L1": {"directions": ["right", "above"]}})
_constraint_form("找到距离田径场左上方、中心距离它最近的一块棒球场", {"L1": {"directions": ["left", "above"]}})
_constraint_form("找到田径场左上方，面积最大的一块棒球场。", {"L1": {"directions": ["left", "above"]}})
_constraint_form("找到距离篮球场最近的一辆车。", {"L1": {}})
_constraint_form("找出与图中最右侧网球场长轴方向一致的车辆？", {"L1": {"predicate": "parallel"}})
_constraint_form("找到与图中篮球场长轴方向一致的车辆", {"L1": {"predicate": "parallel"}})
_constraint_form("图中最下方车辆的右上方有几个篮球场？", {"L1": {"directions": ["right", "above"]}})
_constraint_form("最右侧储罐左上方、中心距离它最远的储罐是哪一座？", {"L1": {"directions": ["left", "above"]}})
_constraint_form("在最右侧储罐左下方的储罐中，面积较大的一座到最右侧储罐中心的距离是多少像素？", {"L1": {"directions": ["left", "below"]}})
_constraint_form("找到最下方飞机右上方、中心距离它最近的另一架飞机。", {"L1": {"directions": ["right", "above"]}})
_constraint_form("中心距离最上方飞机最近的另一架飞机位于其哪个方向？", {"L1": {}})
_constraint_form("找到篮球场左下方、中心距离它最远的两块网球场，按从远到近输出边界框。", {"L1": {"directions": ["left", "below"]}})
_constraint_form("篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？", {"L1": {"directions": ["above"]}, "L2": {"predicate": "parallel"}})
_constraint_form("找到最左侧风力发电机右上方、中心距离它最近的两台风力发电机，按从近到远输出边界框。", {"L1": {"directions": ["right", "above"]}})
_constraint_form("最左侧的风车右上方的风车有多少个", {"L1": {"directions": ["right", "above"]}})
_constraint_form("找到最右侧那艘船上方、中心距离它最近的两辆车，按从近到远输出边界框。", {"L1": {"directions": ["above"]}})
_constraint_form("长轴与最右侧那艘船平行、且中心位于它下方的车辆有几辆？", {"L1": {"directions": ["below"], "predicate": "parallel"}})
_constraint_form("完整位于上方服务区内的车辆中，中心距离下方服务区最近的一辆车是哪辆？", {"L1": {"predicate": "mask_inside"}, "L2": {}})
_constraint_form("位于下方服务区之外的车辆中，面积较大的一辆车是哪辆？给出边界框。", {"L1": {"predicate": "mask_disjoint"}})
_constraint_form("中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个方向？", {"L1": {}, "L2": {}})


def _unsupported(query, kind, reason, code="unsupported_v9_plan"):
    p = base._unsupported(kind, reason, code)
    p.update(route_kind="unsupported", distinct_pairs=[], target_groups=[], semantic_intent=None)
    return p


def _attribute_plan(kind, category, rule):
    rank = None if rule["kind"] == "count" else "largest_area" if rule["order"] == "max" else "smallest_area"
    plan = base._plan(kind, [], category, [], target_attrs=() if rule["kind"] == "count" else ("area_px2", "bbox"),
                      rank=rank, top_k=rule.get("top_k"), selection="all_matching" if rank is None else "top_k",
                      source="v9_attribute_only_grammar")
    plan.update(route_kind="attribute_only", attribute_rule=rule, distinct_pairs=[], target_groups=[],
                semantic_intent={"kind": "count", "scope": "attribute_only"} if kind == "count" else None)
    return plan


# Restrict newly admitted generic forms to exact category aliases and explicit
# category-count / physical mask-area descriptions. Except the reviewed SR15
# public form, never interpret vague `最大` as area by guessing.
_CATEGORY_ALIAS = {re.sub(r"\s+", "", alias).casefold(): canonical_category(cat)
                   for cat, aliases in ALIASES.items() for alias in aliases}
_CATEGORY_ = "(?:" + "|".join(re.escape(k) for k in sorted(_CATEGORY_ALIAS, key=lambda x: (-len(x),x))) + ")"
_UNITS = "[辆艘架座块个台处]"
_COUNT_PATTERNS = (
    re.compile(rf"(?:图中|图片中|图像中)(?P<category>{_CATEGORY_})(?:有)?(?:多少{_UNITS}?|几{_UNITS})", re.I),
    re.compile(rf"(?:图中|图片中|图像中)有(?:多少{_UNITS}?|几{_UNITS})(?P<category>{_CATEGORY_})", re.I),
)
_AREA_PATTERN = re.compile(rf"(?:请)?(?:找出|找到|标出)(?:图中|图片中|图像中)面积(?P<order>最大|最小)的(?:一{_UNITS})?(?P<category>{_CATEGORY_})", re.I)


def _parse_attribute_only(query, answer_kind):
    key = _norm(query)
    if key == _norm("找出图中最大的一艘船。"):
        if answer_kind not in (None, "bboxes"):
            return _unsupported(query, answer_kind, "公开题目与面积排序答案类型不一致。", "answer_kind_mismatch")
        return _attribute_plan("bboxes", "ship", {"kind": "area_extreme", "attribute": "attributes.area_px2", "order": "max", "top_k": 1})
    for pattern in _COUNT_PATTERNS:
        m = pattern.fullmatch(key)
        if m:
            if answer_kind not in (None, "count"):
                return _unsupported(query, answer_kind, "公开题目和计数类型不一致。", "answer_kind_mismatch")
            cat = _CATEGORY_ALIAS[m["category"].casefold()]
            return _attribute_plan("count", cat, {"kind": "count"})
    m = _AREA_PATTERN.fullmatch(key)
    if m:
        if answer_kind not in (None, "bboxes"):
            return _unsupported(query, answer_kind, "公开题目与面积排序答案类型不一致。", "answer_kind_mismatch")
        cat = _CATEGORY_ALIAS[m["category"].casefold()]
        return _attribute_plan("bboxes", cat, {"kind": "area_extreme", "attribute": "attributes.area_px2", "order": "max" if m["order"] == "最大" else "min", "top_k": 1})
    return None


def _append_distinct(pairs, a, b):
    if a != b and [a, b] not in pairs and [b, a] not in pairs:
        pairs.append([a, b])


def _semantic_intent(plan):
    """Identify claim operands without choosing the subject or evaluating it."""
    kind = plan["answer_kind"]
    if kind == "count":
        return {"kind": "count"}
    if kind == "direction":
        for pair in plan["reference_pairs"]:
            if set(pair["relations"]) & set(base.XY):
                return {"kind": "direction", "subject_role": pair["source_role"], "reference_role": pair["target_role"]}
        candidates = [c["role_id"] for c in plan["constraints"] if set(c["relations"]) & set(base.XY)]
        ranks = [c["role_id"] for c in plan["constraints"] if "dist_center_px" in c["relations"]]
        if len(candidates) == 1 and len(ranks) == 1:
            return {"kind": "direction", "reference_role": candidates[0], "selection_role": ranks[0]}
    if kind == "distance_px":
        refs = [c["role_id"] for c in plan["constraints"] if "dist_center_px" in c["relations"]]
        if len(refs) == 1:
            return {"kind": "distance", "reference_role": refs[0], "relation": "dist_center_px"}
    if kind == "boolean":
        for pair in plan["reference_pairs"]:
            relations = set(pair["relations"])
            relation = ("bridge_spans_corridor" if "bridge_spans_corridor" in relations else
                        "mask_partial_overlap" if "mask_partial_overlap" in relations else
                        "parallel" if "axis_angle_difference" in relations else None)
            if relation is not None:
                return {"kind": "boolean", "relation": relation, "subject_role": pair["source_role"], "reference_role": pair["target_role"]}
    if kind in ("area_px2", "area_difference_px2"):
        for pair in plan["reference_pairs"]:
            relations = set(pair["relations"])
            operation = ("intersection" if kind == "area_px2" and "intersection_area_px2" in relations else
                         "subtract" if kind == "area_difference_px2" and "area_greater_than" in relations else None)
            if operation is not None:
                return {"kind": "area", "operation": operation, "subject_role": pair["source_role"], "reference_role": pair["target_role"]}
    return None


def _attach_rules(query, original):
    plan = copy.deepcopy(original)
    legacy = original.get("parser_source") == "validated_legacy_direction_grammar"
    if legacy:
        source = parse_landmark_roles(query)
        if source.get("status") != "ready" or len(source["roles"]) != len(plan["roles"]):
            raise ValueError("legacy_rule_plan_mismatch")
        by_id = {r["role_id"]: r for r in source["roles"]}
        desired = {c["role_id"]: {"directions": c["direction"].split("_")} for c in source["constraints"]}
    else:
        by_id = None
        desired = _PILOT_CONSTRAINTS.get(_norm(query), {})
    for role in plan["roles"]:
        if legacy:
            rule = _legacy_locator(by_id[role["role_id"]])
        else:
            rule = copy.deepcopy(_PILOT_LOCATORS.get(role["description"]))
            if not rule:
                raise ValueError("unsupported_public_locator_description")
        role["locator_rule"] = rule
        role["required_attributes"] = _minimal_attrs(rule)
    if set(desired) != {c["role_id"] for c in plan["constraints"]}:
        raise ValueError("unsupported_or_incomplete_constraint_form")
    for constraint in plan["constraints"]:
        constraint.update(copy.deepcopy(desired[constraint["role_id"]]))
    # Dependent direction locators need both their candidate centers and the
    # prior bound role center; retain this on every candidate of that role.
    roles = {r["role_id"]: r for r in plan["roles"]}
    pairs = []
    for role in plan["roles"]:
        rule = role["locator_rule"]
        dependent = rule.get("reference_role")
        if dependent is not None:
            if rule["kind"].startswith("dependent_") and "center" not in roles[dependent]["required_attributes"]:
                roles[dependent]["required_attributes"].append("center")
            _append_distinct(pairs, role["role_id"], dependent)
    for pair in plan["reference_pairs"]:
        _append_distinct(pairs, pair["source_role"], pair["target_role"])
    if _norm(query) == _norm("中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个方向？"):
        _append_distinct(pairs, "L1", "L2")
    plan.update(route_kind="landmarks", distinct_pairs=pairs, target_groups=[], semantic_intent=_semantic_intent(plan))
    return plan


def _explicit_union(query, answer_kind):
    """Independent full target clauses plus explicit union output only.

    Example: 找到最左侧篮球场右侧的所有车辆；找到最右侧网球场左侧的所有船；合并输出所有目标。
    No implicit AND/OR, same-category unions/rank mixing or ordered combined
    results. Each clause must independently pass the existing direction parser.
    """
    key = _norm(query)
    suffix = re.search(r"[；;，,]合并输出(?:所有目标|边界框)$", key)
    if suffix is None:
        return None
    if answer_kind not in (None, "bboxes"):
        return _unsupported(query, answer_kind, "显式合并仅支持无序对象列表。", "answer_kind_mismatch")
    # Semicolon separates complete instructions; not a free-form split of
    # comma/and which may mean a conjunction on one target group.
    clauses = re.split(r"[；;]", key[:suffix.start()])
    if not 2 <= len(clauses) <= 4 or any(not c for c in clauses):
        return _unsupported(query, "bboxes", "合并任务要求2至4个分号分隔的完整子句。")
    roles, groups, pairs, seen_cats = [], [], [], set()
    for i, clause in enumerate(clauses, 1):
        if not re.match(r"^(?:请)?(?:找到|找出|标出|标记|圈出|寻找)", clause):
            return _unsupported(query, "bboxes", "每个合并子句必须是独立目标选择指令。")
        raw = base.parse_spatial_query(clause, "bboxes")
        if raw.get("status") != "ready" or raw.get("parser_source") != "validated_legacy_direction_grammar" or raw["rank"] is not None or not raw.get("target_category"):
            return _unsupported(query, "bboxes", "仅支持完整独立、无排名的中心方位子句。")
        if raw["target_category"] in seen_cats:
            return _unsupported(query, "bboxes", "显式合并暂限不同目标类别，以免歧义合并。")
        seen_cats.add(raw["target_category"])
        part = _attach_rules(clause, raw)
        remap = {}
        for r in part["roles"]:
            # Equal category/predicate can be the same role across independent
            # clauses. This is a query-text operation, not object association.
            same = next((x for x in roles if x["category"] == r["category"] and x["locator_rule"] == r["locator_rule"]), None)
            if same is None:
                same = copy.deepcopy(r)
                same["role_id"] = f"L{len(roles)+1}"
                roles.append(same)
            remap[r["role_id"]] = same["role_id"]
        for a, b in part["distinct_pairs"]:
            _append_distinct(pairs, remap[a], remap[b])
        constraints = [{**c, "role_id": remap[c["role_id"]]} for c in part["constraints"]]
        groups.append({"target_role_id": f"T{i}", "category": part["target_category"],
                       "constraints": constraints, "target_required_attributes": part["target_required_attributes"],
                       "selection": "all_matching", "rank": None, "top_k": None})
    p = base._plan("bboxes", roles, selection="explicit_target_union", source="v9_explicit_independent_union")
    p.update(route_kind="landmarks", distinct_pairs=pairs, target_groups=groups, semantic_intent=None)
    return p


def parse_spatial_query_v9(query, answer_kind=None):
    """Query-only plan, with no graph access or answer computation."""
    try:
        if boundary_distance_requested(query):
            return _unsupported(query, answer_kind, "本项目距离统一采用 HBB 中心距离。", "boundary_distance_not_supported")
        operator = operator_for_query(query, answer_kind)
        if operator is not None:
            return {"status": "ready", "route_kind": "spatial_operator", "answer_kind": operator["answer_kind"],
                    "operator": operator, "roles": [], "constraints": []}
        attribute = _parse_attribute_only(query, answer_kind)
        if attribute is not None:
            return attribute
        union = _explicit_union(query, answer_kind)
        if union is not None:
            return union
        original = base.parse_spatial_query(query, answer_kind)
        if original["status"] != "ready" or not original["roles"]:
            return _unsupported(query, original.get("answer_kind"), original.get("reason"), original.get("error_code", "unsupported_query"))
        return _attach_rules(query, original)
    except (TypeError, KeyError, ValueError) as exc:
        return _unsupported(query, answer_kind, f"定位/约束规则尚未以可验证方式定义：{exc}")
