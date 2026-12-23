"""Offline planner protocol regressions; these are not model smoke tests.

The client is an in-memory stub and never opens a network connection. One test
uses the existing local tokenizer only; it does not load model weights.
"""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from rs_agent.planner import Planner, PlannerRequestError


_OBSERVATION_PREFIX = "真实OBSERVATION（完整观测另存文件）：\n"


class _CharacterTokenizer:
    """A deterministic budget counter for tests unrelated to real tokenization."""

    def apply_chat_template(self, messages, **kwargs):
        if kwargs != {"tokenize": True, "return_dict": False, "add_generation_prompt": True, "enable_thinking": False}:
            raise AssertionError("Planner must count the same non-thinking chat template it sends")
        return [0] * sum(len(message["content"]) + 8 for message in messages)


class _Response:
    def __init__(self):
        self.content = '{"action":"finish","scope":{"categories":["vehicle"]}}'
        self.choices = [SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content=self.content),
        )]

    def model_dump(self, mode):
        if mode != "json":
            raise AssertionError("Expected a JSON-serializable response snapshot")
        return {"choices": [{"finish_reason": "stop", "message": {"content": self.content}}]}


def _planner(tokenizer=None):
    # Bypass the constructor so tests do not create a real API client.
    planner = Planner.__new__(Planner)
    planner.config = {"model": "offline-protocol-fixture", "max_tokens": 512}
    planner.tokenizer = tokenizer or _CharacterTokenizer()
    create = Mock(return_value=_Response())
    planner.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return planner


class PlannerProtocolTests(unittest.TestCase):
    def test_request_is_a_snapshot_independent_of_later_dialogue_changes(self):
        planner = _planner()
        messages = [
            {"role": "system", "content": "offline fixture"},
            {"role": "user", "content": "车在哪里？"},
        ]
        original = copy.deepcopy(messages)
        request, response, action, error = planner.next_action(messages)
        self.assertIsNone(error)
        self.assertEqual(action["action"], "finish")
        self.assertEqual(request["messages"], original)
        self.assertEqual(response["choices"][0]["finish_reason"], "stop")
        planner.client.chat.completions.create.assert_called_once()

        messages[0]["content"] = "later mutation"
        messages.append({"role": "assistant", "content": "a future response"})
        self.assertEqual(request["messages"], original)
        self.assertIsNot(request["messages"], messages)
        request["messages"][1]["content"] = "request-only mutation"
        self.assertEqual(messages[1]["content"], original[1]["content"])

    def test_failed_api_call_preserves_the_actual_request_snapshot(self):
        planner = _planner()
        planner.client.chat.completions.create.side_effect = TimeoutError("offline fixture timeout")
        messages = [{"role": "user", "content": "fixture question"}]
        original = copy.deepcopy(messages)
        with self.assertRaises(PlannerRequestError) as captured:
            planner.next_action(messages)
        error = captured.exception
        self.assertIn("offline fixture timeout", str(error))
        self.assertEqual(error.request_payload["messages"], original)
        messages[0]["content"] = "later mutation"
        self.assertEqual(error.request_payload["messages"], original)

    def test_uncompressible_context_fails_without_calling_client_or_mutating_history(self):
        planner = _planner()
        messages = [{"role": "system", "content": "x" * 9000}]
        original = copy.deepcopy(messages)
        with self.assertRaisesRegex(ValueError, "exceeds budget"):
            planner.next_action(messages)
        planner.client.chat.completions.create.assert_not_called()
        self.assertEqual(messages, original)

    def test_long_observation_compacts_to_real_qwen_budget_without_mutating_history(self):
        model_path = Path("/data/lz/models/Qwen3-32B")
        if not (model_path / "tokenizer_config.json").is_file():
            self.skipTest("Local Qwen tokenizer is absent")
        try:
            from transformers import AutoTokenizer
        except ImportError:
            self.skipTest("Transformers is not installed in this interpreter")
        tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True, trust_remote_code=False)
        planner = _planner(tokenizer)
        detections = [
            {"source_id": f"hbb_detect:{index}", "category": "vehicle",
             "bbox": [index + 0.123456789, 10.123456789, index + 20.987654321, 50.987654321],
             "confidence": 0.9123456789}
            for index in range(150)
        ]
        old_summary = {
            "tool": "hbb_detect", "status": "ok", "category_counts": {"vehicle": 200},
            "total_detections": 200, "omitted_detections": 50, "detections": detections,
            "warnings": ["Complete measurements are retained in the observation artifact."], "error": None,
        }
        latest_summary = {
            "tool": "obb_detect", "status": "ok", "category_counts": {"airplane": 1},
            "total_detections": 1, "omitted_detections": 0,
            "detections": [{"source_id": "obb_detect:0", "category": "airplane",
                            "bbox": [1, 2, 10, 20], "confidence": 0.9}],
            "warnings": [], "error": None,
        }
        messages = [
            {"role": "system", "content": "离线协议回归测试，不是真实模型冒烟测试。"},
            {"role": "user", "content": "获取车辆和飞机的观测。"},
            {"role": "assistant", "content": '{"action":"call_tool","name":"hbb_detect","arguments":{}}'},
            {"role": "user", "content": _OBSERVATION_PREFIX + json.dumps(old_summary, ensure_ascii=False)},
            {"role": "assistant", "content": '{"action":"call_tool","name":"obb_detect","arguments":{}}'},
            {"role": "user", "content": _OBSERVATION_PREFIX + json.dumps(latest_summary, ensure_ascii=False)},
        ]
        original = copy.deepcopy(messages)
        budget = 8192 - planner.config["max_tokens"] - 32

        def tokens(history):
            return len(tokenizer.apply_chat_template(history, tokenize=True, return_dict=False,
                                                      add_generation_prompt=True, enable_thinking=False))

        self.assertGreater(tokens(messages), budget)
        request, _, _, error = planner.next_action(messages)
        self.assertIsNone(error)
        self.assertLessEqual(tokens(request["messages"]), budget)
        self.assertEqual(messages, original)
        compacted = json.loads(request["messages"][3]["content"][len(_OBSERVATION_PREFIX):])
        self.assertEqual(compacted["detections"], [])
        self.assertTrue(compacted["context_compacted"])
        self.assertEqual(compacted["omitted_detections"], old_summary["total_detections"])
        self.assertEqual(compacted["category_counts"], old_summary["category_counts"])
        self.assertEqual(compacted["warnings"], old_summary["warnings"])
        self.assertEqual(request["messages"][-1], original[-1])
        self.assertEqual(request["messages"][:3], original[:3])


if __name__ == "__main__":
    unittest.main()
