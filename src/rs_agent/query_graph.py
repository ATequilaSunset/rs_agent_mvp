"""Build a query-conditioned center graph without selecting the answer.

The public geometry contract is center_v1. Direction and distance facts in the
new graph are derived from observed E.bbox/center, rather than assuming that an
unversioned input V uses this contract. No dataset, task labels or gold is read.
"""
from __future__ import annotations

import copy
import math
import re


GEOMETRY_SEMANTICS = "center_v1"
ALIASES = {
    "airplane": ("飞机", "airplane", "plane"),
    "airport": ("机场", "airport"),
    "baseballfield": ("棒球场", "baseballfield", "baseball field"),
    "basketballcourt": ("篮球场", "basketballcourt", "basketball court"),
    "bridge": ("桥梁", "桥", "bridge"),
    "chimney": ("烟囱", "chimney"),
    "dam": ("水坝", "大坝", "dam"),
    "expressway-service-area": ("高速公路服务区", "服务区", "expressway-service-area", "expresswayservicearea"),
    "expressway-toll-station": ("高速公路收费站", "收费站", "expressway-toll-station", "expresswaytollstation"),
    "golffield": ("高尔夫球场", "高尔夫", "golffield", "golf field"),
    "groundtrackfield": ("田径场", "groundtrackfield", "ground track field"),
    "harbor": ("港口", "海港", "harbor"),
    "overpass": ("立交桥", "overpass"),
    "ship": ("船舶", "船只", "船", "ship", "boat"),
    "stadium": ("体育场", "stadium"),
    "storagetank": ("储油罐", "储罐", "storagetank", "storage tank"),
    "tenniscourt": ("网球场", "tenniscourt", "tennis court"),
    "trainstation": ("火车站", "铁路车站", "trainstation", "train station"),
    "vehicle": ("车辆", "汽车", "车", "vehicle", "car"),
    "windmill": ("风力发电机", "风车", "windmill", "wind turbine"),
    "helicopter": ("直升机", "helicopter"),
}
_ALIAS = {alias.casefold(): key for key, terms in ALIASES.items() for alias in terms}
_NOUNS = re.compile("|".join(re.escape(a) for a in sorted(_ALIAS, key=lambda x: (-len(x), x))), re.I)
_DIRECTIONS = {
    "左上方": "left_above", "左上侧": "left_above", "左上": "left_above",
    "右上方": "right_above", "右上侧": "right_above", "右上": "right_above",
    "左下方": "left_below", "左下侧": "left_below", "左下": "left_below",
    "右下方": "right_below", "右下侧": "right_below", "右下": "right_below",
    "左侧": "left", "左边": "left", "左方": "left",
    "右侧": "right", "右边": "right", "右方": "right",
    "上方": "above", "上面": "above", "上侧": "above",
    "下方": "below", "下面": "below", "下侧": "below",
}
_DIR_RE = re.compile("|".join(sorted(_DIRECTIONS, key=lambda x: -len(x))))
_MODES = {"最上方": "top", "最上面": "top", "最顶部": "top",
          "最下方": "bottom", "最下面": "bottom", "最底部": "bottom",
          "最左侧": "leftmost", "最左边": "leftmost", "最左方": "leftmost",
          "最右侧": "rightmost", "最右边": "rightmost", "最右方": "rightmost"}
_UNITS = "辆艘架座块个台处"
_NUMBERS = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
            "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_ATOMIC = {"left": (0, -1), "right": (0, 1), "above": (1, -1), "below": (1, 1)}


class QueryGraphError(ValueError):
    def __init__(self, status, code, message, **details):
        super().__init__(message)
        self.status, self.code, self.details = status, code, details


def _fail(status, code, message, **details):
    raise QueryGraphError(status, code, message, **details)


