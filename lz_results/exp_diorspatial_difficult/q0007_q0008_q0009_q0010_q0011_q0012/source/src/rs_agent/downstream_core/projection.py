"""Select original V rows. Every stage retains all E, schema and metadata."""
from collections import defaultdict
from itertools import combinations, product

from ..categories import canonical_category
from ..spatial_graph import MASK_RELATIONS, MASK_METRICS, validate_spatial_graph
from ..spatial_operators import operator_relations
from .templates import X, Y, AREA

DISTANCE = "dist_center_px"
INTERSECTION = "intersection_area_px2"
DEPENDENT = MASK_RELATIONS | MASK_METRICS | {"bridge_spans_corridor"}


def _requirements(graph, task, bindings):
    """Enumerate the entire candidate domain, independent of the projected rows."""
    categories = defaultdict(list)
    nodes = {n["id"]: n for n in graph["E"]}
    missing, candidates, required = [], set(), set()
    for oid, node in nodes.items():
        label = canonical_category(node["category"])
        if label.startswith("unmapped:"):
            missing.append(f"{oid}:unknown_category")
        categories[label].append(oid)

    def attributes(ids, fields):
        for oid in ids:
            n = nodes[oid]
            for f in fields:
                if n.get(f, n["attributes"].get(f)) is None:
                    missing.append(f"{oid}:{f}")

    def require(a, b, relations):
        if a == b:
            return
        relations = set(relations)
        # Each axis needs the observed sign, never just the favorable sign.
        # A tie is directly observable in E. Area comparison uses measured E.
        for axis, names in enumerate((X, Y)):
            if relations.intersection(names):
                relations.difference_update(names)
                x, y = nodes[a]["center"][axis], nodes[b]["center"][axis]
                if x != y:
                    relations.add(names[int(x > y)])
        if relations.intersection(AREA):
            attributes([a, b], ["area_px2"])
            relations.difference_update(AREA)
        if relations & DEPENDENT:
            relations.add(INTERSECTION)
            attributes([a, b], ["area_px2"])
            # Intersection and exact areas imply all topology predicates.
            relations.difference_update(MASK_RELATIONS)
        for name in relations:
            required.add((a, name, b))

    if task.get("operator"):
        spec = task["operator"]
        ids = categories[spec["cat"]]
        candidates.update(ids)
        op = spec["operation"]
        relations = operator_relations(spec)
        if op in {"extrema_distance", "area_extreme"}:
            attributes(ids, ["area_px2"])
        if op == "horizontal_count":
            attributes(ids, ["axis_orientation_deg", "axis_aspect_ratio"])
        if "region" in spec:
            refs = categories[spec["region"]]
            if not refs:
                missing.append("region:no_candidates")
            if spec.get("membership") == "center":
                relations = {"center_in_mask"}
            pairs = product(ids, refs)
        else:
            pairs = combinations(ids, 2) if relations else ()
        for a, b in pairs:
            require(a, b, relations)
    elif task.get("candidate_pair_required"):
        ids = categories[task["target_category"]]
        candidates.update(ids)
        if len(ids) < 2:
            missing.append("distance_pair:too_few_candidates")
        attributes(ids, task["target_required_attributes"])
        for a, b in combinations(ids, 2):
            require(a, b, [DISTANCE])
    else:
        for pair in task.get("reference_pairs", []):
            require(bindings[pair["source_role"]], bindings[pair["target_role"]], pair["relations"])
        for group in task.get("target_groups") or [task]:
            constraints = group.get("constraints", [])
            refs = {bindings[c["role_id"]] for c in constraints}
            ids = [i for i in categories[group.get("category") or group.get("target_category")] if i not in refs]
            candidates.update(ids)
            if not ids and (group.get("rank") or group.get("selection") == "unique_matching"):
                missing.append("target:no_candidates")
            attributes(ids, group.get("target_required_attributes", []))
            for oid, c in product(ids, constraints):
                require(oid, bindings[c["role_id"]], c["relations"])
    return candidates, required, missing


def _index(edges):
    direct = {(e["source"], e["relation"], e["target"]): i for i, e in enumerate(edges)}
    for i, e in enumerate(edges):
        if e.get("symmetric") or e["relation"] == DISTANCE:
            direct.setdefault((e["target"], e["relation"], e["source"]), i)
    return direct


def _select(edges, bindings, required, optimized):
    if not optimized:
        refs = set(bindings.values())
        return {i for i, e in enumerate(edges) if not refs or e["source"] in refs or e["target"] in refs}
    keep = set()
    for i, e in enumerate(edges):
        a, r, b = e["source"], e["relation"], e["target"]
        if (a, r, b) in required or (e.get("symmetric") and (b, r, a) in required):
            keep.add(i)
    return keep


def project(graph, task, bindings, *, optimized):
    """Check the visible graph against source measurements before dispatch.

    A missing row that exists in the source is restored verbatim. Measurements
    absent in the source are recorded separately and cannot yield a negative.
    """
    candidates, required, missing = _requirements(graph, task, bindings)
    keep = _select(graph["V"], bindings, required, optimized)
    source = _index(graph["V"])
    exposed = _index([graph["V"][i] for i in keep])
    unavailable = required - source.keys()
    omitted = required - exposed.keys() - unavailable
    restored = sorted({source[k] for k in omitted})
    keep.update(restored)
    indices = sorted(keep)
    view = {**graph, "V": [graph["V"][i] for i in indices]}
    validate_spatial_graph(view)
    uncovered = required - _index(view["V"]).keys()
    if uncovered != unavailable:
        raise ValueError("Incomplete subgraph after restoring original rows")
    missing.extend(f"{a}:{r}:{b}" for a, r, b in sorted(unavailable))
    audit = {
        "mode": "task_relations" if optimized else "landmark_incident" if bindings else "all_pairs_baseline",
        "status": "needs_evidence" if missing else "restored" if restored else "complete",
        "source_nodes": len(graph["E"]), "kept_nodes": len(view["E"]),
        "source_edges": len(graph["V"]), "kept_edges": len(indices),
        "candidate_ids": sorted(candidates), "retained_edge_indices": indices,
        "restored_edge_indices": restored, "missing_in_source": sorted(set(missing)),
        "required_relations": len(required), "covered_relations": len(required) - len(uncovered),
        "metadata_preserved": view["metadata"] == graph["metadata"],
        "nodes_preserved": view["E"] == graph["E"], "original_edges_only": True,
    }
    return view, audit
