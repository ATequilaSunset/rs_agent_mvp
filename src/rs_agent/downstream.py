"""Live Graph-Board spatial question answering."""
from __future__ import annotations

import copy
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass, fields
from functools import lru_cache
import json
import math
from pathlib import Path
import tempfile
import time
from typing import Mapping

from .qwen4_downstream import (DEFAULT_PROFILE, MODEL, MODEL_PATH, Qwen4TextClient,
                               load_text_tokenizer, standalone_client, text_ids)


from .downstream_core import board_tools, graph_board
from .downstream_core import BOARD_CONDITION
from .downstream_core.transport import _response_dict, _unique_fields, _reject_constant
from .spatial_downstream import (ANSWER_VERSION, decode_spatial_response as decode_response,
                                 prepare_full_graph as prepare_query_graph)


ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class DownstreamConfig:
    condition: str = BOARD_CONDITION
    locator_max_tokens: int = 1536
    model: str = MODEL
    base_url: str = "local"
    profile: str = str(DEFAULT_PROFILE)
    api_key: str = "EMPTY"
    timeout: float = 1800.0
    thinking: bool = True
    seed: int = 42
    temperature: float = 0.6
    top_p: float = 0.95
    top_k: int = 20
    min_p: float = 0.0
    max_tokens: int = 4096
    max_model_len: int = 40960
    tokenizer_path: str = MODEL_PATH
    spatial_system_prompt_path: str = str(ROOT / "prompts/downstream_spatial_system.txt")
    spatial_workflow_prompt_path: str = str(ROOT / "prompts/downstream_spatial_workflow.txt")

    def validate(self):
        if self.condition != BOARD_CONDITION:
            raise ValueError(f"Only {BOARD_CONDITION} is supported")
        if type(self.locator_max_tokens) is not int or self.locator_max_tokens < 1:
            raise ValueError("Invalid locator_max_tokens")
        if not all(isinstance(v, str) and v.strip() for v in (self.model, self.base_url, self.api_key)):
            raise ValueError("model, base_url and api_key must be nonempty strings")
        if self.base_url == "local" and self.model != MODEL:
            raise ValueError(f"Local inference requires {MODEL}")
        if type(self.thinking) is not bool:
            raise ValueError("thinking must be boolean")
        for name in ("seed", "top_k", "max_tokens", "max_model_len"):
            if type(getattr(self, name)) is not int:
                raise ValueError(name + " must be an integer")
        if self.max_tokens < 1 or self.top_k < 1 or self.max_model_len < 1:
            raise ValueError("max_tokens, max_model_len and top_k must be positive")
        bounds = (("temperature", 0, 2, True), ("top_p", 0, 1, False),
                  ("min_p", 0, 1, True))
        for name, low, high, inclusive in bounds:
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value > high
                    or (value < low if inclusive else value <= low)):
                raise ValueError("Invalid " + name)
        if (isinstance(self.timeout, bool) or not isinstance(self.timeout, (int, float))
                or not math.isfinite(self.timeout) or self.timeout <= 0):
            raise ValueError("timeout must be positive and finite")
        return self


def _config(value=None):
    if value is None:
        return DownstreamConfig().validate()
    if isinstance(value, DownstreamConfig):
        return value.validate()
    if not isinstance(value, Mapping):
        raise ValueError("config must be a mapping or DownstreamConfig")
    data = dict(value)
    if "enable_thinking" in data:
        if "thinking" in data and data["thinking"] != data["enable_thinking"]:
            raise ValueError("Conflicting thinking settings")
        data["thinking"] = data.pop("enable_thinking")
    unknown = set(data) - {field.name for field in fields(DownstreamConfig)}
    if unknown:
        raise ValueError("Unknown configuration fields: " + ", ".join(sorted(unknown)))
    return DownstreamConfig(**data).validate()


