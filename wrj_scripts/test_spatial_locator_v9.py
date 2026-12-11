"""Synthetic unit tests only: no model, data collection, Gold, or evaluation."""
from __future__ import annotations

import copy
import json
import unittest

from wrj_scripts.spatial_locator_v9 import prepare_locator_v9, validate_locator_v9


def node(i, category, center=None, area=None, **attrs):
    result = {"id": i, "category": category, "attributes": {"unused_path": "/unused", **attrs},
              "provenance": {"unused": True}}
    if center is not None:
        result["center"] = center
    if area is not None:
        result["attributes"].update(area_px2=area, area_unit="pixel^2")
    return result


def graph(*nodes):
    return {"E": list(nodes), "V": [{"private_for_stage1": "must-not-read"}]}


def role(rid, category, rule, *, depends=(), required=()):
    return {"role_id": rid, "category": category, "description": "定位" + rid,
            "depends_on": list(depends), "required_attributes": list(required), "locator_rule": rule}


def task(*roles, distinct=()):
    return {"status": "ready", "route_kind": "landmarks", "roles": list(roles),
            "distinct_pairs": [list(p) for p in distinct], "target_category": "must-not-expose",
            "constraints": [{"final_target_secret": "must-not-read"}], "query": "must-not-expose-query"}


def response(bindings, status="found", finish="stop"):
    return {"choices": [{"finish_reason": finish, "message": {"content": json.dumps(
        {"status": status, "landmarks": bindings})}}]}


def unique(rid, category):
    return role(rid, category, {"kind": "unique", "category_count": 1})


def extreme(rid, category, attribute="center.0", order="max", **extra):
    return role(rid, category, {"kind": "extreme", "attribute": attribute, "order": order, **extra})


