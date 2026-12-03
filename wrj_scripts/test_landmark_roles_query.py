"""Offline role-plan tests. No model, observed-answer lookup, or gold access."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

if __package__:
    from .landmark_roles_query import parse_landmark_roles
else:
    from landmark_roles_query import parse_landmark_roles


class TestLandmarkRolesQuery(unittest.TestCase):
    def test_center50_question_text_reference_plans(self):
        source = (Path(__file__).resolve().parents[1] / "dataset" /
                  "DIOR_center_relative_50" / "inputs.jsonl")
        with source.open(encoding="utf-8") as f:
            records = [json.loads(line) for line in f if line.strip()]
        self.assertEqual(len(records), 50)
        for record in records:
            query = record["question"]
            with self.subTest(sample_id=record["sample_id"]):
                plan = parse_landmark_roles(query)
                self.assertEqual(plan["status"], "ready")
                self.assertEqual(plan["landmark_count"], 1)
                self.assertTrue(plan["roles"][0]["reference_expression"])
                self.assertIsNone(plan["conjunction"])

    def test_single_rank_and_tie(self):
        query = "找到最上方那块篮球场（以左边为先）右下方最近的三辆车。"
        plan = parse_landmark_roles(query)
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["roles"][0]["reference_expression"],
                         "找到最上方那块篮球场（以左边为先）")
        self.assertEqual(plan["roles"][0]["reference_tie_break"], "leftmost")
        self.assertEqual(plan["constraints"], [{"role_id": "L1", "direction": "right_below"}])
        self.assertEqual(plan["target_category"], "vehicle")
        self.assertEqual((plan["rank"], plan["top_k"], plan["all"]), ("nearest", 3, False))

    def test_two_independent_different_categories(self):
        plan = parse_landmark_roles("找到最上方篮球场右侧且最下方网球场左侧的所有车辆。")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["landmark_count"], 2)
        self.assertEqual([r["reference_category"] for r in plan["roles"]], ["basketballcourt", "tenniscourt"])
        self.assertEqual([r["reference_mode"] for r in plan["roles"]], ["top", "bottom"])
        self.assertEqual(plan["constraints"], [{"role_id": "L1", "direction": "right"},
                                                {"role_id": "L2", "direction": "left"}])
        self.assertEqual(plan["target_category"], "vehicle")
        self.assertTrue(plan["all"])
        self.assertEqual(plan["conjunction"], "and")

    def test_same_category_roles_not_collapsed(self):
        plan = parse_landmark_roles("找到最左侧篮球场右侧且最右侧篮球场左侧的所有车辆。")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual([r["role_id"] for r in plan["roles"]], ["L1", "L2"])
        self.assertEqual([r["reference_mode"] for r in plan["roles"]], ["leftmost", "rightmost"])
        self.assertEqual([r["reference_category"] for r in plan["roles"]], ["basketballcourt", "basketballcourt"])

    def test_three_roles(self):
        plan = parse_landmark_roles("找到最左侧篮球场右侧且最右侧篮球场左侧且最下方网球场上方的所有车辆。")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["landmark_count"], 3)
        self.assertEqual(plan["constraints"][-1], {"role_id": "L3", "direction": "above"})

    def test_unique_and_tie_references(self):
        plan = parse_landmark_roles("找到那个体育场右侧、最下方网球场（以左边为先）左上的全部汽车。")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["roles"][0]["reference_mode"], "unique")
        self.assertEqual(plan["roles"][1]["reference_expression"], "最下方网球场（以左边为先）")
        self.assertEqual(plan["constraints"][1]["direction"], "left_above")
        self.assertEqual(plan["target_category"], "vehicle")

    def test_optional_position_prefix(self):
        plan = parse_landmark_roles("找到位于那座体育场右侧并且位于那块篮球场左侧的所有车。")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual([r["reference_expression"] for r in plan["roles"]],
                         ["找到那座体育场", "那块篮球场"])

    def test_unsupported_fails_closed(self):
        queries = [
            "图中相距最远的两个目标是什么？",
            "找到最上方篮球场右侧或者最下方网球场左侧的所有车辆。",
            "找到最上方篮球场和最下方网球场之间的所有车辆。",
            "找到距离篮球场最近的网球场右侧且最下方体育场左侧的所有车辆。",
            "找到最上方篮球场右侧且最下方网球场左侧最近的三辆车。",
            "找到最上方篮球场右侧且最下方网球场左侧的车并标出所有船。",
            "找到最上方篮球场右侧的所有车且最下方网球场左侧的所有车。",
            "找到最上方篮球场右侧且不在最下方网球场左侧的所有车。",
            "找到最上方篮球场右侧且最上方篮球场下方的所有车。",
            "找到最上方篮球场右侧且最下方网球场左侧的所有车后按距离排序。",
            "找到最上方篮球场右侧且剩余的网球场左侧的所有车。",
        ]
        for query in queries:
            with self.subTest(query=query):
                plan = parse_landmark_roles(query)
                self.assertEqual(plan["status"], "unsupported_query")
                self.assertEqual(plan["roles"], [])
                self.assertEqual(plan["constraints"], [])
                self.assertIsNone(plan["target_category"])
                self.assertTrue(plan["error_code"])

    def test_invalid_query(self):
        for query in (None, "", " ", 123):
            with self.subTest(query=query):
                self.assertEqual(parse_landmark_roles(query)["status"], "unsupported_query")


if __name__ == "__main__":
    unittest.main()
