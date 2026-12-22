"""Validate spatial_answers_v2 claims against the exact graph visible to the model."""
from __future__ import annotations

import copy
import math
import re

from .query_graph import QueryGraphError, center_bindings, check_answer
from .spatial_graph import CENTER_DIRECTION, SCHEMA_VERSION, MASK_RELATIONS, MASK_SYMMETRIC_RELATIONS, center_distance_view, mask_relation_values, noncenter_distance_relation, number
from .spatial_operators import DISTANCE_TOLERANCE_PX, OperatorEvidenceError, boundary_distance_requested, operator_for_query, verify_operator_claim

ANSWER_VERSION = "spatial_answers_v2"
AXIS_RELATIONS = {"parallel", "perpendicular"}
TOPOLOGY_RELATIONS = MASK_RELATIONS | {"bridge_spans_corridor"}
MASK_OPERATIONS = {"intersection": "intersection_area_px2", "iou": "mask_iou", "coverage": "mask_coverage_fraction"}
DISTANCE_OPERATIONS = {"dist_center_px"}
OPPOSITE = {"left": "right", "right": "left", "above": "below", "below": "above"}


def _feedback(code, message, **details):
    item = {"stage": "spatial_evidence", "code": code, "message": message}
    if details:
        item["details"] = details
    return item


def prepare_full_graph(query, graph):
    result = {"status": "invalid_input", "query": query, "TEXT_star": None,
              "bindings": None, "schema_version": SCHEMA_VERSION, "feedback": [],
              "audit": {"projection": "none", "attribute_filtering": "none", "graph_unchanged": False,
                        "answer_schema_version": ANSWER_VERSION, "reference_prebinding": False}}
    if not isinstance(graph, dict) or graph.get("schema_version") != SCHEMA_VERSION:
        result["feedback"].append(_feedback("unsupported_graph_version", "Expected spatial_v2"))
        return result
    try:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Question must be a nonempty string")
        view = center_distance_view(graph)
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        result["feedback"].append(_feedback("invalid_spatial_graph", str(error)))
        return result
    if boundary_distance_requested(query):
        result.update(status="unsupported_query")
        result["feedback"].append(_feedback("center_distance_required", "本项目所有距离题统一采用 HBB 中心距离，请使用中心距离题目。"))
        return result
    result.update(status="ready", TEXT_star=copy.deepcopy(view))
    operator = operator_for_query(query)
    if operator is not None:
        result["operator"] = operator
    result["audit"].update(graph_unchanged=view is graph, input_node_count=len(graph["E"]),
                           input_edge_count=len(graph["V"]), output_node_count=len(graph["E"]),
                           output_edge_count=len(view["V"]), historical_distance_edges_removed=len(graph["V"])-len(view["V"]))
    if view is not graph:
        result["audit"]["projection"] = "center_distance_only"
    return result


def _ids(value, known, name):
    if (not isinstance(value, list) or any(not isinstance(i, str) for i in value)
            or len(value) != len(set(value)) or not set(value) <= known):
        raise ValueError(name + " must contain unique IDs from the current graph")
    return value


