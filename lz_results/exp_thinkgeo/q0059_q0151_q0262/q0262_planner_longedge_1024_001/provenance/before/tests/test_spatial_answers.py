"""Typed answers: interpretation stays with the LLM; graph facts are checked."""
import copy
import json
import unittest
from unittest import mock

from rs_agent.downstream import build_request, decode_response, prepare_query_graph
from test_spatial_pipeline import detection, graph


def edge(source="o001", target="o002", angle=2):
    return {"kind": "edge", "source": source, "relation": "axis_angle_difference",
            "target": target, "value": angle, "unit": "degree"}


def node(identifier, attribute, value):
    return {"kind": "node", "object_id": identifier, "attribute": attribute, "value": value}


def response(value, evidence, refs=None, relation=None, kind="objects", finish="stop"):
    answer = {"answer_type": kind, "answer": value, "evidence": evidence, "reason": "Synthetic test evidence."}
    if refs is not None:
        answer["reference_ids"] = refs
    if relation is not None:
        answer["relation"] = relation
    return {"id": "synthetic-only", "choices": [{"finish_reason": finish,
            "message": {"content": json.dumps(answer)}}]}


def decode(raw, data=None, query="找到与左上方的桥梁长轴方向一致的桥梁"):
    return decode_response(raw, prepare_query_graph(query, graph() if data is None else data))


