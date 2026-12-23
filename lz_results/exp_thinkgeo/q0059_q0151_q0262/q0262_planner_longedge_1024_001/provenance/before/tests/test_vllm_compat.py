from types import SimpleNamespace
import unittest

from rs_agent.vllm_compat import install_request_thinking_policy


class RequestThinkingPolicyTests(unittest.TestCase):
    def test_non_thinking_planner_bypasses_global_reasoning_parser(self):
        class Serving:
            def _should_stream_with_reasoning_parsing(self, request):
                return True

        install_request_thinking_policy(Serving)
        serving = Serving()
        self.assertFalse(serving._should_stream_with_reasoning_parsing(
            SimpleNamespace(chat_template_kwargs={"enable_thinking": False})))
        self.assertTrue(serving._should_stream_with_reasoning_parsing(
            SimpleNamespace(chat_template_kwargs={"enable_thinking": True})))
        self.assertTrue(serving._should_stream_with_reasoning_parsing(SimpleNamespace()))
        installed = Serving._should_stream_with_reasoning_parsing
        install_request_thinking_policy(Serving)
        self.assertIs(Serving._should_stream_with_reasoning_parsing, installed)

    def test_thinking_requests_preserve_the_servers_original_policy(self):
        class Serving:
            def _should_stream_with_reasoning_parsing(self, request):
                return False

        install_request_thinking_policy(Serving)
        self.assertFalse(Serving()._should_stream_with_reasoning_parsing(
            SimpleNamespace(chat_template_kwargs={"enable_thinking": True})))


if __name__ == "__main__":
    unittest.main()