def _parse_answer(parsed, known, *, aggregate=None):
    """Only spatial_answers_v2 is accepted for live inference."""
    if not isinstance(parsed, dict):
        raise ValueError("Final answer must be an object")
    required = {"answer_type", "answer", "evidence", "reason"}
    allowed = required | {"reference_ids", "relation"}
    if parsed.get("answer_type") == "number":
        required |= {"unit", "calculation"}
        allowed |= {"unit", "calculation"}
    if not required <= set(parsed) or set(parsed) - allowed:
        raise ValueError("Expected answer_type/answer/evidence/reason, optional reference_ids/relation")
    answer = copy.deepcopy(parsed)
    answer.setdefault("reference_ids", [])
    answer.setdefault("relation", None)
    if answer["answer_type"] not in {"objects", "boolean", "number"}:
        raise ValueError("Supported answer types: objects, boolean, number")
    value = answer["answer"]
    if answer["answer_type"] == "objects":
        if value is not None:
            _ids(value, known, "answer")
    elif answer["answer_type"] == "boolean" and value is not None and type(value) is not bool:
        raise ValueError("Boolean answer must be true, false or null")
    elif answer["answer_type"] == "number":
        if answer["unit"] not in {"pixel^2", "fraction", "pixel", "meter", "degree", "count"} or answer["relation"] is not None:
            raise ValueError("Numerical answers require an allowed unit and relation null")
        if value is not None:
            if answer["unit"] == "degree" and (not number(value) or not 0 <= value <= 90):
                raise ValueError("Undirected long-axis angles must be in [0,90] degrees")
            if answer["unit"] == "pixel^2" and type(value) is not int:
                raise ValueError("Pixel area answers must be integers or null")
            if answer["unit"] == "count" and (type(value) is not int or aggregate != "count_difference"):
                raise ValueError("Count differences require a signed integer and a count plan")
            if answer["unit"] == "fraction" and (not number(value) or not 0 <= value <= 1):
                raise ValueError("Mask ratios must be fractions in [0,1]")
            if answer["unit"] in {"pixel", "meter"} and (not number(value) or value < 0):
                raise ValueError("Distances must be finite nonnegative numbers or null")
        calculation = answer["calculation"]
        if calculation is None:
            if value is not None:
                raise ValueError("A numerical answer requires calculation evidence")
        else:
            required_calc = {"operation", "operand_ids"}
            from .downstream_core.board_aggregates import UNITS
            scoped = {aggregate} if aggregate in UNITS else set()
            if (not isinstance(calculation, dict) or not required_calc <= set(calculation)
                    or set(calculation) - (required_calc | {"gsd_m_per_pixel"})
                    or calculation["operation"] not in {"subtract", "axis_angle_difference", "axis_length_px",
                                                         *DISTANCE_OPERATIONS, *MASK_OPERATIONS, *scoped}):
                raise ValueError("Invalid numerical calculation operation")
            distance = calculation["operation"] in DISTANCE_OPERATIONS
            if "gsd_m_per_pixel" in calculation and (not distance or answer["unit"] != "meter" or not number(calculation["gsd_m_per_pixel"])
                                                     or calculation["gsd_m_per_pixel"] <= 0):
                raise ValueError("gsd_m_per_pixel must be a positive finite scale for a distance calculation")
            if calculation["operation"] in scoped:
                expected_units = {UNITS[aggregate]}
            elif calculation["operation"] == "axis_angle_difference":
                expected_units = {"degree"}
            elif calculation["operation"] == "axis_length_px":
                expected_units = {"pixel"}
            elif distance:
                expected_units = {"pixel", "meter"}
            else:
                expected_units = {"fraction"} if calculation["operation"] in {"iou", "coverage"} else {"pixel^2"}
            if answer["unit"] not in expected_units:
                raise ValueError("Calculation unit disagrees with operation")
            operands = _ids(calculation["operand_ids"], known, "operand_ids")
            arity = 1 if calculation["operation"] == "axis_length_px" else 2
            if calculation["operation"] in {"count_difference", "half_share"}:
                if not operands:
                    raise ValueError("Set calculations require all observed operand IDs")
            elif len(operands) != arity:
                raise ValueError(f"Numerical calculation requires {arity} distinct object ID(s)")
    _ids(answer["reference_ids"], known, "reference_ids")
    relation = answer["relation"]
    if relation is not None and (not isinstance(relation, str) or not relation.strip()):
        raise ValueError("relation must be null or a nonempty string")
    participants = (value or []) if answer["answer_type"] == "objects" else []
    if answer["answer_type"] == "number" and answer["calculation"] is not None:
        participants = answer["calculation"]["operand_ids"]
    model_format = ANSWER_VERSION
    if not isinstance(answer["reason"], str) or not answer["reason"].strip():
        raise ValueError("reason must be a nonempty string")
    if not isinstance(answer["evidence"], list):
        raise ValueError("evidence must be a list")
    return answer, participants, model_format


class EvidenceIssue(ValueError):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def _equal(a, b):
    if number(a) and number(b):
        return math.isclose(a, b, rel_tol=0, abs_tol=0.05)
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a) == set(b) and all(_equal(a[k], b[k]) for k in a)
    return a == b


def _axis_quality(ids, nodes):
    states = [nodes[i]["attributes"]["axis_status"] for i in ids]
    if "ambiguous" in states:
        raise EvidenceIssue("excluded_ambiguous_axis", "ambiguous_long_axis", "本题涉及的比较对象长轴不明确，应剔除并保留原因。")
    if any(state != "valid" for state in states):
        raise EvidenceIssue("needs_evidence", "axis_measurement_missing", "证据不足：参与比较的对象缺少可靠长轴。")


def _normalize_node_paths(items, nodes):
    """Expand only known, directly observed attribute names on the cited node."""
    from .downstream_core.board_tools import READ_PATHS
    changes = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or item.get("kind") != "node":
            continue
        key, oid = item.get("attribute"), item.get("object_id")
        if not isinstance(key, str) or "." in key or not isinstance(oid, str):
            continue
        node = nodes.get(oid, {})
        path = "attributes." + key
        if path in READ_PATHS and key not in node and node.get("attributes", {}).get(key) is not None:
            item["attribute"] = path
            changes.append(dict(index=i, object_id=oid, original=key, resolved=path))
    return changes


