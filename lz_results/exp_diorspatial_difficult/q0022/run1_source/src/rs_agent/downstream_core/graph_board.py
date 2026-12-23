"""Model-planned row/column views on spatial_v2. Matrices are prompt text only."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from ..geometry import _iou
from ..spatial_graph import validate_spatial_graph
from ..spatial_operators import operator_guidance
from . import board_aggregates, board_selectors, board_tools
from .transport import parse_planning_object


KB = Path(__file__).resolve().parents[3] / "knowledge_base" / "downstream"
LAYERS = {
    "metric": ("dist_center_px", "axis_angle_difference"),
    "direction": ("horizontal", "vertical"),
    "topology": ("center_in_mask", "mask_inside", "mask_intersects", "mask_coverage_fraction", "berthed_at"),
}
AXES = {"horizontal": ("left", "right"), "vertical": ("above", "below")}
INTERSECTION = "intersection_area_px2"
MASK_LABELS = {"mask_inside", "mask_intersects"}
BERTH_OPERATIONS = {"berth_rank": "bboxes", "berth_count": "count"}

SELECTORS = """主体 target 只能写英文单数 category 和 description。保留主体的文字条件，不执行任何筛选，不给主体指定算子、属性过滤器或 ID。
只有参照写 role_id、英文单数 category、description 和有序数组 operators。按出现顺序编号 R1、R2 等。每个参照独立定位，先按类别和可选 filters 筛选，再依次执行每项 {"op":"算子名"}。
参照 filters 只允许 subtype、color、part_colors.top 等值筛选。卡车参照用 vehicle 和 {"subtype":"truck"}。
排或列用 top_row、bottom_row、left_column、right_column 先取整组。水平或竖直长轴用 horizontal_axis、vertical_axis。组内再用 leftmost、rightmost、topmost、bottommost 取位置极值。角落 top_left/top_right/bottom_left/bottom_right 要同时满足两个全局极值。掩码面积用 largest_area、smallest_area。唯一对象用 unique。"""

SELECT = SELECTORS + """
普通关系计划只返回 JSON，字段为 target、references、relations。主体是被查询对象。各项关系的 subject 固定为 target，reference 是角色名，同集合配对填 target。纯属性两个数组为空。先检查所有工具和集合运算，仅当全部不适用时返回 {"unsupported":"原因"}。不输出对象 ID 或答案。
例如“与最右侧码头距离最近的船”
{"target":{"category":"ship","description":"船"},"references":[{"role_id":"R1","category":"harbor","description":"最右码头","operators":[{"op":"rightmost"}]}],"relations":[{"board":"metric","subject":"target","reference":"R1","description":"中心距离最近"}]}"""

GATE = """只输出一个 JSON 对象。先问哪些对象确定无需计算。每板的主体类别行和参照类别列默认全开。只关闭有明确依据的行和列。其余全部保留。禁止按距离、夹角、方向、包含、排名或猜测的答案筛选。
{"revision":null,"gates":[{"board":"metric","layers":["dist_center_px"],"close_rows":"explicit_other_references","close_columns":"non_references"}]}
每个已选板写一项并选全所需层。不要列 ID 或指定保留集合。各板的角色由 relations 自动汇总。
close_rows 默认 none。仅在题目明确问其他对象（如 Which other、From the other、明确排除所有参照）时用 explicit_other_references，关闭已确定的同类参照行。配对、工具、停靠归属均用 none。
close_columns 在明确参照时用 non_references，只关掉该板所有参照之外的列。参照范围不确定用 none。配对和集合工具用 none，保留整组。
主体类别初始包含全部同类对象，包括同类参照。是否关闭参照行由本轮依据原题决定。原计划正确时 revision 为 null。类别与图不符或遗漏参照时用 {"reason":"修改依据","plan":完整修订版语义计划}，保留已有板、角色和比较。修订语法如下。
""" + SELECTORS
ANSWER = """下方 JSON 保留完整节点和元数据，V 仅以 Markdown 矩阵展示。每个表格按行主体相对列参照读取。
只引用表中原始关系名、值和单位。反向标记表示沿原边反向展示，引用时交换端点。自身、同坐标、未记录标签都不是关系边。
掩码整体包含和相交需引用 intersection_area_px2 及面积，未记录标签不等于否定。center_in_mask 的值是布尔值，无 unit。
按原题顺序检查所有参照和每个约束。定位框问题用 objects 返回目标 ID。方位题用 objects 返回主体 ID，reference_ids 写参照，引用双方 center 并在 reason 中说明方向。
定位提示的 target_candidates 是全部保留行。按原题核对主体自身的属性和位置限制，再判断关系。参照的定位条件只用于参照，不能再对主体取相同极值。按各参照角色对应的 ID 使用矩阵。两个对象的长轴是否垂直用 boolean、relation=perpendicular，引用 axis_angle_difference 原边。近似等距时对每个候选计算两列距离之差的绝对值，再与题定阈值比较。只对候选范围判断，距离、夹角或拓扑筛选与排序由你完成。完整包含先检查交集等于目标面积，再比较符合者。多个半径条件必须逐列核对，任一超限即淘汰。
问 OBB 长轴无向夹角数值时，用 answer_type="number"、unit="degree"、relation=null、calculation={"operation":"axis_angle_difference","operand_ids":["主体ID","参照ID"]}，引用原始夹角边，按题目精度提交数值。问哪一个夹角最小则比较全部有效候选的原始夹角，用 objects 与 relation=null。
属性路径从节点根开始。category、center、bbox 在根层。朝向使用 attributes.heading，禁止省略 attributes. 前缀。船头朝向不使用无向长轴。先写简短 reason，再写 answer。核对最终 answer 与解释一致。只输出一个符合原答案协议的 JSON。"""


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _messages(system, content):
    return [{"role": "system", "content": system}, {"role": "user", "content": content}]


def select_messages(query):
    summaries = {}
    for name in LAYERS:
        with (KB / f"{name}.md").open(encoding="utf-8") as file:
            summaries[name] = file.readline().strip()
    guide = (KB / "selection.md").read_text(encoding="utf-8")
    tools = """\n下列情况优先只返回一条工具调用 JSON，替代上述计划，不要同时写 target 或 references。
