"""Query-driven *views* of a validated spatial_v2 graph (Exp8).

The complete original E and geometry-policy metadata are kept. Every retained
edge is copied verbatim from the source graph; neither geometry nor a predicted
answer is computed here. A directional duplicate is only suppressed if an exact
equivalent edge already exists in the selected view. View scope and source
edge indices are recorded separately from the producer's original metadata.
"""
from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from rs_agent.categories import canonical_category
from rs_agent.spatial_graph import CENTER_DIRECTION, validate_spatial_graph


# Spatial_v2 center-based left/right and above/below are inverse *only* under
# CENTER_DIRECTION; old reference-boundary geometry has no such guarantee.
INVERSE_RELATIONS = {
    "left": "right", "right": "left", "above": "below", "below": "above",
    "area_greater_than": "area_less_than", "area_less_than": "area_greater_than",
    "mask_inside": "mask_contains", "mask_contains": "mask_inside",
}
SYMMETRIC_RELATIONS = frozenset({
    "dist_center_px", "dist_mask_px", "axis_angle_difference", "intersection_area_px2", "mask_iou",
    "mask_disjoint", "mask_intersects", "mask_partial_overlap",
})
ASYMMETRIC_RELATIONS = frozenset({"dist_box_px", "mask_coverage_fraction", "bridge_spans_corridor", "center_in_mask", "berthed_at"})
KNOWN_RELATIONS = frozenset(INVERSE_RELATIONS) | SYMMETRIC_RELATIONS | ASYMMETRIC_RELATIONS
MASK_RELATIONS = frozenset({
    "mask_inside", "mask_contains", "mask_disjoint", "mask_intersects", "mask_partial_overlap",
    "mask_iou", "mask_coverage_fraction", "intersection_area_px2", "bridge_spans_corridor", "dist_mask_px",
})
SIGN_FAMILIES = (
    frozenset({"left", "right"}), frozenset({"above", "below"}),
    frozenset({"area_greater_than", "area_less_than"}),
)


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _category(value):
    if not isinstance(value, str) or not value.strip():
        return None
    canonical = canonical_category(value)
    return None if canonical.startswith("unmapped:") else canonical


def _expand(relations):
    """Retain both signs, and measured evidence behind mask topology labels."""
    if not isinstance(relations, (list, tuple, set, frozenset)) or any(
        not isinstance(r, str) or r not in KNOWN_RELATIONS for r in relations
    ):
        raise ValueError("unknown_or_invalid_relation_requirements")
    result = set(relations)
    for family in SIGN_FAMILIES:
        if result & family:
            result |= family
    # The upstream validator requires an actual intersection measurement for
    # every mask metric/topology edge. This is also how the answer verifier
    # distinguishes a measured negative from unobserved segmentation.
    if result & MASK_RELATIONS:
        result.add("intersection_area_px2")
    if "mask_inside" in result or "mask_contains" in result:
        result.add("mask_coverage_fraction")
    return result


def _reverse_relation(relation, center_convention):
    if relation in {"left", "right", "above", "below"} and not center_convention:
        return None
    if relation in INVERSE_RELATIONS:
        return INVERSE_RELATIONS[relation]
    if relation in SYMMETRIC_RELATIONS:
        return relation
    return None


def _equivalent(a, b, center_convention):
    """Exact reverse-equivalence using *two observed edges*, never inference."""
    return (a["source"] == b["target"] and a["target"] == b["source"]
            and _reverse_relation(a["relation"], center_convention) == b["relation"]
            and _json(sorted((k, v) for k, v in a.items() if k not in {"source", "target", "relation"}))
                == _json(sorted((k, v) for k, v in b.items() if k not in {"source", "target", "relation"})))


def _baseline_indices(graph, binding_ids, candidates, candidate_pair_required, category_uncertain):
    if candidate_pair_required and (category_uncertain or candidates is None):
        # We cannot identify the set whose internal evidence is required.
        return set(range(len(graph["V"])))
    return {
        i for i, edge in enumerate(graph["V"])
        if edge["source"] in binding_ids or edge["target"] in binding_ids
        or (candidate_pair_required and edge["source"] in candidates and edge["target"] in candidates)
    }


