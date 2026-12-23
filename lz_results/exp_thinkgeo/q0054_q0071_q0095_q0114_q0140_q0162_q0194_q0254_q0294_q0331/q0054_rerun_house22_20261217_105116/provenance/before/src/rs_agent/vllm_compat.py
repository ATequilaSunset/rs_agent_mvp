"""Request-level thinking policy for the project's vLLM 0.8.5 server.

Its global DeepSeek parser otherwise puts non-thinking Qwen3 JSON in
reasoning_content. Apply the policy before response parsing, keeping the real
model output and the thinking-mode parser unchanged.
"""


def install_request_thinking_policy(serving_class):
    original = serving_class._should_stream_with_reasoning_parsing
    if getattr(original, "_rs_request_thinking_policy", False):
        return

    def should_parse(self, request):
        kwargs = getattr(request, "chat_template_kwargs", None)
        if isinstance(kwargs, dict) and kwargs.get("enable_thinking") is False:
            return False
        return original(self, request)

    should_parse._rs_request_thinking_policy = True
    serving_class._should_stream_with_reasoning_parsing = should_parse


async def honor_thinking_mode(request, call_next):
    from vllm.entrypoints.openai.serving_chat import OpenAIServingChat
    install_request_thinking_policy(OpenAIServingChat)
    return await call_next(request)
