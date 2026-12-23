"""Query-scoped geometric operators over observed spatial_v2 facts.

Operators consume the same graph for planning, answer evidence and independent
recalculation. They never consult benchmark labels or repair model predictions.
A result is scoped to observed entities; detector completeness is unknown.
"""
from __future__ import annotations

from itertools import combinations
import math
import re
from statistics import median

from .categories import canonical_category
from .query_graph import ALIASES
from .spatial_graph import axis_difference


# The thresholds match the reviewed DIOR question geometry rules.
HORIZONTAL_TOLERANCE_DEG = 10.0
MIN_AXIS_ASPECT_RATIO = 1.5
SURFACE_MIN_COVERAGE = .5
DISTANCE_TOLERANCE_PX = .05

_ALIASES = {re.sub(r"\s+", "", alias).casefold(): cat for cat, aliases in ALIASES.items() for alias in aliases}
_ALIASES.update({"道路": "road_surface", "路面": "road_surface", "道路路面": "road_surface", "roadsurface": "road_surface", "码头": "harbor"})
_CATEGORY = "(?:" + "|".join(re.escape(a) for a in sorted(_ALIASES, key=lambda a: (-len(a), a))) + ")"
_UNIT = r"[个辆艘架条座块片处]"
_COUNT = rf"(?:多少{_UNIT}?|几{_UNIT})"
_FIND = r"(?:请)?(?:找到|找出|标出|选择)"
_IMAGE = r"(?:图中|图片中|图像中)?"


def operator_for_query(query, answer_kind=None):
    """Recognize composable public question forms; other queries use existing plans."""
    if not isinstance(query, str):
        return None
    q = re.sub(r"\s+", "", query).rstrip("。？！?!").casefold()
    forms = (
        ("extrema_distance", "distance_px", rf"{_FIND}{_IMAGE}面积最大(?:的)?和面积最小的(?:{_UNIT})?(?P<cat>{_CATEGORY})[，,]计算两者(?:中心(?:点)?(?:之间)?的距离|中心距离)(?:是|为)?多少像素"),
        ("area_extreme", "bboxes", rf"{_FIND}{_IMAGE}(?:面积)?(?P<order>最大|最小)的(?:那{_UNIT}|一{_UNIT})?(?P<cat>{_CATEGORY})"),
        ("dense_group", "bboxes", rf"{_FIND}{_IMAGE}(?:最密集排布的|排布最密集的|排布密集的|密集排布的)(?P<cat>{_CATEGORY})群"),
        ("horizontal_count", "count", rf"{_IMAGE}长轴水平的(?P<cat>{_CATEGORY})(?:有|一共)?{_COUNT}"),
        ("berth_count", "count", rf"(?:计算|请计算)?{_IMAGE}(?P<region>{_CATEGORY})停靠(?:了|有)?{_COUNT}(?P<cat>{_CATEGORY})(?:[？?。；;]按原图可见的实际泊位关系计数)?"),
        ("berth_rank", "bboxes", rf"(?:哪个|哪{_UNIT})(?P<region>{_CATEGORY})(?:停靠(?:的|了)?|的)(?P<cat>{_CATEGORY})最多(?:[？?。；;]按实际泊位归属[，,]每艘船只计入一个码头)?"),
        ("region_count", "count", rf"{_IMAGE}(?P<corner>左下角|右下角|左上角|右上角)?(?P<region>{_CATEGORY})(?:上|内|中)?(?:一共|有|共有)?{_COUNT}(?P<cat>{_CATEGORY})"),
        ("class_count", "count", rf"(?:图中|图片中|图像中)(?P<cat>{_CATEGORY})(?:有|共有|一共)?{_COUNT}"),
        ("class_count", "count", rf"(?:图中|图片中|图像中)(?:有|共有|一共有?){_COUNT}(?P<cat>{_CATEGORY})"),
        ("position_category", "category", rf"在(?P<position>上方|下方|左侧|右侧)的是(?P<cat>{_CATEGORY})还是(?P<other>{_CATEGORY})"),
    )
    for operation, kind, pattern in forms:
        if answer_kind is not None and answer_kind != kind:
            continue
        match = re.fullmatch(pattern, q)
        if match is None:
            continue
        args = {key: value for key, value in match.groupdict().items() if value is not None}
        for key in ("cat", "region", "other"):
            if key in args:
                args[key] = _ALIASES[args[key]]
        if operation in {"berth_count", "berth_rank"} and (args["cat"], args["region"]) != ("ship", "harbor"):
            continue
        if operation == "region_count" and args["region"] not in {"bridge", "road_surface", "expressway-service-area"}:
            continue
        if operation == "region_count" and args["cat"] != "vehicle":
            continue
        if operation == "position_category" and args["cat"] == args["other"]:
            continue
        if operation == "extrema_distance":
            args["metric"] = "dist_center_px"
        if operation == "region_count":
            args["membership"] = "center" if args["region"] == "expressway-service-area" else "surface_coverage"
        return {"operation": operation, "answer_kind": kind, **args}
    return None


