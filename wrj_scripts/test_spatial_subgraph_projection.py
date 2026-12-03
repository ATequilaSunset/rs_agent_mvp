"""Exp8 projection/codec invariants; no inference, model, or gold access."""
import copy
import json
from pathlib import Path
import unittest

from wrj_scripts.spatial_subgraph_projection import (
    ROOT, decode_spatial_edges, encode_spatial_edges, project_spatial_graph,
)
from rs_agent.geometry import build_edges
from rs_agent.spatial_graph import CENTER_DIRECTION, LEGACY_DIRECTION, DEFAULT_POLICY, validate_spatial_graph


def synthetic_graph(*, center=True, unknown=False):
    nodes = []
    for nid, category, bbox in [
        ("a", "ship", [0, 0, 8, 8]), ("b", "vehicle", [10, 20, 12, 22]),
        ("c", "vehicle", [24, 20, 32, 22]), ("d", "unmapped:unknown" if unknown else "bridge", [40, 2, 45, 5]),
    ]:
        nodes.append({"id": nid, "category": category, "bbox": bbox,
                      "center": [(bbox[0]+bbox[2])/2, (bbox[1]+bbox[3])/2],
                      "attributes": {"axis_status": "missing", "axis_reason": "obb_corners_missing"}})
    edges = []
    for a, r, b, *tail in build_edges(nodes, direction_mode="center" if center else "box"):
        item = {"source": a, "relation": r, "target": b}
        if tail:
            item.update(value=tail[0], unit="pixel")
        edges.append(item)
    graph = {"schema_version": "spatial_v2", "E": nodes, "V": edges,
             "metadata": {"policy": DEFAULT_POLICY.copy(), "direction_convention": CENTER_DIRECTION if center else LEGACY_DIRECTION}}
    validate_spatial_graph(graph)
    return graph


def plan(relations, *, pair_required=False, category="vehicle"):
    return {"status": "ready", "roles": [{"role_id": "L1"}], "target_category": category,
            "constraints": [{"role_id": "L1", "relations": relations}],
            "reference_pairs": [], "candidate_pair_required": pair_required}


def load_real(path, sample):
    f = ROOT / path
    if not f.exists():
        raise unittest.SkipTest(f"Historical graph artifact unavailable: {path}")
    with f.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] == sample:
                return json.loads(row["messages"][1]["content"])["TEXT"]
    raise AssertionError(f"Missing sample {sample}")