def _finite(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def canonical_category(value):
    if not isinstance(value, str):
        return None
    return _ALIAS.get(value.strip().casefold())


def _normalize_text(text):
    if not isinstance(text, dict) or not isinstance(text.get("E"), list) or not isinstance(text.get("V"), list):
        _fail("invalid_input", "invalid_text_schema", "TEXT 必须包含列表 E 和 V。")
    nodes, by_id, derived, dropped_fields, normalized_centers = [], {}, [], {}, []
    for position, raw in enumerate(text["E"]):
        if not isinstance(raw, dict):
            _fail("invalid_input", "invalid_node", "E 中对象必须是 JSON 对象。", position=position)
        node_id, category, bbox = raw.get("id"), raw.get("category"), raw.get("bbox")
        if not isinstance(node_id, str) or not node_id.strip() or node_id in by_id:
            _fail("invalid_input", "invalid_node_id", "对象 ID 必须非空且唯一。", position=position)
        if not isinstance(category, str) or not category.strip():
            _fail("invalid_input", "invalid_category", "对象类别必须非空。", object_id=node_id)
        if not isinstance(bbox, list) or len(bbox) != 4 or not all(_finite(v) for v in bbox):
            _fail("invalid_input", "missing_bbox", "需要原图像素 bbox=[xmin,ymin,xmax,ymax]。", object_id=node_id)
        if not (0 <= bbox[0] < bbox[2] and 0 <= bbox[1] < bbox[3]):
            _fail("invalid_input", "invalid_bbox", "bbox 必须非负、有序且具有正面积。", object_id=node_id)
        center = [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2]
        if not all(_finite(v) for v in center):
            _fail("invalid_input", "invalid_center", "bbox 无法产生有限中心坐标。", object_id=node_id)
        if "center" in raw:
            c = raw["center"]
            if not isinstance(c, list) or len(c) != 2 or not all(_finite(v) for v in c) or not all(math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-6) for a, b in zip(c, center)):
                _fail("invalid_input", "center_bbox_conflict", "center 与 bbox 中心不一致。", object_id=node_id)
            if c != center:
                normalized_centers.append(node_id)
            # Tolerance permits rounded input, but strict directional boundaries
            # always use the canonical bbox midpoint, never the rounded side.
        else:
            derived.append(node_id)
        node = {"id": node_id, "category": category, "bbox": copy.deepcopy(bbox), "center": center}
        extras = sorted(set(raw) - set(node))
        if extras:
            dropped_fields[node_id] = extras
        nodes.append(node)
        by_id[node_id] = node
    seen, ignored = set(), []
    for index, edge in enumerate(text["V"]):
        if not isinstance(edge, list) or len(edge) not in (3, 4) or not all(isinstance(v, str) for v in edge[:3]):
            _fail("invalid_input", "invalid_edge", "V 边必须具有字符串主体、关系和参照。", edge_index=index)
        a, relation, b = edge[:3]
        if a not in by_id or b not in by_id or a == b:
            _fail("invalid_input", "invalid_edge_endpoint", "V 的端点必须是两个不同的 E 对象。", edge_index=index)
        key = (a, relation, b)
        if key in seen:
            _fail("invalid_input", "duplicate_edge", "V 中存在重复关系。", edge_index=index)
        seen.add(key)
        if relation in _ATOMIC:
            if len(edge) != 3:
                _fail("invalid_input", "invalid_edge_arity", "方位边应有三个元素。", edge_index=index)
            axis, sign = _ATOMIC[relation]
            difference = by_id[a]["center"][axis] - by_id[b]["center"][axis]
            if difference * sign <= 0:
                _fail("invalid_input", "direction_evidence_conflict", "输入方位边与对象中心矛盾。", edge_index=index)
        elif relation == "dist_center_px":
            expected = math.dist(by_id[a]["center"], by_id[b]["center"])
            if len(edge) != 4 or not _finite(edge[3]) or edge[3] < 0 or not math.isclose(edge[3], expected, rel_tol=1e-9, abs_tol=1e-5):
                _fail("invalid_input", "distance_evidence_conflict", "输入中心距离与 E 中心矛盾。", edge_index=index)
        else:
            # Other semantics never silently become center geometry.
            if relation == "dist_box_px" and len(edge) != 4:
                _fail("invalid_input", "invalid_edge_arity", "旧框距离边也必须包含数值。", edge_index=index)
            if len(edge) == 4 and (not _finite(edge[3]) or edge[3] < 0):
                _fail("invalid_input", "invalid_edge_value", "关系数值必须有限且非负。", edge_index=index)
            ignored.append(index)
    return nodes, {"centers_derived_from_bbox": derived, "centers_normalized_to_bbox": normalized_centers,
                   "omitted_node_fields": dropped_fields,
                   "ignored_source_V_indices": ignored, "input_edge_count": len(text["V"])}


