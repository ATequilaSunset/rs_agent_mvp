"""Exp9 answer-claim validation on the actual exposed Spatial_v2 view.

The model still chooses all targets, references and answers. Witness fields
make individual count, direction and distance claims checkable. A bounded
attribute-only count or unique extremum can be validated against all observed
same-category entities, without providing replacement IDs. General spatial
selection completeness and top-k rank remain uncertified. Nothing in this
module fills a missing witness or repairs a model response. The native
Spatial_v2 decoder remains authoritative for object/boolean/area answers.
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
from rs_agent.spatial_graph import CENTER_DIRECTION, mask_relation_values
from rs_agent.spatial_downstream import _verify_evidence
from rs_agent.spatial_operators import DISTANCE_TOLERANCE_PX, operator_guidance, verify_operator_claim, verify_bound_selection

if __package__:
    from .exp8_runtime import compact, _response_content
    from .spatial_adaptive_pipeline import KIND_GUIDANCE, parse_typed_answer
    from .spatial_locator_v9 import _candidates, _verify_rule
else:
    from exp8_runtime import compact, _response_content
    from spatial_adaptive_pipeline import KIND_GUIDANCE, parse_typed_answer
    from spatial_locator_v9 import _candidates, _verify_rule


_WITNESSES = {"count": {"witness_ids"},
              "direction": {"subject_id", "reference_id"},
              "distance_px": {"subject_id", "reference_id"}}
_INVERSE = {"left": "right", "right": "left", "above": "below", "below": "above"}
_DIR_LABELS = {(True, True): "左上方", (True, False): "左下方",
               (False, True): "右上方", (False, False): "右下方"}
_AREA_RELATIONS = {"area_greater_than", "area_less_than"}
_TOPOLOGY = {"mask_inside", "mask_contains", "mask_disjoint", "mask_intersects",
             "mask_partial_overlap", "bridge_spans_corridor"}
_FACT_DISTANCE_TOLERANCE_PX = DISTANCE_TOLERANCE_PX  # measured fact tolerance; benchmark scoring has its own threshold


def _single_direction_reference(kind, task):
    return (kind in {"bboxes", "ordered_bboxes"} and len((task or {}).get("roles", [])) == 1
            and any(c.get("directions") for c in task.get("constraints", [])))


def answer_guidance_v9(kind, task=None, *, inherited=()):
    """Keep the native answer envelope and add only model-produced witnesses."""
    base = KIND_GUIDANCE[kind]
    if kind == "count":
        base += (" 非null答案必须另含 witness_ids（逐个列出自己判断满足条件的对象ID，"
                 "不重复，个数等于answer；0必须给[]）。evidence须支持每个ID，"
                 "并引用与已绑定地标的实际约束证据。不要把未知测量当作不满足。")
    elif kind in {"direction", "distance_px"}:
        needed = [k for k in ("subject_id", "reference_id") if k not in inherited]
        if needed:
            base += " 非null答案还必须填写" + "和".join(needed) + "，使用图中实际实体ID。"
        if kind == "direction":
            base += " 引用两者center或支持完整方向的方位边。某轴坐标相等时须引用两对象center。"
        else:
            base += " 必须选择该主体与参照的实际 dist_center_px 边编号。所有距离统一为 HBB 中心距离。"
    if task and task.get("route_kind") == "attribute_only":
        base += " 本题只需实体属性；面积必须引用attributes.area_px2，类别计数须为每个见证ID引用category。不使用不存在的掩膜面积。"
    if task and task.get("operator"):
        base += " " + operator_guidance(task["operator"])
    if task and task.get("target_groups"):
        base += " 按各目标角色指定的类别/约束分别选择，再返回所有角色目标ID的无序并集；不得将一组的约束套给另一组。"
    if task and (task.get("constraints") or task.get("target_groups")):
        base += " 对每个选中对象引用其所需方位边/两端center、距离、长轴夹角、掩膜交集等任务谓词证据；仅类别证据不足以证明空间约束。"
    if inherited:
        base += " 程序从已核验的地标自动继承 " + "、".join(inherited) + "，你必须省略这些字段。"
    elif task and task.get("roles"):
        base += " 本题由你定位地标。非null答案须在 reference_ids 中按 task_scope.roles 顺序填写每个角色对应的实际实体ID。"
    else:
        base += " 若题目有参照物，请在reference_ids中列出你选择的参照实体ID，使用图中ID，禁止使用角色名。"
    base += " 数值计算的操作数必须符合题意中的角色及顺序。证据不足输出null，不编造见证。"
    return base


INDEXED_EVIDENCE_GUIDANCE = """只输出一个严格 JSON 对象，包含 answer_type、answer、evidence、reason。reason 简述依据。证据不足时 answer=null。
evidence 是列表。关系证据只输出 {"kind":"edge","index":整数}。从 edge_index[主体ID][参照ID][关系名] 直接查编号，编号从0开始，对应当前可见 V 的顺序。若同名边有多个编号，按实际测量选择。程序按编号取回完整原边，不要重写关系、端点、数值或单位。节点证据仍写 {"kind":"node","object_id":"实际ID","attribute":"属性路径","value":实际值}。
每个目标只引用证明任务所需的事实。方位和距离排序题应分别选取每个目标相对参照的所需方位边、对应距离边。所有距离、最近或最远及邻接计算统一使用 HBB 中心欧氏距离 dist_center_px。证据按目标逐一列出，编号不要重复。
顶层 relation 仅用于长轴 parallel/perpendicular 或掩膜拓扑及横跨判断。普通方位、距离排序、属性筛选的顶层 relation 必须为 null 或省略。不要输出 Markdown。"""


def edge_citation_index(view):
    """Prompt-only lookup. Plain V and the lossless table have the same order."""
    index = {}
    for position, edge in enumerate(view["V"]):
        pair = index.setdefault(edge["source"], {}).setdefault(edge["target"], {})
        key = edge["relation"]
        if key not in pair:
            pair[key] = position
        else:
            if not isinstance(pair[key], list):
                pair[key] = [pair[key]]
            pair[key].append(position)
    return index


def inherited_landmark_fields(kind, task, bindings):
    """Use only verified Step1 assignments, never infer an ID from a target."""
    if not bindings:
        return {}
    ordered = [bindings[role["role_id"]] for role in task["roles"]]
    fields = {"reference_ids": list(dict.fromkeys(ordered))}
    if kind in {"direction", "distance_px"}:
        for field, role in zip(("subject_id", "reference_id"), _semantic_pair(task, kind)):
            if role in bindings:
                fields[field] = bindings[role]
    return fields


def resolve_citations_v9(response, view, inherited, audit):
    """Expand model-selected indices into native evidence on a private copy.

    No search for a better edge, inferred inverse, or fallback to the full
    graph. Keep the original model message and the independent answer intact.
    """
    raw = _response_content(response)
    if not isinstance(raw, dict) or not isinstance(raw.get("evidence"), list):
        raise ValueError("Expected a spatial answer with an evidence list")
    audit.update(visible_edges=len(view["V"]), inherited_fields=copy.deepcopy(inherited),
                 raw_edge_indices=[], edge_indices=[], duplicate_edge_indices=[],
                 reference_source="verified_step1" if inherited else "model")
    for key, value in inherited.items():
        if key in raw and raw[key] != value:
            raise ValueError(f"Model supplied {key} conflicting with the verified Step1 binding")
        raw[key] = value
    evidence = []
    seen = set()
    for item in raw["evidence"]:
        if not isinstance(item, dict):
            raise ValueError("Expected an evidence object")
        if item.get("kind") == "node":
            evidence.append(item)
            continue
        if set(item) != {"kind", "index"} or item["kind"] != "edge":
            raise ValueError("Edge citation must select one visible index without rewriting the edge")
        position = item["index"]
        if type(position) is not int or not 0 <= position < len(view["V"]):
            raise ValueError(f"Invalid visible edge index: {position!r}")
        # Deduplicate only validated, identical references within this view.
        # Preserve first-use order and validate every subsequent item as usual.
        audit["raw_edge_indices"].append(position)
        if position in seen:
            audit["duplicate_edge_indices"].append(position)
            continue
        seen.add(position)
        audit["edge_indices"].append(position)
        evidence.append({"kind": "edge", **copy.deepcopy(view["V"][position])})
    raw["evidence"] = evidence
    # The native parser handles all ID, attribute, measurement and role checks.
    choice = response["choices"][0]
    message = {**choice["message"], "content": compact(raw)}
    return {**response, "choices": [{**choice, "message": message}]}, raw


def _role(task, role_id):
    return next((r for r in (task or {}).get("roles", []) if r.get("role_id") == role_id), {})


def _category_matches(node, category):
    if not category:
        return True
    actual = canonical_category(node.get("category"))
    expected = canonical_category(category)
    return not expected.startswith("unmapped:") and actual == expected


def _known_id(i, nodes, label):
    if not isinstance(i, str) or i not in nodes:
        raise ValueError(f"Invalid {label} ID")
    return i


def _validate_bindings(bindings, nodes):
    bindings = {} if bindings is None else bindings
    if not isinstance(bindings, dict):
        raise ValueError("Invalid bound roles")
    for role, i in bindings.items():
        if not isinstance(role, str):
            raise ValueError("Invalid bound role key")
        _known_id(i, nodes, "bound reference")
    return bindings


def _category_scope(task, node):
    """Match one model-selected candidate to its explicit target group(s)."""
    task = task or {}
    groups = task.get("target_groups") or []
    if groups:
        if any(not isinstance(g, dict) or not g.get("category", g.get("target_category")) for g in groups):
            raise ValueError("Invalid target-group category")
        matching = [g for g in groups if _category_matches(node, g.get("category", g.get("target_category")))]
        if not matching:
            raise ValueError("Selected target outside all target-group categories")
        return matching
    if not _category_matches(node, task.get("target_category")):
        raise ValueError("Selected target category disagrees with query scope")
    return [task]


def _center(node):
    center = node.get("center")
    if (not isinstance(center, list) or len(center) != 2 or any(isinstance(v, bool)
            or not isinstance(v, (int, float)) or not math.isfinite(v) for v in center)):
        raise ValueError("Missing observed center")
    return center


def _center_signs(nodes, subject, reference):
    sx, sy = _center(nodes[subject])
    rx, ry = _center(nodes[reference])
    return ({"left"} if sx < rx else {"right"} if sx > rx else set()) | (
            {"above"} if sy < ry else {"below"} if sy > ry else set())


def _direction_label(nodes, subject, reference):
    signs = _center_signs(nodes, subject, reference)
    horizontal = "left" if "left" in signs else "right" if "right" in signs else None
    vertical = "above" if "above" in signs else "below" if "below" in signs else None
    if horizontal and vertical:
        return _DIR_LABELS[(horizontal == "left", vertical == "above")]
    if horizontal:
        return "左侧" if horizontal == "left" else "右侧"
    if vertical:
        return "上方" if vertical == "above" else "下方"
    raise ValueError("Coincident centers do not have a supported non-null direction")


def _node_citation(evidence, oid, attribute):
    return any(e.get("kind") == "node" and e.get("object_id") == oid and
               e.get("attribute") == attribute for e in evidence)


def _center_citations(evidence, subject, reference):
    return _node_citation(evidence, subject, "center") and _node_citation(evidence, reference, "center")


def _pair_citations(evidence, subject, reference, relation, *, reverse_relation=None):
    return [e for e in evidence if e.get("kind") == "edge" and (
        (e.get("source") == subject and e.get("target") == reference and e.get("relation") == relation)
        or (reverse_relation is not None and e.get("source") == reference and e.get("target") == subject
            and e.get("relation") == reverse_relation))]


def _require_directions(nodes, view, evidence, subject, reference, directions):
    if subject == reference:
        raise ValueError("A spatial relation witness cannot refer to itself")
    center_mode = view.get("metadata", {}).get("direction_convention") == CENTER_DIRECTION
    for relation in directions:
        if relation not in _INVERSE:
            raise ValueError("Unsupported direction predicate")
        if center_mode and relation not in _center_signs(nodes, subject, reference):
            raise ValueError("Selected witness has the wrong center-relative direction")
        # Evidence has already been checked against the exposed view, so an
        # original reverse citation is enough only in the center convention.
        if _pair_citations(evidence, subject, reference, relation,
                           reverse_relation=_INVERSE[relation] if center_mode else None):
            continue
        if center_mode and _center_citations(evidence, subject, reference):
            continue
        raise ValueError("Missing citation for required direction predicate")


def _measured_distance(view, evidence, subject, reference, relation):
    """Find a cited observed edge for the model's declared pair, not a closest pair."""
    if relation != "dist_center_px":
        raise ValueError("Only HBB center-to-center distance is supported")
    reverse = relation
    matching = _pair_citations(evidence, subject, reference, relation, reverse_relation=reverse)
    if not matching:
        raise ValueError("Distance answer lacks its declared pair's measured edge citation")
    # Use actual unrounded graph value, not the model's rounded citation. Both
    # orientations of center distance are documented symmetric; a box distance
    # can only use the specified ordered pair.
    actual = [e for e in view["V"] if e.get("relation") == relation and (
        (e["source"] == subject and e["target"] == reference) or
        (reverse is not None and e["source"] == reference and e["target"] == subject))]
    if not actual:
        raise ValueError("Distance measurement absent from exposed graph")
    values = [e.get("value") for e in actual]
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
           or v < 0 for v in values) or any(e.get("unit") != "pixel" for e in actual):
        raise ValueError("Invalid observed pixel distance")
    if any(not math.isclose(v, values[0], rel_tol=0, abs_tol=1e-6) for v in values):
        raise ValueError("Conflicting observed distance measurements")
    return values[0]