class LocatorV9Tests(unittest.TestCase):
    def test_minimal_grouping_never_reads_targets_or_v(self):
        g = graph(node("b1", "basketballcourt", [4, 6], area=24), node("v1", "car", [2, 5], area=3),
                  node("v2", "vehicle", [8, 2], area=5), node("s1", "ship", [3, 9], area=8))
        plan = task(unique("L1", "basketballcourt"), extreme("L2", "vehicle"))
        original = copy.deepcopy(g)
        messages, audit = prepare_locator_v9(g, plan)
        self.assertEqual(audit["status"], "ready")
        body = json.loads(messages[1]["content"])
        self.assertEqual(body["role_candidates"]["L1"], [{"id": "b1", "category": "basketballcourt", "missing_attributes": []}])
        self.assertEqual([c["id"] for c in body["role_candidates"]["L2"]], ["v1", "v2"])
        self.assertTrue(all(set(c) == {"id", "category", "center", "missing_attributes"} for c in body["role_candidates"]["L2"]))
        for text in ("must-not-read", "must-not-expose", "s1", "unused_path", "provenance", "area_px2"):
            self.assertNotIn(text, messages[1]["content"])
        self.assertEqual(g, original)
        status, bound, verified = validate_locator_v9(response({"L1": "b1", "L2": "v2"}), g, plan)
        self.assertEqual((status, bound), ("found", {"L1": "b1", "L2": "v2"}))
        self.assertFalse(verified["binding_corrected"])

    def test_wrong_category_or_extreme_not_corrected(self):
        g = graph(node("a", "airplane", [4, 9]), node("b", "airplane", [8, 2]), node("v", "vehicle", [10, 1]))
        plan = task(extreme("L1", "airplane"))
        for identifier, reason in (("v", "role_category_mismatch"), ("a", "violates_locator_rule:extreme"),
                                   ("unknown", "unknown_object_id")):
            status, bound, audit = validate_locator_v9(response({"L1": identifier}), g, plan)
            self.assertEqual((status, bound), ("invalid_binding", {}))
            self.assertEqual(audit["reason"], reason)
            self.assertEqual(audit["raw_landmarks"], {"L1": identifier})
            self.assertNotIn("expected_id", audit)

    def test_extreme_tie_requires_explicit_tie_break(self):
        g = graph(node("a", "ship", [4, 9]), node("b", "ship", [4, 2]))
        self.assertEqual(validate_locator_v9(response({"L1": "a"}), g, task(extreme("L1", "ship")))[0], "ambiguous")
        plan = task(extreme("L1", "ship", tie_break={"attribute": "center.1", "order": "min"}))
        self.assertEqual(validate_locator_v9(response({"L1": "b"}), g, plan)[0], "found")
        self.assertEqual(validate_locator_v9(response({"L1": "a"}), g, plan)[0], "invalid_binding")

    def test_missing_area_is_not_bbox_area(self):
        a = node("a", "storagetank", [2, 3], area=25)
        b = node("b", "storagetank", [6, 7]); b["bbox"] = [0, 0, 100, 100]
        g = graph(a, b); plan = task(extreme("L1", "storagetank", "attributes.area_px2", category_count=2))
        messages, audit = prepare_locator_v9(g, plan)
        body = json.loads(messages[1]["content"])
        self.assertEqual(body["role_candidates"]["L1"][1]["missing_attributes"], ["attributes.area_px2"])
        self.assertNotIn("bbox", messages[1]["content"])
        self.assertEqual(audit["roles"]["L1"]["missing_counts"], {"attributes.area_px2": 1})
        self.assertEqual(validate_locator_v9(response({"L1": "a"}), g, plan)[0], "insufficient_evidence")

    def test_unknown_category_and_empty_group(self):
        g = graph(node("a", "ship", [2, 3]), node("unknown", "unknown_object", [1, 1]))
        plan = task(unique("L1", "ship"))
        messages, audit = prepare_locator_v9(g, plan)
        self.assertEqual(audit["unmapped_category_count"], 1)
        self.assertEqual(len(json.loads(messages[1]["content"])["role_candidates"]["L1"]), 1)
        self.assertEqual(validate_locator_v9(response({"L1": "a"}), g, plan)[0], "insufficient_evidence")
        messages, _ = prepare_locator_v9(g, task(unique("L1", "airplane")))
        self.assertEqual(json.loads(messages[1]["content"])["role_candidates"]["L1"], [])

    def test_other_of_and_exact_two_roles(self):
        g = graph(node("a", "bridge", [0, 0]), node("b", "bridge", [1, 1]))
        plan = task(role("L1", "bridge", {"kind": "id_order", "order": "min", "category_count": 2}),
                    role("L2", "bridge", {"kind": "other_of", "reference_role": "L1", "category_count": 2}, depends=["L1"]),
                    distinct=[("L1", "L2")])
        self.assertEqual(validate_locator_v9(response({"L1": "a", "L2": "b"}), g, plan)[0], "found")
        self.assertEqual(validate_locator_v9(response({"L1": "b", "L2": "a"}), g, plan)[0], "invalid_binding")
        self.assertEqual(validate_locator_v9(response({"L1": "a", "L2": "a"}), g, plan)[0], "invalid_binding")
        g["E"].append(node("c", "bridge", [3, 4]))
        self.assertEqual(validate_locator_v9(response({"L1": "a", "L2": "b"}), g, plan)[0], "ambiguous")

    def test_dependent_direction_and_nearest(self):
        g = graph(node("dam", "dam", [5, 5]), node("near", "bridge", [6, 6]), node("far", "bridge", [8, 8]),
                  node("wrong_direction", "bridge", [4, 5]), node("river", "river_corridor", [2, 1]))
        rule = {"kind": "dependent_nearest_direction", "reference_role": "L1", "directions": ["right", "below"]}
        plan = task(unique("L1", "dam"), role("L2", "bridge", rule, depends=["L1"]))
        msg, _ = prepare_locator_v9(g, plan)
        groups = json.loads(msg[1]["content"])["role_candidates"]
        self.assertEqual(groups["L1"][0]["center"], [5, 5])
        self.assertEqual(len(groups["L2"]), 3)  # never pre-filter by direction
        self.assertEqual(validate_locator_v9(response({"L1": "dam", "L2": "near"}), g, plan)[0], "found")
        self.assertEqual(validate_locator_v9(response({"L1": "dam", "L2": "far"}), g, plan)[0], "invalid_binding")
        g["E"][3].pop("center")
        self.assertEqual(validate_locator_v9(response({"L1": "dam", "L2": "near"}), g, plan)[0], "insufficient_evidence")

    def test_dependency_tie_and_unique_direction(self):
        g = graph(node("r", "basketballcourt", [5, 5]), node("a", "tenniscourt", [3, 6]),
                  node("b", "tenniscourt", [4, 7]))
        for kind in ("dependent_unique_direction", "dependent_nearest_direction"):
            plan = task(unique("L1", "basketballcourt"), role("L2", "tenniscourt",
                        {"kind": kind, "reference_role": "L1", "directions": ["left", "below"]}, depends=["L1"]))
            self.assertEqual(validate_locator_v9(response({"L1": "r", "L2": "a"}), g, plan)[0], "ambiguous")

    def test_abstentions_and_strict_json(self):
        g, plan = graph(node("a", "ship", [1, 2])), task(unique("L1", "ship"))
        for status in ("ambiguous", "no_landmark"):
            self.assertEqual(validate_locator_v9(response({}, status), g, plan)[:2], (status, {}))
        for bad in (response({"L1": "a"}, "ambiguous"), response({"X": "a"}), response({"L1": "a"}, finish="length"),
                    {"choices": [{"finish_reason": "stop", "message": {"content": '{"status":"found","landmarks":{"L1":"a","L1":"b"}}'}}]}):
            self.assertEqual(validate_locator_v9(bad, g, plan)[0], "invalid_response")

    def test_unrecognized_or_cyclic_rules_do_not_send(self):
        g = graph(node("a", "ship", [1, 2]))
        for plan in (task(role("L1", "ship", {"kind": "oriented_heading"})), task(
                role("L1", "ship", {"kind": "other_of", "reference_role": "L2", "category_count": 2}, depends=["L2"]),
                role("L2", "ship", {"kind": "other_of", "reference_role": "L1", "category_count": 2}, depends=["L1"]))):
            msg, audit = prepare_locator_v9(g, plan)
            self.assertIsNone(msg)
            self.assertEqual(audit["status"], "unsupported_rule")


if __name__ == "__main__":
    unittest.main()