def parse_query(query):
    """Parse roles and operators only; never enumerate eligible/top-k answers."""
    if not isinstance(query, str) or not query.strip():
        _fail("invalid_input", "missing_query", "query 必须是非空字符串。")
    q = re.sub(r"\s+", "", query)
    unsupported = next((term for term in ("之间", "中间", "附近", "旁边", "内部", "里面", "包含", "朝向", "同向", "两侧") if term in q), None)
    if unsupported:
        _fail("unsupported_query", "unsupported_relation", "当前协议未定义该关系，不能静默退化为单参照方位题。", relation=unsupported,
              required_evidence="需要明确关系的几何定义及参照槽位；双参照题需保留参照对。")
    mentions = [(m.start(), m.end(), _ALIAS[m.group().casefold()], m.group()) for m in _NOUNS.finditer(q)]
    if len(mentions) < 2:
        _fail("unsupported_query", "unresolved_roles", "需要可辨识的参照类别和目标类别。")
    first, last = mentions[0], mentions[-1]
    middle_mentions = mentions[1:-1]
    if any(m[2] != first[2] for m in middle_mentions) or len(middle_mentions) > 1:
        _fail("unsupported_query", "multiple_reference_roles", "当前入口只支持一个参照角色，不能丢弃其他参照。")
    if middle_mentions and not re.search(r"[、,，]?(?:距离|距|离)这[" + _UNITS + r"]?" + re.escape(middle_mentions[0][3]), q[first[1]:last[0]]):
        _fail("unsupported_query", "multiple_reference_roles", "额外参照提及不是受支持的距离复指。")
    prefix, middle, suffix = q[:first[0]], q[first[1]:last[0]], q[last[1]:]
    prefix = re.sub(r"^(?:请)?(?:帮我)?(?:找到|找出|标出|标记|圈出|寻找|把|将)?(?:图中|图片中|图像中)?(?:距离|距|离)?", "", prefix)
    mode = next((value for term, value in _MODES.items() if prefix.startswith(term)), "unique")
    if mode != "unique":
        term = next(term for term, value in _MODES.items() if value == mode and prefix.startswith(term))
        prefix = prefix[len(term):]
    if not re.fullmatch(r"的?[那这]?[" + _UNITS + r"]?的?", prefix):
        _fail("unsupported_query", "unsupported_reference_description", "参照描述超出已验证语法，不能任意选参照。", description=q[:first[1]])
    tie = None
    tie_pattern = r"[（(]以([左右上下])边为先[）)]"
    ties = list(re.finditer(tie_pattern, middle))
    if len(ties) > 1:
        _fail("unsupported_query", "multiple_reference_tie_breaks", "存在多个并列优先条件，不能静默覆盖。")
    if ties:
        if middle[:ties[0].start()] not in ("", "的"):
            _fail("unsupported_query", "unsupported_tie_break_scope", "并列优先条件必须紧随参照描述，不能把目标条件用于参照消歧。")
        tie = {"左": "leftmost", "右": "rightmost", "上": "top", "下": "bottom"}[ties[0].group(1)]
        middle = re.sub(tie_pattern, "", middle)
    if suffix and not re.fullmatch(r"(?:标出来|标出|圈出来|圈出|有哪些|有哪些呢|吗|呢)?[。？?!！]*", suffix):
        _fail("unsupported_query", "unsupported_target_suffix", "目标后仍有未解析条件。", suffix=suffix)
    rank_terms = set(re.findall(r"最近|最远", middle))
    if len(rank_terms) > 1:
        _fail("unsupported_query", "conflicting_rank", "最近与最远不能混为同一选择条件。")
    rank = {"最近": "nearest", "最远": "farthest"}.get(next(iter(rank_terms), None))
    if rank and re.search("所有|全部|哪些", middle):
        _fail("unsupported_query", "conflicting_selection_scope", "数量排序与所有目标混合，选择范围需要明确。")
    count = re.search(r"([0-9]+|[一二两三四五六七八九十]+)[" + _UNITS + r"](?:的)?$", middle)
    top_k = None
    if count:
        token = count.group(1)
        if token.isdigit():
            top_k = int(token)
        elif len(token) == 1:
            top_k = _NUMBERS[token]
        elif re.fullmatch(r"十[一二三四五六七八九]?", token):
            top_k = 10 + (_NUMBERS[token[1]] if len(token) == 2 else 0)
        elif re.fullmatch(r"[二三四五六七八九]十[一二三四五六七八九]?", token):
            top_k = 10 * _NUMBERS[token[0]] + (_NUMBERS[token[2]] if len(token) == 3 else 0)
        else:
            _fail("unsupported_query", "invalid_selection_count", "不支持该数量表达。", expression=token)
        if not 1 <= top_k <= 1000:
            _fail("unsupported_query", "invalid_selection_count", "所需数量必须为正整数且不超过1000。")
        if rank is None:
            _fail("unsupported_query", "unspecified_selection_order", "指定数量而没有选择规则，无法任意挑选。")
    elif rank:
        top_k = 1
    matches = list(_DIR_RE.finditer(middle))
    axes = {}
    for match in matches:
        for atom in _DIRECTIONS[match.group()].split("_"):
            axis, sign = _ATOMIC[atom]
            if axis in axes and axes[axis] != sign:
                _fail("unsupported_query", "conflicting_direction", "同一轴包含互相冲突的方位条件。")
            axes[axis] = sign
    if not axes:
        _fail("unsupported_query", "missing_direction", "当前入口要求明确的中心点相对方位。")
    atoms = (["left" if axes[0] < 0 else "right"] if 0 in axes else []) + (["above" if axes[1] < 0 else "below"] if 1 in axes else [])
    # Reject unparsed content instead of dropping new conditions accidentally.
    residual = middle[:count.start()] + middle[count.end():] if count else middle
    residual = _DIR_RE.sub("", residual)
    if middle_mentions:
        residual = residual.replace(middle_mentions[0][3], "")
    residual = re.sub(r"最近|最远|所有|全部|有哪些|哪些|距离|以及|并且|且|同时|距|离|的|这|那|[、,，]|[" + _UNITS + r"]", "", residual)
    if residual:
        _fail("unsupported_query", "unparsed_condition", "问题包含当前未解析的约束。", remaining=residual)
    return {"reference_category": first[2], "target_category": last[2], "reference_mode": mode,
            "reference_tie_break": tie, "reference_expression": q[:first[1]],
            "direction": "_".join(atoms), "rank": rank, "top_k": top_k, "all": rank is None}


