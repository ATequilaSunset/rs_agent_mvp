"""Synthetic CPU unit tests for Exp9 answer envelopes and chosen witnesses."""
from __future__ import annotations

import copy
import json
import unittest

from wrj_scripts.spatial_answer_v9 import answer_guidance_v9, parse_answer_v9
from rs_agent.spatial_graph import CENTER_DIRECTION


def fixture():
    # These are synthetic facts, not predictions/gold from either benchmark.
    def node(i, category, x, y, area):
        return {"id": i, "category": category, "center": [x, y],
                "bbox": [x-1, y-1, x+1, y+1],
                "attributes": {"axis_status": "valid", "area_px2": area}}
    nodes = [node("r", "vehicle", 20, 20, 8), node("a", "ship", 10, 10, 11),
             node("b", "ship", 30, 20, 9), node("q", "airplane", 10, 20, 6)]
    edges = [{"source": "a", "target": "r", "relation": "left"},
             {"source": "r", "target": "a", "relation": "below"},
             {"source": "b", "target": "r", "relation": "right"},
             {"source": "r", "target": "a", "relation": "dist_center_px", "value": 14.142136, "unit": "pixel"},
             {"source": "a", "target": "r", "relation": "dist_box_px", "value": 12.727922, "unit": "pixel"},
             {"source": "a", "target": "r", "relation": "axis_angle_difference", "value": 20, "unit": "degree", "symmetric": True},
             {"source": "b", "target": "r", "relation": "axis_angle_difference", "value": 4, "unit": "degree", "symmetric": True}]
    return {"schema_version": "spatial_v2", "E": nodes, "V": edges,
            "metadata": {"direction_convention": CENTER_DIRECTION,
                         "policy": {"parallel_tolerance_deg": 10, "perpendicular_tolerance_deg": 10}}}


def node_e(i, key, val):
    return {"kind": "node", "object_id": i, "attribute": key, "value": val}


def edge_e(source, target, relation, **extra):
    return {"kind": "edge", "source": source, "target": target, "relation": relation, **extra}


def reply(kind, answer, evidence, **extra):
    raw = {"answer_type": kind, "answer": answer, "reason": "synthetic unit assertion",
           "evidence": evidence, **extra}
    return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(raw, ensure_ascii=False)}}]}


def scope(**extra):
    return {"target_category": "ship", "roles": [{"role_id": "L1", "category": "vehicle"}],
            "constraints": [{"role_id": "L1", "relations": ["left", "right", "above", "below"],
                             "directions": ["left", "above"]}], **extra}


