"""Real local-LLM client; no mock or rule-based replacement planner."""
import copy
import json
from openai import OpenAI


class PlannerRequestError(RuntimeError):
    def __init__(self, message, request_payload):
        super().__init__(message)
        self.request_payload = request_payload


class Planner:
    def __init__(self, config):
        self.config = config
        self.client = OpenAI(
            base_url=config["base_url"], api_key="EMPTY",
            timeout=config.get("timeout_seconds", 120), max_retries=1,
        )
        from transformers import AutoTokenizer
        self.tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)

    def _messages_within_budget(self, messages):
        result = copy.deepcopy(messages)
        budget = 8192 - self.config.get("max_tokens", 512) - 32
        def count():
            return len(self.tokenizer.apply_chat_template(result, tokenize=True, return_dict=False,
                                                          add_generation_prompt=True, enable_thinking=False))
        if count() > budget:
            for message in result:
                prefix = "真实OBSERVATION（完整观测另存文件）：\n"
                if message["role"] == "user" and message["content"].startswith(prefix):
                    summary = json.loads(message["content"][len(prefix):])
                    summary["detections"] = []
                    summary["omitted_detections"] = summary["total_detections"]
                    summary["context_compacted"] = True
                    message["content"] = prefix + json.dumps(summary, ensure_ascii=False)
                    if count() <= budget:
                        break
        if count() > budget:
            raise ValueError("Planner context exceeds budget after observation compaction")
        return result

    def next_action(self, messages):
        request = {
            "model": self.config["model"], "messages": self._messages_within_budget(messages),
            "temperature": self.config.get("temperature", 0.7),
            "top_p": self.config.get("top_p", 0.8),
            "seed": self.config.get("seed", 42),
            "max_tokens": self.config.get("max_tokens", 512),
            "response_format": {"type": "json_object"},
            "extra_body": {
                "top_k": self.config.get("top_k", 20),
                "chat_template_kwargs": {"enable_thinking": False},
            },
        }
        try:
            response = self.client.chat.completions.create(**request)
        except Exception as exc:
            raise PlannerRequestError(f"{type(exc).__name__}: {exc}", request) from exc
        raw = response.model_dump(mode="json")
        content = response.choices[0].message.content or ""
        error = None
        action = None
        try:
            if response.choices[0].finish_reason != "stop":
                raise ValueError(f"Unexpected finish_reason: {response.choices[0].finish_reason}")
            action = json.loads(content)
            if not isinstance(action, dict):
                raise ValueError("Action must be a JSON object")
        except (ValueError, json.JSONDecodeError) as exc:
            error = str(exc)
        return request, raw, action, error
