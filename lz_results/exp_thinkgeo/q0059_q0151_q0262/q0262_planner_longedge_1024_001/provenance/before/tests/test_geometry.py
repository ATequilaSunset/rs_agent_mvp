import math
import unittest

from rs_agent.geometry import build_edges


def node(node_id, bbox, **attributes):
    return {"id": node_id, "category": "airplane", "bbox": bbox, **attributes}


class GeometryTests(unittest.TestCase):
    def test_direction_uses_reference_boundary_not_reference_center(self):
        edges = build_edges([node("a", [0, 0, 20, 20]), node("b", [9, 0, 100, 20])])
        self.assertNotIn(["a", "left", "b"], edges)
        self.assertIn(["b", "right", "a"], edges)

    def test_boundary_is_strict_and_diagonal_is_two_facts(self):
        boundary = build_edges([node("a", [0, 0, 20, 20]), node("b", [10, 10, 20, 20])])
        self.assertNotIn(["a", "left", "b"], boundary)
        self.assertNotIn(["a", "above", "b"], boundary)
        diagonal = build_edges([node("a", [0, 0, 10, 10]), node("b", [20, 20, 30, 30])])
        self.assertIn(["a", "left", "b"], diagonal)
        self.assertIn(["a", "above", "b"], diagonal)

    def test_direction_does_not_invent_inverse(self):
        edges = build_edges([node("a", [0, 0, 100, 100]), node("b", [60, 0, 70, 10])])
        self.assertIn(["a", "left", "b"], edges)
        self.assertNotIn(["b", "right", "a"], edges)

    def test_distances_have_distinct_meanings_and_box_distance_is_directed(self):
        edges = build_edges([node("a", [0, 0, 100, 100]), node("b", [70, 70, 80, 80])])
        distances = {tuple(edge[:3]): edge[3] for edge in edges if edge[1].startswith("dist_")}
        self.assertAlmostEqual(distances["a", "dist_center_px", "b"], math.hypot(25, 25), places=6)
        self.assertAlmostEqual(distances["a", "dist_box_px", "b"], math.hypot(20, 20), places=6)
        self.assertEqual(distances["b", "dist_box_px", "a"], 0)

    def test_no_semantic_containment_or_heading_from_measurements(self):
        nodes = [node("a", [0, 0, 100, 100], axis_orientation_deg=10),
                 node("b", [20, 20, 30, 30], axis_orientation_deg=10)]
        edges = build_edges(nodes)
        self.assertFalse({edge[1] for edge in edges} & {"inside", "same_heading", "different_heading"})
        self.assertTrue(all(edge[0] != edge[2] for edge in edges))
        self.assertEqual(edges, build_edges(list(reversed(nodes))))

    def test_empty_single_and_invalid_measurements(self):
        self.assertEqual(build_edges([]), [])
        self.assertEqual(build_edges([node("one", [0, 0, 10, 10])]), [])
        for nodes in ([node("a", [0, 0, 0, 1])],
                      [node("a", [0, 0, float("nan"), 1])],
                      [node("a", [0, 0, 1, 1]), node("a", [2, 2, 3, 3])]):
            with self.subTest(nodes=nodes), self.assertRaises(ValueError):
                build_edges(nodes)


if __name__ == "__main__":
    unittest.main()
