"""Unit tests for the Exp9 text-only planner (no inference or graph data)."""
from pathlib import Path
import collections
import json
import unittest

from wrj_scripts.spatial_query_roles_v9 import parse_spatial_query_v9
from wrj_scripts.spatial_query_roles import parse_spatial_query
from wrj_scripts.landmark_roles_query import parse_landmark_roles


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "dataset/DIOR_unified_spatial/benchmark_77/queries.jsonl"


class Exp9RoleTests(unittest.TestCase):
    def test_public_query_plans(self):
        rows = [json.loads(line) for line in PUBLIC.read_text().splitlines() if line.strip()]
        self.assertEqual(len(rows), 77)
        route_counts = collections.Counter()
        for row in rows:
            with self.subTest(sample=row["sample_id"]):
                plan = parse_spatial_query_v9(row["query"], row["answer_kind"])
                route_counts[plan["route_kind"]] += 1
                self.assertEqual(plan["answer_kind"], row["answer_kind"])
                if row["sample_id"].endswith("SR16"):
                    self.assertEqual(plan["error_code"], "directed_heading_not_supported")
                    continue
                self.assertEqual(plan["status"], "ready")
                if row["sample_id"].endswith("SR15"):
                    self.assertEqual(plan["route_kind"], "attribute_only")
                    self.assertEqual(plan["roles"], [])
                    self.assertEqual(plan["attribute_rule"]["attribute"], "attributes.area_px2")
                    continue
                old = parse_spatial_query(row["query"], row["answer_kind"])
                self.assertEqual(plan["target_category"], old["target_category"])
                self.assertEqual(plan["rank"], old["rank"])
                self.assertEqual(plan["top_k"], old["top_k"])
                self.assertEqual(plan["reference_pairs"], old["reference_pairs"])
                self.assertEqual(plan["candidate_pair_required"], old["candidate_pair_required"])
                self.assertEqual([r["description"] for r in plan["roles"]], [r["description"] for r in old["roles"]])
                for r in plan["roles"]:
                    self.assertIn(r["locator_rule"]["kind"], {"unique", "extreme", "other_of", "dependent_unique_direction", "dependent_nearest_direction", "id_order"})
                    self.assertTrue({"id", "category"}.issubset(r["required_attributes"]))
                    self.assertNotIn("bbox", r["required_attributes"])
                if row["source_dataset"] == "center50":
                    self.assertEqual(plan["route_kind"], "landmarks")
                    self.assertEqual(len(plan["roles"]), 1)
                    signs = parse_landmark_roles(row["query"])["constraints"][0]["direction"].split("_")
                    self.assertEqual(plan["constraints"][0]["directions"], signs)
        self.assertEqual(route_counts, {"landmarks": 75, "attribute_only": 1, "unsupported": 1})

    def test_dep_role_preserves_only_needed_geometry(self):
        plan = parse_spatial_query_v9("篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？", "count")
        roles = plan["roles"]
        self.assertEqual(roles[0]["locator_rule"], {"kind": "unique", "category_count": 1})
        self.assertIn("center", roles[0]["required_attributes"])
        self.assertEqual(roles[1]["locator_rule"], {"kind": "dependent_nearest_direction", "reference_role": "L1", "directions": ["left", "below"]})
        self.assertNotIn("axis_orientation_deg", roles[1]["required_attributes"])
        self.assertEqual(plan["constraints"][1]["predicate"], "parallel")
        self.assertIn(["L2", "L1"], plan["distinct_pairs"])

    def test_unique_role_drops_center(self):
        p = parse_spatial_query_v9("位于立交桥右上方的服务区是哪一个？", "bboxes")
        self.assertEqual(p["roles"][0]["required_attributes"], ["id", "category"])

    def test_exact_cardinality_and_area(self):
        p = parse_spatial_query_v9("面积较大的储罐中心位于另一座储罐的哪个方向？", "direction")
        self.assertEqual(p["roles"][0]["locator_rule"], {"kind": "extreme", "attribute": "attributes.area_px2", "order": "max", "category_count": 2})
        self.assertEqual(p["roles"][1]["locator_rule"], {"kind": "other_of", "reference_role": "L1", "category_count": 2})
        self.assertEqual(p["semantic_intent"], {"kind": "direction", "subject_role": "L1", "reference_role": "L2"})
        self.assertEqual(len(p["distinct_pairs"]), 1)

    def test_explicit_tie_break(self):
        q = "找到最左侧的篮球场（以上边为先）右方的所有车辆。"
        p = parse_spatial_query_v9(q, "bboxes")
        self.assertEqual(p["status"], "ready")
        self.assertEqual(p["roles"][0]["locator_rule"], {"kind": "extreme", "attribute": "center.0", "order": "min", "tie_break": {"attribute": "center.1", "order": "min"}})

    def test_attribute_only_strict_grammar(self):
        count = parse_spatial_query_v9("图中有多少辆汽车？", "count")
        self.assertEqual(count["route_kind"], "attribute_only")
        self.assertEqual(count["target_category"], "vehicle")
        self.assertEqual(count["attribute_rule"], {"kind": "count"})
        area = parse_spatial_query_v9("找到图中面积最小的一座桥梁", "bboxes")
        self.assertEqual(area["route_kind"], "attribute_only")
        self.assertEqual(area["attribute_rule"], {"kind": "area_extreme", "attribute": "attributes.area_px2", "order": "min", "top_k": 1})
        for query, kind in (("找到图中最大的一座桥梁", "bboxes"), ("找出图中距离最远的两个目标", "bboxes"), ("图中有几个个车", "count"), ("图中有多少辆汽车", "bboxes")):
            self.assertEqual(parse_spatial_query_v9(query, kind)["route_kind"], "unsupported")

    def test_explicit_target_union(self):
        q = "找到最左侧篮球场右侧的所有车辆；找到最右侧网球场左侧的所有船；合并输出所有目标。"
        p = parse_spatial_query_v9(q, "bboxes")
        self.assertEqual(p["selection"], "explicit_target_union")
        self.assertIsNone(p["target_category"])
        self.assertEqual(p["constraints"], [])
        self.assertEqual([g["category"] for g in p["target_groups"]], ["vehicle", "ship"])
        self.assertEqual([g["constraints"][0]["directions"] for g in p["target_groups"]], [["right"], ["left"]])
        self.assertEqual(parse_spatial_query_v9(q.split("；合并")[0], "bboxes")["status"], "unsupported_query")
        self.assertEqual(parse_spatial_query_v9(q, "ordered_bboxes")["status"], "unsupported_query")

    def test_union_shared_reference(self):
        q = "找到最左侧篮球场右侧的所有车辆；找到最左侧篮球场左侧的所有船；合并输出边界框。"
        p = parse_spatial_query_v9(q, "bboxes")
        self.assertEqual(p["status"], "ready")
        self.assertEqual(len(p["roles"]), 1)
        self.assertEqual([g["constraints"][0]["role_id"] for g in p["target_groups"]], ["L1", "L1"])

    def test_copy_isolation(self):
        q = "最左侧的风车右上方的风车有多少个"
        p = parse_spatial_query_v9(q, "count")
        p["roles"][0]["locator_rule"]["order"] = "max"
        self.assertEqual(parse_spatial_query_v9(q, "count")["roles"][0]["locator_rule"]["order"], "min")


if __name__ == "__main__":
    unittest.main()