def operator_relations(spec):
    """Original edge types needed for the full observed candidate scope."""
    return {"dense_group": {"dist_center_px"}, "extrema_distance": {"dist_center_px"},
            "region_count": {"center_in_mask", "intersection_area_px2", "mask_coverage_fraction"},
            "berth_count": {"berthed_at"}, "berth_rank": {"berthed_at"}}.get(spec["operation"], set())


def operator_categories(spec):
    return {spec[key] for key in ("cat", "region", "other") if key in spec}


def boundary_distance_requested(query):
    return bool(re.search(r"(?:掩码|边界|边缘|边界框|轮廓)(?:之间|间)?的?(?:最短|最小|最近)(?:间距|距离)|(?:边界|边缘|轮廓)间距|中心(?:点)?(?:到|至)(?:参照物?的?)?(?:边界|边缘|水平框|bbox)|minimum\s+mask\s+distance|center.to.box", query or "", re.I))


def operator_guidance(spec):
    rules = {
        "class_count": "统计当前图中该类别的全部不同实体，引用每个目标的category。",
        "area_extreme": "比较该类别全部候选真实掩码面积 attributes.area_px2，取唯一极值。引用所选面积及该实体的HBB定位bbox。任一候选缺面积或极值并列时输出null。",
        "extrema_distance": "先比较全部同类候选掩码面积，唯一最大与唯一最小为测量对象，分别引用面积并引用指定的实际距离边 " + str(spec.get("metric")) + "。",
        "dense_group": "用所有同类候选真实HBB长边的中位数作邻接半径，中心欧氏距离≤半径即连边；取唯一最大的非单例连通分量，返回其全部ID并逐个引用center。缺HBB、关系或出现并列则输出null。",
        "horizontal_count": f"遍历全部候选。有效OBB长轴模180度，长短轴比≥{MIN_AXIS_ASPECT_RATIO:g}且水平偏差≤{HORIZONTAL_TOLERANCE_DEG:g}度才计数。每个目标引用attributes.axis_orientation_deg与attributes.axis_aspect_ratio。缺轴测量不能按0计。",
        "region_count": "选择题述区域（无方位限定时考虑全部该类区域；角落区域须同时在两轴方向极端）。车辆HBB中心是否落入区域掩码由center_in_mask测量；服务区据此计数，桥梁/道路另需mask_coverage_fraction≥0.5。对每个目标引用相应关系边，引用区域attributes.area_px2，角落参照还须引用center，按唯一ID计数。缺必要测量则输出null。",
        "berth_count": "依据所有船与港口实际观察的 berthed_at 布尔关系，统计停靠的唯一船ID。引用每艘入选船的实际泊位关系及港口category。缺少任何归属观察时输出null。中心距离只可作为空间辅助信息，停靠归属由视觉关系决定。",
        "berth_rank": "依据所有船与港口实际观察的 berthed_at 布尔关系，每艘船最多归属一个港口，比较各港停靠船只数量，选唯一最多港口。引用该港category及归属船的泊位关系。缺少任何归属观察时输出null。",
        "position_category": "比较题中两类全部候选的center，依据上下左右选择唯一位置极值的实体并引用其center与category。两类都须有观测。",
    }
    return rules[spec["operation"]] + " 所有计算仅覆盖当前图中观测到的候选，缺测或不确定时返回null。"


class OperatorEvidenceError(ValueError):
    """An operator cannot establish a unique result from the observed graph."""