def _verify_evidence(items, graph):
    """Check claimed facts only. Never choose references or generate target IDs."""
    nodes = {n["id"]: n for n in graph["E"]}
    verified, covered = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Evidence items must be objects")
        kind = item.get("kind")
        if kind == "node":
            if set(item) != {"kind", "object_id", "attribute", "value"}:
                raise ValueError("Node evidence needs kind/object_id/attribute/value")
            identifier, path = item["object_id"], item["attribute"]
            _ids([identifier], set(nodes), "evidence object_id")
            if not isinstance(path, str) or not path:
                raise ValueError("Evidence attribute must be a dotted attribute name")
            actual = nodes[identifier]
            for key in path.split("."):
                if not isinstance(actual, dict) or key not in actual:
                    raise EvidenceIssue("needs_evidence", "attribute_missing", "图中缺少模型引用的实体属性。")
                actual = actual[key]
            area_conflict = path == "attributes.area_px2" and (type(item["value"]) is not int or item["value"] != actual)
            if area_conflict or not _equal(item["value"], actual):
                raise EvidenceIssue("answer_conflict", "attribute_value_conflict", "模型引用的属性值与当前图不一致。")
            covered.add(identifier)
            verified.append(copy.deepcopy(item))
        elif kind == "edge":
            required = {"kind", "source", "relation", "target"}
            if not required <= set(item) or set(item) - (required | {"value", "unit", "symmetric", "provenance"}):
                raise ValueError("Edge evidence needs kind/source/relation/target and optional value/unit")
            source, target, relation = item["source"], item["target"], item["relation"]
            _ids([source, target], set(nodes), "evidence endpoints")
            if not isinstance(relation, str) or not relation:
                raise ValueError("Evidence relation must be a nonempty string")
            if noncenter_distance_relation(relation):
                raise EvidenceIssue("answer_conflict", "center_distance_required", "距离证据仅接受 HBB 中心距离。")
            if relation == "axis_angle_difference":
                _axis_quality([source, target], nodes)
            actual = next((e for e in graph["V"] if e["relation"] == relation and
                           ((e["source"] == source and e["target"] == target) or
                            (e.get("symmetric") is True and e["source"] == target and e["target"] == source))), None)
            if actual is None:
                raise EvidenceIssue("needs_evidence", "relation_missing", "图中缺少模型引用的关系证据。")
            for key in ("value", "unit"):
                equal = key in item and key in actual and _equal(item[key], actual[key])
                if key == "value" and relation == "intersection_area_px2":
                    equal = type(item.get(key)) is int and item[key] == actual[key]
                if key == "value" and relation in {"mask_iou", "mask_coverage_fraction"}:
                    equal = number(item.get(key)) and math.isclose(item[key], actual[key], rel_tol=0, abs_tol=.0005)
                if key in actual and not equal:
                    raise EvidenceIssue("answer_conflict", "relation_value_conflict", "模型引用的关系数值或单位与当前图不一致。")
                if key in item and key not in actual:
                    raise EvidenceIssue("answer_conflict", "invented_relation_value", "模型为图中关系添加了没有记录的值。")
            if "symmetric" in item and item["symmetric"] != actual.get("symmetric", False):
                raise EvidenceIssue("answer_conflict", "relation_symmetry_conflict", "关系对称性与图中记录不一致。")
            if "provenance" in item and item["provenance"] != actual.get("provenance"):
                raise EvidenceIssue("answer_conflict", "relation_provenance_conflict", "关系观察来源与图中记录不一致。")
            covered.update([source, target])
            verified.append(copy.deepcopy(item))
        else:
            raise ValueError("Evidence kind must be node or edge")
    return verified, covered


def _ground_reversed_directions(answer, prepared):
    """Use visible edges only. Never substitute IDs, drop claims or infer missing edges."""
    graph = prepared["TEXT_star"]
    ids = answer["answer"]
    if (graph["metadata"].get("direction_convention") != CENTER_DIRECTION
            or answer["answer_type"] != "objects" or not ids or answer["relation"] is not None
            or len(answer["reference_ids"]) != 1):
        return None
    try:
        bindings = center_bindings(prepared["query"], graph["E"])
    except QueryGraphError:
        return None
    if bindings["reference_ids"] != answer["reference_ids"]:
        return None
    selection = check_answer(ids, {**prepared, "bindings": bindings})
    if selection["status"] != "consistent":
        return None

    ref = bindings["reference_id"]
    candidates = set(bindings["candidate_ids"])
    edges = {(e["source"], e["relation"], e["target"]): e for e in graph["V"]}
    items = list(answer["evidence"])
    changes = []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or item.get("kind") != "edge":
            continue
        s, rel, t = (item.get(k) for k in ("source", "relation", "target"))
        if not all(isinstance(x, str) for x in (s, rel, t)) or rel not in OPPOSITE or (s, rel, t) in edges:
            continue
        # Both directed views must exist, including for cited rejected candidates.
        if (set(item) != {"kind", "source", "relation", "target"}
                or not ((s == ref and t in candidates) or (t == ref and s in candidates))
                or (s, OPPOSITE[rel], t) not in edges or (t, rel, s) not in edges):
            return None
        items[index] = {"kind": "edge", **edges[t, rel, s]}
        changes.append({"index": index, "original": item, "grounded": items[index]})
    if not changes:
        return None

    # Recheck every claim, including non-directional measurements, before adding
    # canonical target -> reference citations. An uncited target stays invalid.
    verified, covered = _verify_evidence(items, graph)
    if not set(ids) <= covered:
        return None
    required = bindings["direction"].split("_")
    if bindings["rank"]:
        required.append("dist_center_px")
    added = []
    for identifier in ids:
        for relation in required:
            edge = edges.get((identifier, relation, ref))
            if edge is None:
                return None
            citation = {"kind": "edge", **edge}
            if citation not in verified:
                added.append(citation)
    evidence, covered = _verify_evidence(verified + added, graph)
    return evidence, covered, {"source": "visible_graph", "changes": changes, "added": added,
                               "selection_checks": selection["checks"]}