def _pair_roles(pair):
    role_order = pair.get("roles")
    if not isinstance(role_order, list) or len(role_order) != 2:
        role_order = [pair.get("source_role"), pair.get("target_role")]
    return tuple(role_order)


def _one_role(task, relations):
    selected = {c.get("role_id") for c in (task or {}).get("constraints", [])
                if relations.intersection(c.get("relations", []))}
    selected.discard(None)
    return next(iter(selected)) if len(selected) == 1 else None


def _semantic_pair(task, kind):
    task = task or {}
    spec = task.get("semantic_intent") or {}
    s, r = spec.get("subject_role"), spec.get("reference_role")
    if s or r:
        return s, r
    if kind == "direction" and task.get("selection") == "reference_pair_direction":
        pairs = task.get("reference_pairs", [])
        if len(pairs) == 1:
            return _pair_roles(pairs[0])
    rels = set(_INVERSE) if kind == "direction" else {"dist_center_px"}
    return None, _one_role(task, rels)


def _require_role(task, bindings, nodes, role_id, oid, label):
    if not role_id:
        return False
    if role_id in bindings and oid != bindings[role_id]:
        raise ValueError(f"Declared {label} disagrees with bound role {role_id}")
    # In direct routing the model chooses the reference. Do not precompute an
    # extremum; only verify its declared category when query roles are known.
    if not _category_matches(nodes[oid], _role(task, role_id).get("category")):
        raise ValueError(f"Declared {label} category disagrees with role {role_id}")
    return role_id in bindings


