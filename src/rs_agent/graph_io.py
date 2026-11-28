"""Export and validate the exact two-message text-graph interchange format."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path


DIOR_CATEGORY_ZH = {
    "airplane": "飞机", "airport": "机场", "baseballfield": "棒球场",
    "basketballcourt": "篮球场", "bridge": "桥梁", "chimney": "烟囱",
    "dam": "水坝", "expresswayservicearea": "高速公路服务区",
    "expresswaytollstation": "高速公路收费站", "golffield": "高尔夫球场",
    "groundtrackfield": "田径场", "harbor": "港口", "overpass": "立交桥",
    "ship": "船", "stadium": "体育场", "storagetank": "储油罐",
    "tenniscourt": "网球场", "trainstation": "火车站", "vehicle": "车",
    "windmill": "风车",
}
_DIRECTIONS = {"left", "right", "above", "below"}
_DISTANCES = {"dist_center_px", "dist_box_px"}
_RELATIONS = _DIRECTIONS | _DISTANCES | {"inside", "same_heading", "different_heading"}


def _nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _exact_keys(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f"{label} must have exactly {sorted(keys)}")


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def load_system_template(reference_path) -> str:
    """Read the system text unchanged and require agreement across reference rows."""
    template = None
    with Path(reference_path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line, object_pairs_hook=_unique_keys)
                messages = record["messages"]
                if not isinstance(messages, list) or len(messages) != 2:
                    raise ValueError("expected exactly two messages")
                for message, role in zip(messages, ("system", "user")):
                    _exact_keys(message, ("role", "content"), "message")
                    if message["role"] != role or not _nonempty_string(message["content"]):
                        raise ValueError("invalid reference message")
                current = messages[0]["content"]
                if template is not None and current != template:
                    raise ValueError("reference system messages differ")
                template = current
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"invalid reference line {line_number}: {error}") from error
    if template is None:
        raise ValueError("reference contains no records")
    return template


def make_record(sample_id, question, nodes, edges, system_template) -> dict:
    """Keep graph geometry in E/V and all measurement provenance outside E."""
    if not all(_nonempty_string(value) for value in (sample_id, question, system_template)):
        raise ValueError("sample_id, question and system_template must be nonempty strings")
    entities = []
    for node in nodes:
        category = node["category"]
        if not _nonempty_string(category):
            raise ValueError("category must be a nonempty string")
        key = "".join(character for character in category.lower() if character.isalnum())
        entities.append({"id": node["id"], "category": DIOR_CATEGORY_ZH.get(key, category),
                         "bbox": copy.deepcopy(node["bbox"])})
    content = {"query": question, "TEXT": {"E": entities, "V": copy.deepcopy(edges)}}
    return {"id": sample_id, "messages": [
        {"role": "system", "content": system_template},
        {"role": "user", "content": json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"))},
    ]}


def validate_record(record, width, height, system_template=None) -> None:
    """Raise ValueError for protocol, bounds, endpoint, or geometric violations.

    Semantic inside/heading edges are supported by the interchange vocabulary;
    this structural validator cannot certify their evidence. The geometry
    producer deliberately never creates those edges.
    """
    if not all(_number(value) and value > 0 for value in (width, height)):
        raise ValueError("image width and height must be finite and positive")
    _exact_keys(record, ("id", "messages"), "record")
    if not _nonempty_string(record["id"]):
        raise ValueError("record id must be a nonempty string")
    messages = record["messages"]
    if not isinstance(messages, list) or len(messages) != 2:
        raise ValueError("record must have exactly system and user messages")
    for message, role in zip(messages, ("system", "user")):
        _exact_keys(message, ("role", "content"), "message")
        if message["role"] != role or not _nonempty_string(message["content"]):
            raise ValueError("invalid message role or content")
    if system_template is not None and messages[0]["content"] != system_template:
        raise ValueError("system template changed")
    try:
        content = json.loads(messages[1]["content"], object_pairs_hook=_unique_keys)
    except (TypeError, ValueError) as error:
        raise ValueError("user.content must be a JSON string with unique fields") from error
    _exact_keys(content, ("query", "TEXT"), "user payload")
    if not _nonempty_string(content["query"]):
        raise ValueError("query must be a nonempty string")
    graph = content["TEXT"]
    if isinstance(graph, dict) and graph.get("schema_version") == "spatial_v2":
        from .spatial_graph import validate_spatial_graph
        validate_spatial_graph(graph, width, height)
        return
    _exact_keys(graph, ("E", "V"), "TEXT")
    if not isinstance(graph["E"], list) or not isinstance(graph["V"], list):
        raise ValueError("E and V must be lists")
    boxes = {}
    for node in graph["E"]:
        _exact_keys(node, ("id", "category", "bbox"), "node")
        node_id = node["id"]
        if not _nonempty_string(node_id) or node_id in boxes or not _nonempty_string(node["category"]):
            raise ValueError("node IDs must be unique; IDs and categories must be strings")
        box = node["bbox"]
        if not isinstance(box, list) or len(box) != 4 or not all(_number(value) for value in box):
            raise ValueError("bbox requires four finite numeric coordinates")
        if not (0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height):
            raise ValueError("bbox must be ordered, positive-area and inside the image")
        boxes[node_id] = box
    seen = set()
    for edge in graph["V"]:
        if not isinstance(edge, list) or len(edge) not in (3, 4):
            raise ValueError("edge must be a list of length three or four")
        subject, relation, reference = edge[:3]
        if not all(isinstance(value, str) for value in edge[:3]) or relation not in _RELATIONS:
            raise ValueError("invalid edge IDs or relation")
        if subject not in boxes or reference not in boxes or subject == reference:
            raise ValueError("edge endpoints must exist and differ")
        key = (subject, relation, reference)
        if key in seen:
            raise ValueError("duplicate edge")
        seen.add(key)
        if len(edge) != (4 if relation in _DISTANCES else 3):
            raise ValueError("edge arity does not match relation")
        a, b = boxes[subject], boxes[reference]
        cx, cy = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
        conditions = {"left": cx < b[0], "right": cx > b[2], "above": cy < b[1], "below": cy > b[3]}
        if relation in _DIRECTIONS and not conditions[relation]:
            raise ValueError("direction edge contradicts bbox boundary semantics")
        if relation in _DISTANCES:
            if not _number(edge[3]) or edge[3] < 0:
                raise ValueError("distance must be finite and nonnegative")
            if relation == "dist_center_px":
                expected = math.hypot(cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2)
            else:
                expected = math.hypot(max(b[0] - cx, 0, cx - b[2]), max(b[1] - cy, 0, cy - b[3]))
            if not math.isclose(edge[3], expected, rel_tol=1e-9, abs_tol=1e-6):
                raise ValueError("distance contradicts bbox geometry")