def _check_area_calculation(answer, evidence, graph):
    """Verify the LLM's ordered subtraction; never choose operands or repair it."""
    nodes = {n["id"]: n for n in graph["E"]}
    operands = answer["calculation"]["operand_ids"]
    operation = answer["calculation"]["operation"]
    if operation in MASK_OPERATIONS:
        relation = MASK_OPERATIONS[operation]
        edge = next((e for e in graph["V"] if e["relation"] == relation and
                     ([e["source"], e["target"]] == operands or
                      (e.get("symmetric") is True and [e["target"], e["source"]] == operands))), None)
        if edge is None or not any(e["kind"] == "edge" and e["relation"] == relation and
                                   ([e["source"], e["target"]] == operands or
                                    (edge.get("symmetric") is True and [e["target"], e["source"]] == operands))
                                   for e in evidence):
            raise EvidenceIssue("needs_evidence", "mask_metric_missing", "须引用所选两个实例的实际掩码度量边。")
        value = answer["answer"]
        if (value != edge["value"] if operation == "intersection" else
                not math.isclose(value, edge["value"], rel_tol=0, abs_tol=.0005)):
            raise EvidenceIssue("answer_conflict", "mask_metric_conflict", "模型数值与图中掩码度量不一致，未改写答案。")
        return
    values = []
    for identifier in operands:
        area = nodes[identifier]["attributes"].get("area_px2")
        if area is None:
            raise EvidenceIssue("needs_evidence", "area_measurement_missing", "操作数缺少掩码面积测量。")
        if not any(e["kind"] == "node" and e["object_id"] == identifier
                   and e["attribute"] == "attributes.area_px2" for e in evidence):
            raise EvidenceIssue("needs_evidence", "operand_area_evidence_missing", "须分别引用两个操作数的面积属性。")
        values.append(area)
    if answer["answer"] != values[0] - values[1]:
        raise EvidenceIssue("answer_conflict", "area_arithmetic_conflict", "模型给出的面积差与所引用面积的减法不一致，保留原始答案，不替换数值。")


def _check_distance_calculation(answer, evidence, graph, query):
    """Validate the selected pair and explicit query scale, without repairing output."""
    operands = answer["calculation"]["operand_ids"]
    relation = answer["calculation"]["operation"]
    if relation != "dist_center_px":
        raise EvidenceIssue("answer_conflict", "distance_definition_conflict", "距离定义与原题要求不一致。")
    def matches(e):
        return e.get("relation") == relation and ([e["source"], e["target"]] == operands
            or (relation == "dist_center_px" and [e["target"], e["source"]] == operands))
    edge = next((e for e in graph["V"] if matches(e)), None)
    if edge is None or not any(e["kind"] == "edge" and matches(e) for e in evidence):
        raise EvidenceIssue("needs_evidence", "distance_evidence_missing", "须引用所选两对象的实际距离测量边。")
    if edge.get("unit") != "pixel":
        raise EvidenceIssue("needs_evidence", "distance_unit_missing", "距离边必须以原图像素计量。")
    if answer["unit"] == "pixel":
        if not math.isclose(answer["answer"], edge["value"], rel_tol=0, abs_tol=DISTANCE_TOLERANCE_PX):
            raise EvidenceIssue("answer_conflict", "distance_arithmetic_conflict", "像素距离与实际测量不一致。")
        return {"operation": relation, "operand_ids": copy.deepcopy(operands), "distance_px": edge["value"]}
    # Match an explicit length-per-pixel quantity, never a bare GSD number or
    # a reciprocal pixels-per-meter value. Multiple differing scales are ambiguous.
    numeric = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?"
    unit = r"(?:meters?|metres?|m|米)\s*(?:/|per|每)\s*(?:pixels?|px|像素)"
    scales = [float(m.group(1)) for m in re.finditer(r"(?<![0-9A-Za-z_.])(" + numeric + r")\s*" + unit + r"(?![a-z])", query, re.I)]
    if (not scales or any(not math.isfinite(s) or s <= 0 for s in scales)
            or any(not math.isclose(s, scales[0], rel_tol=1e-12, abs_tol=0) for s in scales)):
        raise EvidenceIssue("needs_evidence", "gsd_missing_or_ambiguous", "题目须明确给出唯一、正值的 GSD（米/像素）；不能猜测比例或将像素/米直接相乘。")
    gsd = scales[0]
    declared = answer["calculation"].get("gsd_m_per_pixel")
    if declared is not None and not math.isclose(declared, gsd, rel_tol=1e-12, abs_tol=0):
        raise EvidenceIssue("answer_conflict", "gsd_conflict", "模型声明的 GSD 与原问题不一致。")
    if edge.get("unit") != "pixel":
        raise EvidenceIssue("needs_evidence", "distance_unit_missing", "中心距离边必须以原图像素计量。")
    expected = edge["value"] * gsd
    whole = re.search(r"nearest\s+(?:whole(?:\s+number)?|integer)|round\w*[^.;。]{0,45}\binteger\b|四舍五入[^。；]{0,15}整数|保留整数", query, re.I)
    if whole and answer["answer"] != round(answer["answer"]):
        raise EvidenceIssue("answer_conflict", "distance_rounding_conflict", "题目要求最近整数，模型距离未按整数舍入。")
    tolerance = .500000001 if whole else .005000001
    if not math.isfinite(expected) or not math.isclose(answer["answer"], expected, rel_tol=0, abs_tol=tolerance):
        raise EvidenceIssue("answer_conflict", "distance_arithmetic_conflict", "米制距离与所引用像素距离乘题目 GSD 不一致；保留模型原答案。")
    return {"operation": relation, "operand_ids": copy.deepcopy(operands),
            "distance_px": edge["value"], "gsd_m_per_pixel": gsd, "gsd_source": "query",
            "expected_distance_m": expected, "rounding_tolerance_m": tolerance}


