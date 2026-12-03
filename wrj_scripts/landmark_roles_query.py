"""Text-only reference-role decomposition for the three-path experiment.

The original center_v1 parser remains frozen. Its single-reference grammar is
reused verbatim. Multi-reference support is deliberately a bounded extension:
an explicit conjunction of independently locatable references, each with a
center-relative direction and one shared target category (all matching targets).
No observed IDs, coordinates, labels, edges, or final answers enter this parser.
Unsupported grammar fails closed, never silently dropping a reference or clause.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from rs_agent.query_graph import ALIASES, QueryGraphError, parse_query


TIE_LABELS = {"leftmost": "左", "rightmost": "右", "top": "上", "bottom": "下"}
_NOUNS = re.compile("|".join(re.escape(a) for a in sorted(
    {alias for aliases in ALIASES.values() for alias in aliases},
    key=lambda a: (-len(a), a))), re.I)
_DIRECTION = (
    r"(?:左上(?:方|侧)?|右上(?:方|侧)?|左下(?:方|侧)?|右下(?:方|侧)?|"
    r"左侧|左边|左方|右侧|右边|右方|上方|上面|上侧|下方|下面|下侧)"
)
_TIE = r"(?:[（(]以[左右上下]边为先[）)])?"
# Every clause must carry its own complete reference and direction. A comma
# or enumerative connector never licenses dropping an unparsed clause.
_SEPARATOR = re.compile(r"[、,，]?(?:并且|同时|以及|且|和)|[、,，]")
_AFTER_REFERENCE = re.compile(r"的?" + _TIE + r"的?" + _DIRECTION + r"的?")
_AFTER_LAST_REFERENCE = re.compile(r"的?" + _TIE + r"的?" + _DIRECTION +
                                   r"的?(?:所有|全部|哪些)?(?:的)?")
_COMMAND = r"(?:请)?(?:帮我)?(?:找到|找出|标出|标记|圈出|寻找|把|将)?(?:图中|图片中|图像中)?"
_TARGET_SUFFIX = re.compile(r"(?:标出来|标出|圈出来|圈出|有哪些|有哪些呢|吗|呢)?[。？?!！]*")


def _unsupported(code, message, *, original_error=None):
    result = {
        "status": "unsupported_query", "roles": [], "target_category": None,
        "constraints": [], "conjunction": None, "rank": None, "top_k": None,
        "all": None, "landmark_count": 0, "error_code": code, "error": message,
    }
    if original_error is not None:
        result["single_parser_error_code"] = original_error.code
    return result


def _role_from_spec(spec, index):
    expression = spec["reference_expression"]
    tie = spec["reference_tie_break"]
    if tie is not None:
        # Exact v3 behavior: restore an explicit tie-break stripped by the
        # existing parser, not a target-side condition or an inferred value.
        expression += f"（以{TIE_LABELS[tie]}边为先）"
    role = {
        "role_id": f"L{index}", "reference_expression": expression,
        "reference_category": spec["reference_category"],
        "reference_mode": spec["reference_mode"], "reference_tie_break": tie,
    }
    constraint = {"role_id": role["role_id"], "direction": spec["direction"]}
    return role, constraint


def _ready(specs):
    roles, constraints = zip(*(_role_from_spec(spec, i) for i, spec in enumerate(specs, 1)))
    return {
        "status": "ready", "roles": list(roles), "target_category": specs[0]["target_category"],
        "constraints": list(constraints), "conjunction": "and" if len(specs) > 1 else None,
        "rank": specs[0]["rank"], "top_k": specs[0]["top_k"], "all": specs[0]["all"],
        "landmark_count": len(specs),
    }


def _strip_position_prefix(clause, first):
    """Accept optional '位于'/'在' before a reference, not arbitrary rewrites."""
    if first:
        match = re.match(r"^(" + _COMMAND + r")(?:位于|在)", clause)
        return match.group(1) + clause[match.end():] if match else clause
    return re.sub(r"^(?:位于|在)", "", clause)


def parse_landmark_roles(query):
    """Return an auditable role plan, or explicit unsupported status.

    Examples of supported multi-reference queries:
      找到最上方篮球场右侧且最下方网球场左侧的所有车辆。
      找到最左侧篮球场右侧、最右侧篮球场左侧的所有车辆。
    All references must be independent unique/extremal descriptions and each
    must constrain the same target; rank/OR/negation/dependency/between are
    intentionally unsupported in this first multi-reference grammar.
    """
    try:
        single = parse_query(query)
    except QueryGraphError as error:
        single_error = error
    else:
        return _ready([single])

    if not isinstance(query, str) or not query.strip():
        return _unsupported(single_error.code, str(single_error), original_error=single_error)

    q = re.sub(r"\s+", "", query)
    clauses = _SEPARATOR.split(q)
    if len(clauses) < 2:
        return _unsupported(single_error.code, str(single_error), original_error=single_error)

    # Exact shared target is the final category mention in the final clause.
    # Reject partial requests like 'A右侧的车且B左侧的船' or nested references.
    final_mentions = list(_NOUNS.finditer(clauses[-1]))
    if len(final_mentions) != 2 or not _TARGET_SUFFIX.fullmatch(clauses[-1][final_mentions[-1].end():]):
        return _unsupported("unsupported_multi_landmark_syntax", "多地标查询必须共享一个末尾目标类别。",
                            original_error=single_error)
    target_mention = final_mentions[-1]
    target_term = target_mention.group()
    clauses[-1] = clauses[-1][:target_mention.start()]

    specs = []
    reference_keys = set()
    for i, raw_clause in enumerate(clauses):
        clause = _strip_position_prefix(raw_clause, first=(i == 0))
        references = list(_NOUNS.finditer(clause))
        if len(references) != 1:
            return _unsupported("unsupported_multi_landmark_syntax", f"第 {i+1} 条约束应包含一个独立地标。",
                                original_error=single_error)
        ref = references[0]
        after_ref = clause[ref.end():]
        relation_pattern = _AFTER_LAST_REFERENCE if i == len(clauses) - 1 else _AFTER_REFERENCE
        if not relation_pattern.fullmatch(after_ref):
            return _unsupported("unsupported_multi_landmark_constraint", f"第 {i+1} 条约束超出独立地标方位合取语法。",
                                original_error=single_error)
        # '距/离' can be stripped as an introductory phrase by the frozen
        # parser; disallow those in a multi-reference role description to
        # avoid pretending nested/dependent relations are independent.
        if any(word in clause[:ref.start()] for word in ("距", "离", "或", "不", "并非")):
            return _unsupported("unsupported_multi_landmark_reference", f"第 {i+1} 个地标不是独立定位描述。",
                                original_error=single_error)
        if i > 0 and re.match(r"^(?:请|帮我|找到|找出|标出|标记|圈出|寻找|把|将)", clause):
            return _unsupported("unsupported_multi_landmark_syntax", "不支持多个独立答题指令。",
                                original_error=single_error)
        try:
            spec = parse_query(clause + target_term)
        except QueryGraphError as error:
            return _unsupported("unsupported_multi_landmark_reference", f"第 {i+1} 个地标/方位无法解析：{error}",
                                original_error=single_error)
        if not spec["all"] or spec["rank"] is not None or spec["top_k"] is not None:
            return _unsupported("unsupported_multi_landmark_selection", "多地标版本暂不支持距离排序及数量约束。",
                                original_error=single_error)
        key = (spec["reference_category"], spec["reference_mode"], spec["reference_tie_break"])
        if key in reference_keys:
            return _unsupported("repeated_reference_description", "多个角色的定位描述等价，暂不自动合并或区分。",
                                original_error=single_error)
        reference_keys.add(key)
        specs.append(spec)

    if len({spec["target_category"] for spec in specs}) != 1:
        return _unsupported("unsupported_multi_landmark_target", "多地标版本要求同一目标类别。",
                            original_error=single_error)
    return _ready(specs)