class OperatorFacts:
    def __init__(self, graph):
        self.nodes = {n["id"]: n for n in graph["E"]}
        self.edges = {}
        for edge in graph["V"]:
            source, relation, target = (edge[k] for k in ("source", "relation", "target"))
            self.edges[source, relation, target] = edge
            if edge.get("symmetric") is True or relation == "dist_center_px":
                self.edges[target, relation, source] = edge

    def candidates(self, category):
        return sorted(i for i, n in self.nodes.items() if canonical_category(n["category"]) == category)

    def attr(self, oid, key):
        value = self.nodes[oid]["attributes"].get(key)
        if value is None:
            raise OperatorEvidenceError(f"Missing {key} for {oid}")
        return value

    def hbb(self, oid, *, required=True):
        node = self.nodes[oid]
        measured = {m["tool"]: m["bbox"] for m in node.get("provenance", {}).get("measurements", [])}
        box = next((measured[t] for t in ("hbb_detect", "obb_detect", "vlm_perception") if t in measured), None)
        if box is None and node.get("provenance", {}).get("tool") in {"hbb_detect", "obb_detect", "vlm_perception"}:
            box = node["bbox"]
        if box is None and required:
            raise OperatorEvidenceError(f"Missing observed HBB for {oid}")
        return box

    def center(self, oid, *, require_hbb=False):
        box = self.hbb(oid, required=require_hbb)
        center = self.nodes[oid]["center"]
        if box is not None and any(not math.isclose(center[i], (box[i] + box[i + 2]) / 2, abs_tol=1e-6) for i in range(2)):
            raise OperatorEvidenceError(f"Graph center does not match observed HBB for {oid}; rebuild graph")
        return center

    def edge(self, source, relation, target):
        edge = self.edges.get((source, relation, target))
        if edge is None:
            raise OperatorEvidenceError(f"Missing measured {relation} for {source}, {target}")
        return edge["value"]


def _unique_extreme(values, *, largest):
    if not values:
        raise OperatorEvidenceError("No observed candidates")
    extreme = (max if largest else min)(values.values())
    winners = [oid for oid, value in values.items() if value == extreme]
    if len(winners) != 1:
        raise OperatorEvidenceError("Observed extremum is tied")
    return winners[0]


def connected_center_groups(centers, long_sides, distances):
    """Single-linkage connectivity with the median measured HBB long side."""
    if not centers:
        raise OperatorEvidenceError("No observed grouping candidates")
    radius = median(long_sides.values())
    adjacent = {i: set() for i in centers}
    for (a, b), distance in distances.items():
        if distance <= radius:
            adjacent[a].add(b)
            adjacent[b].add(a)
    unseen, groups = set(centers), []
    while unseen:
        component, stack = set(), [min(unseen)]
        while stack:
            oid = stack.pop()
            if oid in unseen:
                unseen.remove(oid)
                component.add(oid)
                stack.extend(adjacent[oid] & unseen)
        groups.append(sorted(component))
    return radius, sorted(groups, key=lambda group: (-len(group), group))