def _check_topology_claim(answer, evidence, graph):
    """Check claimed pixel-set topology, including negative Boolean answers."""
    relation = answer["relation"]
    nodes = {n["id"]: n for n in graph["E"]}
    measured_relation = "bridge_spans_corridor" if relation == "bridge_spans_corridor" else "intersection_area_px2"
    facts = [e for e in evidence if e["kind"] == "edge" and e["relation"] == measured_relation]
    selected = set(answer["answer"] or []) if answer["answer_type"] == "objects" else set()
    refs = set(answer["reference_ids"])
    if answer["answer_type"] == "objects":
        if selected & refs:
            raise EvidenceIssue("answer_conflict", "topology_reference_returned", "参照物不能作为自身的拓扑筛选目标。")
        if not selected:
            return
        # Evidence is oriented from selected subject -> reference. Symmetric
        # relations may cite the reversed edge; inside/contains cannot.
        symmetric = relation in MASK_SYMMETRIC_RELATIONS
        pairs = []
        for e in facts:
            if e["source"] in selected and (e["target"] in refs or (not refs and e["target"] in selected)):
                pairs.append(e)
            elif symmetric and e["target"] in selected and e["source"] in refs:
                pairs.append({**e, "source": e["target"], "target": e["source"]})
        covered = {e["source"] for e in pairs}
        if symmetric and not refs:
            covered.update(e["target"] for e in pairs)
        if not selected <= covered:
            raise EvidenceIssue("needs_evidence", "target_topology_missing", "所选对象缺少与参照物的掩码关系证据。")
        facts = pairs
    if not facts:
        raise EvidenceIssue("needs_evidence", "topology_pair_missing", "缺少实际掩码交集/横跨测量，不能用 bbox 代替。")
    matches = []
    for e in facts:
        if relation == "bridge_spans_corridor":
            matches.append(e["value"])
        else:
            a, b = (nodes[e[k]]["attributes"].get("area_px2") for k in ("source", "target"))
            if a is None or b is None:
                raise EvidenceIssue("needs_evidence", "mask_measurement_missing", "拓扑判断需要两个实际实例掩码。")
            # Use the edge value from the graph, not a rounded LLM citation.
            i = next(edge["value"] for edge in graph["V"]
                     if edge["relation"] == measured_relation
                     and {edge["source"], edge["target"]} == {e["source"], e["target"]})
            matches.append(mask_relation_values(i, a, b)[relation])
    expected = all(matches)
    if (answer["answer_type"] == "objects" and not expected) or (answer["answer_type"] == "boolean" and answer["answer"] is not expected):
        raise EvidenceIssue("answer_conflict", "topology_answer_conflict", "拓扑结论与掩码测量证据不一致，未改写模型答案。")


def _check_angle_calculation(answer, evidence, graph):
    """Verify a numeric OBB angle against the cited pair in the visible graph."""
    operands = set(answer["calculation"]["operand_ids"])
    def matches(edge):
        return (edge.get("relation") == "axis_angle_difference"
                and {edge["source"], edge["target"]} == operands)

    if not any(e["kind"] == "edge" and matches(e) for e in evidence):
        raise EvidenceIssue("needs_evidence", "pair_angle_missing", "须引用两个操作数之间的原始长轴夹角边。")
    # _verify_evidence has already checked the endpoints, axis quality and unit.
    edge = next(e for e in graph["V"] if matches(e))
    if edge.get("unit") != "degree" or not math.isclose(answer["answer"], edge["value"], rel_tol=0, abs_tol=0.005):
        raise EvidenceIssue("answer_conflict", "angle_value_conflict", "数值答案与原图无向夹角不一致。")
    return [edge]