class TypedSpatialAnswersTests(unittest.TestCase):
    def test_reference_selection_among_many_objects_without_query_keyword_gate(self):
        data = graph([detection(0, 179), detection(1, 1), detection(2, 60)])
        result = decode(response(["o002"], [edge()], ["o001"], "parallel"), data)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["target_ids"], ["o002"])
        self.assertEqual(result["reference_ids"], ["o001"])
        self.assertEqual(result["objects"][0]["id"], "o002")
        self.assertAlmostEqual(result["angle_difference_deg"], 2)
        self.assertFalse(result["question_semantics_certified"])
        self.assertEqual(result["selection_completeness"], "not_certified")

    def test_no_reference_is_required_for_category_or_position_selection(self):
        evidence = [node("o001", "category", "bridge"), node("o002", "category", "bridge")]
        result = decode(response(["o001", "o002"], evidence), query="找出所有桥梁")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["reference_ids"], [])
        data = graph()
        center = data["E"][0]["center"]
        result = decode(response(["o001"], [node("o001", "center", center)]), data, "找出图中最左边的对象")
        self.assertEqual(result["status"], "answered")

    def test_multiple_targets_and_cross_category_axis_selection(self):
        data = graph([detection(0, 179), detection(1, 1, "vehicle"), detection(2, 3, "vehicle")])
        result = decode(response(["o002", "o003"], [edge(), edge("o001", "o003", 4)], ["o001"], "parallel"), data)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["target_ids"], ["o002", "o003"])
        self.assertEqual(len(result["angle_evidence"]), 2)
        self.assertIsNone(result["angle_difference_deg"])

    def test_unreferenced_axis_group_is_allowed(self):
        result = decode(response(["o001", "o002"], [edge()], relation="parallel"))
        self.assertEqual(result["status"], "answered")

    def test_boolean_pair_can_be_selected_from_many_different_categories(self):
        data = graph([detection(0, 179), detection(1, 1, "vehicle"), detection(2, 60, "vehicle")])
        result = decode(response(True, [edge()], relation="parallel", kind="boolean"), data,
                        "这座桥梁与左边那辆车长轴一致吗？")
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["value"])
        self.assertIsNone(result["target_ids"])
        self.assertEqual(result["object_ids"], ["o001", "o002"])

    def test_nonselected_ambiguous_object_does_not_block_selection(self):
        result = decode(response(["o002"], [edge()], ["o001"], "parallel"))
        self.assertEqual(result["status"], "answered")
        result = decode(response(["o003"], [edge("o001", "o003", 30)], ["o001"], "parallel"))
        self.assertEqual(result["status"], "excluded_ambiguous_axis")
        self.assertIsNone(result["target_ids"])

    def test_wrong_target_angle_is_rejected_without_substituting_targets(self):
        data = graph([detection(0, 179), detection(1, 1), detection(2, 60)])
        raw = response(["o003"], [edge("o001", "o003", 61)], ["o001"], "parallel")
        result = decode(raw, data)
        self.assertEqual(result["status"], "answer_conflict")
        self.assertEqual(result["raw_target_ids"], ["o003"])
        self.assertIsNone(result["target_ids"])
        self.assertEqual(result["raw_answer"], json.loads(raw["choices"][0]["message"]["content"]))

    def test_fabricated_attribute_or_angle_is_rejected(self):
        for evidence in ([edge(angle=12)], [node("o002", "category", "ship")]):
            result = decode(response(["o002"], evidence))
            self.assertEqual(result["status"], "answer_conflict")

    def test_missing_angle_edge_is_not_reconstructed_as_model_evidence(self):
        data = graph()
        data["V"] = [e for e in data["V"] if e["relation"] != "axis_angle_difference"]
        result = decode(response(["o002"], [edge()], ["o001"], "parallel"), data)
        self.assertEqual(result["status"], "needs_evidence")

    def test_axis_reference_cannot_count_as_its_own_selected_match(self):
        result = decode(response(["o001", "o002"], [edge()], ["o001"], "parallel"))
        self.assertEqual(result["status"], "answer_conflict")
        self.assertIsNone(result["target_ids"])

    def test_selected_object_requires_evidence(self):
        result = decode(response(["o002"], [node("o001", "category", "bridge")]))
        self.assertEqual(result["status"], "needs_evidence")

    def test_unknown_reference_target_and_proof_ids_are_rejected(self):
        for raw in (response(["invented"], []), response(["o002"], [edge()], ["invented"], "parallel"),
                    response(["o002"], [edge(target="invented")])):
            self.assertEqual(decode(raw)["status"], "invalid_response")

    def test_null_and_empty_object_list_have_different_meanings(self):
        result = decode(response(None, []))
        self.assertEqual(result["status"], "needs_evidence")
        self.assertIsNone(result["target_ids"])
        result = decode(response([], []))
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["target_ids"], [])

    def test_symmetric_angle_evidence_can_reverse_endpoints(self):
        result = decode(response(["o002"], [edge("o002", "o001", 2)], ["o001"], "parallel"))
        self.assertEqual(result["status"], "answered")

    def test_full_graph_is_sent_before_any_question_role_or_answer_selection(self):
        data = graph()
        with mock.patch("rs_agent.query_graph.parse_query", side_effect=AssertionError("legacy role parser")):
            prepared = prepare_query_graph("查询中不要求预定义关键词或参照语法", data)
            request = build_request(prepared)
        self.assertEqual(json.loads(request["messages"][1]["content"])["TEXT"], data)
        self.assertIsNone(prepared["bindings"])
        self.assertFalse(prepared["audit"]["reference_prebinding"])
        self.assertIn("answer_type", request["messages"][0]["content"])

    def test_truncated_json_and_wrong_answer_type_are_not_accepted(self):
        result = decode(response(["o002"], [edge()], finish="length"))
        self.assertEqual(result["status"], "invalid_response")
        raw = response(["o002"], [edge()])
        parsed = json.loads(raw["choices"][0]["message"]["content"])
        parsed["answer_type"] = "unimplemented_type"
        raw["choices"][0]["message"]["content"] = json.dumps(parsed)
        self.assertEqual(decode(raw)["status"], "invalid_response")

    def test_single_json_fence_is_audited_without_changing_answer_values(self):
        raw = response(["o002"], [edge()], ["o001"], "parallel")
        original = json.loads(raw["choices"][0]["message"]["content"])
        raw["choices"][0]["message"]["content"] = "\n```json\n" + json.dumps(original) + "\n```\n"
        result = decode(raw)
        self.assertEqual(result["status"], "answered")
        self.assertTrue(result["transport_wrapper_removed"])
        self.assertEqual(result["raw_answer"], original)
        self.assertEqual(result["target_ids"], ["o002"])

    def test_prose_or_multiple_fenced_blocks_are_not_extracted_as_answers(self):
        for prefix, suffix in (("An answer follows:\n", ""), ("", "\nExtra explanation"),
                               ("", "\n```json\n{}\n```")):
            raw = response(["o002"], [edge()])
            content = raw["choices"][0]["message"]["content"]
            raw["choices"][0]["message"]["content"] = prefix + "```json\n" + content + "\n```" + suffix
            self.assertEqual(decode(raw)["status"], "invalid_response")


if __name__ == "__main__":
    unittest.main()