def _attribute_evidence(task, nodes, evidence, oid):
    rule = (task or {}).get("attribute_rule") or {}
    if rule.get("kind") == "area_extreme":
        area = nodes[oid].get("attributes", {}).get("area_px2")
        if type(area) is not int or area < 0 or not _node_citation(evidence, oid, "attributes.area_px2"):
            raise ValueError("Claimed area-ranked target has no cited mask area")
    elif rule.get("kind") == "count" and not _node_citation(evidence, oid, "category"):
        raise ValueError("Attribute count witness needs a cited category")


def _attribute_only_consistency(task, nodes, raw, audit):
    """Bounded checking of a *claimed* scalar/unique target, not answer repair."""
    if not task or task.get("route_kind") != "attribute_only":
        return
    rule = task.get("attribute_rule") or {}
    category = task.get("target_category")
    if not category or canonical_category(category).startswith("unmapped:"):
        raise ValueError("Attribute task category is unrecognized")
    if any(canonical_category(n.get("category")).startswith("unmapped:") for n in nodes.values()):
        raise ValueError("Unknown observed category prevents certified attribute-only claim")
    matched = [n for n in nodes.values() if _category_matches(n, category)]
    if rule.get("kind") == "count":
        # No replacement answer or expected IDs are emitted; only certify the
        # model's witness completeness over the OBSERVED category entities.
        if set(raw.get("witness_ids", [])) != {n["id"] for n in matched}:
            raise ValueError("Attribute count witnesses do not cover observed category scope")
        audit["selection_completeness"] = "verified_observed_category_only"
    elif rule.get("kind") == "area_extreme":
        order = rule.get("order", rule.get("mode"))
        if rule.get("attribute") != "attributes.area_px2" or order not in {"min", "max"} or rule.get("top_k") != 1:
            raise ValueError("Unsupported attribute-only area comparison rule")
        areas = [n.get("attributes", {}).get("area_px2") for n in matched]
        if not areas or any(type(area) is not int or area <= 0 for area in areas):
            raise ValueError("Missing measured mask area for one or more observed candidates")
        if len(raw["answer"]) != 1:
            raise ValueError("Unique area-extremum task requires exactly one claimed target")
        chosen = nodes[raw["answer"][0]]["attributes"]["area_px2"]
        # Compare just the claimed measurement to observed candidate values.
        # Tie or a superior candidate makes the claim invalid; do not supply
        # the alternative ID, which would silently solve the question.
        if areas.count(chosen) != 1 or any((a > chosen if order == "max" else a < chosen) for a in areas):
            raise ValueError("Claimed unique area extremum is not supported over observed candidates")
        audit["ranking_correctness"] = "verified_unique_observed_area_extremum"
        audit["selection_completeness"] = "verified_unique_observed_area_extremum"
    else:
        raise ValueError("Unsupported attribute-only claim")