def _check_axis_claim(answer, evidence, graph):
    relation = answer["relation"]
    if relation in TOPOLOGY_RELATIONS:
        _check_topology_claim(answer, evidence, graph)
        return []
    if relation not in AXIS_RELATIONS:
        if answer["answer_type"] == "boolean":
            raise EvidenceIssue("unsupported_relation", "boolean_relation_not_implemented", "当前布尔校验支持长轴与已测量掩码拓扑关系。")
        if relation is not None:
            raise EvidenceIssue("unsupported_relation", "selection_relation_not_implemented", "当前显式关系筛选支持平行和垂直；其他筛选可引用节点属性与原始关系，relation 设为 null。")
        return []
    edges = [e for e in evidence if e["kind"] == "edge" and e["relation"] == "axis_angle_difference"]
    if answer["answer_type"] == "objects":
        selected, refs = set(answer["answer"]), set(answer["reference_ids"])
        if selected & refs:
            raise EvidenceIssue("answer_conflict", "reference_returned_as_axis_target", "参照物不应通过自身长轴一致性被返回为关系筛选目标。")
        edges = [e for e in edges if
                 ((e["source"] in selected and e["target"] in refs) or (e["target"] in selected and e["source"] in refs))
                 or (not refs and e["source"] in selected and e["target"] in selected)]
        covered = {i for e in edges for i in (e["source"], e["target"])}
        if not selected <= covered:
            raise EvidenceIssue("needs_evidence", "target_angle_missing", "所选对象缺少与参照物（或同组对象）的夹角证据。")
        if not selected:
            return []
    if not edges:
        raise EvidenceIssue("needs_evidence", "pair_angle_missing", "证据不足：缺少所判断对象的夹角证据。")
    policy = graph["metadata"]["policy"]
    matches = [(e["value"] <= policy["parallel_tolerance_deg"] if relation == "parallel"
                else 90 - e["value"] <= policy["perpendicular_tolerance_deg"]) for e in edges]
    expected = all(matches)
    if (answer["answer_type"] == "objects" and not expected) or (answer["answer_type"] == "boolean" and answer["answer"] is not expected):
        raise EvidenceIssue("answer_conflict", "axis_answer_conflict", "模型的关系结论与图中夹角及配置容差不一致，未替换模型答案。")
    return edges


def _check_axis_length(answer, evidence, nodes, query):
    oid, = answer["calculation"]["operand_ids"]
    _axis_quality([oid], nodes)
    length = nodes[oid]["attributes"].get("axis_length_px")
    if not number(length) or not any(e["kind"] == "node" and e["object_id"] == oid
                                    and e["attribute"] == "attributes.axis_length_px" for e in evidence):
        raise EvidenceIssue("needs_evidence", "missing_axis_length", "须引用操作数的 OBB 长轴长度。")
    rounded = re.search(r"(?:two|2)\s+decimal\s+places|[两二2]位小数", query, re.I)
    expected = round(length, 2) if rounded else length
    if not math.isclose(answer["answer"], expected, rel_tol=0, abs_tol=1e-6):
        raise EvidenceIssue("answer_conflict", "axis_length_conflict", "提交的长度与指定对象的 OBB 测量不符。")
    return dict(object_id=oid, axis_length_px=length, expected=expected)


def _check_tool_claim(prepared, answer, evidence, participants, result):
    from .downstream_core import board_tools
    plan = prepared["board_plan"]
    call = plan["tool_call"]
    # Recompute from immutable graph facts, never trust a cached tool response.
    obs = board_tools.execute(call, prepared["query"], prepared["TEXT_star"], plan["gates"])
    if obs != prepared.get("tool_result"):
        raise EvidenceIssue("answer_conflict", "tool_result_conflict", "工具输出与当前图不一致。")
    if call["tool"] == "aggregate":
        from .downstream_core import board_aggregates
        try:
            result.update(board_aggregates.verify(call, obs, answer, participants, evidence, prepared["query"]))
        except ValueError as exc:
            raise EvidenceIssue("answer_conflict", "aggregate_conflict", str(exc)) from exc
    elif call["tool"] == "edit":
        centers = {e["object_id"] for e in evidence if e["kind"] == "node" and e["attribute"] == "center"}
        distances = obs["nearest_dist_center_px"]
        if not centers.issuperset(distances):
            raise EvidenceIssue("needs_evidence", "missing_centers", "平移计数须引用全部候选的原始中心。")
        expected = {i for i, d in distances.items() if d <= call["radius_px"]}
        if (answer["answer_type"] != "objects" or answer["relation"] is not None
                or answer["reference_ids"] or set(participants) != expected):
            raise EvidenceIssue("answer_conflict", "translated_count_conflict", "平移后符合半径的对象集合与提交不符。")
        result.update(count=len(expected), selection_completeness="complete_observed_candidates")
    elif call["mode"] in {"max", "min"}:
        values = obs["values"]
        extreme = (max if call["mode"] == "max" else min)(values.values())
        if (answer["answer_type"] != "number" or answer["calculation"]["operation"] != "axis_length_px"
                or values.get(participants[0]) != extreme):
            raise EvidenceIssue("answer_conflict", "axis_extremum_conflict", "提交的操作数不是指定候选集的长轴极值。")
    else:
        cited = {e["object_id"] for e in evidence if e["kind"] == "node" and e["attribute"] == call["attribute"]}
        if answer["answer_type"] == "objects" and not set(participants) <= cited.intersection(obs["values"]):
            raise EvidenceIssue("needs_evidence", "missing_read_evidence", "须引用所选对象的 read 属性。")
    result["tool_audit"] = dict(call=call, recomputed=True)