class ProjectionTests(unittest.TestCase):
    def test_incident_union_and_role_filtered_forward(self):
        graph = synthetic_graph()
        original = copy.deepcopy(graph)
        p = plan(["left", "dist_center_px", "dist_box_px"])
        b, ba = project_spatial_graph(graph, {"L1":"a"}, p, optimized=False)
        v, audit = project_spatial_graph(graph, {"L1":"a"}, p, optimized=True)
        self.assertEqual(graph, original)
        self.assertEqual(b["V"], [e for e in graph["V"] if "a" in (e["source"], e["target"])])
        self.assertEqual(v["E"], graph["E"])
        self.assertEqual(v["metadata"], graph["metadata"])
        self.assertEqual(v["V"], [graph["V"][i] for i in audit["retained_edge_indices"]])
        self.assertEqual(audit["status"], "applied")
        self.assertTrue(audit["directional_duplicate_removals"])
        self.assertEqual({(e["source"], e["target"], e["relation"]) for e in v["V"]},
                         {(i,"a",r) for i in ("b","c") for r in ("right","dist_center_px","dist_box_px")})
        self.assertEqual(ba["source_nodes"], ba["kept_nodes"])

    def test_asymmetric_pair_keeps_both_explicit_directions(self):
        graph = synthetic_graph()
        p = {"status":"ready", "roles":[{"role_id":"L1"},{"role_id":"L2"}], "target_category":None,
             "constraints":[], "reference_pairs":[{"roles":["L1","L2"],"relations":["dist_box_px"]},
                                                    {"source_role":"L2","target_role":"L1","relations":["dist_box_px"]}],
             "candidate_pair_required":False}
        v, a = project_spatial_graph(graph, {"L1":"a","L2":"b"}, p, optimized=True)
        self.assertEqual(a["status"], "applied")
        self.assertEqual(len(v["V"]), 2)
        self.assertNotEqual(v["V"][0]["value"], v["V"][1]["value"])
        self.assertEqual(a["directional_duplicate_removals"], [])

    def test_boundary_direction_is_not_inverse(self):
        graph = synthetic_graph(center=False)
        v, a = project_spatial_graph(graph, {"L1":"a"}, plan(["left"]), optimized=True)
        self.assertEqual(a["status"], "applied")
        self.assertEqual(a["directional_duplicate_removals"], [])
        self.assertEqual(len(v["V"]), 4)

    def test_unknown_and_candidate_pair_fallback(self):
        graph = synthetic_graph(unknown=True)
        v, a = project_spatial_graph(graph, {"L1":"a"}, plan(["dist_center_px"], pair_required=True), optimized=True)
        self.assertEqual(a["status"], "fallback")
        self.assertEqual(a["fallback_reason"], "uncertain_target_category")
        self.assertEqual(v, graph)

    def test_candidate_pairs_preserved_not_deduped(self):
        graph = synthetic_graph()
        v, a = project_spatial_graph(graph, {"L1":"a"}, plan(["dist_center_px"], pair_required=True), optimized=True)
        self.assertEqual(a["status"], "applied")
        pair = [e for e in graph["V"] if {e["source"], e["target"]} == {"b", "c"}]
        self.assertTrue(pair)
        self.assertTrue(all(e in v["V"] for e in pair))

    def test_unknown_relation_fallback(self):
        graph = synthetic_graph()
        b, _ = project_spatial_graph(graph,{"L1":"a"},plan(["unrecognized_relation"]),optimized=False)
        v, a = project_spatial_graph(graph,{"L1":"a"},plan(["unrecognized_relation"]),optimized=True)
        self.assertEqual(v,b)
        self.assertEqual(a["status"],"fallback")
        self.assertEqual(a["fallback_reason"],"unknown_or_invalid_relation_requirements")

    def test_real_mask_role_projection(self):
        graph = load_real("lz_results/exp2/refinement_01/upstream/graph.jsonl", "dior-spatial-SR29")
        p = {"status":"ready", "roles":[{"role_id":"L1"},{"role_id":"L2"}], "target_category":"vehicle",
             "constraints":[{"role_id":"L1","relations":["mask_inside"]}, {"role_id":"L2","relations":["dist_center_px"]}],
             "reference_pairs":[],"candidate_pair_required":False}
        bindings = {"L1":"o001","L2":"o002"}  # actual detector IDs, not gold
        b, _ = project_spatial_graph(graph,bindings,p,optimized=False)
        v,a = project_spatial_graph(graph,bindings,p,optimized=True)
        self.assertEqual((len(graph["V"]),len(b["V"]),len(v["V"])),(320,170,16))
        self.assertEqual(a["status"], "applied")
        self.assertEqual(a["relation_counts"], {"dist_center_px":5,"intersection_area_px2":5,"mask_coverage_fraction":5,"mask_inside":1})
        self.assertTrue(all(e in graph["V"] for e in v["V"]))
        self.assertTrue(all(e["target"] == "o001" for e in v["V"] if e["relation"] == "mask_coverage_fraction"))
        self.assertEqual(a["missing_measurement_facts"],[])
        validate_spatial_graph(v)

    def test_real_obb_symmetric_measurement_preserves_raw_direction(self):
        graph = load_real("lz_results/exp1/upstream/graph.jsonl", "dior-spatial-SR24")
        # Existing detector's node ID and values, no annotation/gold lookup.
        anchor = next(n["id"] for n in graph["E"] if n["category"] == "basketballcourt")
        v,a = project_spatial_graph(graph,{"L1":anchor},plan(["axis_angle_difference"],category="tenniscourt"),optimized=True)
        self.assertEqual(a["status"], "applied")
        self.assertTrue(v["V"])
        self.assertTrue(all(e["relation"] == "axis_angle_difference" and e.get("symmetric") is True
                            and anchor in (e["source"], e["target"]) and e in graph["V"] for e in v["V"]))
        validate_spatial_graph(v)

    def test_lossless_codec_with_optional_fields_duplicate_bool_and_order(self):
        edges = [
            {"source":"a","relation":"left","target":"b"},
            {"source":"a","relation":"axis_angle_difference","target":"b","value":0.972065461297035,"unit":"degree","symmetric":True},
            {"source":"a","relation":"bridge_spans_corridor","target":"b","value":False},
            {"target":"d","relation":"extension","source":"a","value":None,"extra":{"arr":[1,2.0,True]}},
            {"source":"a","relation":"left","target":"b"},
        ]
        encoded = encode_spatial_edges(edges)
        decoded = decode_spatial_edges(encoded)
        options = dict(ensure_ascii=False,separators=(",",":"),allow_nan=False)
        self.assertEqual(json.dumps(decoded,**options),json.dumps(edges,**options))
        self.assertEqual(decode_spatial_edges(encode_spatial_edges([])),[])
        bad = copy.deepcopy(encoded); bad["rows"][0][0] = True
        with self.assertRaises(ValueError):
            decode_spatial_edges(bad)


if __name__ == "__main__":
    unittest.main()