def _target_witness_constraints(nodes, view, bindings, evidence, oid, groups):
    """Check explicit predicates for a supplied witness; never inspect omitted IDs."""
    for group in groups:
        try:
            if group.get("rank") in {"largest_area", "smallest_area"}:
                area = nodes[oid].get("attributes", {}).get("area_px2")
                if type(area) is not int or area < 0 or not _node_citation(evidence, oid, "attributes.area_px2"):
                    raise ValueError("Selected area-ranked witness needs cited measured mask area")
            for constraint in group.get("constraints", []):
                ref = bindings.get(constraint.get("role_id"))
                if ref is None:
                    continue  # Direct routing lacks fixed role bindings.
                if oid == ref:
                    raise ValueError("Selected witness equals its own reference")
                dirs = constraint.get("directions") or []
                _require_directions(nodes, view, evidence, oid, ref, dirs)
                for relation in set(constraint.get("relations", [])) & {"dist_center_px"}:
                    _measured_distance(view, evidence, oid, ref, relation)
                predicate = constraint.get("predicate")
                axis = constraint.get("axis_relation") or constraint.get("axis_predicate") or predicate
                if axis in {"parallel", "perpendicular"}:
                    citations = _pair_citations(evidence, oid, ref, "axis_angle_difference",
                                                reverse_relation="axis_angle_difference")
                    if not citations:
                        raise ValueError("Selected witness lacks cited axis-angle measurement")
                    actual = [e["value"] for e in view["V"] if e.get("relation") == "axis_angle_difference"
                              and {e.get("source"), e.get("target")} == {oid, ref}]
                    policy = view.get("metadata", {}).get("policy", {})
                    limit = policy.get("parallel_tolerance_deg" if axis == "parallel" else "perpendicular_tolerance_deg")
                    if not actual or limit is None or not all((v if axis == "parallel" else 90-v) <= limit for v in actual):
                        raise ValueError("Selected witness violates measured axis predicate")
                if predicate in {"mask_inside", "mask_disjoint"}:
                    citations = _pair_citations(evidence, oid, ref, "intersection_area_px2",
                                                reverse_relation="intersection_area_px2")
                    areas = [nodes[i].get("attributes", {}).get("area_px2") for i in (oid, ref)]
                    actual = [e["value"] for e in view["V"] if e.get("relation") == "intersection_area_px2"
                              and {e.get("source"), e.get("target")} == {oid, ref}]
                    if (not citations or not actual or any(type(area) is not int or area <= 0 for area in areas)):
                        raise ValueError("Selected witness lacks actual mask measurements and citation")
                    expected = areas[0] if predicate == "mask_inside" else 0
                    if not all(value == expected for value in actual):
                        raise ValueError("Selected witness violates measured mask predicate")
            return
        except ValueError as exc:
            last = exc
    if groups:
        raise last