def evaluate_operator(graph, spec):
    """Compute all observed candidates and requisite citations, independently of the LLM."""
    facts = OperatorFacts(graph)
    ids = facts.candidates(spec["cat"])
    op = spec["operation"]
    selected, refs, citations = [], [], []
    unknown = [i for i, n in facts.nodes.items() if canonical_category(n["category"]).startswith("unmapped:")]
    if unknown:
        raise OperatorEvidenceError(f"Unmapped observed categories prevent complete operator scope: {unknown}")
    audit = {"operation": op, "candidate_ids": ids, "scope": "observed_candidates",
             "unknown_category_ids": unknown, "upstream_coverage": "not_certified"}
    def node(oid, attribute):
        citations.append(("node", oid, attribute))
    def edge(source, relation, target):
        citations.append(("edge", source, relation, target))
    if op == "class_count":
        selected = ids
        for oid in selected:
            node(oid, "category")
    elif op in {"area_extreme", "extrema_distance"}:
        areas = {oid: facts.attr(oid, "area_px2") for oid in ids}
        audit["areas_px2"] = areas
        if op == "area_extreme":
            selected = [_unique_extreme(areas, largest=spec["order"] == "最大")]
            node(selected[0], "bbox")
        else:
            selected = [_unique_extreme(areas, largest=True), _unique_extreme(areas, largest=False)]
            if selected[0] == selected[1]:
                raise OperatorEvidenceError("Distance requires two different area extrema")
            if spec["metric"] == "dist_center_px":
                for oid in selected:
                    facts.center(oid)
            audit["distance_px"] = facts.edge(selected[0], spec["metric"], selected[1])
            edge(selected[0], spec["metric"], selected[1])
        for oid in selected:
            node(oid, "attributes.area_px2")
    elif op == "horizontal_count":
        axes = {}
        for oid in ids:
            attrs = facts.nodes[oid]["attributes"]
            if attrs.get("axis_status") != "valid":
                raise OperatorEvidenceError(f"Missing reliable OBB for {oid}")
            angle, ratio = facts.attr(oid, "axis_orientation_deg"), facts.attr(oid, "axis_aspect_ratio")
            axes[oid] = {"angle_deg": angle, "aspect_ratio": ratio}
            if ratio >= MIN_AXIS_ASPECT_RATIO and axis_difference(angle, 0) <= HORIZONTAL_TOLERANCE_DEG:
                selected.append(oid)
                node(oid, "attributes.axis_orientation_deg")
                node(oid, "attributes.axis_aspect_ratio")
        audit["axes"] = axes
    elif op == "dense_group":
        centers = {oid: facts.center(oid) for oid in ids}
        lengths = {oid: max(b[2]-b[0], b[3]-b[1]) for oid in ids for b in [facts.hbb(oid)]}
        distances = {}
        for a, b in combinations(ids, 2):
            facts.edge(a, "dist_center_px", b)
            distances[a, b] = math.dist(centers[a], centers[b])
        radius, groups = connected_center_groups(centers, lengths, distances)
        if len(groups[0]) < 2 or (len(groups) > 1 and len(groups[0]) == len(groups[1])):
            raise OperatorEvidenceError("No uniquely largest non-singleton group")
        selected = groups[0]
        audit.update(neighbor_radius_px=radius, components=groups, hbb_long_sides_px=lengths,
                     neighbor_pairs=[{"ids": [a, b], "distance_px": d} for (a, b), d in distances.items() if d <= radius])
        for oid in selected:
            node(oid, "center")
    elif op == "region_count":
        refs = facts.candidates(spec["region"])
        if not refs:
            raise OperatorEvidenceError("No observed reference region")
        if "corner" in spec:
            cx = {oid: facts.center(oid) for oid in refs}
            corner = spec["corner"]
            x = _unique_extreme({oid: p[0] for oid, p in cx.items()}, largest=corner.startswith("右"))
            y = _unique_extreme({oid: p[1] for oid, p in cx.items()}, largest="下" in corner)
            if x != y:
                raise OperatorEvidenceError("Corner reference is ambiguous across the two axes")
            refs = [x]
            node(x, "center")
        for ref in refs:
            facts.attr(ref, "area_px2")
            node(ref, "attributes.area_px2")
        measurements = []
        for oid in ids:
            facts.center(oid, require_hbb=True)
            hits = []
            for ref in refs:
                inside = facts.edge(oid, "center_in_mask", ref)
                coverage = facts.edge(oid, "mask_coverage_fraction", ref) if spec["membership"] == "surface_coverage" else None
                qualifies = inside and (coverage is None or coverage >= SURFACE_MIN_COVERAGE)
                measurements.append({"object_id": oid, "region_id": ref, "center_inside": inside, "coverage": coverage, "selected": qualifies})
                if qualifies:
                    hits.append(ref)
            if hits:
                selected.append(oid)
                # Any qualifying region is sufficient for the unique-ID union.
                citations.append([[("edge", oid, "center_in_mask", ref)] +
                                  ([("edge", oid, "mask_coverage_fraction", ref)] if spec["membership"] == "surface_coverage" else [])
                                  for ref in hits])
        audit["measurements"] = measurements
    elif op in {"berth_count", "berth_rank"}:
        refs = facts.candidates(spec["region"])
        if not refs:
            raise OperatorEvidenceError("No observed harbor for berth assignment")
        assignments = {ref: [] for ref in refs}
        measurements = []
        for oid in ids:
            states = {ref: facts.edge(oid, "berthed_at", ref) for ref in refs}
            positive = [ref for ref, value in states.items() if value is True]
            if len(positive) > 1:
                raise OperatorEvidenceError(f"Multiple incompatible visual berth assignments for {oid}")
            assigned = positive[0] if positive else None
            if assigned is not None:
                assignments[assigned].append(oid)
            measurements.append({"object_id": oid, "observed_berth_relations": states, "assigned_harbor": assigned})
        counts = {ref: len(ship_ids) for ref, ship_ids in assignments.items()}
        winner = None if op == "berth_count" else _unique_extreme(counts, largest=True)
        selected = sorted(oid for ship_ids in assignments.values() for oid in ship_ids) if winner is None else [winner]
        for ref in refs if winner is None else [winner]:
            node(ref, "category")
            for oid in assignments[ref]:
                edge(oid, "berthed_at", ref)
        audit.update(harbor_ship_ids=assignments, harbor_counts=counts, measurements=measurements,
                     selected_harbor=winner, visual_berth_certified=True,
                     scope="observed_visual_berth_relations")
    elif op == "position_category":
        other = facts.candidates(spec["other"])
        if not ids or not other:
            raise OperatorEvidenceError("Both compared categories require observed candidates")
        position = spec["position"]
        axis = 1 if position in {"上方", "下方"} else 0
        values = {oid: facts.center(oid)[axis] for oid in ids + other}
        selected = [_unique_extreme(values, largest=position in {"下方", "右侧"})]
        audit["position_coordinates"] = values
        node(selected[0], "category")
        node(selected[0], "center")
    else:
        raise ValueError(f"Unknown operator: {op}")
    audit.update(selected_ids=selected, reference_ids=refs, selected_count=len(selected))
    return audit, citations