def project_spatial_graph(graph, bindings, plan, *, optimized: bool):
    """Return `(view, audit)` for fixed landmark IDs and a query-only plan.

    B (`optimized=False`): union all incident edges for every bound landmark,
    plus all candidate-pair evidence if the query requires internal relations.
    C: role-specific projected relation types for all category candidates,
    explicit ordered reference-pair constraints, and safe directional dedup.

    `plan['constraints']` is a list of {role_id, relations}; relations describe
    candidate→role evidence. `reference_pairs` is a list of
    {source_role, target_role, relations}. The candidate category is a canonical
    label or None for a pure landmark-pair task; `candidate_pair_required`
    indicates all candidate-to-candidate relations must remain. Uncertain
    optimization falls back to B; an uncertain candidate-pair scope uses all V.
    Missing evidence remains missing, including undetected mask/axis measures.
    """
    if type(optimized) is not bool:
        raise ValueError("optimized must be boolean")
    validate_spatial_graph(graph)
    if not isinstance(plan, dict) or not isinstance(bindings, dict) or not bindings:
        raise ValueError("a validated role plan and nonempty bindings are required")
    by_id = {node["id"]: node for node in graph["E"]}
    if any(not isinstance(k, str) or not k or not isinstance(v, str) or v not in by_id for k, v in bindings.items()):
        raise ValueError("landmark bindings must have known role and node IDs")
    if not isinstance(plan.get("roles"), list) or any(not isinstance(r, dict) for r in plan["roles"]):
        raise ValueError("missing declared roles")
    role_ids = [role.get("role_id") for role in plan["roles"]]
    if any(not isinstance(r, str) or not r for r in role_ids) or len(set(role_ids)) != len(role_ids) or set(role_ids) != set(bindings):
        raise ValueError("bindings must cover all declared roles exactly")
    categories = {node_id: _category(node["category"]) for node_id, node in by_id.items()}
    category_raw = plan.get("target_category")
    category = _category(category_raw)
    candidates = {node_id for node_id, c in categories.items() if c == category} if category else None
    category_uncertain = category_raw is not None and (category is None or None in categories.values())
    pair_flag = plan.get("candidate_pair_required", False)
    pair_uncertain = type(pair_flag) is not bool
    if pair_uncertain:
        pair_flag = True
    center_convention = graph["metadata"].get("direction_convention") == CENTER_DIRECTION
    baseline = _baseline_indices(graph, set(bindings.values()), candidates, pair_flag, category_uncertain or pair_uncertain)
    selected = set(baseline)
    fallback = None
    removed = []
    required_details = []
    missing = []

    if optimized:
        # demands specify ordered source/target sets and role-specific types.
        # They may overlap; selection/dedup uses the union of requirements.
        demands = []
        constraints = plan.get("constraints", [])
        pairs = plan.get("reference_pairs", [])
        try:
            if plan.get("status") != "ready" or pair_uncertain:
                raise ValueError("unsupported_or_uncertain_plan")
            if category_uncertain:
                raise ValueError("uncertain_target_category")
            if category_raw is not None and not candidates:
                raise ValueError("no_observed_target_candidates")
            if not isinstance(constraints, list) or not isinstance(pairs, list):
                raise ValueError("invalid_constraints_or_reference_pairs")
            for rule in constraints:
                if not isinstance(rule, dict) or rule.get("role_id") not in bindings or candidates is None:
                    raise ValueError("unresolved_candidate_role_constraint")
                role = rule["role_id"]
                rels = _expand(rule.get("relations"))
                demands.append((candidates, {bindings[role]}, rels, f"candidate→{role}"))
            for pair in pairs:
                if not isinstance(pair, dict):
                    raise ValueError("unresolved_reference_pair")
                source, target = pair.get("source_role"), pair.get("target_role")
                role_order = pair.get("roles")
                if role_order is not None:
                    if not isinstance(role_order, list) or len(role_order) != 2:
                        raise ValueError("unresolved_reference_pair")
                    if source is None and target is None:
                        source, target = role_order
                    elif role_order != [source, target]:
                        raise ValueError("contradictory_reference_pair_order")
                if source not in bindings or target not in bindings:
                    raise ValueError("unresolved_reference_pair")
                if source == target or bindings[source] == bindings[target]:
                    raise ValueError("reference_pair_has_same_node")
                rels = _expand(pair.get("relations"))
                demands.append(({bindings[source]}, {bindings[target]}, rels, f"{source}→{target}"))
            if pair_flag and candidates is None:
                raise ValueError("uncertain_candidate_pair_scope")
            if not demands and not pair_flag:
                raise ValueError("no_explicit_relation_scope")
        except (ValueError, TypeError, KeyError) as exc:
            fallback = str(exc)
        else:
            # Direct means the observed edge follows a requested direction;
            # opposite means that its original form may still supply the
            # requested fact (symmetric or valid inverse relation only).
            direct, opposite, preserve = set(), set(), set()
            for i in baseline:
                e = graph["V"][i]
                source, target, relation = e["source"], e["target"], e["relation"]
                if pair_flag and source in candidates and target in candidates:
                    preserve.add(i)
                for sources, targets, relations, _ in demands:
                    reverse = _reverse_relation(relation, center_convention)
                    if source in sources and target in targets:
                        if relation in relations:
                            direct.add(i)
                        elif relation not in KNOWN_RELATIONS:
                            preserve.add(i)  # future extension: conservative
                    if target in sources and source in targets:
                        if reverse in relations:
                            # An unflagged extension must never be reversed.
                            opposite.add(i)
                        elif relation not in KNOWN_RELATIONS:
                            preserve.add(i)
                        elif (relation in {"left", "right", "above", "below"}
                              and not center_convention and relation in relations):
                            preserve.add(i)  # legacy boundary mode: no inverse fact

            selected = direct | opposite | preserve
            # Only remove an *observed* reverse edge if its direct counterpart
            # exists with precisely the same payload/unit/flags. Direct claims
            # requested by another role and candidate-pair evidence are protected.
            by_triplet = {(graph["V"][i]["source"], graph["V"][i]["relation"], graph["V"][i]["target"]): i for i in direct}
            for i in sorted(opposite - direct - preserve):
                e = graph["V"][i]
                r = _reverse_relation(e["relation"], center_convention)
                other = by_triplet.get((e["target"], r, e["source"]))
                if other is not None and _equivalent(e, graph["V"][other], center_convention):
                    selected.remove(i)
                    removed.append({"removed_index": i, "equivalent_retained_index": other})
            for sources, targets, relations, scope in demands:
                required_details.append({"scope": scope, "source_ids": sorted(sources), "target_ids": sorted(targets),
                                         "relations": sorted(relations)})
                # Record only explicitly expected numerical/measurement facts,
                # never label absent logical topology/direction edges as false.
                metrics = relations & {"dist_center_px", "dist_box_px", "dist_mask_px", "center_in_mask", "axis_angle_difference", "intersection_area_px2",
                                       "mask_coverage_fraction", "mask_iou", "bridge_spans_corridor"}
                triples = {(graph["V"][i]["source"], graph["V"][i]["relation"], graph["V"][i]["target"]) for i in selected}
                for source in sorted(sources):
                    for target in sorted(targets):
                        if source == target:
                            continue
                        for relation in sorted(metrics):
                            if (source, relation, target) not in triples and not (relation in SYMMETRIC_RELATIONS and (target, relation, source) in triples):
                                missing.append({"scope": scope, "source": source, "relation": relation, "target": target})

    # Every retained mask fact/bridge measurement needs its original
    # intersection measurement, even after relation-type filtering. Keep the
    # source relation and orientation unchanged and verify the resultant view.
    mask_pairs = {frozenset((graph["V"][i]["source"], graph["V"][i]["target"]))
                  for i in selected if graph["V"][i]["relation"] in MASK_RELATIONS}
    closure = {i for i, e in enumerate(graph["V"]) if e["relation"] == "intersection_area_px2"
               and frozenset((e["source"], e["target"])) in mask_pairs}
    selected |= closure
    view = copy.deepcopy(graph)
    view["V"] = [copy.deepcopy(graph["V"][i]) for i in sorted(selected)]
    try:
        validate_spatial_graph(view)
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        # The complete original was already validated. A missing extension
        # dependency in an optimized view must never turn into an invalid graph.
        if not optimized:
            raise
        fallback = "view_validation_failed:" + type(exc).__name__
        return _validated_fallback(graph, bindings, plan, fallback)
    audit = {
        "mode": "optimized" if optimized else "incident_union",
        "scope": "partial_graph_view",
        "status": "fallback" if fallback is not None else "applied",
        "fallback_reason": fallback,
        "source_nodes": len(graph["E"]), "kept_nodes": len(view["E"]),
        "source_edges": len(graph["V"]), "incident_edges": len(baseline), "kept_edges": len(view["V"]),
        "landmark_bindings": dict(bindings), "target_category": category,
        "candidate_ids": sorted(candidates) if candidates is not None else None,
        "candidate_pair_required": pair_flag, "category_uncertain": category_uncertain,
        "required_evidence": required_details,
        "missing_measurement_facts": missing,
        "retained_edge_indices": sorted(selected), "directional_duplicate_removals": removed,
        "source_graph_sha256": hashlib.sha256(_json(graph).encode("utf-8")).hexdigest(),
        "relation_counts": dict(Counter(e["relation"] for e in view["V"])),
        "metadata_preserved": view["metadata"] == graph["metadata"],
        "original_edges_only": True,
        "missing_edge_semantics": "unobserved_or_omitted_not_false",
    }
    return view, audit