单类对象仅凭朝向等属性筛选用 read，例如 {"tool":"read","category":"airplane","attribute":"attributes.heading","mode":"values"}。
求同类对象最大或最小 OBB 长轴长度必须调用 read，attribute 为 attributes.axis_length_px，mode 为 max 或 min。其他属性只能用 values。
假设平移一个对象后统计同类中有邻居的对象数（含半径边界），先声明 edit 意图。description 原样保留待移动对象的完整位置描述，不做定位。radius_px 为邻居半径。示例：最左的车辆向上平移 80 像素，计数半径 100 像素，输出 {"tool":"edit","category":"vehicle","description":"最左的车辆","radius_px":100}。下一轮看到节点后再选择对象 ID 和位移。其他关系题继续用原计划。"""
    tools += """\n实际停靠归属涉及船集合与码头集合，优先返回一个操作。问哪个码头停靠船最多只返回 {"operation":"berth_rank"}。问全部码头共停靠几艘船只返回 {"operation":"berth_count"}。不要将一个集合写成 unique。船组紧凑度不使用停靠归属。"""
    tools += "\n集合统计、覆盖率、分组、两对象长轴差、四邻域、内场形状优先使用上文 aggregate，无需关系板也可以调用工具。"
    return _messages(guide + "\n" + SELECT + tools, compact({"query": query, "summaries": summaries}))


EDIT_GATE = """你负责在调用 edit 前，根据原题和 candidate_centers 确定唯一移动对象。中心为 [x,y]，x 越小越左，y 越小越上。
先写简短 edit_reason，引用移动对象原始中心。极值按对应坐标严格比较。角落位置同时看两个坐标，区分上排左侧与全图最上方。不要把移动方向当成原始位置。
然后填写 tool_call，object_id 必须是你选中的候选 ID。operation 为 translate。向右 delta_x 为正、向左为负，向下 delta_y 为正、向上为负，另一轴填 0。位移量与计数半径要分清。
最后提交整组 metric Gate，仅 dist_center_px，close_rows 和 close_columns 均为 none，revision 为 null。编辑 ID 只指定移动对象，保留全部同类用于计数。
仅输出如下结构的 JSON，按原题替换占位 ID 和位移量。
{"edit_reason":"选择该对象的依据","tool_call":{"tool":"edit","object_id":"实际ID","operation":"translate","delta_x":0,"delta_y":0},"revision":null,"gates":[{"board":"metric","layers":["dist_center_px"],"close_rows":"none","close_columns":"none"}]}
无法确定唯一对象时返回 {"needs_evidence":"原因"}。"""


def gate_messages(query, nodes, plan):
    selected = plan["selected_boards"]
    # selected has already passed the LAYERS allowlist.
    docs = [f"## {name}\n" + (KB / f"{name}.md").read_text(encoding="utf-8") for name in selected]
    plan["resolution"] = board_selectors.resolve(plan["semantic_plan"], nodes)
    if plan["resolution"]["errors"]:
        docs.append('定位错误无法修订时只返回 {"needs_evidence":"原因"}。')
    if "edit_intent" in plan:
        ids = plan["resolution"]["target"].get("ids", [])
        centers = {n["id"]: n["center"] for n in nodes if n["id"] in ids}
        return _messages(EDIT_GATE + "\n" + "\n".join(docs),
                         compact(dict(query=query, edit_intent=plan["edit_intent"], candidate_centers=centers,
                                      semantic_plan=plan["semantic_plan"], selected_boards=selected, E=nodes)))
    if plan.get("tool_call") or plan.get("operator"):
        docs.append('工具与集合操作的 revision 必须为 null，close_rows、close_columns 均为 none。')
        call = plan.get("tool_call", {})
        if call.get("operation") == "coverage":
            docs.append('覆盖率只用 topology 的 mask_coverage_fraction，分母对象在行。')
        elif call.get("operation") == "compact_groups":
            docs.append('完整排分组用 metric，同时包含 dist_center_px 和 axis_angle_difference。')
        elif "operator" in plan:
            docs.append('实际泊位观测在 V 中，按拓扑知识库提交集合 Gate，程序在投影时检查 V。')
    return _messages(GATE + "\n" + "\n".join(docs) + "\n直接输出 Gate JSON，禁止计算或解释。",
                     compact({"query": query, "semantic_plan": plan["semantic_plan"],
                              "selected_boards": selected, "resolution": plan["resolution"], "E": nodes}))


class PlanError(ValueError):
    def __init__(self, status, reason):
        self.status = status
        super().__init__(reason)


def _payload(response, status, refusal, fields, *, audit):
    try:
        obj, warning = parse_planning_object(response)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise PlanError(status, str(exc)) from exc
    if warning:
        if status == "invalid_gates":
            audit["transport_warning"] = "gate_" + warning
        else:
            audit["selection_transport_warning"] = warning
    if refusal and isinstance(obj, dict) and set(obj) == {refusal} and isinstance(obj[refusal], str) and obj[refusal].strip():
        raise PlanError("unsupported_query" if refusal == "unsupported" else refusal, obj[refusal])
    if status == "invalid_semantic_plan" and isinstance(obj, dict) and "tool" in obj:
        return obj
    if status == "invalid_semantic_plan" and isinstance(obj, dict) and set(obj) == {"operation"}:
        return obj
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise PlanError(status, f"Expected fields {fields}")
    return obj


def _description(obj, fields):
    return (isinstance(obj, dict) and set(obj) == set(fields)
            and all(isinstance(v, str) and v.strip() for v in obj.values()))


def _valid_list(values, allowed):
    return (isinstance(values, list) and all(isinstance(v, str) and v in allowed for v in values)
            and len(values) == len(set(values)))


def _validate_plan(semantic, *, internal=False, allow_set=False):
    error = "invalid_semantic_plan"
    if not isinstance(semantic, dict) or set(semantic) != {"target", "references", "relations"}:
        raise PlanError(error, "Expected target, references and relations")
    target, refs, relations = semantic["target"], semantic["references"], semantic["relations"]
    if internal:
        if not board_selectors.valid_selector(target, target=True):
            raise PlanError(error, "Invalid tool target")
    elif not _description(target, ("category", "description")):
        raise PlanError(error, "Board selection cannot filter target rows")
    if not isinstance(refs, list) or not isinstance(relations, list):
        raise PlanError(error, "Expected reference and relation arrays")
    roles = set()
    for i, ref in enumerate(refs, 1):
        if not board_selectors.valid_selector(ref, allow_set=allow_set) or ref["role_id"] != f"R{i}":
            raise PlanError(error, f"Invalid selector for R{i}")
        roles.add(ref["role_id"])
    used = set()
    for rel in relations:
        if (not _description(rel, ("board", "subject", "reference", "description"))
                or rel["subject"] != "target" or rel["board"] not in LAYERS):
            raise PlanError(error, "Invalid relation description, subject or board")
        role = rel["reference"]
        if role == "target":
            continue
        if role not in roles:
            raise PlanError(error, f"Undeclared reference {role}")
        used.add(role)
    if used != roles:
        raise PlanError(error, "Every reference must participate in a relation")
    return list(dict.fromkeys(rel["board"] for rel in relations))


def selection(response):
    plan = {}
    semantic = _payload(response, "invalid_semantic_plan", "unsupported", ("target", "references", "relations"), audit=plan)
    if "tool" in semantic:
        plan["edit_intent" if semantic["tool"] == "edit" else "tool_call"] = semantic
        try:
            semantic = board_tools.semantic_plan(semantic)
        except (TypeError, ValueError, OverflowError) as exc:
            raise PlanError("invalid_semantic_plan", str(exc)) from exc
    if "operation" in semantic:
        op = semantic["operation"]
        if not isinstance(op, str) or op not in BERTH_OPERATIONS:
            raise PlanError("invalid_semantic_plan", "Unknown berth operation")
        plan["operator"] = dict(operation=op, answer_kind=BERTH_OPERATIONS[op], cat="ship", region="harbor")
        semantic = dict(target=dict(category="ship", description="全部船", operator="all"),
                        references=[dict(role_id="R1", category="harbor", description="全部码头", operator="all")],
                        relations=[dict(board="topology", subject="target", reference="R1", description=op)])
    selected = _validate_plan(semantic, internal=bool(plan.keys() & {"tool_call", "edit_intent", "operator"}), allow_set="operator" in plan)
    plan.update(semantic_plan=semantic, selected_boards=selected)
    return plan


def _revise(original, revision):
    if revision is None:
        return original
    if (not isinstance(revision, dict) or set(revision) != {"reason", "plan"}
            or not isinstance(revision["reason"], str) or not revision["reason"].strip()):
        raise PlanError("invalid_revision", "A revision requires a reason and a complete plan")
    updated = revision["plan"]
    boards = _validate_plan(updated)

    def comparisons(plan):
        return Counter((r["board"], r["reference"]) for r in plan["relations"])

    before = comparisons(original)
    if set(boards) != {b for b, _ in before} or before - comparisons(updated):
        raise PlanError("invalid_revision", "Revisions cannot drop boards or reference comparisons")
    return updated


def _explicit_others(query, category):
    """Require a target-scope cue, not e.g. 'each other' or 'one other neighbor'."""
    if re.search(r"(?:^|[.?!]\s+)exclude (?:the |all )?(?:\w+ )?reference(?:s| \w+s)\b|(?:^|[。？！])排除[^。？]{0,10}参照", query, re.I):
        return True
    for match in re.finditer(r"\b(?:which|among the|from the|all|every) (?:other|remaining) (\w+(?:[ -]\w+){0,3})", query.lower()):
        words = match[1].split()
        for end in range(1, len(words) + 1):
            label = " ".join(words[:end])
            if any(board_selectors.same_category(name, category) for name in (label, label.removesuffix("s"))):
                return True
    return False


def _expand_gates(expressions, semantic, resolved, query):
    """Compile exclusions once. A model can neither enumerate nor rank the rows to keep."""
    expected = {r["board"] for r in semantic["relations"]}
    if not isinstance(expressions, list) or len(expressions) != len(expected):
        raise PlanError("invalid_gates", "Expected one gate per selected board")
    target = resolved["target"]["ids"]
    refs = resolved["references"]
    bindings = resolved["bindings"]
    sets = resolved.get("set_bindings", {})
    # A pair comparison needs the whole class, including any fixed references.
    allow_other = (bindings and not sets and not resolved["errors"]
                   and not any(r["reference"] == "target" for r in semantic["relations"])
                   and _explicit_others(query, semantic["target"]["category"]))
    gates, decisions = [], []
    for expr in expressions:
        if not isinstance(expr, dict) or set(expr) != {"board", "layers", "close_rows", "close_columns"}:
            raise PlanError("invalid_gates", "Expected board, layers and exclusion policies")
        board, layers = expr["board"], expr["layers"]
        if (not isinstance(board, str) or board not in expected or not layers
                or not _valid_list(layers, LAYERS[board])
                or expr["close_rows"] not in ("none", "explicit_other_references")
                or expr["close_columns"] not in ("none", "non_references")):
            raise PlanError("invalid_gates", "Invalid board, layer or exclusion policy")
        expected.remove(board)
        if (sets and layers != ["berthed_at"]) or (not sets and "berthed_at" in layers):
            raise PlanError("invalid_gates", "Berth layers require a set-valued harbor role")
        closed = set(bindings.values()) if allow_other and expr["close_rows"] == "explicit_other_references" else set()
        rows = [key for key in target if key not in closed]
        used = {r["reference"] for r in semantic["relations"] if r["board"] == board}
        if "target" in used:
            gates.append(dict(board=board, layers=layers, mode="candidate_pair", rows=rows, columns=rows.copy()))
            decisions.append(dict(board=board, roles=["target"], closed_rows=[], closed_columns=[]))
        roles = [rid for rid in refs if rid in used]
        if not roles:
            continue
        domain = list(dict.fromkeys(key for rid in roles for key in refs[rid]["category"]))
        possible = []
        for rid in roles:
            if rid in bindings:
                possible.append(bindings[rid])
            elif rid in sets:
                possible.extend(sets[rid])
            else:
                # Never turn a tie or a missing measurement into a guessed binding.
                possible.extend(refs[rid]["category"])
        specific = list(dict.fromkeys(possible))
        columns = specific if expr["close_columns"] == "non_references" or sets else domain
        mode = "set_reference" if sets else "single_reference" if len(roles) == 1 else "multi_reference"
        gates.append(dict(board=board, mode=mode, layers=layers, rows=rows, columns=columns))
        active = set(columns)
        decisions.append(dict(board=board, roles=roles, closed_rows=[k for k in target if k in closed],
                              closed_columns=[k for k in domain if k not in active]))
    return gates, decisions


def gate_plan(response, plan, nodes, query):
    editing = "edit_intent" in plan
    refusal = "needs_evidence" if editing or plan["resolution"]["errors"] else None
    fields = ("revision", "gates", "edit_reason", "tool_call") if editing else ("revision", "gates")
    obj = _payload(response, "invalid_gates", refusal, fields, audit=plan)
    plan.update(revision=obj["revision"], gate_expressions=obj["gates"])
    if (editing or plan.get("tool_call") or plan.get("operator")) and obj["revision"] is not None:
        raise PlanError("invalid_revision", "A Gate cannot change a tool or operation")
    semantic = _revise(plan["semantic_plan"], obj["revision"])
    original = plan["resolution"]
    resolved = original if obj["revision"] is None else board_selectors.resolve(semantic, nodes)
    if original["target"].get("category") and original["target"]["category"] != resolved["target"].get("category"):
        raise PlanError("invalid_revision", "Cannot change an observed target domain")
    if any(resolved["bindings"].get(rid) != key for rid, key in original["bindings"].items()):
        raise PlanError("invalid_revision", "Cannot replace an already resolved reference")
    plan.update(effective_plan=semantic, effective_resolution=resolved)
    gates, decisions = _expand_gates(obj["gates"], semantic, resolved, query)
    plan.update(gates=gates, exclusions=decisions, bindings=resolved["bindings"])
    if resolved["errors"]:
        raise PlanError("needs_evidence", compact(resolved["errors"]))
    if any(not gate["rows"] or len(set(gate["rows"] + gate["columns"])) < 2 for gate in gates):
        raise PlanError("needs_evidence", "No distinct pair available for comparison")
    if editing:
        reason = obj["edit_reason"]
        if not isinstance(reason, str) or not reason.strip():
            raise PlanError("invalid_bindings", "Missing edit binding rationale")
        if any(g["close_rows"] != "none" or g["close_columns"] != "none" for g in obj["gates"]):
            raise PlanError("invalid_gates", "A translation must keep the whole class")
        try:
            board_tools.validate_translation(obj["tool_call"], resolved["target"]["ids"], query,
                                             plan["edit_intent"]["radius_px"])
        except (ValueError, OverflowError) as exc:
            raise PlanError("invalid_bindings", str(exc)) from exc
        plan.update(edit_reason=reason, tool_call=obj["tool_call"])
    if "set_bindings" in resolved:
        plan["set_bindings"] = resolved["set_bindings"]


def _edge_index(edges):
    index = {(e["source"], e["relation"], e["target"]): i for i, e in enumerate(edges)}
    for i, e in enumerate(edges):
        if e.get("symmetric") or e["relation"] == "dist_center_px":
            index.setdefault((e["target"], e["relation"], e["source"]), i)
    return index


def _header(value):
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _berth_candidates(rows, columns, nodes, lookup, edges):
    """Geometry prioritizes inspection only. Never derive a berth edge from a box."""
    candidates = {}
    unique_counts = dict.fromkeys(columns, 0)
    missing, ambiguous, outside = [], [], {}
    observed = 0
    for ship in rows:
        hits = []
        for harbor in columns:
            overlap = _iou(nodes[ship]["bbox"], nodes[harbor]["bbox"])
            if overlap > 0:
                hits.append(harbor)
            index = lookup.get((ship, "berthed_at", harbor))
            if index is not None:
                observed += 1
                if edges[index]["value"] and not overlap:
                    outside.setdefault(ship, []).append(harbor)
        candidates[ship] = hits
        if len(hits) == 1:
            unique_counts[hits[0]] += 1
        elif hits:
            ambiguous.append(ship)
        else:
            missing.append(ship)
    # A diagnostic ranking, never a substitute for measured berth assignments.
    ranking = sorted(columns, key=lambda k: -unique_counts[k])
    return dict(rule="HBB IoU > 0", candidates_by_ship=candidates,
                candidate_leaders=[k for k in ranking if unique_counts[k] and unique_counts[k] == unique_counts[ranking[0]]],
                unobserved_pairs=len(rows) * len(columns) - observed,
                total_pairs=len(rows) * len(columns), candidate_pairs=sum(map(len, candidates.values())),
                unique_candidate_counts=unique_counts, unmatched_ships=missing, ambiguous_ships=ambiguous,
                observed_pairs=observed, observed_positive_outside_candidates=outside)


def project(graph, gates):
    """Select original edge indices per rectangular gate, then union in source order."""
    edges = graph["V"]
    lookup = _edge_index(edges)
    nodes = {n["id"]: n for n in graph["E"]}
    keep, missing, tables = set(), [], []
    berth = None

    def cell(layer, a, b):
        if a == b:
            return "自身"
        for rel in AXES.get(layer, (layer,)):
            idx = lookup.get((a, rel, b))
            if idx is None:
                continue
            keep.add(idx)
            edge = edges[idx]
            value = compact(edge["value"]) if "value" in edge else rel
            return value if edge["source"] == a else value + " (反向)"
        if layer in MASK_LABELS:
            # These labels are positive-only. Intersection and areas carry the measurement.
            return "未记录标签"
        if layer in AXES:
            axis = 0 if layer == "horizontal" else 1
            if nodes[a]["center"][axis] == nodes[b]["center"][axis]:
                return "同坐标"
        missing.append({"row": a, "column": b, "layer": layer})
        return "缺测"

    for gate in gates:
        rows, cols = gate["rows"], gate["columns"]
        if gate["mode"] == "set_reference":
            berth = _berth_candidates(rows, cols, nodes, lookup, edges)
            # Keep all original visual observations, including negatives and
            # positives outside the geometric shortlist, for the shared checker.
            lines = ["### HBB 相交候选（仅供核查，不代表停靠）", "", "| 船 | 候选码头 |", "|---|---|"]
            for ship, hits in berth["candidates_by_ship"].items():
                lines.append(f"| {_header(ship)} | {', '.join(map(_header, hits)) or '无'} |")
            tables.append("\n".join(lines))
        layers = list(gate["layers"])
        if MASK_LABELS.intersection(layers) or "mask_coverage_fraction" in layers:
            # The shared spatial_v2 validator verifies ratios against the original intersection.
            layers.append(INTERSECTION)
        for layer in layers:
            unit = {"dist_center_px": "pixel", "axis_angle_difference": "degree",
                    INTERSECTION: "pixel^2", "mask_coverage_fraction": "fraction"}.get(layer)
            title = f"### {gate['board']} / {layer}" + (f" ({unit})" if unit else "")
            lines = [title, "", "| 主体 / 参照 | " + " | ".join(map(_header, cols)) + " |",
                     "|" + "---|" * (len(cols) + 1)]
            for row in rows:
                cells = [cell(layer, row, col) for col in cols]
                lines.append(f"| {_header(row)} | " + " | ".join(cells) + " |")
            tables.append("\n".join(lines))

    indices = sorted(keep)
    view = {**graph, "V": [edges[i] for i in indices]}
    validate_spatial_graph(view)
    audit = {"mode": "graph_board", "source_edges": len(edges), "kept_edges": len(indices),
             "source_nodes": len(nodes), "kept_nodes": len(nodes), "retained_edge_indices": indices,
             "missing_in_source": missing, "status": "needs_evidence" if missing else "complete"}
    if berth is not None:
        audit["berth_candidates"] = berth
    return view, audit, "\n\n".join(tables)


def answer_messages(system, prepared):
    graph = prepared["TEXT_star"]
    # No second copy of the edge list in the prompt. Verification still sees spatial_v2.
    content = compact({"query": prepared["query"], **{k: v for k, v in graph.items() if k != "V"}})
    plan = prepared["board_plan"]
    if plan.get("set_bindings"):
        hints = {"ships": plan["gates"][0]["rows"], "harbors": plan["set_bindings"]["R1"]}
        content += "\n定位提示 " + compact(hints)
    elif plan["gates"]:
        hints = {"target_candidates": list(dict.fromkeys(k for gate in plan["gates"] for k in gate["rows"])),
                 "references": [{**role, "id": plan["bindings"][role["role_id"]]}
                                for role in plan["effective_plan"]["references"]]}
        content += "\n定位提示 " + compact(hints)
    instructions = system + "\n" + ANSWER
    if "operator" in plan:
        instructions += "\n" + operator_guidance(plan["operator"])
        instructions += " 用 objects 提交目标 ID。berthed_at 引用原图有向布尔边，relation=null。禁止将 HBB 相交作为停靠证据。"
    if "tool_call" in plan:
        call = plan["tool_call"]
        instructions += "\n" + board_tools.answer_instructions(call)
        # A translated task must not expose the original distances as current ones.
        context = compact({"tool_call": call, "tool_result": prepared["tool_result"]})
    else:
        context = prepared["board_markdown"] or "仅使用节点属性。"
    return _messages(instructions, content + "\n\n" + context)


def answer_schema():
    """Ordered generation for spatial_answers_v2. Keep graph validation in the shared decoder."""
    text = {"type": "string"}
    ids = {"type": "array", "items": text}
    null = {"type": "null"}

    def record(fields, optional=()):
        return {"type": "object", "properties": fields,
                "required": [key for key in fields if key not in optional], "additionalProperties": False}

    node = record(dict(kind={"const": "node"}, object_id=text, attribute=text, value={}))
    edge = record(dict(kind={"const": "edge"}, source=text, relation=text, target=text,
                       value={}, unit=text, symmetric={"type": "boolean"}, provenance={}),
                  ("value", "unit", "symmetric", "provenance"))
    evidence = {"type": "array", "items": {"anyOf": [node, edge]}}
    calculation = record(dict(operation=text, operand_ids=ids, gsd_m_per_pixel={"type": "number"}),
                         ("gsd_m_per_pixel",))

    def branch(kind, value):
        # XGrammar compiles properties in insertion order. Both keys are
        # required in every branch, even for an empty selection or a null claim.
        fields = dict(answer_type={"const": kind}, reason={"type": "string", "minLength": 1},
                      answer={"anyOf": [value, null]})
        if kind == "number":
            fields.update(unit=text, calculation={"anyOf": [calculation, null]})
        fields.update(reference_ids=ids, relation={"anyOf": [text, null]}, evidence=evidence)
        return record(fields, ("reference_ids", "relation"))

    return {"anyOf": [branch("objects", ids), branch("boolean", {"type": "boolean"}),
                      branch("number", {"type": "number"})]}


def planning_schema(stage, *, resolution_errors=False, edit_ids=None):
    """Constrain the local decoder's syntax. Runtime validation still checks graph semantics."""
    def record(required, optional=None):
        return {"type": "object", "properties": {**required, **(optional or {})},
                "required": list(required), "additionalProperties": False}

    def array(items):
        return {"type": "array", "items": items}

    def choices(values):
        return {"type": "string", "enum": sorted(values)}

    text = {"type": "string"}

    allowed = board_selectors.SINGLE | board_selectors.BANDS.keys() | board_selectors.AXES.keys()
    filters = record({}, {k: text for k in sorted(board_selectors.FILTERS)})
    reference = record(dict(role_id=text, category=text, description=text,
                            operators=array(record({"op": choices(allowed)}))), {"filters": filters})
    target = record(dict(category=text, description=text))
    relation = record(dict(board=choices(LAYERS), subject=choices(["target"]), reference=text, description=text))
    plan = record(dict(target=target, references=array(reference), relations=array(relation)))
    if stage == "board_selection":
        read = record(dict(tool=choices(["read"]), category=text, attribute=choices(board_tools.READ_PATHS),
                           mode=choices(board_tools.READ_MODES)))
        edit = record(dict(tool=choices(["edit"]), category=text, description=text, radius_px={"type": "number"}))
        return {"anyOf": [plan, *board_aggregates.schemas(record, choices), read, edit, record({"operation": choices(BERTH_OPERATIONS)}),
                          record({"unsupported": text})]}
    if stage != "board_gating":
        raise ValueError("Expected a board planning stage")
    if edit_ids is not None:
        refusal = record({"needs_evidence": text})
        if not edit_ids:
            return refusal
        call = record(dict(tool=choices(["edit"]), object_id=choices(edit_ids), operation=choices(["translate"]),
                           delta_x={"type": "number"}, delta_y={"type": "number"}))
        pair = record(dict(board=choices(["metric"]), layers=array(choices(["dist_center_px"])),
                           close_rows=choices(["none"]), close_columns=choices(["none"])))
        proposal = record(dict(edit_reason=text, tool_call=call, revision={"type": "null"}, gates=array(pair)))
        return {"anyOf": [proposal, refusal]}
    gate = record(dict(board=choices(LAYERS), layers=array(choices(set().union(*LAYERS.values()))),
                       close_rows=choices(["none", "explicit_other_references"]),
                       close_columns=choices(["none", "non_references"])))
    revision = {"anyOf": [{"type": "null"}, record({"reason": text, "plan": plan})]}
    proposal = record({"revision": revision, "gates": array(gate)})
    # Relationship measurements are checked during projection. The planner sees only E.
    if resolution_errors:
        return {"anyOf": [proposal, record({"needs_evidence": text})]}
    return proposal
