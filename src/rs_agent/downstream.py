"""Observable single-pass downstream execution over the current TEXT only.

Preparation and replay do not construct an API client.  Evidence checks reject
conflicting answers; they never repair IDs or claim upstream scene completeness.
"""
from __future__ import annotations

import copy
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time
import types
from typing import Any, Mapping

from .qwen4_downstream import (DEFAULT_PROFILE, MODEL, MODEL_PATH, Qwen4TextClient,
                               load_text_tokenizer, standalone_client, text_ids)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KB = ROOT / "knowledge_base/rs_graph_qa/v0.2.0_center"
MODES = {"baseline", "workflow", "knowledge"}


def prepare_query_graph(query, text):
    if isinstance(text, dict) and text.get("schema_version") == "spatial_v2":
        from .spatial_downstream import prepare_full_graph
        return prepare_full_graph(query, text)
    if isinstance(text, dict) and "schema_version" in text:
        return {"status": "invalid_input", "query": query, "TEXT_star": None,
                "bindings": None, "audit": {}, "feedback": [
                    {"stage": "input", "code": "unsupported_graph_version",
                     "message": "不支持的图协议版本，未降级为旧版协议。"}]}
    from .query_graph import prepare_query_graph as prepare
    return prepare(query, text)


def check_answer(ids, prepared):
    from .query_graph import check_answer as check
    return check(ids, prepared)


@dataclass(frozen=True)
class DownstreamConfig:
    mode: str = "workflow"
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
    system_prompt_path: str = str(ROOT / "prompts/downstream_system.txt")
    workflow_prompt_path: str = str(ROOT / "prompts/downstream_workflow.txt")
    spatial_system_prompt_path: str = str(ROOT / "prompts/downstream_spatial_system.txt")
    spatial_workflow_prompt_path: str = str(ROOT / "prompts/downstream_spatial_workflow.txt")
    kb_dir: str = str(DEFAULT_KB)

    def validate(self):
        if self.mode not in MODES:
            raise ValueError("mode must be baseline, workflow, or knowledge")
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


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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


def _coverage_feedback(items):
    items = copy.deepcopy(items)
    if not any(item.get("code") == "upstream_coverage_unknown" for item in items):
        items.append(_feedback("evidence_scope", "upstream_coverage_unknown",
                               "只能核查当前 TEXT 内的一致性；上游是否漏检、错检仍未知。"))
    return items


def _retrieve_knowledge(query, text, kb_dir):
    directory = Path(kb_dir)
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("geometry_semantics") != "center_v1" or manifest.get("frozen") is not True:
        raise ValueError("Knowledge mode requires a frozen center_v1 knowledge base")
    path = directory / "retrieve.py"
    # Execute the existing read-only retriever without creating a __pycache__ in
    # the frozen KB directory.  Its entry/config integrity checks remain active.
    module = types.ModuleType("rs_agent_readonly_center_retrieval")
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    result = module.retrieve(query, text, directory)
    return result, {"kb_version": result["kb_version"],
                    "manifest_sha256": _hash(manifest_path),
                    "retriever_sha256": _hash(path),
                    "matched_ids": result["matched_ids"]}