def _validated_fallback(graph, bindings, plan, reason):
    try:
        view, audit = project_spatial_graph(graph, bindings, plan, optimized=False)
    except (KeyError, TypeError, ValueError, OverflowError):
        # If a future extension's graph-view validator needs more than incident
        # evidence, the complete source is the only admissible fallback.
        view = copy.deepcopy(graph)
        audit = {"source_edges": len(graph["V"]), "kept_edges": len(graph["V"]),
                 "retained_edge_indices": list(range(len(graph["V"]))),
                 "scope": "complete_graph_fallback", "landmark_bindings": dict(bindings)}
    audit.update(mode="optimized", status="fallback", fallback_reason=reason)
    return view, audit


EDGE_CODEC_FORMAT = "spatial_edges_table_v1"
SPATIAL_EDGE_CODEC_INSTRUCTIONS = (
    "TEXT.V 是可逆边表：schemas 为字段名列表，每行 rows 的第一个整数是从 0 开始的 schema 索引，"
    "后续值依次与该 schema 的字段名对应。source 是主体 ID、target 是参照 ID、relation 是关系类型，"
    "value/unit 是原始测量值和单位；symmetric=true 的测量与主体顺序无关。"
    "没有某行不代表关系为假；只能依据实际保留的原始测量和 E 属性判断。"
)