def _native_pair_consistency(value, kind, view, task, bindings):
    if not task or value["answer"] is None:
        return False
    spec = task.get("semantic_intent") or {}
    if kind == "boolean" and spec.get("kind") == "boolean" and spec.get("relation"):
        if value.get("relation") != spec["relation"]:
            raise ValueError("Boolean relation contradicts parsed task predicate")
    if not bindings:
        return False
    pairs = task.get("reference_pairs", [])
    if kind in {"area_px2", "area_difference_px2"}:
        rels = {"intersection_area_px2"} if kind == "area_px2" else _AREA_RELATIONS
        relevant = [p for p in pairs if rels.intersection(p.get("relations", []))]
        if spec.get("operand_roles"):
            relevant = [{"roles": spec["operand_roles"]}]
        elif spec.get("kind") == "area" and spec.get("subject_role") and spec.get("reference_role"):
            relevant = [{"roles": [spec["subject_role"], spec["reference_role"]]}]
        if len(relevant) == 1:
            a, b = _pair_roles(relevant[0])
            if a in bindings and b in bindings:
                operands = value["calculation"]["operand_ids"]
                expected = [bindings[a], bindings[b]]
                # Intersection is symmetric; subtraction is ordered.
                same = operands == expected if kind == "area_difference_px2" else set(operands) == set(expected)
                if not same:
                    raise ValueError("Calculation operands disagree with bound roles/order")
                return True
        return False
    if kind == "boolean":
        relation = value.get("relation")
        if relation in {"parallel", "perpendicular"}:
            measured, reverse = "axis_angle_difference", "axis_angle_difference"
            relevant = [p for p in pairs if measured in p.get("relations", [])]
        elif relation in _TOPOLOGY:
            relevant = [p for p in pairs if relation in p.get("relations", [])]
            measured = "bridge_spans_corridor" if relation == "bridge_spans_corridor" else "intersection_area_px2"
            reverse = measured if measured == "intersection_area_px2" else None
        else:
            return False
        if spec.get("kind") == "boolean" and spec.get("subject_role") and spec.get("reference_role"):
            relevant = [{"roles": [spec["subject_role"], spec["reference_role"]]}]
        if len(relevant) == 1:
            a, b = _pair_roles(relevant[0])
            if a in bindings and b in bindings:
                if not _pair_citations(value["evidence"], bindings[a], bindings[b], measured, reverse_relation=reverse):
                    raise ValueError("Boolean claim lacks evidence for its bound role pair")
                # Verify this particular declared relation against the actual
                # bound pair, rather than an AND over unrelated cited pairs.
                subject, ref = bindings[a], bindings[b]
                actual = [e["value"] for e in view["V"] if e.get("relation") == measured and (
                    (e.get("source") == subject and e.get("target") == ref) or
                    (reverse is not None and e.get("source") == ref and e.get("target") == subject))]
                if not actual:
                    raise ValueError("Actual boolean measurement missing for bound role pair")
                if relation in {"parallel", "perpendicular"}:
                    policy = view["metadata"]["policy"]
                    limit = policy["parallel_tolerance_deg" if relation == "parallel" else "perpendicular_tolerance_deg"]
                    truth = [(v if relation == "parallel" else 90-v) <= limit for v in actual]
                elif relation == "bridge_spans_corridor":
                    if any(type(v) is not bool for v in actual):
                        raise ValueError("Invalid observed bridge-spanning Boolean")
                    truth = actual
                else:
                    by_id = {n["id"]: n for n in view["E"]}
                    aa, ba = (by_id[i].get("attributes", {}).get("area_px2") for i in (subject, ref))
                    if any(type(v) is not int or v <= 0 for v in (aa, ba)):
                        raise ValueError("Bound mask pair lacks measured areas")
                    truth = [mask_relation_values(v, aa, ba)[relation] for v in actual]
                if any(value["answer"] is not v for v in truth):
                    raise ValueError("Boolean answer disagrees with its bound role pair measurement")
                return True
    return False