def _build_request_parts(prepared, config):
    cfg = _config(config)
    if prepared.get("status") != "ready":
        raise ValueError("Cannot build a model request before graph preparation is ready")
    spatial = prepared.get("schema_version") == "spatial_v2"
    if spatial and cfg.mode == "knowledge":
        raise ValueError("spatial_v2 does not use the center_v1 knowledge base; choose baseline or workflow")
    system_path = Path(cfg.spatial_system_prompt_path if spatial else cfg.system_prompt_path)
    system = system_path.read_text(encoding="utf-8").rstrip("\n")
    if not system.strip():
        raise ValueError("Empty downstream system prompt")
    audit = {"mode": cfg.mode, "system_prompt_sha256": _hash(system_path)}
    if spatial:
        audit.update(schema_version="spatial_v2", graph_projection="none", answer_schema_version="spatial_answers_v2")
    retrieval = None
    if cfg.mode == "workflow":
        path = Path(cfg.spatial_workflow_prompt_path if spatial else cfg.workflow_prompt_path)
        workflow = path.read_text(encoding="utf-8").strip()
        if not workflow:
            raise ValueError("Empty downstream workflow prompt")
        system += "\n\n<fixed_workflow>\n" + workflow + "\n</fixed_workflow>"
        audit["workflow_prompt_sha256"] = _hash(path)
    elif cfg.mode == "knowledge":
        retrieval, knowledge_audit = _retrieve_knowledge(prepared["query"], prepared["TEXT_star"], cfg.kb_dir)
        context = json.dumps(retrieval["knowledge_context"], ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False)
        system += "\n\n通用辅助规则仅解释如何核验当前证据，不包含本题场景事实。\n"
        system += '<retrieved_task_rules kb_version="' + str(retrieval["kb_version"]) + '">\n'
        system += context + "\n</retrieved_task_rules>"
        audit.update(knowledge_audit)
    payload = {"query": prepared["query"], "TEXT": copy.deepcopy(prepared["TEXT_star"])}
    if spatial and prepared.get("operator"):
        from .spatial_operators import operator_guidance

        operator = prepared["operator"]
        payload["task_scope"] = copy.deepcopy(operator)
        system += "\n" + operator_guidance(operator)
        if operator["answer_kind"] in {"count", "category"}:
            system += "\nanswer_type=objects，answer 为符合要求的实体 ID 列表；计数由列表长度得到，类别由唯一选中实体的 category 得到。"
    request = {
        "model": cfg.model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": json.dumps(payload, ensure_ascii=False,
                                                              separators=(",", ":"), allow_nan=False)}],
        "temperature": cfg.temperature, "top_p": cfg.top_p, "seed": cfg.seed,
        "max_tokens": cfg.max_tokens,
        "extra_body": {"top_k": cfg.top_k, "min_p": cfg.min_p,
                       "chat_template_kwargs": {"enable_thinking": cfg.thinking}},
    }
    return request, audit, retrieval


def build_request(prepared, config=None):
    """Build the exact API body; does not construct a client or read any gold."""
    return _build_request_parts(prepared, config)[0]


class _DuplicateKey(ValueError):
    pass


def _unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise _DuplicateKey("Duplicate JSON field: " + key)
        obj[key] = value
    return obj


def _reject_constant(value):
    raise ValueError("Invalid JSON numeric constant: " + value)


def _finite_json(value):
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_finite_json(item) for item in value)
    if isinstance(value, dict):
        return all(_finite_json(item) for item in value.values())
    return True


def _response_dict(response):
    if hasattr(response, "model_dump"):
        response = response.model_dump(mode="json")
    if not isinstance(response, dict):
        raise ValueError("Response must be an API response object")
    return copy.deepcopy(response)


