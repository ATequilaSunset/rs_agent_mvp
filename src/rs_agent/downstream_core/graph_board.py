"""Model-planned row/column views on spatial_v2. Matrices are prompt text only."""
from __future__ import annotations

import json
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
MODES = {"single_reference", "multi_reference", "candidate_pair", "global", "set_reference"}
BERTH_OPERATIONS = {"berth_rank": "bboxes", "berth_count": "count"}

SELECTORS = """每个角色写英文单数 category、description 和有序数组 operators。参照加 role_id。先按类别和可选 filters 筛选，再依次执行每项 {"op":"算子名"}，每步仅作用于前一步的结果。
filters 只允许 subtype、color、part_colors.top 等值筛选。卡车用 vehicle 和 {"subtype":"truck"}。方向和排布写入 operators。
排或列用 top_row、bottom_row、left_column、right_column 先取整组。水平或竖直长轴用 horizontal_axis、vertical_axis。组内再用 leftmost、rightmost、topmost、bottommost 取位置极值。角落 top_left/top_right/bottom_left/bottom_right 要同时满足两个全局极值。掩码面积用 largest_area、smallest_area。唯一对象用 unique。
主体可用 all 取全部，或 exclude 排除参照。关系决定的排名留给答题阶段。参照按出现顺序编号 R1、R2 等。"""

SELECT = SELECTORS + """
普通关系计划只返回 JSON，字段为 target、references、relations。以第一对象为主体。每项关系的 subject 固定为 target，reference 是角色名，同集合配对填 target。纯属性两个数组为空。先检查所有工具和集合运算，仅当全部不适用时返回 {"unsupported":"原因"}。不输出对象 ID 或答案。
例如“与最右侧码头距离最近的船”：
{"target":{"category":"ship","description":"全部船","operators":[{"op":"all"}]},"references":[{"role_id":"R1","category":"harbor","description":"最右码头","operators":[{"op":"rightmost"}]}],"relations":[{"board":"metric","subject":"target","reference":"R1","description":"中心距离最近"}]}"""

GATE = """只输出一个 JSON 对象，首字符 {，末字符 }。只决定读取哪些关系，不计算距离、夹角、阈值或答案，不写分析、解释前缀或代码围栏。
{"revision":null,"gates":[{"board":"metric","layers":["dist_center_px"],"mode":"multi_reference","rows":"target","columns":["R1","R2"]}]}
按已选板与 resolution 的角色选择知识库中的层和模式。rows 用 target，必要时可用 category、filtered 或 others，必须覆盖所有候选。columns 按序写角色名数组，配对或全局写 ["target"]。各板分别覆盖其参照。
原计划正确时 revision 必须为 null。确需修改时用 {"reason":"修改依据","plan":完整修订版语义计划}，保留全部板和比较。无法定位时只返回 {"needs_evidence":"原因"}。
修订时沿用以下角色语法。
""" + SELECTORS
ANSWER = """下方 JSON 保留完整节点和元数据，V 仅以 Markdown 矩阵展示。每个表格按行主体相对列参照读取。
只引用表中原始关系名、值和单位。反向标记表示沿原边反向展示，引用时交换端点。自身、同坐标、未记录标签都不是关系边。
掩码整体包含和相交需引用 intersection_area_px2 及面积，未记录标签不等于否定。center_in_mask 的值是布尔值，无 unit。
按原题顺序检查所有参照和每个约束。定位框问题用 objects 返回目标 ID。方位题用 objects 返回主体 ID，reference_ids 写参照，引用双方 center 并在 reason 中说明方向。
若有定位提示，按各参照角色对应的 ID 使用矩阵。两个对象的长轴是否垂直用 boolean、relation=perpendicular，引用 axis_angle_difference 原边。近似等距时对每个候选计算两列距离之差的绝对值，再与题定阈值比较。只对候选范围判断，距离、夹角或拓扑筛选与排序由你完成。完整包含先检查交集等于目标面积，再比较符合者。多个半径条件必须逐列核对，任一超限即淘汰。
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
假设平移一个对象后统计同类中有邻居的对象数（含半径边界）必须调用 edit。移动对象不用 R1。示例：最左的车辆向上平移 80 像素，计数半径 100 像素，输出 {"tool":"edit","category":"vehicle","selector":"leftmost","direction":"up","pixels":80,"radius_px":100}。
selector 取 leftmost/rightmost/topmost/bottommost，direction 取 left/right/up/down。严格按原题提取两个像素量。其他关系题继续用原计划。"""
    tools += """\n实际停靠归属涉及船集合与码头集合，优先返回一个操作。问哪个码头停靠船最多只返回 {"operation":"berth_rank"}。问全部码头共停靠几艘船只返回 {"operation":"berth_count"}。不要将一个集合写成 unique。船组紧凑度不使用停靠归属。"""
    tools += "\n集合统计、覆盖率、分组、两对象长轴差、四邻域、内场形状优先使用上文 aggregate，无需关系板也可以调用工具。"
    return _messages(guide + "\n" + SELECT + tools, compact({"query": query, "summaries": summaries}))


