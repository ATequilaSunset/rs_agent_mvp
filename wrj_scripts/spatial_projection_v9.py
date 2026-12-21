"""Exp9 evidence views. Preserve native Spatial_v2 facts and provenance.

Reuse Exp8's verified direction/measurement registry. Multiple explicit target
groups are projected independently and unioned by original edge index, never
by guessing relations. Attribute-only queries can avoid V altogether.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import sys

SRC=str(Path(__file__).resolve().parents[1]/"src")
if SRC not in sys.path:sys.path.insert(0,SRC)
from rs_agent.categories import canonical_category
from rs_agent.spatial_graph import validate_spatial_graph

if __package__:
    from .spatial_subgraph_projection import project_spatial_graph
    from .exp8_runtime import compact
else:
    from spatial_subgraph_projection import project_spatial_graph
    from exp8_runtime import compact


def _category(raw):
    if not isinstance(raw,str) or not raw.strip():return None
    value=canonical_category(raw)
    return None if value.startswith("unmapped:") else value


def _fingerprint(graph):return hashlib.sha256(compact(graph).encode()).hexdigest()


def project_operator_graph_v9(graph, task):
    """Retain every operator candidate and the original required pair facts."""
    from rs_agent.spatial_operators import operator_categories, operator_relations

    spec = task["operator"]
    categories = operator_categories(spec)
    relations = operator_relations(spec)
    # Preserve unknown-category entities, so projection cannot make uncertain
    # detections disappear or claim complete category grounding.
    nodes = [n for n in graph["E"] if _category(n["category"]) in categories or _category(n["category"]) is None]
    ids = {n["id"] for n in nodes}
    indices = [i for i, e in enumerate(graph["V"]) if e["source"] in ids and e["target"] in ids and e["relation"] in relations]
    view = copy.deepcopy({**graph, "E": nodes, "V": [graph["V"][i] for i in indices]})
    validate_spatial_graph(view)
    return view, {"mode": "spatial_operator", "scope": "all_observed_operator_candidates", "status": "applied",
                  "source_nodes": len(graph["E"]), "kept_nodes": len(nodes), "source_edges": len(graph["V"]),
                  "kept_edges": len(indices), "retained_edge_indices": indices, "source_graph_sha256": _fingerprint(graph),
                  "original_nodes_only": True, "original_edges_only": True, "metadata_preserved": True}


def project_attribute_graph_v9(graph,task,*,optimized=False):
    """Only category/real node attributes are needed; no target is selected.

    B keeps all E and removes V; C retains all nodes of a resolved category.
    Unknown categories disable E clipping; missing required attributes remain
    visible, not zero-filled. Full native node records retain provenance.
    """
    validate_spatial_graph(graph)
    if task.get("route_kind")!="attribute_only" or task.get("roles") or task.get("constraints") or task.get("reference_pairs"):
        raise ValueError("Attribute-only view requires a verified relation-free task")
    rule=task.get("attribute_rule",{})
    if rule.get("kind") not in {"count","area_extreme"}:
        raise ValueError("Unsupported attribute-only rule")
    category=_category(task.get("target_category"))
    unknown=[n["id"] for n in graph["E"] if _category(n["category"]) is None]
    clip=optimized and category is not None and not unknown
    nodes=[n for n in graph["E"] if not clip or _category(n["category"])==category]
    view=copy.deepcopy(graph);view["E"]=copy.deepcopy(nodes);view["V"]=[]
    validate_spatial_graph(view)
    return view,{"mode":"attribute_only","scope":"category_node_view" if clip else "all_node_view",
                 "status":"applied","category_filter_applied":clip,"unknown_category_ids":unknown,
                 "required_attributes":copy.deepcopy(task.get("target_required_attributes",[])),
                 "source_nodes":len(graph["E"]),"kept_nodes":len(nodes),"source_edges":len(graph["V"]),"kept_edges":0,
                 "retained_edge_indices":[],"source_graph_sha256":_fingerprint(graph),"original_nodes_only":True,
                 "original_edges_only":True,"metadata_preserved":view["metadata"]==graph["metadata"],"missing_edge_semantics":"unobserved_or_omitted_not_false"}


def project_landmark_graph_v9(graph,bindings,task,*,optimized):
    groups=task.get("target_groups") or []
    if not groups:
        return project_spatial_graph(graph,bindings,task,optimized=optimized)
    if not isinstance(groups,list) or len(groups)<2:
        raise ValueError("Malformed multi-target groups")
    group_ids=[g.get("target_role_id") for g in groups]
    if any(not isinstance(i,str) for i in group_ids) or len(set(group_ids))!=len(group_ids):
        raise ValueError("Invalid target role IDs")
    categories=[_category(g.get("category")) for g in groups]
    # The supported multi-target grammar has independent category groups with
    # disjoint classes and no cross-candidate comparisons. Unknown scope is
    # conservative full graph retention, never silent candidate truncation.
    if None in categories or len(set(categories))!=len(categories) or task.get("candidate_pair_required"):
        validate_spatial_graph(graph)
        return copy.deepcopy(graph),{"status":"fallback","scope":"complete_graph_fallback","fallback_reason":"uncertain_multi_target_scope",
                                    "source_edges":len(graph["V"]),"kept_edges":len(graph["V"]),"retained_edge_indices":list(range(len(graph["V"]))),"source_graph_sha256":_fingerprint(graph)}
    if not optimized:
        baseline=copy.deepcopy(task);baseline["target_category"]=None
        return project_spatial_graph(graph,bindings,baseline,optimized=False)
    selected=set();audits=[]
    for group,category in zip(groups,categories):
        local=copy.deepcopy(task);local.pop("target_groups",None)
        local.update(target_category=category,constraints=copy.deepcopy(group["constraints"]),
                     target_required_attributes=copy.deepcopy(group.get("target_required_attributes",[])))
        view,audit=project_spatial_graph(graph,bindings,local,optimized=True)
        indices=audit.get("retained_edge_indices")
        if not isinstance(indices,list) or [graph["V"][i] for i in indices]!=view["V"]:
            raise ValueError("Per-target projection lost original edge provenance")
        selected.update(indices);audits.append({"target_role_id":group["target_role_id"],"category":category,"audit":audit})
    view=copy.deepcopy(graph);view["V"]=[copy.deepcopy(graph["V"][i]) for i in sorted(selected)]
    validate_spatial_graph(view)
    return view,{"status":"applied" if all(x["audit"]["status"]=="applied" for x in audits) else "fallback",
                 "mode":"multi_target_union","scope":"partial_graph_view","source_nodes":len(graph["E"]),"kept_nodes":len(view["E"]),
                 "source_edges":len(graph["V"]),"kept_edges":len(view["V"]),"retained_edge_indices":sorted(selected),
                 "target_group_audits":audits,"landmark_bindings":copy.deepcopy(bindings),"source_graph_sha256":_fingerprint(graph),
                 "original_edges_only":True,"metadata_preserved":view["metadata"]==graph["metadata"],"missing_edge_semantics":"unobserved_or_omitted_not_false"}