def decode_response(response, prepared):
    """Decode strict JSON and check TEXT-local evidence, without fixing IDs."""
    if prepared.get("schema_version") == "spatial_v2":
        from .spatial_downstream import decode_spatial_response
        return decode_spatial_response(response, prepared)
    answer = {"status": "invalid_response", "target_ids": None, "raw_target_ids": None,
              "objects": [], "finish_reason": None, "strict_json_valid": False,
              "evidence_consistency": None, "checks": {}, "feedback": [],
              "observation_coverage_certified": False, "upstream_coverage": "unknown"}
    if prepared.get("status") != "ready":
        answer.update(status=prepared.get("status", "invalid_input"),
                      feedback=copy.deepcopy(prepared.get("feedback", [])))
        return answer
    try:
        raw = _response_dict(response)
        choice = raw["choices"][0]
        content = choice["message"].get("content")
        finish = choice.get("finish_reason")
        answer["finish_reason"] = finish
        parsed = json.loads(content, object_pairs_hook=_unique_fields,
                            parse_constant=_reject_constant)
        if not _finite_json(parsed):
            raise ValueError("Non-finite JSON number")
        if isinstance(parsed, dict):
            answer["raw_target_ids"] = copy.deepcopy(parsed.get("target_ids"))
        if not isinstance(parsed, dict) or set(parsed) != {"target_ids"}:
            raise ValueError("Expected exactly the target_ids field")
        ids = parsed["target_ids"]
        if ids is not None and (not isinstance(ids, list) or any(not isinstance(i, str) for i in ids)):
            raise ValueError("target_ids must be null or a list of strings")
        if ids is not None:
            candidates = prepared["bindings"]["candidate_ids"]
            known = {n["id"] for n in prepared["TEXT_star"]["E"]}
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate target IDs")
            if not set(ids) <= known:
                raise ValueError("Target IDs do not exist in the current TEXT")
            if not set(ids) <= set(candidates):
                raise ValueError("Target IDs are not current target-category candidates")
        answer["strict_json_valid"] = True
    except (KeyError, IndexError, AttributeError, TypeError, ValueError, RecursionError, OverflowError) as error:
        answer["feedback"].append(_feedback("answer_decode", "invalid_final_JSON",
                                            "模型最终输出未通过严格 JSON/候选 ID 校验。",
                                            error=str(error)))
        if answer["finish_reason"] not in (None, "stop"):
            answer["feedback"].append(_feedback("generation", "incomplete_generation",
                                                "生成未正常结束，不能使用其中的目标 ID。",
                                                finish_reason=answer["finish_reason"]))
        return answer
    if finish != "stop":
        answer["feedback"].append(_feedback("generation", "incomplete_generation",
                                            "生成未正常结束，不能使用其中的目标 ID。", finish_reason=finish))
        return answer
    if ids is None:
        answer.update(status="abstained")
        answer["feedback"].append(_feedback("answer", "model_abstained", "模型明确返回 null，未给出目标。"))
        return answer
    try:
        consistency = check_answer(copy.deepcopy(ids), prepared)
    except Exception as error:
        consistency = {"status": "answer_conflict", "checks": {}, "feedback": [
            _feedback("answer_validation", "consistency_check_failed", "答案一致性检查未能完成。",
                      error=type(error).__name__ + ": " + str(error))]}
    answer.update(evidence_consistency=consistency.get("status"),
                  checks=copy.deepcopy(consistency.get("checks", {})))
    answer["feedback"].extend(copy.deepcopy(consistency.get("feedback", [])))
    if consistency.get("status") != "consistent":
        answer["status"] = "answer_conflict"
        return answer
    by_id = {n["id"]: n for n in prepared["TEXT_star"]["E"]}
    answer.update(status="answered", target_ids=copy.deepcopy(ids),
                  objects=[copy.deepcopy(by_id[i]) for i in ids])
    return answer