def gate_messages(query, nodes, plan):
    selected = plan["selected_boards"]
    # selected has already passed the LAYERS allowlist.
    docs = [f"## {name}\n" + (KB / f"{name}.md").read_text(encoding="utf-8") for name in selected]
    if plan.get("tool_call", {}).get("tool") == "edit":
        docs.append('edit 平移后需要整组比较。revision=null，使用一个 metric 的 dist_center_px 层，'
                    'mode 为 candidate_pair，rows 为 target，columns 为 ["target"]。不新增参照。')
    if plan.get("tool_call", {}).get("tool") == "aggregate":
        op = plan["tool_call"]["operation"]
        if op == "coverage":
            docs.append('覆盖率只用 topology，唯一一层 mask_coverage_fraction，single_reference，'
                        'rows 为 target，columns 为 ["R1"]，revision=null。分母对象在行。')
        elif op == "compact_groups":
            docs.append('完整排分组只需一个 metric Gate。layers 同时包含 dist_center_px 和 axis_angle_difference，'
                        'mode 为 candidate_pair，rows 为 target，columns 为 ["target"]，revision=null。')
    if "operator" in plan:
        docs.append('实际泊位观测在 V 中，本轮只能看到 E。按拓扑知识库提交集合 Gate，'
                    '由程序在投影时检查 V。revision 必须为 null。')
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
    if isinstance(obj, dict) and set(obj) == {refusal} and isinstance(obj[refusal], str) and obj[refusal].strip():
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


def _validate_plan(semantic, *, allow_set=False):
    error = "invalid_semantic_plan"
    if not isinstance(semantic, dict) or set(semantic) != {"target", "references", "relations"}:
        raise PlanError(error, "Expected target, references and relations")
    target, refs, relations = semantic["target"], semantic["references"], semantic["relations"]
    if not board_selectors.valid_selector(target, target=True):
        raise PlanError(error, "Invalid target selector")
    if not isinstance(refs, list) or not isinstance(relations, list):
        raise PlanError(error, "Expected reference and relation arrays")
    roles = set()
    for i, ref in enumerate(refs, 1):
        if not board_selectors.valid_selector(ref, allow_set=allow_set) or ref["role_id"] != f"R{i}":
            raise PlanError(error, f"Invalid selector for R{i}")
        roles.add(ref["role_id"])
    if not roles and "exclude" in board_selectors.operators(target):
        raise PlanError(error, "No references to exclude")
    used = set()
    for rel in relations:
        if (not _description(rel, ("board", "subject", "reference", "description"))
                or rel["subject"] != "target" or rel["board"] not in LAYERS):
            raise PlanError(error, "Invalid relation description, subject or board")
        role = rel["reference"]
        if role == "target":
            if board_selectors.operators(target)[-1] not in board_selectors.SETS:
                raise PlanError(error, "Pair comparison needs multiple candidates")
        elif role not in roles:
            raise PlanError(error, f"Undeclared reference {role}")
        else:
            used.add(role)
    if used != roles:
        raise PlanError(error, "Every reference must participate in a relation")
    return list(dict.fromkeys(rel["board"] for rel in relations))


def selection(response, nodes):
    plan = {}
    semantic = _payload(response, "invalid_semantic_plan", "unsupported", ("target", "references", "relations"), audit=plan)
    if "tool" in semantic:
        plan["tool_call"] = semantic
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
    selected = _validate_plan(semantic, allow_set="operator" in plan)
    plan.update(semantic_plan=semantic, selected_boards=selected)
    if selected:
        plan["resolution"] = board_selectors.resolve(semantic, nodes)
    return plan