def verify_operator_claim(graph, spec, *, selected_ids, value, evidence, reference_ids=()):
    """Reject incomplete/incorrect claims; audit all observed candidate facts.

    The model must cite the measurements supporting its result. Completeness and
    ranking are then checked against every observed candidate, including those
    omitted by the model. The returned audit does not replace the model answer.
    """
    audit, citations = evaluate_operator(graph, spec)
    expected = audit["selected_ids"]
    if sorted(selected_ids) != sorted(expected):
        raise ValueError("Selected witnesses disagree with the complete observed operator result")
    if reference_ids:
        allowed_refs = set(audit["reference_ids"])
        if spec["operation"] == "extrema_distance":
            allowed_refs.update(expected)
        if not set(reference_ids) <= allowed_refs:
            raise ValueError("Declared reference is outside the observed operator reference scope")
    if spec["answer_kind"] == "count" and value != len(expected):
        raise ValueError("Count disagrees with the complete observed operator result")
    if spec["answer_kind"] == "distance_px" and not math.isclose(value, audit["distance_px"], rel_tol=0, abs_tol=DISTANCE_TOLERANCE_PX):
        raise ValueError("Distance disagrees with the measured extrema pair")
    def cited(citation):
        if citation[0] == "node":
            _, oid, attribute = citation
            found = any(e.get("kind") == "node" and e.get("object_id") == oid and e.get("attribute") == attribute for e in evidence)
        else:
            _, source, relation, target = citation
            symmetric = relation == "dist_center_px"
            found = any(e.get("kind") == "edge" and e.get("relation") == relation and
                        ((e.get("source"), e.get("target")) == (source, target) or
                         (symmetric and (e.get("source"), e.get("target")) == (target, source))) for e in evidence)
        return found

    for citation in citations:
        if isinstance(citation, list):
            found = any(all(cited(fact) for fact in group) for group in citation)
        else:
            found = cited(citation)
        if not found:
            raise OperatorEvidenceError(f"Missing operator result citation: {citation}")
    return audit


