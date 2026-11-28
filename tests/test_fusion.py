import copy
import itertools
import unittest

from rs_agent.geometry import fuse_observations


def detection(source_id, bbox, category="airplane", confidence=0.9, **attributes):
    return {"source_id": source_id, "category": category, "bbox": bbox,
            "confidence": confidence, **attributes}


class FusionTests(unittest.TestCase):
    def test_priority_provenance_and_input_immutability(self):
        observations = [
            {"tool": "segment_objects", "detections": [detection("seg-1", [1, 1, 11, 11], mask_path="mask.npy")]},
            {"tool": "obb_detect", "detections": [detection("obb-1", [0, 1, 10, 11], axis_orientation_deg=42)]},
            {"tool": "hbb_detect", "detections": [detection("hbb-1", [0, 0, 10, 10])]},
        ]
        original = copy.deepcopy(observations)
        nodes = fuse_observations(observations)
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0]["bbox"], [0, 0, 10, 10])
        self.assertEqual(nodes[0]["id"], "o001")
        self.assertEqual([m["tool"] for m in nodes[0]["measurements"]], ["hbb_detect", "obb_detect", "segment_objects"])
        self.assertEqual(nodes[0]["measurements"][1]["detection"]["axis_orientation_deg"], 42)
        self.assertEqual(observations, original)
        nodes[0]["measurements"][2]["detection"]["bbox"][0] = 999
        self.assertEqual(observations, original)

    def test_categories_are_not_matched_by_overlapping_boxes_or_class_id(self):
        observations = [
            {"tool": "hbb_detect", "detections": [detection("a", [0, 0, 10, 10], "airplane", class_id=0)]},
            {"tool": "obb_detect", "detections": [detection("b", [0, 0, 10, 10], "ship", class_id=0)]},
        ]
        self.assertEqual(len(fuse_observations(observations)), 2)

    def test_one_to_one_and_same_tool_objects_remain_separate(self):
        observations = [
            {"tool": "hbb_detect", "detections": [detection("h1", [0, 0, 10, 10]), detection("h2", [1, 0, 11, 10])]},
            {"tool": "obb_detect", "detections": [detection("r1", [0, 0, 10, 10])]},
        ]
        nodes = fuse_observations(observations)
        self.assertEqual(len(nodes), 2)
        self.assertEqual(sorted(len(n["measurements"]) for n in nodes), [1, 2])
        matched = next(n for n in nodes if len(n["measurements"]) == 2)
        self.assertEqual(matched["measurements"][0]["detection"]["source_id"], "h1")
        for n in nodes:
            self.assertEqual(len({m["tool"] for m in n["measurements"]}), len(n["measurements"]))

    def test_obb_precedes_seg_when_hbb_absent(self):
        nodes = fuse_observations([
            {"tool": "Segment", "detections": [detection("s1", [1, 0, 11, 10])]},
            {"tool": "OBB", "detections": [detection("r1", [0, 0, 10, 10])]},
        ])
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0]["bbox"], [0, 0, 10, 10])

    def test_iou_threshold_and_deterministic_ids(self):
        observations = [
            {"tool": "hbb_detect", "detections": [detection("z", [20, 0, 30, 10], "ship"), detection("a", [0, 0, 10, 10])]},
            {"tool": "obb_detect", "detections": [detection("b", [5, 0, 15, 10])]},
            {"tool": "segment_objects", "detections": []},
        ]
        expected = fuse_observations(observations)
        self.assertEqual(len(expected), 3)
        for permuted in itertools.permutations(observations):
            inputs = copy.deepcopy(list(permuted))
            for observation in inputs:
                observation["detections"].reverse()
            self.assertEqual(fuse_observations(inputs), expected)
        self.assertEqual(len(fuse_observations(observations, iou_threshold=0.3)), 2)

    def test_empty_and_malformed_detection(self):
        self.assertEqual(fuse_observations([]), [])
        for threshold in (0, -1, 1.1, float("nan"), True):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                fuse_observations([], threshold)
        with self.assertRaises(ValueError):
            fuse_observations([{"tool": "hbb_detect", "detections": [detection("x", [0, 0, 1, 1], confidence=float("nan"))]}])


if __name__ == "__main__":
    unittest.main()