def _revise(original, revision):
    if revision is None:
        return original
    if (not isinstance(revision, dict) or set(revision) != {"reason", "plan"}
            or not isinstance(revision["reason"], str) or not revision["reason"].strip()):
        raise PlanError("invalid_revision", "A revision requires a reason and a complete plan")
    updated = revision["plan"]
    boards = _validate_plan(updated)
    before = Counter(r["board"] for r in original["relations"])
    after = Counter(r["board"] for r in updated["relations"])
    if set(boards) != set(before) or before - after or len(updated["references"]) < len(original["references"]):
        raise PlanError("invalid_revision", "Revisions cannot change boards or drop required roles or comparisons")
    return updated


def _expand_gates(expressions, semantic, resolved):
    if not isinstance(expressions, list) or not expressions:
        raise PlanError("invalid_gates", "Expected a nonempty gate array")
    bindings = resolved["bindings"]
    target = resolved["target"]
    if resolved.get("set_bindings"):
        # Only the two berth operators issue a set role. No pruning by the model.
        expected_gate = dict(board="topology", mode="set_reference", rows="target",
                             columns=["R1"], layers=["berthed_at"])
        if expressions != [expected_gate]:
            raise PlanError("invalid_gates", "Berth assignment requires all ships × all harbors")
        return [dict(expected_gate, rows=target["ids"], columns=resolved["set_bindings"]["R1"])], []
    rows_by_name = {"target": target["ids"], "category": target["category"], "filtered": target["filtered"],
                    "others": [key for key in target["filtered"] if key not in bindings.values()]}
    expected = {(r["board"], r["reference"]) for r in semantic["relations"]}
    covered, gates, warnings = set(), [], []
    required = set(target["ids"])
    for i, expr in enumerate(expressions):
        if not isinstance(expr, dict) or set(expr) != {"board", "mode", "rows", "columns", "layers"}:
            raise PlanError("invalid_gates", f"Gate {i}: unexpected fields")
        board, mode = expr["board"], expr["mode"]
        name, roles, layers = expr["rows"], expr["columns"], expr["layers"]
        if (not isinstance(board, str) or board not in LAYERS or not isinstance(mode, str) or mode not in MODES
                or not layers or not _valid_list(layers, LAYERS[board])
                or not isinstance(name, str) or name not in rows_by_name
                or not roles or not _valid_list(roles, {*bindings, "target"})):
            raise PlanError("invalid_gates", f"Gate {i}: invalid board, mode, layers or set expression")
        rows = rows_by_name[name]
        if mode == "set_reference" or "berthed_at" in layers:
            raise PlanError("invalid_gates", "Berth layers require a set-valued harbor role")
        missing = required - set(rows)
        if missing:
            raise PlanError("invalid_bindings", f"Gate {i}: omitted candidates {sorted(missing)}")
        extra = [key for key in rows if key not in required]
        if extra:
            warnings.append({"gate": i, "code": "extra_candidates", "ids": extra})
        if mode in {"candidate_pair", "global"}:
            if roles != ["target"] or len(target["ids"]) < 2:
                raise PlanError("invalid_gates", f"Gate {i}: invalid pair comparison")
            cols = rows.copy()
        else:
            if (roles != [role for role in bindings if role in roles]
                    or (mode == "single_reference") != (len(roles) == 1)):
                raise PlanError("invalid_bindings", f"Gate {i}: wrong reference order or mode")
            cols = list(dict.fromkeys(bindings[role] for role in roles))
            if len(set(rows + cols)) < 2:
                raise PlanError("invalid_gates", f"Gate {i}: no distinct object pair")
        covered.update((board, role) for role in roles)
        gates.append(dict(expr, rows=rows, columns=cols))
    if covered != expected:
        raise PlanError("invalid_bindings", "Gate roles disagree with the effective plan for one or more boards")
    return gates, warnings


