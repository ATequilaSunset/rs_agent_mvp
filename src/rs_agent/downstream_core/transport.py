import copy
import json
import math
import re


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


def parse_content(response):
    content = response["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("Final content must be text")
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```", content.strip(), flags=re.I)
    value = json.loads(fence.group(1) if fence else content,
                       object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
    if not _finite_json(value):
        raise ValueError("Nonfinite response")
    return value, bool(fence)


def parse_planning_object(response):
    """Accept one terminal planning object. Never search past an earlier JSON candidate."""
    choice = response["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete planning response")
    content = choice["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("Planning content must be text")
    text = content.strip()
    start = re.search(r"[`{}\[\]]", text)
    if start is None or text[start.start()] not in "{`":
        raise ValueError("Expected a single terminal JSON object")
    body = text[start.start():]
    # parse_content consumes the entire suffix, rejects duplicate keys, NaN,
    # nested nonfinite values, and any trailing text or second JSON document.
    obj, fenced = parse_content({"choices": [{"message": {"content": body}}]})
    if not isinstance(obj, dict):
        raise ValueError("Expected a planning object")
    wrapper = None
    if start.start():
        wrapper = "prose_before_json_fence" if fenced else "prose_before_json"
    return obj, wrapper
