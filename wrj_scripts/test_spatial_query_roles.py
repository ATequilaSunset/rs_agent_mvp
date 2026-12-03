"""Structural, query-only tests for Exp8 role planning (no Gold/model calls)."""
import json
from collections import Counter
from pathlib import Path
import unittest

from wrj_scripts.spatial_query_roles import parse_spatial_query, SUPPORTED_ANSWER_KINDS

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "dataset/DIOR_spatial_reasoning_pilot/questions_modified.jsonl"
CENTER50_PUBLIC = ROOT / "dataset/DIOR_center_relative_50/inputs.jsonl"


class SpatialRoleTests(unittest.TestCase):
    def test_center50_public_original_queries(self):
        """The combined 77-question benchmark retains all 50 original plans.

        Verify against the strict original *query-only* grammar; do not read
        the original GT graph or final IDs/boxes, and do not assert equivalence
        of predicted fused centers to the XML HBB reference geometry.
        """
        from rs_agent.categories import canonical_category
        from rs_agent.query_graph import parse_query

        rows = [json.loads(line) for line in CENTER50_PUBLIC.read_text().splitlines() if line.strip()]
        self.assertEqual(len(rows), 50)
        self.assertEqual(len({row["sample_id"] for row in rows}), 50)
        rank_counts = Counter()
        for row in rows:
            with self.subTest(sample=row["sample_id"]):
                source = parse_query(row["question"])
                plan = parse_spatial_query(row["question"], "bboxes")
                self.assertEqual(plan["status"], "ready")
                self.assertEqual(plan["parser_source"], "validated_legacy_direction_grammar")
                self.assertEqual(plan["answer_kind"], "bboxes")
                self.assertEqual(plan["target_category"], canonical_category(source["target_category"]))
                self.assertEqual(plan["landmark_count"], 1)
                self.assertEqual(len(plan["roles"]), 1)
                description = source["reference_expression"]
                if source["reference_tie_break"] is not None:
                    tie_label = {"leftmost": "左", "rightmost": "右", "top": "上", "bottom": "下"}
                    description += f"（以{tie_label[source['reference_tie_break']]}边为先）"
                self.assertEqual(plan["roles"][0], {
                    "role_id": "L1", "description": description,
                    "category": canonical_category(source["reference_category"]),
                    "depends_on": [], "required_attributes": ["id", "category", "center"],
                })
                parts = set(source["direction"].split("_"))
                required = []
                if parts & {"left", "right"}:
                    required.extend(["left", "right"])
                if parts & {"above", "below"}:
                    required.extend(["above", "below"])
                if source["rank"] is not None:
                    required.append("dist_center_px")
                self.assertEqual(plan["constraints"], [{"role_id": "L1", "relations": required}])
                self.assertEqual(plan["target_required_attributes"], ["id", "category", "bbox", "center"])
                self.assertEqual(plan["rank"], source["rank"])
                self.assertEqual(plan["top_k"], source["top_k"])
                self.assertEqual(plan["selection"], "top_k" if source["rank"] else "all_matching")
                self.assertFalse(plan["candidate_pair_required"])
                self.assertEqual(plan["reference_pairs"], [])
                rank_counts[plan["rank"]] += 1
        self.assertEqual(rank_counts, {"nearest": 20, "farthest": 20, None: 10})

    def test_public_question_revision(self):
        # Use the public question list, never private plans or draft answers.
        rows = [json.loads(line) for line in PUBLIC.read_text().splitlines() if line.strip()]
        expected_unsupported = {"SR15": "no_fixed_landmark", "SR16": "directed_heading_not_supported"}
        self.assertEqual(len(rows), 27)
        for row in rows:
            with self.subTest(task=row["task_id"]):
                plan = parse_spatial_query(row["question"], row["answer_kind"])
                self.assertEqual(plan["answer_kind"], row["answer_kind"])
                if row["task_id"] in expected_unsupported:
                    self.assertEqual(plan["status"], "unsupported_query")
                    self.assertEqual(plan["error_code"], expected_unsupported[row["task_id"]])
                    self.assertEqual(plan["roles"], [])
                    continue
                self.assertEqual(plan["status"], "ready")
                self.assertTrue(plan["roles"])
                ids = set()
                for role in plan["roles"]:
                    self.assertNotIn(role["role_id"], ids)
                    self.assertLessEqual(set(role["depends_on"]), ids)
                    self.assertFalse(role["category"].startswith("unmapped:"))
                    self.assertTrue({"id", "category"} <= set(role["required_attributes"]))
                    ids.add(role["role_id"])
                self.assertEqual(plan["landmark_count"], len(ids))
                for constraint in plan["constraints"]:
                    self.assertIn(constraint["role_id"], ids)
                    self.assertTrue(constraint["relations"])
                for pair in plan["reference_pairs"]:
                    self.assertEqual(pair["roles"], [pair["source_role"], pair["target_role"]])
                    self.assertLessEqual(set(pair["roles"]), ids)
                    self.assertTrue(pair["relations"])
                self.assertIn(plan["answer_kind"], SUPPORTED_ANSWER_KINDS)

    def test_mask_and_distance_different_roles(self):
        q = "完整位于上方服务区内的车辆中，中心距离下方服务区最近的一辆车是哪辆？"
        p = parse_spatial_query(q, "bboxes")
        self.assertEqual([r["category"] for r in p["roles"]], ["expressway-service-area"] * 2)
        self.assertEqual(p["target_category"], "vehicle")
        relation = {c["role_id"]: set(c["relations"]) for c in p["constraints"]}
        self.assertEqual(relation["L2"], {"dist_center_px"})
        self.assertTrue({"mask_inside", "intersection_area_px2", "mask_coverage_fraction"} <= relation["L1"])
        self.assertNotIn("dist_box_px", relation["L2"])
        self.assertEqual(p["rank"], "nearest")
        self.assertEqual(p["top_k"], 1)

    def test_dependent_reference_is_localization_only(self):
        p = parse_spatial_query("篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？", "count")
        self.assertEqual(p["roles"][1]["depends_on"], ["L1"])
        self.assertIn("欧氏距离", p["roles"][1]["description"])
        self.assertNotIn("平行", p["roles"][1]["description"])
        self.assertNotIn("有几块", p["roles"][1]["description"])
        rel = {c["role_id"]: c["relations"] for c in p["constraints"]}
        self.assertEqual(rel["L1"], ["above", "below"])
        self.assertEqual(rel["L2"], ["axis_angle_difference"])
        self.assertEqual(p["reference_pairs"][0]["roles"], ["L2", "L1"])

    def test_reference_pair_outputs(self):
        p = parse_spatial_query("图中位于下方的那个储罐的面积比上方那个储罐的面积大多少平方像素？", "area_difference_px2")
        self.assertIsNone(p["target_category"])
        self.assertEqual(p["constraints"], [])
        self.assertEqual(p["reference_pairs"][0]["roles"], ["L1", "L2"])
        self.assertEqual(p["reference_pairs"][0]["relations"], ["area_greater_than", "area_less_than"])
        q = parse_spatial_query("图中的两座桥梁是平行关系么？", "boolean")
        self.assertEqual(q["reference_pairs"][0]["relations"], ["axis_angle_difference"])

    def test_latest_windmill_question_not_stale(self):
        p = parse_spatial_query("最左侧的风车右上方的风车有多少个", "count")
        self.assertEqual(p["landmark_count"], 1)
        self.assertEqual(p["target_category"], "windmill")
        self.assertIsNone(p["rank"])
        self.assertNotIn("dist_center_px", p["constraints"][0]["relations"])

    def test_legacy_direction_grammar(self):
        q = "找到最上方篮球场右侧且最下方网球场左侧的所有车辆。"
        p = parse_spatial_query(q, "bboxes")
        self.assertEqual(p["parser_source"], "validated_legacy_direction_grammar")
        self.assertEqual(p["landmark_count"], 2)
        self.assertEqual([c["relations"] for c in p["constraints"]], [["left", "right"]] * 2)

    def test_fail_closed(self):
        for q in ["", "图中任意距离最近的两辆车", "数量最多的类别是什么", "在两个未知物体之间找目标", "找出最左侧篮球场右侧的车辆且验证车辆之间重叠"]:
            with self.subTest(q=q):
                self.assertEqual(parse_spatial_query(q)["status"], "unsupported_query")
        p = parse_spatial_query("最左侧的风车右上方的风车有多少个", "direction")
        self.assertEqual(p["error_code"], "answer_kind_mismatch")
        self.assertEqual(parse_spatial_query("找到最上方飞机左侧的车辆。", "unknown")["error_code"], "unsupported_answer_kind")

    def test_no_mutable_plan_alias(self):
        q = "找到距离篮球场最近的一辆车。"
        p = parse_spatial_query(q)
        p["roles"][0]["description"] = "changed"
        p["constraints"][0]["relations"].clear()
        r = parse_spatial_query(q)
        self.assertNotEqual(r["roles"][0]["description"], "changed")
        self.assertEqual(r["constraints"][0]["relations"], ["dist_center_px"])


if __name__ == "__main__":
    unittest.main()