def _extremal(nodes, mode):
    axis = 1 if mode in ("top", "bottom") else 0
    best = (min if mode in ("top", "leftmost") else max)(n["center"][axis] for n in nodes)
    return [n for n in nodes if n["center"][axis] == best]


def center_bindings(query, nodes):
    """Resolve a single explicit center-relative query from observed nodes only."""
    spec = parse_query(query)
    refs = [n for n in nodes if canonical_category(n["category"]) == spec["reference_category"]]
    if not refs:
        _fail("needs_evidence", "missing_reference", "当前 E 未观察到所需参照类别。", category=spec["reference_category"])
    if spec["reference_mode"] != "unique":
        refs = _extremal(refs, spec["reference_mode"])
    if len(refs) > 1 and spec["reference_tie_break"]:
        refs = _extremal(refs, spec["reference_tie_break"])
    if len(refs) != 1:
        _fail("needs_evidence", "ambiguous_reference", "参照物无法唯一确定。", candidate_reference_ids=[n["id"] for n in refs])
    ref = refs[0]
    candidates = [n for n in nodes if canonical_category(n["category"]) == spec["target_category"] and n["id"] != ref["id"]]
    if not candidates:
        _fail("needs_evidence", "missing_target_category", "当前 E 没有所需目标候选，未检出不等于不存在。", category=spec["target_category"])
    return {**spec, "reference_id": ref["id"], "reference_ids": [ref["id"]],
            "candidate_ids": [n["id"] for n in candidates]}


def prepare_query_graph(query, text):
    """Normalize observed geometry, bind roles, and emit all candidate-to-ref facts."""
    base = {"status": "invalid_input", "query": query, "TEXT_star": None, "bindings": None,
            "geometry_semantics": GEOMETRY_SEMANTICS, "audit": {}, "feedback": []}
    try:
        nodes, audit = _normalize_text(text)
        bindings = center_bindings(query, nodes)
        by_id = {n["id"]: n for n in nodes}
        ref = by_id[bindings["reference_id"]]
        candidates = [by_id[i] for i in bindings["candidate_ids"]]
        edges = []
        for node in candidates:
            for relation, (axis, sign) in _ATOMIC.items():
                if (node["center"][axis] - ref["center"][axis]) * sign > 0:
                    edges.append([node["id"], relation, ref["id"]])
            edges.append([node["id"], "dist_center_px", ref["id"], math.dist(node["center"], ref["center"])])
        source_keys = {tuple(e[:3]) for e in text["V"]}
        audit.update(input_node_count=len(nodes), output_node_count=len(nodes), output_edge_count=len(edges),
                     E_order_preserved=True, node_ids_categories_bboxes_preserved=True,
                     geometry_policy="derive_center_v1_from_observed_E_bbox_or_consistent_center",
                     source_V_semantics_assumed=False, output_V_provenance="TEXT.E bbox/center; deterministic center_v1 geometry",
                     derived_relation_count=sum(tuple(e[:3]) not in source_keys for e in edges),
                     candidate_filter="category only; exclude reference; no direction or distance or top-k filtering",
                     labels_or_gold_read=False, observation_coverage="unknown; consistency does not certify detection completeness",
                     truncated=False)
        base.update(status="ready", TEXT_star={"E": nodes, "V": edges}, bindings=bindings, audit=audit)
        return base
    except QueryGraphError as error:
        base.update(status=error.status, feedback=[{"stage": "prepare", "code": error.code,
                                                  "message": str(error), "details": error.details}])
        return base