def gate_plan(response, plan, nodes):
    """Preserve both requests and the resolution of any proposed correction, even on rejection."""
    obj = _payload(response, "invalid_gates", "needs_evidence", ("revision", "gates"), audit=plan)
    plan.update(revision=obj["revision"], gate_expressions=obj["gates"])
    if (plan.get("tool_call") or plan.get("operator")) and obj["revision"] is not None:
        raise PlanError("invalid_revision", "A Gate cannot change a tool or operation")
    semantic = _revise(plan["semantic_plan"], obj["revision"])
    resolved = plan["resolution"] if obj["revision"] is None else board_selectors.resolve(semantic, nodes)
    plan.update(effective_plan=semantic, effective_resolution=resolved)
    if resolved["errors"]:
        raise PlanError("needs_evidence", compact(resolved["errors"]))
    gates, warnings = _expand_gates(obj["gates"], semantic, resolved)
    return {"bindings": resolved["bindings"], "gates": gates, "warnings": warnings,
            **({"set_bindings": resolved["set_bindings"]} if "set_bindings" in resolved else {})}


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


def project(graph, gates, *, target_ids=None):
    """Select original edge indices per rectangular gate, then union in source order."""
    edges = graph["V"]
    lookup = _edge_index(edges)
    nodes = {n["id"]: n for n in graph["E"]}
    keep, missing, tables = set(), [], []
    required = set(target_ids) if target_ids is not None else set(nodes)
    optional_missing = []
    berth = None

    def cell(layer, a, b, pair):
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
        # Only pair gates expand the candidate set on both axes. A fixed
        # reference is required even when it is outside the target set.
        bucket = missing if a in required and (not pair or b in required) else optional_missing
        bucket.append({"row": a, "column": b, "layer": layer})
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
        pair = gate["mode"] in {"candidate_pair", "global"}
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
                cells = [cell(layer, row, col, pair) for col in cols]
                lines.append(f"| {_header(row)} | " + " | ".join(cells) + " |")
            tables.append("\n".join(lines))

    indices = sorted(keep)
    view = {**graph, "V": [edges[i] for i in indices]}
    validate_spatial_graph(view)
    audit = {"mode": "graph_board", "source_edges": len(edges), "kept_edges": len(indices),
             "source_nodes": len(nodes), "kept_nodes": len(nodes), "retained_edge_indices": indices,
             "missing_in_source": missing, "status": "needs_evidence" if missing else "complete"}
    if optional_missing:
        audit["missing_extra_candidates"] = optional_missing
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
        hints = {"target_candidates": plan["effective_resolution"]["target"]["ids"],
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


def planning_schema(stage):
    """Constrain the local decoder's syntax. Runtime validation still checks graph semantics."""
    def record(required, optional=None):
        return {"type": "object", "properties": {**required, **(optional or {})},
                "required": list(required), "additionalProperties": False}

    def array(items):
        return {"type": "array", "items": items}

    def choices(values):
        return {"type": "string", "enum": sorted(values)}

    text = {"type": "string"}

    def selector(reference):
        fields = {"role_id": text} if reference else {}
        allowed = board_selectors.SINGLE | board_selectors.SETS
        if reference:
            allowed = allowed - {"all", "exclude"}
        fields.update(category=text, description=text, operators=array(record({"op": choices(allowed)})))
        filters = record({}, {k: text for k in sorted(board_selectors.FILTERS)})
        return record(fields, {"filters": filters})

    relation = record(dict(board=choices(LAYERS), subject=choices(["target"]), reference=text, description=text))
    plan = record(dict(target=selector(False), references=array(selector(True)), relations=array(relation)))
    if stage == "board_selection":
        read = record(dict(tool=choices(["read"]), category=text, attribute=choices(board_tools.READ_PATHS),
                           mode=choices(board_tools.READ_MODES)))
        edit = record(dict(tool=choices(["edit"]), category=text, selector=choices(board_tools.POSITIONS),
                           direction=choices(board_tools.SHIFTS), pixels={"type": "number"}, radius_px={"type": "number"}))
        return {"anyOf": [plan, *board_aggregates.schemas(record, choices), read, edit, record({"operation": choices(BERTH_OPERATIONS)}),
                          record({"unsupported": text})]}
    if stage != "board_gating":
        raise ValueError("Expected a board planning stage")
    gate = record(dict(board=choices(LAYERS), layers=array(choices(set().union(*LAYERS.values()))),
                       mode=choices(MODES), rows=choices(["target", "filtered", "others", "category"]),
                       columns=array(text)))
    revision = {"anyOf": [{"type": "null"}, record({"reason": text, "plan": plan})]}
    return {"anyOf": [record({"revision": revision, "gates": array(gate)}), record({"needs_evidence": text})]}