def parse_answer_v9(response, kind, view, task=None, bindings=None, *, check_direct_citations=False):
    """Return exact model JSON and audit. Raise ValueError on invalid claims.

    `view` is the validated, decoded evidence actually sent to the LLM, never
    the hidden full graph. General spatial checks concern chosen witnesses;
    only explicitly bounded attribute-only plans additionally compare the
    claim against observed category scope. Scalar extensions strip their new
    witness fields only in a private copy passed to the Exp8 envelope decoder.
    """
    raw = _response_content(response)
    if not isinstance(raw, dict):
        raise ValueError("Expected spatial answer object")
    extras = _WITNESSES.get(kind, set())
    cleaned = {k: v for k, v in raw.items() if k not in extras}
    delegated = response
    if extras:
        delegated = copy.deepcopy(response)
        delegated["choices"][0]["message"]["content"] = compact(cleaned)
    value = parse_typed_answer(delegated, kind, view)
    nodes = {n["id"]: n for n in view["E"]}
    bindings = _validate_bindings(bindings, nodes)
    evidence, covered = _verify_evidence(value["evidence"], view)
    refs = value.get("reference_ids", [])
    if bindings and any(i not in set(bindings.values()) for i in refs):
        raise ValueError("Declared reference_ids contradict fixed landmark bindings")
    audit = {"status": "validated", "native_envelope_reused": True,
             "reference_ids_binding_checked": bool(bindings and refs),
             "witness_consistency": "not_requested", "bound_pair_checked": False,
             "selection_completeness": "not_certified", "ranking_correctness": "not_certified",
             "upstream_coverage": "not_certified", "answer_repaired": False}
    answer = value["answer"]
    if answer is None:
        if kind == "count" and "witness_ids" in raw and raw["witness_ids"] not in (None, []):
            raise ValueError("Null count may not claim a witnessed target list")
        if kind in {"direction", "distance_px"}:
            for k in extras:
                if raw.get(k) is not None:
                    _known_id(raw[k], nodes, k)
        audit.update(status="explicit_abstention", witness_consistency="not_applicable")
        return raw, audit
    if (task or {}).get("error_code") == "directed_heading_not_supported":
        raise ValueError("Directed heading lacks suitable evidence; undirected OBB axis is insufficient")
    if extras and not extras <= set(raw):
        raise ValueError("Non-null typed answer lacks mandatory model witnesses")

    if (task or {}).get("operator"):
        spec = task["operator"]
        if kind == "count":
            selected = raw["witness_ids"]
            if (not isinstance(selected, list) or any(not isinstance(i, str) or i not in nodes for i in selected)
                    or len(set(selected)) != len(selected) or len(selected) != answer):
                raise ValueError("Count/unique witness mismatch")
        elif kind == "distance_px":
            selected = [_known_id(raw["subject_id"], nodes, "subject"), _known_id(raw["reference_id"], nodes, "reference")]
        else:
            selected = answer
        calculation = verify_operator_claim(view, spec, selected_ids=selected, value=answer, evidence=evidence,
                                            reference_ids=refs)
        audit.update(witness_consistency="operator_recomputed_from_observed_facts",
                     selection_completeness="complete_observed_candidates", ranking_correctness="checked_by_operator",
                     operator_calculation=calculation)
        return raw, audit

    # Direct inference must ground its declared landmarks using the same rules
    # as Step1. The IDs and ordering come from the actual model response.
    roles = (task or {}).get("roles", [])
    if not bindings and roles and all(role.get("locator_rule") for role in roles):
        declared = refs
        if not declared and len(roles) == 1 and kind in {"direction", "distance_px"}:
            declared = [raw["reference_id"]]
        if len(declared) != len(roles):
            raise ValueError("Direct answer must declare every landmark in role order")
        unknown = [n for n in nodes.values() if canonical_category(n["category"]).startswith("unmapped:")]
        for role, reference in zip(roles, declared):
            reference = _known_id(reference, nodes, "direct reference")
            candidates = _candidates(nodes, role)
            if nodes[reference] not in candidates:
                raise ValueError("Direct reference category disagrees with role")
            _verify_rule(nodes[reference], candidates, role, nodes, bindings)
            if unknown:
                _verify_rule(nodes[reference], candidates + unknown, role, nodes, bindings)
            bindings[role["role_id"]] = reference
        if any(bindings[a] == bindings[b] for a, b in task.get("distinct_pairs", [])):
            raise ValueError("Direct landmark bindings violate distinct roles")
        audit["model_declared_reference_bindings"] = copy.deepcopy(bindings)

    if kind == "count":
        witnesses = raw["witness_ids"]
        if (not isinstance(witnesses, list) or any(not isinstance(i, str) or i not in nodes for i in witnesses)
                or len(set(witnesses)) != len(witnesses) or len(witnesses) != answer):
            raise ValueError("Count/unique witness mismatch")
        if not set(witnesses) <= covered:
            raise ValueError("Every count witness must have cited evidence")
        for i in witnesses:
            groups = _category_scope(task, nodes[i])
            _attribute_evidence(task, nodes, evidence, i)
            _target_witness_constraints(nodes, view, bindings, evidence, i, groups)
        audit.update(witness_consistency="count_matches_cited_witnesses", witness_count=len(witnesses))
    elif kind in {"direction", "distance_px"}:
        subject = _known_id(raw["subject_id"], nodes, "subject")
        ref = _known_id(raw["reference_id"], nodes, "reference")
        if subject == ref:
            raise ValueError("Subject and reference must differ")
        s_role, r_role = _semantic_pair(task, kind)
        s_bound = _require_role(task, bindings, nodes, s_role, subject, "subject")
        r_bound = _require_role(task, bindings, nodes, r_role, ref, "reference")
        if not s_role:
            groups = _category_scope(task, nodes[subject])
            _target_witness_constraints(nodes, view, bindings, evidence, subject, groups)
        # Even an underspecified plan cannot permit a different reference from
        # fixed bindings when all relevant reference roles are known.
        if bindings and not r_role and ref not in bindings.values():
            raise ValueError("Declared measurement reference not among fixed roles")
        if refs and ref not in refs:
            raise ValueError("Chosen reference omitted from declared reference_ids")
        if kind == "direction":
            if answer != _direction_label(nodes, subject, ref):
                raise ValueError("Direction answer disagrees with observed object centers")
            signs = _center_signs(nodes, subject, ref)
            if not _center_citations(evidence, subject, ref):
                # Cardinal labels need both centers to establish equality of
                # the other axis; an absent opposite edge is not that proof.
                if len(signs) != 2 or view.get("metadata", {}).get("direction_convention") != CENTER_DIRECTION:
                    raise ValueError("Direction needs both center citations for equality or a non-center graph convention")
                _require_directions(nodes, view, evidence, subject, ref, sorted(signs))
            audit.update(witness_consistency="direction_matches_cited_center_facts", bound_pair_checked=s_bound or r_bound)
        else:
            spec = (task or {}).get("semantic_intent") or {}
            relation = spec.get("distance_relation", spec.get("relation", "dist_center_px"))
            measured = _measured_distance(view, evidence, subject, ref, relation)
            if not math.isclose(answer, measured, rel_tol=0, abs_tol=_FACT_DISTANCE_TOLERANCE_PX):
                raise ValueError("Distance answer disagrees with cited observed measurement")
            audit.update(witness_consistency="distance_matches_cited_pair", measured_distance_relation=relation,
                         measurement_tolerance_px=_FACT_DISTANCE_TOLERANCE_PX, bound_pair_checked=s_bound or r_bound)
    elif kind in {"bboxes", "ordered_bboxes"}:
        # With no locator, check the model's own single-reference declaration.
        # Never infer a reference from a selected edge or from image geometry.
        witness_refs = bindings
        if check_direct_citations and answer and not bindings and _single_direction_reference(kind, task):
            if len(refs) != 1:
                raise ValueError("Direct single-landmark selection requires one declared reference ID")
            role = task["roles"][0]["role_id"]
            _require_role(task, bindings, nodes, role, refs[0], "reference")
            witness_refs = {role: refs[0]}
            audit["model_declared_reference"] = refs[0]
        for oid in answer:
            groups = _category_scope(task, nodes[oid])
            _attribute_evidence(task, nodes, evidence, oid)
            _target_witness_constraints(nodes, view, witness_refs, evidence, oid, groups)
        rule = (task or {}).get("attribute_rule") or {}
        if rule.get("kind") == "area_extreme" and len(answer) > rule.get("top_k", 1):
            raise ValueError("Area attribute task returned more targets than requested")
        audit["witness_consistency"] = "native_objects_and_category_scope"
    elif kind in {"area_px2", "area_difference_px2", "boolean"}:
        audit["bound_pair_checked"] = _native_pair_consistency(value, kind, view, task, bindings)
        audit["witness_consistency"] = "native_fact_and_calculation_checks"
    _attribute_only_consistency(task, nodes, raw, audit)
    if bindings and kind in {"count", "bboxes", "ordered_bboxes", "direction", "distance_px"}:
        selected = raw["witness_ids"] if kind == "count" else [raw["subject_id"]] if kind in {"direction", "distance_px"} else answer
        checked = verify_bound_selection(view, task, bindings, selected)
        if checked is not None:
            audit.update(selection_completeness="complete_observed_candidates", ranking_correctness="checked_by_operator",
                         bound_selection_calculation=checked)
    return raw, audit