def check_answer(ids, prepared):
    """Post-check a returned answer against observed evidence; never repair it.

    This checker is separate from projection and runs only after the model has
    selected IDs. It can diagnose model conflicts, not unseen/missed detections.
    """
    feedback, checks = [], {}
    def issue(code, message, **details):
        feedback.append({"stage": "answer_validation", "code": code, "message": message, "details": details})
    if prepared.get("status") != "ready":
        issue("preparation_not_ready", "输入证据准备未完成。")
        return {"status": "answer_conflict", "feedback": feedback, "checks": checks}
    b = prepared["bindings"]
    if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids) or not set(ids) <= set(b["candidate_ids"]):
        issue("invalid_candidate_ids", "选择必须是当前全部类别候选中的唯一 ID。")
        return {"status": "answer_conflict", "feedback": feedback, "checks": checks}
    by_id = {n["id"]: n for n in prepared["TEXT_star"]["E"]}
    ref = by_id[b["reference_id"]]
    def eligible(nid):
        return all((by_id[nid]["center"][axis] - ref["center"][axis]) * sign > 0
                   for axis, sign in (_ATOMIC[a] for a in b["direction"].split("_")))
    qualified = [i for i in b["candidate_ids"] if eligible(i)]
    checks["selected_ids_satisfy_direction"] = all(eligible(i) for i in ids)
    if not checks["selected_ids_satisfy_direction"]:
        issue("selected_direction_conflict", "返回目标违反问题的中心点方位条件。", conflicting_ids=[i for i in ids if not eligible(i)])
    if b["all"]:
        checks["complete_qualified_set"] = set(ids) == set(qualified)
        checks["required_E_order"] = ids == qualified
        if not checks["complete_qualified_set"]:
            issue("incomplete_all_selection", "“所有”题没有返回全部且仅返回合格的已观察候选。")
        elif not checks["required_E_order"]:
            issue("selection_order_conflict", "“所有”题应保持 E 中顺序。")
    else:
        k = b["top_k"]
        checks["enough_qualified_evidence"] = len(qualified) >= k
        if len(qualified) < k:
            issue("insufficient_qualified_candidates", "当前已观察证据不足以给出所需数量，应返回 null。", required=k, observed=len(qualified))
        checks["requested_count"] = len(ids) == k
        if len(ids) != k:
            issue("selection_count_conflict", "返回数量与问题要求不符。", required=k, returned=len(ids))
        distance = lambda nid: math.dist(by_id[nid]["center"], ref["center"])
        distances = [distance(i) for i in ids]
        reverse = b["rank"] == "farthest"
        checks["distance_order"] = distances == sorted(distances, reverse=reverse)
        if not checks["distance_order"]:
            issue("selection_order_conflict", "返回 ID 的中心距离顺序不符。")
        if len(ids) == k and set(ids) <= set(qualified) and len(qualified) >= k:
            cutoff = sorted((distance(i) for i in qualified), reverse=reverse)[k - 1]
            strictly_better = {i for i in qualified if (distance(i) > cutoff if reverse else distance(i) < cutoff)}
            at_cutoff = {i for i in qualified if distance(i) == cutoff}
            checks["unique_cutoff"] = len(strictly_better) + len(at_cutoff) == k
            if not checks["unique_cutoff"]:
                issue("ambiguous_distance_cutoff", "第 k 位存在会改变答案集合的距离并列，当前问题未给出并列规则。")
            checks["global_top_k"] = strictly_better <= set(ids) and set(ids) <= strictly_better | at_cutoff
            if not checks["global_top_k"]:
                issue("selection_rank_conflict", "完整合格集合中仍有更符合最近/最远要求的候选。")
    checks["observation_coverage_certified"] = False
    return {"status": "answer_conflict" if feedback else "consistent", "feedback": feedback, "checks": checks}
