"""Exp9 E-only role-localized input and conservative landmark verification.

The locator receives only the observed candidates of each reference category
and the attributes needed by that reference's query-only rule. It never sees
the downstream target, original question or V. Verification checks a claimed
binding against observed E and never supplies a corrected binding or answer.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path
import sys

SRC = str(Path(__file__).resolve().parents[1] / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from rs_agent.categories import canonical_category

if __package__:
    from .exp8_runtime import compact, _response_content
else:
    from exp8_runtime import compact, _response_content


LOCATOR_SYSTEM_V9 = """你是地标实体定位助手，只处理下面每个 role_id 的参照定位描述、定位规则及该类别的观测候选。候选仅按类别筛选，未替你判断极值或方位。role_candidates 是从原图 E 提取的最小观测视图，不是完整图；候选顺序不代表空间或距离顺序。没有最终目标、原问题或 V，不回答任何后续任务。
先核对角色类别及定位规则；图像 x 向右、y 向下，center.0 是中心 x，center.1 是中心 y。min/max 表示最小/最大，category_count 若提供则要求该类别候选数恰好相等；tie_break 仅在主极值并列时使用。真实 attributes.area_px2 是掩膜前景像素面积，缺失不可用框面积猜测。id_order 仅用于对明确要求两座同类物体的对称关系角色命名。若规则依赖另一角色，先定位依赖角色，再按指定的中心相对方向及欧氏距离定位当前角色，other_of 指同类中的另一座。distinct_pairs 的角色必须不同。
候选属性缺失会明确列于 missing_attributes，未映射类别数也有单独标记；无法从观测确证唯一绑定、类别集合不确定、并列无有效判据或缺少依赖证据时不要补造属性或猜测 ID。所有已要求角色均唯一确定时立刻输出严格 JSON：{"status":"found","landmarks":{"角色ID":"候选对象ID"}}；任一角色不明确输出 {"status":"ambiguous","landmarks":{}}。不得输出最终目标、推理过程或 Markdown。"""

_EXTREME_FIELDS = {"center.0", "center.1", "attributes.area_px2"}
_DIRECTIONS = {"left", "right", "above", "below"}
_DEPENDENT = {"other_of", "dependent_unique_direction", "dependent_nearest_direction"}
_RULE_TYPES = {"unique", "extreme", "other_of", "dependent_unique_direction",
               "dependent_nearest_direction", "id_order"}
_RETAINABLE = {"id", "category", "center", "bbox", "attributes.area_px2", "attributes.axis_status",
               "attributes.axis_orientation_deg"}
_MISSING = object()


class _LocatorIssue(ValueError):
    def __init__(self, status, reason, role_id=None):
        super().__init__(reason)
        self.status, self.reason, self.role_id = status, reason, role_id


def _raise(status, reason, role_id=None):
    raise _LocatorIssue(status, reason, role_id)


def _category(label):
    if not isinstance(label, str) or not label.strip():
        return None
    value = canonical_category(label)
    return None if value.startswith("unmapped:") else value


def _field_path(field):
    # A coordinate component is exposed as the original center vector; never
    # synthesize an altered center, area, direction, distance or bounding box.
    if field in {"center.0", "center.1"}:
        return "center"
    if field in {"area_px2", "axis_status", "axis_orientation_deg"}:
        return "attributes." + field
    if field not in _RETAINABLE:
        _raise("unsupported_rule", "unknown_required_attribute:" + str(field))
    return field


def _value(obj, path):
    for key in path.split("."):
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        elif isinstance(obj, list) and key in ("0", "1") and int(key) < len(obj):
            obj = obj[int(key)]
        else:
            return _MISSING
    return obj


def _finite(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _available(node, path):
    value = _value(node, path)
    if value is _MISSING or value is None:
        return False
    if path in ("id", "category"):
        return isinstance(value, str) and bool(value.strip())
    if path == "center":
        return isinstance(value, list) and len(value) == 2 and all(_finite(x) for x in value)
    if path == "bbox":
        return (isinstance(value, list) and len(value) == 4 and all(_finite(x) for x in value)
                and value[0] < value[2] and value[1] < value[3])
    if path == "attributes.area_px2":
        return type(value) is int and value > 0 and _value(node, "attributes.area_unit") == "pixel^2"
    if path == "attributes.axis_status":
        return value == "valid"
    if path == "attributes.axis_orientation_deg":
        return (_finite(value) and 0 <= value < 180
                and _value(node, "attributes.axis_status") == "valid")
    return False


def _copy_field(dst, path, value):
    keys = path.split(".")
    for key in keys[:-1]:
        dst = dst.setdefault(key, {})
    dst[keys[-1]] = copy.deepcopy(value)


def _graph_entities(graph):
    # Do not invoke the whole-graph validator here: by design the locator's
    # evidence domain is E alone. The downstream pipeline validates the source
    # Spatial_v2 graph before entering this routine.
    if not isinstance(graph, dict) or not isinstance(graph.get("E"), list):
        _raise("invalid_graph", "missing_entity_list")
    nodes, unmapped = {}, []
    for node in graph["E"]:
        if (not isinstance(node, dict) or not isinstance(node.get("id"), str)
                or not node["id"].strip() or node["id"] in nodes):
            _raise("invalid_graph", "invalid_or_duplicate_entity_id")
        nodes[node["id"]] = node
        if _category(node.get("category")) is None:
            unmapped.append(node)
    return nodes, unmapped


def _rule_schema(role, roles):
    rid, rule = role["role_id"], role.get("locator_rule")
    if not isinstance(rule, dict) or rule.get("kind") not in _RULE_TYPES:
        _raise("unsupported_rule", "unknown_locator_rule", rid)
    kind = rule["kind"]
    allowed = {"kind", "category_count"}
    if "category_count" in rule and (type(rule["category_count"]) is not int or rule["category_count"] < 1):
        _raise("unsupported_rule", "invalid_category_count", rid)
    if kind == "unique" and rule.get("category_count", 1) != 1:
        _raise("unsupported_rule", "unique_requires_one_candidate", rid)
    if kind == "extreme":
        allowed |= {"attribute", "order", "tie_break"}
        if rule.get("attribute") not in _EXTREME_FIELDS or rule.get("order") not in {"min", "max"}:
            _raise("unsupported_rule", "invalid_extremum_rule", rid)
        if "tie_break" in rule:
            tie = rule["tie_break"]
            if (not isinstance(tie, dict) or set(tie) != {"attribute", "order"}
                    or tie["attribute"] not in _EXTREME_FIELDS or tie["order"] not in {"min", "max"}):
                _raise("unsupported_rule", "invalid_tie_break", rid)
    elif kind == "id_order":
        allowed.add("order")
        if rule.get("order") not in {"min", "max"} or rule.get("category_count") != 2:
            _raise("unsupported_rule", "id_order_only_for_explicit_pair", rid)
    elif kind in _DEPENDENT:
        allowed.add("reference_role")
        ref = rule.get("reference_role")
        if not isinstance(ref, str) or ref == rid or ref not in roles or ref not in role["depends_on"]:
            _raise("unsupported_rule", "unresolved_role_dependency", rid)
        if kind == "other_of":
            if (_category(role["category"]) != _category(roles[ref]["category"])
                    or rule.get("category_count", 2) != 2):
                _raise("unsupported_rule", "other_requires_same_category_pair", rid)
        else:
            allowed.add("directions")
            dirs = rule.get("directions")
            if (not isinstance(dirs, list) or not dirs or any(d not in _DIRECTIONS for d in dirs)
                    or len(dirs) != len(set(dirs)) or len(set(dirs) & {"left", "right"}) > 1
                    or len(set(dirs) & {"above", "below"}) > 1):
                _raise("unsupported_rule", "invalid_direction_dependencies", rid)
    if set(rule) - allowed:
        _raise("unsupported_rule", "unexpected_locator_rule_fields", rid)
    if kind not in _DEPENDENT and role["depends_on"]:
        _raise("unsupported_rule", "unexpected_dependencies_for_independent_rule", rid)
    if kind in _DEPENDENT and role["depends_on"] != [rule["reference_role"]]:
        _raise("unsupported_rule", "dependency_list_not_equal_to_rule", rid)


def _task_roles(task):
    if (not isinstance(task, dict) or task.get("status") != "ready"
            or not isinstance(task.get("roles"), list) or not task["roles"]):
        _raise("unsupported_rule", "missing_ready_landmark_roles")
    roles = {}
    for role in task["roles"]:
        if not isinstance(role, dict):
            _raise("unsupported_rule", "invalid_role")
        rid = role.get("role_id")
        if (not isinstance(rid, str) or not rid.strip() or rid in roles
                or not _category(role.get("category")) or not isinstance(role.get("description"), str)
                or not role["description"].strip()):
            _raise("unsupported_rule", "invalid_or_duplicate_role", rid)
        deps = role.get("depends_on", [])
        if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps) or len(deps) != len(set(deps)):
            _raise("unsupported_rule", "bad_dependency_list", rid)
        roles[rid] = {**role, "depends_on": deps}
    for role in roles.values():
        _rule_schema(role, roles)
    complete, visiting = set(), set()
    def visit(rid):
        if rid in visiting:
            _raise("unsupported_rule", "cyclic_role_dependency", rid)
        if rid in complete:
            return
        visiting.add(rid)
        for ref in roles[rid]["depends_on"]:
            if ref not in roles:
                _raise("unsupported_rule", "unknown_role_dependency", rid)
            visit(ref)
        visiting.remove(rid)
        complete.add(rid)
    for rid in roles:
        visit(rid)
    pairs = task.get("distinct_pairs", [])
    if (not isinstance(pairs, list) or any(not isinstance(p, list) or len(p) != 2
            or any(not isinstance(r, str) or r not in roles for r in p) or p[0] == p[1] for p in pairs)):
        _raise("unsupported_rule", "bad_distinct_role_pairs")
    return roles, pairs


def _role_fields(roles):
    fields = {}
    for rid, role in roles.items():
        declared = role.get("required_attributes", [])
        if not isinstance(declared, list) or any(not isinstance(x, str) for x in declared):
            _raise("unsupported_rule", "bad_required_attributes", rid)
        fields[rid] = list(dict.fromkeys(["id", "category", *(_field_path(x) for x in declared)]))
    def add(role, field):
        field = _field_path(field)
        if field not in fields[role]:
            fields[role].append(field)
    for rid, role in roles.items():
        rule = role["locator_rule"]
        if rule["kind"] == "extreme":
            add(rid, rule["attribute"])
            if "tie_break" in rule:
                add(rid, rule["tie_break"]["attribute"])
        if rule["kind"] in {"dependent_unique_direction", "dependent_nearest_direction"}:
            add(rid, "center")
            add(rule["reference_role"], "center")
    return fields


def _candidates(nodes, role):
    return [node for node in nodes.values() if _category(node.get("category")) == _category(role["category"])]


def prepare_locator_v9(graph, task):
    """Prepare a minimal role-grouped E-only request, or explicit failure.

    Missing fields are listed, and available raw fields are copied unchanged.
    Category filtering does not inspect any coordinates or rank candidates.
    """
    try:
        nodes, unmapped = _graph_entities(graph)
        roles, pairs = _task_roles(task)
        fields = _role_fields(roles)
        role_specs, groups, coverage = [], {}, {}
        for rid, role in roles.items():
            role_specs.append({"role_id": rid, "description": role["description"],
                               "category": _category(role["category"]), "depends_on": copy.deepcopy(role["depends_on"]),
                               "locator_rule": copy.deepcopy(role["locator_rule"]),
                               "required_attributes": list(fields[rid])})
            candidates = []
            missing_counts = {field: 0 for field in fields[rid]}
            for node in _candidates(nodes, role):
                candidate = {}; missing = []
                for field in fields[rid]:
                    raw = _value(node, field)
                    if not _available(node, field):
                        missing.append(field)
                        missing_counts[field] += 1
                    # Keep literal observed fields even if marked unreliable;
                    # never insert a fabricated coordinate or measured value.
                    if raw is not _MISSING:
                        _copy_field(candidate, field, raw)
                    if field == "attributes.area_px2":
                        unit = _value(node, "attributes.area_unit")
                        if unit is not _MISSING:
                            _copy_field(candidate, "attributes.area_unit", unit)
                    if field == "attributes.axis_orientation_deg":
                        status = _value(node, "attributes.axis_status")
                        if status is not _MISSING:
                            _copy_field(candidate, "attributes.axis_status", status)
                candidate["missing_attributes"] = missing
                candidates.append(candidate)
            groups[rid] = candidates
            coverage[rid] = {"candidate_count": len(candidates), "required_attributes": fields[rid],
                             "missing_counts": {k: n for k, n in missing_counts.items() if n}}
        body = {"landmark_queries": role_specs, "distinct_pairs": copy.deepcopy(pairs),
                "role_candidates": groups, "unmapped_category_count": len(unmapped)}
        messages = [{"role": "system", "content": LOCATOR_SYSTEM_V9}, {"role": "user", "content": compact(body)}]
        return messages, {"status": "ready", "source_node_count": len(nodes), "unmapped_category_count": len(unmapped),
                          "roles": coverage, "target_query_exposed": False, "edges_exposed": False,
                          "selection_mode": "category_only_no_rank_or_direction_filter"}
    except _LocatorIssue as error:
        return None, {"status": error.status, "reason": error.reason, "role_id": error.role_id}
    except (TypeError, ValueError, KeyError, OverflowError) as error:
        return None, {"status": "unsupported_rule", "reason": type(error).__name__ + ":" + str(error)}


def _all_fields(candidates, path, rid):
    if any(not _available(node, path) for node in candidates):
        _raise("insufficient_evidence", "missing_candidate_attribute:" + path, rid)


def _unique_binding(candidates, chosen, rid, *, reason):
    if not candidates:
        _raise("insufficient_evidence", "no_observed_candidate:" + reason, rid)
    if len(candidates) > 1:
        _raise("ambiguous", "not_unique:" + reason, rid)
    if chosen["id"] != candidates[0]["id"]:
        _raise("invalid_binding", "violates_locator_rule:" + reason, rid)


def _extrema(candidates, attribute, order, rid):
    _all_fields(candidates, _field_path(attribute), rid)
    values = [_value(node, attribute) for node in candidates]
    if not all(_finite(v) for v in values):
        _raise("insufficient_evidence", "missing_extremum_measurement", rid)
    extreme = (min if order == "min" else max)(values)
    # Exact equality of the actual stored measurements. Do not change native
    # graph geometry by introducing a new spatial tolerance policy.
    return [node for node, value in zip(candidates, values) if value == extreme]


def _direction_match(node, ref, directions):
    x, y = node["center"]; rx, ry = ref["center"]
    observed = {"left": x < rx, "right": x > rx, "above": y < ry, "below": y > ry}
    return all(observed[d] for d in directions)


def _verify_rule(node, candidates, role, nodes, bindings):
    rid, rule = role["role_id"], role["locator_rule"]
    if not candidates:
        _raise("insufficient_evidence", "no_observed_category_candidate", rid)
    requested_count = rule.get("category_count")
    if requested_count is not None and len(candidates) != requested_count:
        _raise("insufficient_evidence" if len(candidates) < requested_count else "ambiguous",
               "required_category_count_not_met", rid)
    kind = rule["kind"]
    if kind == "unique":
        _unique_binding(candidates, node, rid, reason="unique_category")
    elif kind == "extreme":
        matching = _extrema(candidates, rule["attribute"], rule["order"], rid)
        if len(matching) > 1 and "tie_break" in rule:
            tie = rule["tie_break"]
            matching = _extrema(matching, tie["attribute"], tie["order"], rid)
        _unique_binding(matching, node, rid, reason="extreme")
    elif kind == "id_order":
        expected = (min if rule["order"] == "min" else max)(n["id"] for n in candidates)
        if node["id"] != expected:
            _raise("invalid_binding", "violates_explicit_pair_naming", rid)
    else:
        ref = nodes[bindings[rule["reference_role"]]]
        others = [n for n in candidates if n["id"] != ref["id"]]
        if kind == "other_of":
            _unique_binding(others, node, rid, reason="other_of")
        else:
            _all_fields([ref, *others], "center", rid)
            matching = [n for n in others if _direction_match(n, ref, rule["directions"])]
            if kind == "dependent_nearest_direction" and matching:
                rx, ry = ref["center"]
                lengths = [math.hypot(n["center"][0] - rx, n["center"][1] - ry) for n in matching]
                best = min(lengths)
                matching = [n for n, value in zip(matching, lengths) if value == best]
            _unique_binding(matching, node, rid, reason=kind)


def validate_locator_v9(response, graph, task):
    """Validate a model's claimed binding; never return a substitute binding.

    Extrema/comparison rules are evaluated solely to test the claim on the
    observed E graph. The audit records the raw model map and failure reason,
    not an expected/corrected object ID. No task answer is computed.
    """
    audit = {"status": None, "observed_graph_only": True, "binding_corrected": False,
             "validated_roles": [], "raw_landmarks": None}
    try:
        nodes, unmapped = _graph_entities(graph)
        roles, pairs = _task_roles(task)
        fields = _role_fields(roles)
        audit["unmapped_category_count"] = len(unmapped)
        audit["unmapped_object_ids"] = [n["id"] for n in unmapped]
        audit["unmapped_role_checks"] = {}
        try:
            value = _response_content(response)
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            _raise("invalid_response", str(error))
        if not isinstance(value, dict) or set(value) != {"status", "landmarks"}:
            _raise("invalid_response", "invalid_landmark_response_envelope")
        status, bindings = value["status"], value["landmarks"]
        if isinstance(bindings, dict):
            audit["raw_landmarks"] = copy.deepcopy(bindings)
        if status in ("ambiguous", "no_landmark") and bindings == {}:
            audit.update(status=status, reason="model_abstained")
            return status, {}, audit
        if (status != "found" or not isinstance(bindings, dict) or set(bindings) != set(roles)
                or any(not isinstance(i, str) or not i.strip() for i in bindings.values())):
            _raise("invalid_response", "missing_or_invalid_role_mapping")
        for rid, role in roles.items():
            if bindings[rid] not in nodes:
                _raise("invalid_binding", "unknown_object_id", rid)
            selected = nodes[bindings[rid]]
            if _category(selected.get("category")) != _category(role["category"]):
                _raise("invalid_binding", "role_category_mismatch", rid)
            if any(not _available(selected, field) for field in fields[rid]):
                _raise("insufficient_evidence", "selected_required_attribute_missing", rid)
        for a, b in pairs:
            if bindings[a] == bindings[b]:
                _raise("invalid_binding", "required_distinct_roles_bound_to_same_object", a)
        verified = set()
        def visit(rid):
            if rid in verified:
                return
            role = roles[rid]
            for dep in role["depends_on"]:
                visit(dep)
            selected = nodes[bindings[rid]]
            candidates = _candidates(nodes, role)
            _verify_rule(selected, candidates, role, nodes, bindings)
            if unmapped:
                # Unknowns cannot supply a missing candidate or a binding. They
                # can only challenge an already valid claim. For these rules
                # adding all possible competitors covers ties, missing data,
                # competing extrema, dependencies and exact-count constraints.
                try:
                    _verify_rule(selected, candidates + unmapped, role, nodes, bindings)
                except _LocatorIssue as issue:
                    audit["unmapped_role_checks"][rid] = {
                        "status": "potential_conflict", "reason": issue.reason}
                    _raise("insufficient_evidence", "unmapped_observed_categories", rid)
                audit["unmapped_role_checks"][rid] = {"status": "binding_unchanged"}
            audit["validated_roles"].append(rid)
            verified.add(rid)
        for rid in roles:
            visit(rid)
        audit.update(status="found", reason="all_observed_role_rules_verified")
        return "found", copy.deepcopy(bindings), audit
    except _LocatorIssue as error:
        audit.update(status=error.status, reason=error.reason, role_id=error.role_id)
        return error.status, {}, audit
    except (TypeError, ValueError, KeyError, OverflowError) as error:
        audit.update(status="unsupported_rule", reason=type(error).__name__ + ":" + str(error))
        return "unsupported_rule", {}, audit