def verify_bound_selection(graph, task, bindings, selected_ids):
    """Check full candidate filters/ranks for an already grounded spatial plan.

    Each target group retains its own categories, relations, and reference
    bindings. Unsupported or unbound plans return None for the caller's existing
    claim-local checks; known predicates with missing measurements fail closed.
    """
    from .spatial_graph import CENTER_DIRECTION, mask_relation_values

    groups = task.get("target_groups") or [task]
    if any(not (g.get("category") or g.get("target_category")) for g in groups):
        return None
    if any(c.get("role_id") not in bindings for g in groups for c in g.get("constraints", [])):
        return None
    if graph["metadata"].get("direction_convention") != CENTER_DIRECTION:
        return None
    supported_ranks = {None, "nearest", "farthest", "largest_area", "smallest_area"}
    supported_predicates = {None, "center_in_mask", "parallel", "perpendicular", "mask_inside", "mask_disjoint", "mask_contains", "mask_partial_overlap", "mask_intersects"}
    if any(g.get("rank") not in supported_ranks or any(c.get("predicate") not in supported_predicates for c in g.get("constraints", [])) for g in groups):
        return None
    facts = OperatorFacts(graph)
    audit, expected = [], []
    for group in groups:
        category = group.get("category") or group["target_category"]
        constraints = group.get("constraints", [])
        candidates = [oid for oid in facts.candidates(category) if oid not in {bindings[c["role_id"]] for c in constraints}]
        qualified = []
        for oid in candidates:
            applicable = True
            for constraint in constraints:
                ref = bindings[constraint["role_id"]]
                x, y = facts.nodes[oid]["center"]
                rx, ry = facts.nodes[ref]["center"]
                direction = {"left": x < rx, "right": x > rx, "above": y < ry, "below": y > ry}
                if not all(direction[d] for d in constraint.get("directions", [])):
                    applicable = False
                    break
            if not applicable:
                continue
            for constraint in constraints:
                ref = bindings[constraint["role_id"]]
                predicate = constraint.get("predicate")
                if "max_distance_px" in constraint or "min_distance_px" in constraint:
                    distance = facts.edge(oid, "dist_center_px", ref)
                    if not constraint.get("min_distance_px", 0) <= distance <= constraint.get("max_distance_px", math.inf):
                        applicable = False
                        break
                if predicate == "center_in_mask":
                    applicable = facts.edge(oid, predicate, ref) is True
                elif predicate in {"parallel", "perpendicular"}:
                    angle = facts.edge(oid, "axis_angle_difference", ref)
                    limit = graph["metadata"]["policy"][predicate + "_tolerance_deg"]
                    applicable = (angle if predicate == "parallel" else 90-angle) <= limit
                elif predicate in supported_predicates - {None, "parallel", "perpendicular"}:
                    area, ref_area = facts.attr(oid, "area_px2"), facts.attr(ref, "area_px2")
                    intersection = facts.edge(oid, "intersection_area_px2", ref)
                    applicable = mask_relation_values(intersection, area, ref_area)[predicate]
                if not applicable:
                    break
            if applicable:
                qualified.append(oid)
        rank, selection = group.get("rank"), group.get("selection")
        chosen, values = qualified, {}
        if rank is not None:
            if rank in {"largest_area", "smallest_area"}:
                values = {oid: facts.attr(oid, "area_px2") for oid in qualified}
            else:
                rank_refs = [bindings[c["role_id"]] for c in constraints if "dist_center_px" in c.get("relations", [])]
                if len(rank_refs) != 1:
                    return None
                values = {oid: facts.edge(oid, "dist_center_px", rank_refs[0]) for oid in qualified}
            k = group.get("top_k")
            if type(k) is not int or k <= 0:
                return None
            if len(values) < k:
                raise OperatorEvidenceError("Too few observed qualified candidates for the requested ranking")
            chosen = sorted(values, key=values.get, reverse=rank in {"farthest", "largest_area"})[:k]
            if sum(v == values[chosen[-1]] for v in values.values()) > sum(values[i] == values[chosen[-1]] for i in chosen):
                raise OperatorEvidenceError("Observed candidates are tied at the ranking cutoff")
        elif selection == "unique_matching" and len(qualified) != 1:
            raise OperatorEvidenceError("Observed relation does not identify a unique matching object")
        expected.extend(chosen)
        audit.append({"category": category, "candidates": candidates, "qualified": qualified,
                      "rank": rank, "rank_measurements": values, "selected": chosen})
    if set(selected_ids) != set(expected) or len(selected_ids) != len(expected):
        raise ValueError("Claimed selection differs from the complete observed spatial filter/rank")
    if task.get("answer_kind") == "ordered_bboxes":
        if len(audit) != 1:
            raise ValueError("Ordered selection requires one ranked group")
        values = audit[0]["rank_measurements"]
        if [values[i] for i in selected_ids] != [values[i] for i in expected]:
            raise ValueError("Claimed order differs from the observed requested rank")
    return {"groups": audit, "scope": "observed_candidates", "upstream_coverage": "not_certified"}
