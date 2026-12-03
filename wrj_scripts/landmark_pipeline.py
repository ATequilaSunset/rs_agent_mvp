"""Shared spatial_v2 graph contract for WRJ reasoning (no legacy adapter).

Graph interchange is exactly the upstream schema and the native spatial answer
schema. Projection selects whole existing edge objects; no geometry is rebuilt.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from rs_agent.spatial_graph import SCHEMA_VERSION, validate_spatial_graph
from rs_agent.spatial_downstream import ANSWER_VERSION, decode_spatial_response, prepare_full_graph



def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

def _unique_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value

def _reject_constant(value):
    raise ValueError(f"not a JSON number: {value}")

def strict_json(raw):
    if not isinstance(raw, str):
        raise ValueError("expected textual JSON")
    return json.loads(raw, object_pairs_hook=_unique_keys, parse_constant=_reject_constant)

def read_record(record):
    """Validate the upstream JSONL record using its existing graph validator."""
    if not isinstance(record, dict) or not isinstance(record.get("id"), str) or not record["id"].strip():
        raise ValueError("record needs a nonempty string id")
    messages = record.get("messages")
    if not isinstance(messages, list) or len(messages) != 2:
        raise ValueError("record needs system and user messages")
    for msg, role in zip(messages, ("system", "user")):
        if not isinstance(msg, dict) or msg.get("role") != role or not isinstance(msg.get("content"), str):
            raise ValueError(f"invalid {role} message")
    payload = strict_json(messages[1]["content"])
    if not isinstance(payload, dict) or set(payload) != {"query", "TEXT"}:
        raise ValueError("expected query and TEXT")
    if not isinstance(payload["query"], str) or not payload["query"].strip():
        raise ValueError("empty query")
    validate_spatial_graph(payload["TEXT"])
    return payload


def project_graph(graph, select):
    """Keep full nodes, metadata, version and selected unmodified edge objects."""
    result = copy.deepcopy(graph)
    result["V"] = [copy.deepcopy(e) for e in graph["V"] if select(e)]
    # Since mask edges depend on the pair's intersection measurement, consumers
    # must select COMPLETE endpoint pairs rather than arbitrary mask edge types.
    validate_spatial_graph(result)
    return result


def project_incident_edges(graph, landmark_id):
    if landmark_id not in {node["id"] for node in graph["E"]}:
        raise ValueError("unknown landmark ID")
    return project_graph(graph, lambda e: landmark_id in (e["source"], e["target"]))


def prepare_answer_messages(full_messages):
    """Use the SAME answer contract and explanation as the native downstream."""
    body = strict_json(full_messages[1]["content"])
    validate_spatial_graph(body["TEXT"])
    system = (ROOT / "prompts/downstream_spatial_system.txt").read_text(encoding="utf-8").rstrip()
    return [{"role": "system", "content": system},
            {"role": "user", "content": compact(body)}]


def decode_answer(response, query, graph):
    prepared = prepare_full_graph(query, graph)
    result = decode_spatial_response(response, prepared)
    # Native decoder understands historical saved axis responses for replay.
    # New runs accept only the existing spatial_answers_v2 contract.
    if result.get("model_answer_format") not in (None, ANSWER_VERSION):
        result.update(status="invalid_response", target_ids=None, object_ids=None, objects=[],
                      answer_type=None, value=None, relation=None, angle_difference_deg=None,
                      feedback=[{"stage": "spatial_evidence", "code": "obsolete_answer_format",
                                 "message": "Use spatial_answers_v2 for new runs"}])
    return result


def route_for_counts(nodes, edges, *, max_nodes, max_edges,
                     full_prompt_tokens=None, answer_max_tokens=4096, max_model_len=40960,
                     route_policy="adaptive"):
    """Choose the experimental route, separately from per-request context checks.

    Adaptive routing requires both counts within thresholds and a fitting full
    prompt for direct inference. Fixed-policy ablations never switch routes;
    context overflow is handled by the request guard.
    """
    if route_policy in ("direct", "landmark"):
        return route_policy
    if route_policy != "adaptive":
        raise ValueError("route_policy must be adaptive, direct, or landmark")
    if nodes > max_nodes or edges > max_edges:
        return "landmark"
    if full_prompt_tokens is not None and full_prompt_tokens + answer_max_tokens > max_model_len:
        return "landmark"
    return "direct"

def _response_content(response):
    """Require a single normal completion; never consume hidden reasoning."""
    try:
        choices = response["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError("expected one completion choice")
        choice = choices[0]
        if choice["finish_reason"] != "stop":
            raise ValueError(f"non-stop completion: {choice['finish_reason']}")
        return strict_json(choice["message"]["content"])
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("malformed completion response") from error

def _landmark(response, node_ids):
    parsed = _response_content(response)
    if not isinstance(parsed, dict) or set(parsed) != {"status", "landmark_ids"}:
        raise ValueError("landmark response must contain exactly status and landmark_ids")
    status, ids = parsed["status"], parsed["landmark_ids"]
    if not isinstance(ids, list):
        raise ValueError("landmark_ids must be a list")
    if status == "found" and len(ids) == 1 and isinstance(ids[0], str) and ids[0] in node_ids:
        return status, ids[0]
    if status in ("no_landmark", "ambiguous") and not ids:
        return status, None
    raise ValueError("unknown, invalid or non-unique landmark response")

def _tokens(counter, messages):
    if counter is None:
        return None
    count = counter(messages)
    if type(count) is not int or count < 0:
        raise ValueError("token_counter must return a nonnegative integer")
    return count

def run_pipeline(record, complete, **kwargs):
    """Unified entry for direct and landmark-based reasoning."""
    if __package__:
        from .landmark_roles_pipeline import run_roles_pipeline
    else:
        from landmark_roles_pipeline import run_roles_pipeline
    return run_roles_pipeline(record, complete, **kwargs)