class AnswerV9Tests(unittest.TestCase):
    def setUp(self):
        self.view = fixture()

    def test_count_verified_chosen_witnesses_not_completion(self):
        evidence = [edge_e("a", "r", "left"), edge_e("r", "a", "below")]
        response = reply("count", 1, evidence, witness_ids=["a"], reference_ids=["r"])
        before = copy.deepcopy(response)
        parsed, audit = parse_answer_v9(response, "count", self.view, scope(), {"L1": "r"})
        self.assertEqual(response, before)
        self.assertEqual(parsed, json.loads(response["choices"][0]["message"]["content"]))
        self.assertEqual(audit["selection_completeness"], "not_certified")
        self.assertEqual(audit["ranking_correctness"], "not_certified")
        for count, ids, evidence_ in [(2, ["a"], evidence), (2, ["a", "a"], evidence),
                 (1, ["q"], [node_e("q", "category", "airplane")]),
                 (1, ["b"], [edge_e("b", "r", "right")]), (1, ["missing"], []),
                 (1, ["a"], [])]:
            with self.subTest(count=count, ids=ids):
                with self.assertRaises(ValueError):
                    parse_answer_v9(reply("count", count, evidence_, witness_ids=ids), "count", self.view, scope(), {"L1": "r"})
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("count", 0, []), "count", self.view)
        parse_answer_v9(reply("count", 0, [], witness_ids=[]), "count", self.view)

    def test_orthogonal_axis_claim_and_count_evidence(self):
        task = scope(constraints=[{"role_id": "L1", "relations": ["axis_angle_difference"], "axis_relation": "parallel"}])
        parse_answer_v9(reply("count", 1, [edge_e("b", "r", "axis_angle_difference", value=4, unit="degree")], witness_ids=["b"]),
                        "count", self.view, task, {"L1": "r"})
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("count", 1, [edge_e("a", "r", "axis_angle_difference", value=20, unit="degree")], witness_ids=["a"]),
                            "count", self.view, task, {"L1": "r"})

    def test_direction_correct_pair_and_sign(self):
        evidence = [edge_e("a", "r", "left"), edge_e("r", "a", "below")]
        result, audit = parse_answer_v9(reply("direction", "左上方", evidence, subject_id="a", reference_id="r"),
                    "direction", self.view, scope(), {"L1": "r"})
        self.assertEqual(result["answer"], "左上方")
        self.assertTrue(audit["bound_pair_checked"])
        for answer, subject, ref in [("右上方", "a", "r"), ("左上方", "a", "b"), ("左上方", "r", "r")]:
            with self.assertRaises(ValueError):
                parse_answer_v9(reply("direction", answer, evidence, subject_id=subject, reference_id=ref),
                                "direction", self.view, scope(), {"L1": "r"})
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("direction", "右侧", [edge_e("b", "r", "right")], subject_id="b", reference_id="r"),
                            "direction", self.view)
        parse_answer_v9(reply("direction", "右侧", [node_e("b", "center", [30,20]), node_e("r", "center", [20,20])], subject_id="b", reference_id="r"),
                        "direction", self.view)

    def test_distance_edge_and_tolerance(self):
        evidence = [edge_e("r", "a", "dist_center_px", value=14.14, unit="pixel")]
        task = scope(constraints=[{"role_id": "L1", "relations": ["dist_center_px"]}])
        parsed, audit = parse_answer_v9(reply("distance", 14.14, evidence, unit="pixel", subject_id="a", reference_id="r"),
                           "distance_px", self.view, task, {"L1": "r"})
        self.assertEqual(parsed["answer"], 14.14)
        self.assertTrue(audit["bound_pair_checked"])
        for value, evidence_ in [(14.3, evidence), (14.142136, []),
             (12.727922, [edge_e("a", "r", "dist_box_px", value=12.727922, unit="pixel")])]:
            with self.assertRaises(ValueError):
                parse_answer_v9(reply("distance", value, evidence_, unit="pixel", subject_id="a", reference_id="r"),
                                "distance_px", self.view, task, {"L1": "r"})

    def test_native_category_and_claimed_binding(self):
        evidence = [node_e("a", "category", "ship"), edge_e("a", "r", "left"), edge_e("r", "a", "below")]
        result, _ = parse_answer_v9(reply("objects", ["a"], evidence, reference_ids=["r"]),
                             "bboxes", self.view, scope(), {"L1": "r"})
        self.assertEqual(result["answer"], ["a"])
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("objects", ["a"], evidence, reference_ids=["q"]),
                            "bboxes", self.view, scope(), {"L1": "r"})
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("objects", ["q"], [node_e("q", "category", "airplane")]),
                            "bboxes", self.view, scope(), {"L1": "r"})

    def test_native_area_arithmetic_bound_operand_order(self):
        task = {"reference_pairs": [{"roles": ["L1", "L2"], "relations": ["area_greater_than", "area_less_than"]}]}
        evidence = [node_e("a", "attributes.area_px2", 11), node_e("r", "attributes.area_px2", 8)]
        opts = {"unit": "pixel^2", "calculation": {"operation": "subtract", "operand_ids": ["a", "r"]}}
        _, audit = parse_answer_v9(reply("number", 3, evidence, **opts), "area_difference_px2", self.view, task, {"L1": "a", "L2": "r"})
        self.assertTrue(audit["bound_pair_checked"])
        opts["calculation"]["operand_ids"] = ["r", "a"]
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("number", -3, evidence, **opts), "area_difference_px2", self.view, task, {"L1": "a", "L2": "r"})

    def test_native_boolean_rejects_unrelated_pair_even_with_true_target_citation(self):
        task = {"semantic_intent": {"kind": "boolean", "relation": "parallel",
                                     "subject_role": "L1", "reference_role": "L2"}}
        correct = edge_e("b", "r", "axis_angle_difference", value=4, unit="degree")
        unrelated = edge_e("a", "r", "axis_angle_difference", value=20, unit="degree")
        _, audit = parse_answer_v9(reply("boolean", True, [correct], relation="parallel"),
                    "boolean", self.view, task, {"L1": "b", "L2": "r"})
        self.assertTrue(audit["bound_pair_checked"])
        # Native decoder checks conjunction over supplied pair facts. A false
        # unrelated pair must not be used to answer false about the true pair.
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("boolean", False, [correct, unrelated], relation="parallel"),
                    "boolean", self.view, task, {"L1": "b", "L2": "r"})

    def test_role_scoped_compound_target_witnesses(self):
        task = {"target_groups": [
            {"target_role_id": "T1", "category": "ship", "constraints": [{"role_id": "L1", "directions": ["left"]}]},
            {"target_role_id": "T2", "category": "airplane", "constraints": [{"role_id": "L1", "directions": ["left"]}]}
        ]}
        evidence = [edge_e("a", "r", "left"), node_e("q", "center", [10,20]), node_e("r", "center", [20,20])]
        value, _ = parse_answer_v9(reply("objects", ["a", "q"], evidence), "bboxes", self.view, task, {"L1": "r"})
        self.assertEqual(value["answer"], ["a", "q"])
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("objects", ["b", "q"], [edge_e("b", "r", "right"), *evidence]),
                            "bboxes", self.view, task, {"L1": "r"})

    def test_attribute_only_and_null(self):
        task = {"route_kind": "attribute_only", "target_category": "ship",
                "attribute_rule": {"kind": "area_extreme", "attribute": "attributes.area_px2", "order": "max", "top_k": 1}}
        parsed, audit = parse_answer_v9(reply("objects", ["a"], [node_e("a", "attributes.area_px2", 11)]),
                            "bboxes", self.view, task)
        self.assertEqual(parsed["answer"], ["a"])
        self.assertEqual(audit["ranking_correctness"], "verified_unique_observed_area_extremum")
        self.assertEqual(audit["upstream_coverage"], "not_certified")
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("objects", ["a"], [node_e("a", "category", "ship")]), "bboxes", self.view, task)
        wrong = reply("objects", ["b"], [node_e("b", "attributes.area_px2", 9)])
        wrong_before = copy.deepcopy(wrong)
        with self.assertRaises(ValueError):
            parse_answer_v9(wrong, "bboxes", self.view, task)
        self.assertEqual(wrong, wrong_before)
        for altered in ("tie", "missing", "unknown"):
            changed = copy.deepcopy(self.view)
            b = next(n for n in changed["E"] if n["id"] == "b")
            if altered == "tie": b["attributes"]["area_px2"] = 11
            elif altered == "missing": b["attributes"].pop("area_px2")
            else: b["category"] = "unmapped:unknown-object"
            with self.assertRaises(ValueError):
                parse_answer_v9(reply("objects", ["a"], [node_e("a", "attributes.area_px2", 11)]), "bboxes", changed, task)
        _, audit = parse_answer_v9(reply("count", None, []), "count", self.view)
        self.assertEqual(audit["status"], "explicit_abstention")
        self.assertIn("witness_ids", answer_guidance_v9("count"))

    def test_attribute_count_completeness_and_heading_abstention(self):
        task = {"route_kind": "attribute_only", "target_category": "ship", "attribute_rule": {"kind": "count"}}
        evidence = [node_e("a", "category", "ship"), node_e("b", "category", "ship")]
        result, audit = parse_answer_v9(reply("count", 2, evidence, witness_ids=["a", "b"]), "count", self.view, task)
        self.assertEqual(result["answer"], 2)
        self.assertEqual(audit["selection_completeness"], "verified_observed_category_only")
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("count", 1, evidence, witness_ids=["a"]), "count", self.view, task)
        changed = copy.deepcopy(self.view)
        changed["E"][-1]["category"] = "unknown"
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("count", 2, evidence, witness_ids=["a", "b"]), "count", changed, task)
        heading = {"route_kind": "unsupported", "error_code": "directed_heading_not_supported"}
        with self.assertRaises(ValueError):
            parse_answer_v9(reply("objects", ["a"], [node_e("a", "category", "ship")]), "bboxes", self.view, heading)
        parsed, audit = parse_answer_v9(reply("objects", None, []), "bboxes", self.view, heading)
        self.assertIsNone(parsed["answer"])
        self.assertEqual(audit["status"], "explicit_abstention")


if __name__ == "__main__":
    unittest.main()