def _save(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def _reserve_output(path):
    if path is None:
        return None
    path = Path(path).resolve()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise FileExistsError("Refuse to overwrite a nonempty output directory: " + str(path))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _feedback(stage, code, message, **details):
    item = {"stage": stage, "code": code, "message": message}
    if details:
        item["details"] = details
    return item


def _default_client(config):
    from openai import OpenAI
    return OpenAI(base_url=config.base_url, api_key=config.api_key,
                  timeout=config.timeout, max_retries=0)


@lru_cache(maxsize=2)
def _local_tokenizer(path, model, profile):
    if model == MODEL:
        return load_text_tokenizer(path, profile)
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(path, local_files_only=True)


def _count_input_tokens(request, config):
    tokenizer = _local_tokenizer(str(config.tokenizer_path), config.model, config.profile)
    if config.model == MODEL:
        return len(text_ids(tokenizer, request["messages"], config.thinking))
    return len(tokenizer.apply_chat_template(request["messages"], tokenize=True,
                                            add_generation_prompt=True, return_dict=False,
                                            enable_thinking=config.thinking))


class _ContextOverflow(ValueError):
    pass


def _invoke(client, request):
    retries = getattr(client, "max_retries", 0)
    if isinstance(retries, int) and retries != 0:
        raise ValueError("Injected SDK client must have max_retries=0")
    if callable(client) and not hasattr(client, "chat"):
        return client(copy.deepcopy(request))
    return client.chat.completions.create(**copy.deepcopy(request))


@contextmanager
def _live_client(client, config, folder):
    """Enter owned resources only after graph validation."""
    if client is not None:
        yield client
    elif config.base_url != "local":
        yield _default_client(config)
    else:
        directory = nullcontext(folder) if folder else tempfile.TemporaryDirectory()
        with directory as root, standalone_client(config.profile, Path(root) / "runtime",
                                                 config.max_model_len, config.tokenizer_path) as local:
            yield local


def _request(messages, cfg, budget):
    return {
        "model": cfg.model, "messages": messages, "max_tokens": budget,
        "temperature": cfg.temperature, "top_p": cfg.top_p, "seed": cfg.seed,
        "extra_body": {"top_k": cfg.top_k, "min_p": cfg.min_p,
                       "chat_template_kwargs": {"enable_thinking": cfg.thinking}},
    }


def build_request(prepared, config=None):
    cfg = _config(config)
    if prepared["status"] != "ready":
        raise ValueError("Expected validated spatial_v2 input")
    system = "\n".join(Path(p).read_text(encoding="utf-8").strip() for p in
                       (cfg.spatial_system_prompt_path, cfg.spatial_workflow_prompt_path))
    if "board_plan" not in prepared:
        raise ValueError("Graph-Board planning must precede answer generation")
    return _request(graph_board.answer_messages(system, prepared), cfg, cfg.max_tokens)


def _tokens(request, cfg, client):
    if cfg.model == MODEL and getattr(client, "tokenizer", None) is not None:
        return len(text_ids(client.tokenizer, request["messages"], cfg.thinking))
    return _count_input_tokens(request, cfg)


def _call(request, stage, cfg, client, steps):
    n = _tokens(request, cfg, client)
    step = dict(stage=stage, prompt_tokens=n, request=request, model_called=False)
    steps.append(step)
    if n + request["max_tokens"] > cfg.max_model_len:
        step["status"] = "context_overflow"
        raise _ContextOverflow(f"{stage} requires {n} input + {request['max_tokens']} output tokens")
    start = time.monotonic()
    step.update(model_called=True, status="api_error")
    try:
        step["response"] = _response_dict(_invoke(client, request))
    finally:
        step["elapsed_seconds"] = round(time.monotonic() - start, 3)
    step["status"] = "received"
    return step["response"]


def _plan_boards(prepared, cfg, client, steps):
    """Bind one question-only semantic plan to the graph in a separate model turn."""
    graph, query = prepared["TEXT_star"], prepared["query"]
    plan = prepared["board_plan"] = {}

    def ask(stage, messages):
        request = _request(messages, cfg, cfg.locator_max_tokens)
        if isinstance(client, Qwen4TextClient) and not cfg.thinking:
            request["extra_body"]["planning_schema"] = graph_board.planning_schema(
                stage, resolution_errors=bool(plan.get("resolution", {}).get("errors")),
                edit_ids=plan["resolution"]["target"].get("ids", []) if "edit_intent" in plan else None)
        return _call(request, stage, cfg, client, steps)

    try:
        response = ask("board_selection", graph_board.select_messages(query))
        plan.update(graph_board.selection(response))
        steps[-1]["status"] = "selected"
        if plan["selected_boards"]:
            response = ask("board_gating", graph_board.gate_messages(query, graph["E"], plan))
            graph_board.gate_plan(response, plan, graph["E"], query)
            steps[-1]["status"] = "planned"
        else:
            prepared["route"] = "attribute_only"
            plan.update(bindings={}, gates=[])
    except graph_board.PlanError as exc:
        steps[-1]["status"] = exc.status
        plan["error"] = {"stage": steps[-1]["stage"], "reason": str(exc)}
        return _failure(exc.status, exc, stage_name=steps[-1]["stage"])

    view, audit, markdown = graph_board.project(graph, plan["gates"])
    prepared.update(TEXT_star=view, projection_audit=audit, board_markdown=markdown)
    prepared["audit"].update(projection=audit["mode"], output_edge_count=len(view["V"]),
                             graph_unchanged=prepared["audit"]["graph_unchanged"] and view == graph)
    if "operator" in plan:
        prepared["operator"] = plan["operator"]
    if audit["missing_in_source"]:
        if "berth_candidates" in audit:
            diagnostic = audit["berth_candidates"]
            return _failure("needs_evidence", "Missing visual berthed_at observations; HBB overlap is candidate-only",
                            stage_name="projection", missing=audit["missing_in_source"],
                            candidate_leaders=diagnostic["candidate_leaders"], unobserved_pairs=diagnostic["unobserved_pairs"])
        return _failure("needs_evidence", "Missing source measurements", missing=audit["missing_in_source"])
    if "tool_call" in plan:
        try:
            prepared["tool_result"] = board_tools.execute(plan, query, view)
        except (ValueError, OverflowError) as exc:
            plan["error"] = {"stage": plan["tool_call"]["tool"], "reason": str(exc)}
            return _failure("needs_evidence", exc, stage_name=plan["tool_call"]["tool"])
    return None


def _infer(prepared, cfg, client, steps):
    failure = _plan_boards(prepared, cfg, client, steps)
    if failure:
        return failure
    request = build_request(prepared, cfg)
    if isinstance(client, Qwen4TextClient) and not cfg.thinking:
        request["extra_body"]["answer_schema"] = graph_board.answer_schema()
    response = _call(request, "answer", cfg, client, steps)
    answer = decode_response(response, prepared)
    steps[-1]["status"] = answer["status"]
    return answer


def _failure(status, message, **details):
    return dict(status=status, answer_schema_version=ANSWER_VERSION, target_ids=None, objects=[],
                feedback=[_feedback("downstream", status, str(message), **details)])


def extract_input(record):
    """Read only public question fields from plain or upstream JSONL records."""
    if not isinstance(record, dict):
        raise ValueError("Expected a JSON object")
    if record.get("_input_error"):
        raise ValueError(record["_input_error"])
    payload = record
    if "query" not in record and "TEXT" not in record:
        users = [m for m in record.get("messages", []) if isinstance(m, dict) and m.get("role") == "user"]
        if len(users) != 1:
            raise ValueError("Expected exactly one upstream user message")
        payload = users[0].get("content")
        if isinstance(payload, str):
            payload = json.loads(payload, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
        if not isinstance(payload, dict):
            raise ValueError("Invalid upstream question payload")
    return payload.get("query"), payload.get("TEXT"), record.get("sample_id", record.get("id"))


def execute_record(record, operation="live", config=None, *, client=None, sample_id=None,
                   output_dir=None):
    if operation != "live":
        raise ValueError("Only live downstream inference is supported")
    cfg = _config(config)
    folder = _reserve_output(output_dir)
    steps, prepared = [], {"audit": {}, "route": "invalid"}
    try:
        query, graph, sid = extract_input(record)
        sample_id = sample_id or sid
        prepared = prepare_query_graph(query, graph)
        if prepared["status"] != "ready":
            answer = _failure(prepared["status"], prepared["feedback"][0]["message"])
            answer["feedback"] = prepared["feedback"]
        else:
            prepared["route"] = "graph_board"
            with _live_client(client, cfg, folder) as live:
                answer = _infer(prepared, cfg, live, steps)
    except _ContextOverflow as exc:
        answer = _failure("context_overflow", exc)
    except Exception as exc:
        # Record single-question failures without invalidating subsequent questions.
        status = "api_error" if steps and steps[-1].get("status") == "api_error" else "processing_error"
        answer = _failure(status, f"{type(exc).__name__}: {exc}")
    calls = sum(step["model_called"] for step in steps)
    answer.update(sample_id=sample_id, model_call_count=calls, model_called=bool(calls),
                  condition=cfg.condition, route=prepared.get("route"))
    if folder:
        _save(folder / "prepared.json", prepared)
        _save(folder / "steps.json", steps)
        _save(folder / "answer.json", answer)
        _save(folder / "config.json", {k: v for k, v in asdict(cfg).items() if k != "api_key"})
    response = steps[-1].get("response") if steps and steps[-1]["stage"] == "answer" else None
    return {**answer, "answer": answer, "prepared": prepared, "steps": steps, "response": response}


def run_query(query, text, config=None, *, client=None, sample_id=None, output_dir=None, answer_kind=None):
    return execute_record({"query": query, "TEXT": text, "answer_kind": answer_kind},
                          config=config, client=client, sample_id=sample_id, output_dir=output_dir)
