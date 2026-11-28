import copy
import unittest

from rs_agent.graph_qa import parse_target_ids


class TargetExtractionTests(unittest.TestCase):
    def setUp(self):
        self.nodes = [
            {"id": "o001", "category": "船", "bbox": [0, 0, 10, 10]},
            {"id": "o002", "category": "船", "bbox": [20, 20, 30, 30]},
        ]

    def test_selection_maps_only_existing_ids_and_preserves_order_without_mutation(self):
        original = copy.deepcopy(self.nodes)
        result = parse_target_ids('{"target_ids":["o002","o001"]}', self.nodes)
        self.assertEqual(result["status"], "valid")
        self.assertEqual([obj["bbox"] for obj in result["extracted_objects"]], [[20, 20, 30, 30], [0, 0, 10, 10]])
        result["extracted_objects"][0]["bbox"][0] = 99
        self.assertEqual(self.nodes, original)

    def test_unknown_and_known_empty_are_different_states(self):
        self.assertEqual(parse_target_ids('{"target_ids":null}', self.nodes)["status"], "abstained")
        empty = parse_target_ids('{"target_ids":[]}', self.nodes)
        self.assertEqual(empty["status"], "valid")
        self.assertEqual(empty["extracted_objects"], [])

    def test_invalid_or_duplicate_ids_do_not_become_partial_correct_answers(self):
        for content in ['{"target_ids":["o001","missing"]}', '{"target_ids":["o001","o001"]}', '{"target_ids":[true]}']:
            with self.subTest(content=content):
                result = parse_target_ids(content, self.nodes)
                self.assertEqual(result["status"], "invalid_response")
                self.assertEqual(result["extracted_objects"], [])

    def test_malformed_or_ambiguous_json_is_not_silently_repaired(self):
        for content in ['```json\n{"target_ids":[]}\n```', '{"target_ids":[],"target_ids":null}', '{"target_ids":[],"explanation":"guess"}', '[]']:
            with self.subTest(content=content):
                self.assertEqual(parse_target_ids(content, self.nodes)["status"], "invalid_response")


if __name__ == "__main__":
    unittest.main()