def encode_spatial_edges(edges):
    """Serialize field names once per exact key schema; preserve row order.

    Schema identity includes the original key order. A missing key stays
    missing, an explicit null stays null, and duplicate rows remain duplicate
    rows. Unknown future JSON fields and values are carried losslessly.
    """
    if not isinstance(edges, list):
        raise ValueError("V must contain a list of spatial edges")
    _json(edges)
    schemas = []
    schema_ids = {}
    rows = []
    for edge in edges:
        if not isinstance(edge, dict) or any(not isinstance(k, str) for k in edge) or any(not isinstance(edge.get(k), str) or not edge[k] for k in ("source", "relation", "target")):
            raise ValueError("invalid spatial edge")
        keys = tuple(edge)
        if keys not in schema_ids:
            schema_ids[keys] = len(schemas)
            schemas.append(list(keys))
        rows.append([schema_ids[keys], *(copy.deepcopy(edge[k]) for k in keys)])
    encoded = {"format": EDGE_CODEC_FORMAT, "schemas": schemas, "rows": rows}
    if _json(decode_spatial_edges(encoded)) != _json(edges):
        raise ValueError("spatial edge codec failed exact JSON roundtrip")
    return encoded


def decode_spatial_edges(encoded):
    if not isinstance(encoded, dict) or set(encoded) != {"format", "schemas", "rows"} or encoded["format"] != EDGE_CODEC_FORMAT:
        raise ValueError("unknown spatial edge codec format")
    schemas, rows = encoded["schemas"], encoded["rows"]
    if not isinstance(schemas, list) or not isinstance(rows, list):
        raise ValueError("invalid schemas or rows")
    for schema in schemas:
        if (not isinstance(schema, list) or any(not isinstance(k, str) for k in schema)
                or len(set(schema)) != len(schema) or not {"source", "relation", "target"} <= set(schema)):
            raise ValueError("invalid schema fields")
    result = []
    for row in rows:
        if not isinstance(row, list) or not row or type(row[0]) is not int or not 0 <= row[0] < len(schemas) or len(row) != len(schemas[row[0]]) + 1:
            raise ValueError("row does not match its schema")
        edge = dict(zip(schemas[row[0]], copy.deepcopy(row[1:])))
        if any(not isinstance(edge.get(k), str) or not edge[k] for k in ("source", "relation", "target")):
            raise ValueError("invalid decoded spatial edge")
        result.append(edge)
    _json(result)
    return result