def extract_input(record):
    """Whitelist query/TEXT, ignoring legacy system messages and label fields."""
    if not isinstance(record, dict):
        raise ValueError("Each input record must be a JSON object")
    sample_id = record.get("sample_id", record.get("id"))
    if "query" in record or "TEXT" in record:
        return record.get("query"), copy.deepcopy(record.get("TEXT")), sample_id
    messages = record.get("messages")
    if not isinstance(messages, list):
        raise ValueError("Input must contain query/TEXT or legacy messages")
    users = [m for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    if len(users) != 1:
        raise ValueError("Legacy input must have exactly one user message")
    content = users[0].get("content")
    if isinstance(content, str):
        content = json.loads(content, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
    if not isinstance(content, dict) or not _finite_json(content):
        raise ValueError("Legacy user content must be a JSON query/TEXT object")
    return content.get("query"), copy.deepcopy(content.get("TEXT")), sample_id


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
    """Enter owned resources only after validation and the context check."""
    if client is not None:
        yield client
    elif config.base_url != "local":
        yield _default_client(config)
    else:
        directory = nullcontext(folder) if folder else tempfile.TemporaryDirectory()
        with directory as root, standalone_client(config.profile, Path(root) / "runtime",
                                                 config.max_model_len, config.tokenizer_path) as local:
            yield local


def _execute(query, text, config, *, operation, client=None, response=None,
             sample_id=None, output_dir=None, raw_input=None, input_error=None):
    if operation not in {"prepare", "live", "replay"}:
        raise ValueError("Unknown execution operation")
    if operation == "live" and response is not None:
        raise ValueError("A supplied response requires explicit replay=True")
    if operation == "replay" and response is None:
        raise ValueError("Replay requires a saved response")
    folder = _reserve_output(output_dir)
    raw_input = copy.deepcopy(raw_input if raw_input is not None else
                              {"query": query, "TEXT": text, "sample_id": sample_id})
    events = []
    trace = {"execution_mode": operation, "replay_only": operation == "replay",
             "model_called": False, "model_call_count": 0, "automatic_retries": 0,
             "events": events}
    generation = {"execution_mode": operation, "model_called": False,
                  "response_received": False, "usage": None, "finish_reason": None,
                  "elapsed_seconds": None, "input_tokens": None,
                  "usage_source": None}

    def event(stage, status, **details):
        events.append({"at_utc": datetime.now(timezone.utc).isoformat(),
                       "stage": stage, "status": status, **details})
        if folder:
            _save(folder / "trace.json", trace)

    if folder:
        try:
            _save(folder / "raw_input.json", raw_input)
        except (ValueError, TypeError, RecursionError, OverflowError) as error:
            # A Python caller can supply non-JSON values such as NaN.  Preserve
            # an explicit representation and fail closed, with a complete trace.
            _save(folder / "raw_input.json", {"encoding": "python_repr",
                                               "raw_repr": repr(raw_input),
                                               "serialization_error": str(error)})
            input_error = "Input is not strict JSON: " + str(error)
    if (operation == "live" and not input_error and (client is None or isinstance(client, Qwen4TextClient))
            and (not isinstance(text, dict) or text.get("schema_version") != "spatial_v2")):
        input_error = "Live graph QA requires a spatial_v2 graph"
    if input_error:
        prepared = {"status": "invalid_input", "query": query, "TEXT_star": None,
                    "bindings": None, "audit": {}, "feedback": [
                        _feedback("input", "invalid_input_record", str(input_error))]}
    else:
        try:
            prepared = prepare_query_graph(query, copy.deepcopy(text))
        except Exception as error:
            prepared = {"status": "invalid_input", "query": query, "TEXT_star": None,
                        "bindings": None, "audit": {}, "feedback": [
                            _feedback("prepare", "prepare_failed", "输入准备未能完成。",
                                      error=type(error).__name__ + ": " + str(error))]}
    event("prepare", prepared["status"])
    if folder:
        _save(folder / "prepare.json", prepared)
        _save(folder / "TEXT_star.json", prepared.get("TEXT_star"))
        _save(folder / "bindings.json", prepared.get("bindings"))
        _save(folder / "projection_audit.json", prepared.get("audit", {}))
    feedback = _coverage_feedback(prepared.get("feedback", []))
    request, raw_response = None, None
    answer = {"status": prepared["status"], "target_ids": None, "raw_target_ids": None,
              "objects": [], "upstream_coverage": "unknown", "observation_coverage_certified": False}
    if prepared.get("schema_version") == "spatial_v2":
        answer.update(relation=None, value=None, object_ids=None, angle_difference_deg=None,
                      raw_answer=None, reason=None, answer_type=None, answer_schema_version="spatial_answers_v2",
                      reference_ids=[], reference_objects=[], evidence=[], angle_evidence=[])
    if prepared["status"] == "ready":
        try:
            cfg = _config(config)
            request, request_audit, retrieval = _build_request_parts(prepared, cfg)
            if folder:
                safe_config = asdict(cfg)
                safe_config["api_key"] = "EMPTY" if cfg.api_key == "EMPTY" else "[REDACTED]"
                for name in ("system_prompt_path", "workflow_prompt_path", "spatial_system_prompt_path",
                             "spatial_workflow_prompt_path", "kb_dir", "tokenizer_path", "profile"):
                    safe_config[name] = str(safe_config[name])
                _save(folder / "config.json", safe_config)
                _save(folder / "request.json", request)
                _save(folder / "request_audit.json", request_audit)
                if retrieval is not None:
                    _save(folder / "retrieval.json", retrieval)
            event("request", "prepared", mode=cfg.mode)
        except Exception as error:
            answer["status"] = "configuration_error"
            feedback.append(_feedback("request", "request_build_failed", "无法建立下游请求。",
                                      error=type(error).__name__ + ": " + str(error)))
            event("request", "configuration_error")
        else:
            if operation == "prepare":
                answer["status"] = "ready"
            else:
                started = time.monotonic()
                try:
                    if operation == "replay":
                        raw_response = _response_dict(response)
                        event("response", "replayed", real_inference=False)
                    else:
                        preflight_started = time.monotonic()
                        if isinstance(client, Qwen4TextClient):
                            tokens = len(text_ids(client.tokenizer, request["messages"], cfg.thinking))
                        else:
                            tokens = _count_input_tokens(request, cfg)
                        context_audit = {"input_tokens": tokens, "max_tokens": cfg.max_tokens,
                                         "max_model_len": cfg.max_model_len,
                                         "fits_context": tokens + cfg.max_tokens <= cfg.max_model_len,
                                         "truncated": False,
                                         "preflight_elapsed_seconds": round(time.monotonic() - preflight_started, 6)}
                        generation.update(input_tokens=tokens, max_tokens=cfg.max_tokens,
                                          max_model_len=cfg.max_model_len)
                        if folder:
                            _save(folder / "context_audit.json", context_audit)
                        if not context_audit["fits_context"]:
                            raise _ContextOverflow("Full input plus output budget exceeds the configured context")
                        with _live_client(client, cfg, folder) as actual_client:
                            retries = getattr(actual_client, "max_retries", 0)
                            if isinstance(retries, int) and retries != 0:
                                raise ValueError("Injected SDK client must have max_retries=0")
                            trace["model_called"] = True
                            trace["model_call_count"] = 1
                            generation["model_called"] = True
                            started = time.monotonic()
                            generation["started_at_utc"] = datetime.now(timezone.utc).isoformat()
                            transport = "local_qwen4" if isinstance(actual_client, Qwen4TextClient) else "api"
                            generation["transport"] = transport
                            event(transport, "calling", sdk_max_retries=0)
                            raw_response = _response_dict(_invoke(actual_client, request))
                            event(transport, "completed", elapsed_seconds=round(time.monotonic() - started, 6))
                            generation["elapsed_seconds"] = round(time.monotonic() - started, 6)
                    generation.update(response_received=True, usage=copy.deepcopy(raw_response.get("usage")),
                                      usage_source="replayed_response" if operation == "replay" else "live_response")
                    choices = raw_response.get("choices") or []
                    if choices and isinstance(choices[0], dict):
                        generation["finish_reason"] = choices[0].get("finish_reason")
                    if folder:
                        _save(folder / "response.json", raw_response)
                        choices = raw_response.get("choices") or []
                        message = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
                        if not isinstance(message, dict):
                            message = {}
                        for name, value in (("llm_final_answer.txt", message.get("content")),
                                            ("llm_thinking.txt", message.get("reasoning_content"))):
                            (folder / name).write_text(value if isinstance(value, str) else "", encoding="utf-8")
                    decoded = decode_response(raw_response, prepared)
                    # The shared decoder also understands saved historical axis pairs.
                    # Never promote those outputs to new spatial_answers_v2 results.
                    if operation == "live" and decoded.get("model_answer_format") == "legacy_axis_pair":
                        answer.update(status="invalid_response", model_answer_format="legacy_axis_pair",
                                      raw_answer=decoded["raw_answer"], finish_reason=decoded["finish_reason"],
                                      strict_json_valid=False)
                        feedback.append(_feedback("spatial_evidence", "obsolete_answer_format",
                                                  "实时问答只接受 spatial_answers_v2，旧答案仅供回放。"))
                    else:
                        answer = decoded
                        feedback.extend(answer.pop("feedback", []))
                    event("answer", answer["status"])
                except _ContextOverflow as error:
                    answer.update(status="context_error", target_ids=None,
                                  raw_target_ids=None, objects=[])
                    feedback.append(_feedback("context", "context_budget_exceeded",
                                              "完整输入与输出预算超出上下文，已阻断调用；未截断任何证据。",
                                              input_tokens=generation["input_tokens"],
                                              max_tokens=cfg.max_tokens, max_model_len=cfg.max_model_len))
                    generation["error"] = str(error)
                    event("context", "context_error")
                except Exception as error:
                    error_status = ("replay_error" if operation == "replay" else
                                    "generation_error" if generation.get("transport") == "local_qwen4" else
                                    "api_error" if trace["model_called"] else "configuration_error")
                    answer.update(status=error_status,
                                  target_ids=None, raw_target_ids=None, objects=[])
                    feedback.append(_feedback("replay" if operation == "replay" else generation.get("transport", "preflight"),
                                              "response_unavailable", "未取得可用的完整响应；不会自动重试。",
                                              error=type(error).__name__ + ": " + str(error)))
                    generation["error"] = type(error).__name__ + ": " + str(error)
                    if trace["model_called"]:
                        generation["elapsed_seconds"] = round(time.monotonic() - started, 6)
                    event("response", answer["status"], elapsed_seconds=round(time.monotonic() - started, 6))
    answer.update(sample_id=sample_id, query=query, execution_mode=operation,
                  replay_only=operation == "replay", model_called=trace["model_called"],
                  model_call_count=trace["model_call_count"], feedback=feedback)
    if folder:
        generation["status"] = answer["status"]
        _save(folder / "generation.json", generation)
        _save(folder / "answer.json", answer)
        _save(folder / "feedback.json", feedback)
        _save(folder / "trace.json", trace)
    return {**copy.deepcopy(answer), "answer": answer, "prepared": prepared,
            "request": request, "response": raw_response, "trace": trace,
            "output_dir": str(folder) if folder else None}


def prepare_query(query, text, config=None, *, sample_id=None, output_dir=None):
    """Prepare a reviewable request without connecting to any service."""
    return _execute(query, text, config, operation="prepare", sample_id=sample_id,
                    output_dir=output_dir)


def run_query(query, text, config=None, *, client=None, response=None, replay=False,
              sample_id=None, output_dir=None):
    """Run one request, or explicitly replay one saved response without inference."""
    return _execute(query, text, config, operation="replay" if replay else "live",
                    client=client, response=response, sample_id=sample_id, output_dir=output_dir)


def execute_record(record, operation, config=None, *, client=None, response=None,
                   sample_id=None, output_dir=None):
    """CLI adapter for plain or legacy records; extra labels never enter prompts."""
    try:
        query, text, supplied_id = extract_input(record)
        selected_id = supplied_id if supplied_id is not None else sample_id
        error = None
    except (ValueError, TypeError, RecursionError) as exc:
        query, text, selected_id, error = None, None, sample_id, str(exc)
    return _execute(query, text, config, operation=operation, client=client,
                    response=response, sample_id=selected_id, output_dir=output_dir,
                    raw_input=record, input_error=error)