def decode_spatial_response(response, prepared):
    from .downstream_core.transport import _response_dict, parse_content
    result = {"status": "invalid_response", "answer_schema_version": ANSWER_VERSION,
              "answer_type": None, "target_ids": None, "raw_target_ids": None,
              "reference_ids": [], "reference_objects": [], "relation": None, "value": None,
              "object_ids": None, "angle_difference_deg": None, "angle_evidence": [], "evidence": [],
              "objects": [], "reason": None, "raw_answer": None, "finish_reason": None,
              "unit": None, "calculation": None,
              "strict_json_valid": False, "evidence_consistency": None, "checks": {}, "feedback": [],
              "validation_scope": "graph_facts_declared_axis_mask_topology_and_mask_arithmetic",
              "question_semantics_certified": False, "selection_completeness": "not_certified",
              "observation_coverage_certified": False, "upstream_coverage": "unknown"}
    if prepared.get("status") != "ready":
        result.update(status=prepared.get("status", "invalid_input"), feedback=copy.deepcopy(prepared.get("feedback", [])))
        return result
    graph = prepared["TEXT_star"]
    nodes = {n["id"]: n for n in graph["E"]}
    try:
        raw = _response_dict(response)
        choice = raw["choices"][0]
        result["finish_reason"] = choice.get("finish_reason")
        parsed, fenced = parse_content(raw)
        result["transport_format"] = "json_code_fence" if fenced else "json"
        result["transport_wrapper_removed"] = fenced
        result["raw_answer"] = copy.deepcopy(parsed)
        if raw.get("answer_decoder") == "xgrammar":
            # Check the actual wire order, without reordering or repairing the model output.
            if fenced or not isinstance(parsed, dict) or list(parsed)[:3] != ["answer_type", "reason", "answer"]:
                raise ValueError("Expected a single JSON object starting with answer_type, reason, answer")
            result["answer_decoder"] = "xgrammar"
            result["reason_before_answer"] = True
        call = prepared.get("board_plan", {}).get("tool_call", {})
        aggregate = call.get("operation") if call.get("tool") == "aggregate" else None
        answer, participants, model_format = _parse_answer(parsed, set(nodes), aggregate=aggregate)
        result.update(strict_json_valid=True, model_answer_format=model_format, answer_type=answer["answer_type"])
        if answer["answer_type"] == "objects":
            result["raw_target_ids"] = copy.deepcopy(answer["answer"])
        if result["finish_reason"] != "stop":
            result["feedback"].append(_feedback("incomplete_generation", "模型生成未正常结束，保留原始响应供检查。"))
            return result
        refs = answer["reference_ids"]
        result.update(reference_ids=copy.deepcopy(refs), reference_objects=[copy.deepcopy(nodes[i]) for i in refs],
                      reason=answer["reason"])
        if answer["relation"] in AXIS_RELATIONS:
            _axis_quality(list(dict.fromkeys(refs + participants)), nodes)
        changes = _normalize_node_paths(answer["evidence"], nodes)
        if changes:
            result["attribute_path_audit"] = changes
        try:
            evidence, covered = _verify_evidence(answer["evidence"], graph)
        except EvidenceIssue as issue:
            # The standalone direction checker can audit reversed endpoints.
            # Planned A/B/C requests always require the original citations.
            if issue.code != "relation_missing" or not prepared.get("query") or prepared.get("task"):
                raise
            grounded = _ground_reversed_directions(answer, prepared)
            if grounded is None:
                raise
            evidence, covered, result["direction_evidence_audit"] = grounded
            result["feedback"].append(_feedback(
                "direction_evidence_grounded", "原始方向引用反向。参照物和目标集合经几何复核后，已从可见图中重新取证。"))
        result["evidence"] = evidence
        if answer["answer"] is None:
            result.update(status="needs_evidence", evidence_consistency="insufficient")
            result["feedback"].append(_feedback("model_reported_insufficient_evidence", answer["reason"]))
            return result
        if answer["answer_type"] == "objects" and not set(answer["answer"]) <= covered:
            raise EvidenceIssue("needs_evidence", "target_evidence_missing", "返回的目标缺少可核验的实体属性或关系证据。")
        if aggregate:
            # The tool rechecks the complete scope and all witnesses below.
            angles = []
            if aggregate == "coverage" and answer["answer_type"] == "number" and answer["calculation"]["operation"] == "coverage":
                _check_area_calculation(answer, evidence, graph)
        elif answer["answer_type"] == "number":
            angles = []
            if answer["calculation"]["operation"] == "axis_length_px":
                result["axis_length_audit"] = _check_axis_length(answer, evidence, nodes, prepared.get("query", ""))
            elif answer["unit"] in {"pixel", "meter"}:
                result["distance_conversion_audit"] = _check_distance_calculation(answer, evidence, graph, prepared.get("query", ""))
            elif answer["unit"] == "degree":
                angles = _check_angle_calculation(answer, evidence, graph)
            else:
                _check_area_calculation(answer, evidence, graph)
        else:
            angles = _check_axis_claim(answer, evidence, graph)
        operator = prepared.get("operator") or operator_for_query(prepared.get("query"))
        if prepared.get("board_plan", {}).get("tool_call"):
            _check_tool_claim(prepared, answer, evidence, participants, result)
        if operator is not None:
            expected_type = "number" if operator["answer_kind"] == "distance_px" else "objects"
            if answer["answer_type"] != expected_type or (expected_type == "number" and answer["unit"] != "pixel"):
                raise EvidenceIssue("answer_conflict", "operator_answer_type_conflict", "答案类型或单位与通用空间算子不一致。")
            try:
                calculation = verify_operator_claim(graph, operator, selected_ids=participants,
                                                    value=len(participants) if operator["answer_kind"] == "count" else answer["answer"],
                                                    evidence=evidence, reference_ids=refs)
            except OperatorEvidenceError as exc:
                raise EvidenceIssue("needs_evidence", "operator_evidence_missing", str(exc)) from exc
            except ValueError as exc:
                raise EvidenceIssue("answer_conflict", "operator_answer_conflict", str(exc)) from exc
            result["operator_calculation"] = calculation
        elif (not aggregate and result.get("tool_audit", {}).get("call", {}).get("tool") != "edit"
              and answer["answer_type"] == "objects" and answer["relation"] is None
              and graph["metadata"].get("direction_convention") == CENTER_DIRECTION and prepared.get("query") and not prepared.get("task", {}).get("roles")):
            # Reuse the established center-query checker for recognized
            # single-landmark direction/ranking forms after model inference.
            try:
                bindings = center_bindings(prepared["query"], graph["E"])
            except QueryGraphError as exc:
                if exc.status == "needs_evidence":
                    raise EvidenceIssue("needs_evidence", exc.code, str(exc)) from exc
            else:
                if refs and refs != bindings["reference_ids"]:
                    raise EvidenceIssue("answer_conflict", "center_reference_conflict", "模型参照物与题目的中心定位规则不一致。")
                ids = participants
                if bindings["all"]:
                    # Compare unordered IDs in observed entity order.
                    ids = [n["id"] for n in graph["E"] if n["id"] in participants]
                checked = check_answer(ids, {**prepared, "bindings": bindings})
                if checked["status"] != "consistent":
                    raise EvidenceIssue("answer_conflict", "center_selection_conflict", str(checked["feedback"]))
                result["center_selection_audit"] = checked["checks"]
        task = prepared.get("task", {})
        if task.get("status") == "ready" and not operator:
            from .downstream_core.claims import check_task
            try:
                result["task_audit"] = check_task(answer, prepared)
            except OperatorEvidenceError as exc:
                raise EvidenceIssue("needs_evidence", "task_evidence_missing", str(exc)) from exc
            except ValueError as exc:
                raise EvidenceIssue("answer_conflict", "task_claim_conflict", str(exc)) from exc
            result["selection_completeness"] = "complete_observed_candidates"
            for field in ("count", "direction"):
                if field in result["task_audit"]:
                    result[field] = result["task_audit"][field]
        result.update(status="answered", relation=answer["relation"], evidence_consistency="consistent",
                      angle_evidence=copy.deepcopy(angles),
                      checks={"ids_exist": True, "evidence_matches_graph": True, "declared_relation_consistent": True})
        if answer["answer_type"] == "objects":
            ids = answer["answer"]
            result.update(target_ids=copy.deepcopy(ids), object_ids=copy.deepcopy(ids),
                          objects=[copy.deepcopy(nodes[i]) for i in ids])
        elif answer["answer_type"] == "number":
            ids = answer["calculation"]["operand_ids"]
            result.update(value=answer["answer"], unit=answer["unit"],
                          calculation=copy.deepcopy(answer["calculation"]), object_ids=copy.deepcopy(ids),
                          objects=[copy.deepcopy(nodes[i]) for i in ids], selection_completeness="not_applicable")
            result["checks"]["arithmetic_consistent"] = True
            if "axis_length_audit" in result:
                result["validation_scope"] += "_and_obb_axis_length"
            elif answer["unit"] == "meter":
                result["checks"]["gsd_matches_query"] = True
                result["validation_scope"] += "_and_metric_center_distance"
        else:
            ids = list(dict.fromkeys([i for e in evidence for i in
                        ([e["object_id"]] if e["kind"] == "node" else [e["source"], e["target"]])]))
            result.update(value=answer["answer"], object_ids=ids, objects=[copy.deepcopy(nodes[i]) for i in ids],
                          selection_completeness="not_applicable")
        if len(angles) == 1:
            result["angle_difference_deg"] = angles[0]["value"]
        if "center_selection_audit" in result:
            result["selection_completeness"] = "complete_observed_candidates"
            result["checks"]["center_selection_recomputed"] = True
        if "tool_audit" in result:
            result["checks"]["tool_recomputed"] = True
            result["validation_scope"] += "_and_node_tool"
            if aggregate or result["tool_audit"]["call"].get("mode") in {"min", "max"}:
                result["selection_completeness"] = "complete_observed_candidates"
        if operator is not None:
            result["checks"]["operator_recomputed"] = True
            result["selection_completeness"] = "complete_observed_candidates"
            if operator["answer_kind"] == "count":
                result["count"] = len(participants)
            elif operator["answer_kind"] == "category":
                result["category"] = nodes[participants[0]]["category"]
    except EvidenceIssue as issue:
        result.update(status=issue.status, evidence_consistency="conflicting" if issue.status == "answer_conflict" else "insufficient")
        result["feedback"].append(_feedback(issue.code, str(issue)))
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, RecursionError) as error:
        result.update(status="invalid_response")
        result["feedback"].append(_feedback("invalid_final_JSON", "模型输出未通过答案协议校验。", error=str(error)))
    return result
