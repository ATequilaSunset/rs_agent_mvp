"""Adversarial, label-free checks of query binding and evidence projection."""
import copy
import math
import unittest

from rs_agent.query_graph import check_answer, prepare_query_graph


def node(nid, category, x, y):
    return {"id": nid, "category": category, "bbox": [x - 2, y - 2, x + 2, y + 2]}


def scene():
    return {"E": [node("r", "飞机", 100, 100), node("a", "车", 80, 130),
                  node("b", "汽车", 95, 120), node("c", "vehicle", 120, 120),
                  node("d", "车", 10, 10), node("unrelated", "船", 400, 400)], "V": []}


QUERY = "找到最上方那架飞机左下方最近的两辆车。"


class QueryGraphTests(unittest.TestCase):
    def test_projection_preserves_every_candidate_and_other_E_nodes(self):
        raw = scene()
        original = copy.deepcopy(raw)
        p = prepare_query_graph(QUERY, raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(raw, original)
        self.assertEqual(p["bindings"]["reference_id"], "r")
        self.assertEqual(p["bindings"]["candidate_ids"], ["a", "b", "c", "d"])
        self.assertEqual([n["id"] for n in p["TEXT_star"]["E"]], [n["id"] for n in raw["E"]])
        self.assertEqual({e[0] for e in p["TEXT_star"]["V"]}, {"a", "b", "c", "d"})
        self.assertEqual({e[2] for e in p["TEXT_star"]["V"]}, {"r"})
        self.assertNotIn("answer_ids", p["bindings"])
        self.assertNotIn("eligible_ids", p["bindings"])
        self.assertFalse(p["audit"]["labels_or_gold_read"])

    def test_post_check_nearest_and_no_repair(self):
        p = prepare_query_graph(QUERY, scene())
        self.assertEqual(check_answer(["b", "a"], p)["status"], "consistent")
        wrong = ["b", "c"]
        result = check_answer(wrong, p)
        self.assertEqual(result["status"], "answer_conflict")
        self.assertEqual(wrong, ["b", "c"])
        self.assertIn("selected_direction_conflict", [x["code"] for x in result["feedback"]])

    def test_order_and_global_rank_are_checked_separately(self):
        raw = scene()
        raw["E"].append(node("e", "车", 50, 150))
        p = prepare_query_graph(QUERY, raw)
        self.assertIn("selection_order_conflict", [x["code"] for x in check_answer(["a", "b"], p)["feedback"]])
        self.assertIn("selection_rank_conflict", [x["code"] for x in check_answer(["b", "e"], p)["feedback"]])

    def test_all_is_complete_and_uses_E_order(self):
        p = prepare_query_graph("标出那架飞机左下方的所有车。", scene())
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(check_answer(["a", "b"], p)["status"], "consistent")
        self.assertEqual(check_answer(["b"], p)["status"], "answer_conflict")
        self.assertEqual(check_answer(["b", "a"], p)["status"], "answer_conflict")

    def test_aliases_and_distance_coreference(self):
        raw = {"E": [node("r", "船舶", 100, 100), node("a", "vehicle", 120, 130)], "V": []}
        p = prepare_query_graph("找到图中最上方那艘船右下方、距离这艘船最远的一辆车。", raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(p["bindings"]["rank"], "farthest")
        self.assertEqual(p["bindings"]["top_k"], 1)
        self.assertEqual(check_answer(["a"], p)["status"], "consistent")

    def test_storage_and_windmill_aliases_and_unit_ge(self):
        raw = {"E": [node("r", "储油罐", 100, 100), node("a", "风车", 120, 130), node("b", "windmill", 130, 140)], "V": []}
        p = prepare_query_graph("找到那座储罐右下方最近的两个风力发电机。", raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(p["bindings"]["candidate_ids"], ["a", "b"])

    def test_same_class_reference_is_excluded_only_itself(self):
        raw = {"E": [node("r", "储罐", 100, 100), node("a", "储油罐", 80, 80), node("b", "storagetank", 120, 80)], "V": []}
        p = prepare_query_graph("找到最下方那座储罐左上方最近的一座储罐。", raw)
        self.assertEqual(p["bindings"]["reference_id"], "r")
        self.assertEqual(p["bindings"]["candidate_ids"], ["a", "b"])

    def test_center_direction_does_not_require_crossing_box_boundary(self):
        raw = {"E": [{"id": "r", "category": "飞机", "bbox": [80, 80, 120, 120]}, node("a", "车", 95, 105)],
               "V": [["a", "dist_box_px", "r", 0]]}
        p = prepare_query_graph("标出那架飞机左下方的所有车。", raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertIn(["a", "left", "r"], p["TEXT_star"]["V"])
        self.assertIn(["a", "below", "r"], p["TEXT_star"]["V"])
        self.assertFalse(p["audit"]["source_V_semantics_assumed"])
        self.assertEqual(p["audit"]["ignored_source_V_indices"], [0])

    def test_conflicting_source_geometry_blocks(self):
        for edge in (["a", "right", "r"], ["a", "dist_center_px", "r", 1]):
            with self.subTest(edge=edge):
                raw = scene()
                raw["V"] = [edge]
                self.assertEqual(prepare_query_graph(QUERY, raw)["status"], "invalid_input")

    def test_unique_reference_ambiguity_and_explicit_tie(self):
        raw = scene()
        raw["E"].append(node("r2", "飞机", 120, 100))
        p = prepare_query_graph(QUERY, raw)
        self.assertEqual(p["status"], "needs_evidence")
        self.assertEqual(p["feedback"][0]["code"], "ambiguous_reference")
        p = prepare_query_graph("找到最上方那架飞机（以左边为先）左下方最近的两辆车。", raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(p["bindings"]["reference_id"], "r")

    def test_source_order_and_id_do_not_break_reference_ties(self):
        raw = scene()
        raw["E"].append(node("a-ref", "飞机", 120, 100))
        for nodes in (raw["E"], list(reversed(raw["E"]))):
            self.assertEqual(prepare_query_graph(QUERY, {"E": nodes, "V": []})["status"], "needs_evidence")

    def test_unsupported_relations_and_additional_constraints(self):
        queries = ["找到两艘船之间的车。", "标出桥梁附近的所有车。",
                   "找到那座桥左侧且那艘船右侧最近的一辆车。",
                   "找到那架飞机左下方距离不超过10米最近的一辆车。",
                   "找到那架飞机左侧且右侧最近的一辆车。",
                   "找到第一架飞机左侧最近的一辆车。"]
        for query in queries:
            with self.subTest(query=query):
                self.assertEqual(prepare_query_graph(query, scene())["status"], "unsupported_query")

    def test_missing_observation_is_not_an_empty_answer(self):
        raw = scene()
        raw["E"] = [n for n in raw["E"] if n["category"] != "飞机"]
        self.assertEqual(prepare_query_graph(QUERY, raw)["feedback"][0]["code"], "missing_reference")
        raw = {"E": [node("r", "飞机", 100, 100)], "V": []}
        self.assertEqual(prepare_query_graph(QUERY, raw)["feedback"][0]["code"], "missing_target_category")

    def test_bad_nodes_and_edges(self):
        variants = []
        raw = scene(); raw["E"].append(copy.deepcopy(raw["E"][0])); variants.append(raw)
        raw = scene(); raw["E"][0]["center"] = [50, 50]; variants.append(raw)
        raw = scene(); raw["E"][0]["bbox"][0] = math.nan; variants.append(raw)
        raw = scene(); raw["V"] = [["a", "left", "missing"]]; variants.append(raw)
        raw = scene(); raw["V"] = [["a", "left", "r"]] * 2; variants.append(raw)
        for raw in variants:
            with self.subTest(raw=raw):
                self.assertEqual(prepare_query_graph(QUERY, raw)["status"], "invalid_input")

    def test_prepare_is_idempotent_and_drops_untrusted_node_extras(self):
        raw = scene()
        raw["E"][1]["is_answer"] = True
        p = prepare_query_graph(QUERY, raw)
        self.assertNotIn("is_answer", p["TEXT_star"]["E"][1])
        self.assertEqual(p["audit"]["omitted_node_fields"], {"a": ["is_answer"]})
        p2 = prepare_query_graph(QUERY, p["TEXT_star"])
        self.assertEqual(p2["TEXT_star"], p["TEXT_star"])
        self.assertEqual(p2["bindings"], p["bindings"])

    def test_distance_cutoff_tie_is_not_broken_by_id(self):
        raw = {"E": [node("r", "飞机", 100, 100), node("a", "车", 90, 110), node("b", "车", 110, 110)], "V": []}
        p = prepare_query_graph("找到那架飞机下方最近的一辆车。", raw)
        result = check_answer(["a"], p)
        self.assertEqual(result["status"], "answer_conflict")
        self.assertIn("ambiguous_distance_cutoff", [x["code"] for x in result["feedback"]])

    def test_insufficient_k_and_invalid_ids(self):
        p = prepare_query_graph("找到那架飞机左下方最近的三辆车。", scene())
        self.assertIn("insufficient_qualified_candidates", [x["code"] for x in check_answer(["b", "a"], p)["feedback"]])
        for ids in (["r"], ["a", "a"], ["unknown"], None, "a"):
            with self.subTest(ids=ids):
                self.assertEqual(check_answer(ids, p)["status"], "answer_conflict")

    def test_count_is_not_silently_truncated_or_dropped(self):
        for word, expected in (("十二", 12), ("二十三", 23), ("10", 10)):
            p = prepare_query_graph("找到那架飞机左下方最近的" + word + "辆车。", scene())
            self.assertEqual(p["status"], "ready", p)
            self.assertEqual(p["bindings"]["top_k"], expected)
        for bad in ("找到那架飞机左下方最近的两辆三辆车。", "找到那架飞机左下方最近的所有车。", "标出那架飞机左侧3的所有车。"):
            self.assertEqual(prepare_query_graph(bad, scene())["status"], "unsupported_query")

    def test_conflicting_tie_descriptions_and_huge_JSON_integers(self):
        p = prepare_query_graph("找到最上方那架飞机（以左边为先）（以右边为先）左侧最近的一辆车。", scene())
        self.assertEqual(p["status"], "unsupported_query")
        self.assertEqual(p["feedback"][0]["code"], "multiple_reference_tie_breaks")
        raw = scene()
        raw["E"][0]["bbox"][2] = 10 ** 500
        self.assertEqual(prepare_query_graph(QUERY, raw)["status"], "invalid_input")
        p = prepare_query_graph("找到那架飞机左侧最近的两辆（以左边为先）车。", scene())
        self.assertEqual(p["status"], "unsupported_query")
        self.assertEqual(p["feedback"][0]["code"], "unsupported_tie_break_scope")

    def test_rounded_center_cannot_move_a_strict_direction_boundary(self):
        raw = {"E": [{"id": "r", "category": "飞机", "bbox": [40, 40, 60, 60]},
                     {"id": "a", "category": "车", "bbox": [49, 30, 51, 32], "center": [49.9999995, 31]}], "V": []}
        p = prepare_query_graph("标出那架飞机左侧的所有车。", raw)
        self.assertEqual(p["status"], "ready", p)
        self.assertEqual(p["TEXT_star"]["E"][1]["center"], [50, 31])
        self.assertNotIn(["a", "left", "r"], p["TEXT_star"]["V"])
        self.assertEqual(p["audit"]["centers_normalized_to_bbox"], ["a"])
        self.assertEqual(check_answer(["a"], p)["status"], "answer_conflict")


if __name__ == "__main__":
    unittest.main()
