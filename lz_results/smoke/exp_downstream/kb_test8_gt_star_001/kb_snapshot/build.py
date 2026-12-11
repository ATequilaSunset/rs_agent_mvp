"""Build task rules from an explicit code/spec allowlist, never scene samples."""
import ast
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TASK = "rs_graph_qa"
VERSION = "v0.1.0"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(name, value):
    (HERE / name).parent.mkdir(parents=True, exist_ok=True)
    (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(name, values):
    (HERE / name).write_text("".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" for v in values), encoding="utf-8")


def module_from_file(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_system_only(path):
    """Decode only messages[0]; user content and sample IDs are never decoded."""
    decoder = json.JSONDecoder()
    template = None
    count = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            key = line.index('"messages"')
            start = line.index('[', line.index(':', key))
            first, end = decoder.raw_decode(line[start+1:].lstrip())
            assert set(first) == {"role", "content"} and first["role"] == "system"
            assert isinstance(first["content"], str) and first["content"]
            if template is None:
                template = first["content"]
            assert first["content"] == template, "Reference system is not uniform"
            count += 1
    assert count and template
    return template, count


def source_registry():
    specs = [
        ("SRC-GRAPH", "src/rs_agent/graph_io.py", "实现行为", ["DIOR_CATEGORY_ZH", "make_record", "validate_record", "load_system_template"], "protocol"),
        ("SRC-GEOMETRY", "src/rs_agent/geometry.py", "实现行为", ["_center", "build_edges"], "geometry"),
        ("SRC-PARSER", "src/rs_agent/graph_qa.py", "实现行为", ["parse_target_ids", "main"], "output_and_inference_contract"),
        ("SRC-SCORING", "src/rs_agent/evaluation.py", "实现行为", ["_accepted_objects", "_matches", "evaluate_predictions"], "scoring_metadata_only"),
        ("SRC-SPLIT", "src/rs_agent/data.py", "实现行为", ["module_docstring", "_test_root", "load_inputs"], "split_metadata_only"),
        ("SRC-CONFIG", "configs/default.yaml", "实现行为", ["whole_configuration"], "configuration_metadata"),
        ("SRC-TOOLS", "skill.md", "规范定义", ["Shared contract"], "perception_limitations"),
        ("SRC-PLANNER", "prompts/planner_system.txt", "规范定义", ["whole_prompt"], "upstream_phase_boundary"),
        ("SRC-README", "README.md", "规范定义", ["architecture_intro", "partial_graph_limitation"], "selected_architecture_only"),
    ]
    registry = []
    for source_id, rel, category, locators, purpose in specs:
        raw = (ROOT / rel).read_bytes()
        text = raw.decode("utf-8")
        lines = text.splitlines(keepends=True)
        tree = ast.parse(text) if rel.endswith(".py") else None
        symbols = {}
        if tree:
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    symbols[node.name] = (node.lineno, node.end_lineno)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            symbols[target.id] = (node.lineno, node.end_lineno)
            symbols["module_docstring"] = (1, tree.body[0].end_lineno)
        segments = []
        snapshot = []
        for locator in locators:
            if tree:
                first, last = symbols[locator]
            elif locator == "Shared contract":
                first = next(i for i, line in enumerate(lines, 1) if line.strip() == "## Shared contract")
                last = next(i for i, line in enumerate(lines, 1) if line.startswith("## Tool:")) - 1
            elif locator == "architecture_intro":
                first = next(i for i, line in enumerate(lines, 1) if line.startswith("遥感图像 agent"))
                last = first
            elif locator == "partial_graph_limitation":
                first = next(i for i, line in enumerate(lines, 1) if line.startswith("- 原E/V协议"))
                last = first
            else:
                first, last = 1, len(lines)
            excerpt = "".join(lines[first-1:last])
            segments.append({"locator": locator, "start_line": first, "end_line": last, "sha256": digest(excerpt.encode())})
            snapshot.append(f"# {rel}:{first}-{last} :: {locator}\n{excerpt}\n")
        snapshot_path = f"sources/{source_id}.txt"
        (HERE / snapshot_path).parent.mkdir(parents=True, exist_ok=True)
        (HERE / snapshot_path).write_text("".join(snapshot), encoding="utf-8")
        registry.append({"id": source_id, "path": rel, "category": category, "purpose": purpose,
            "source_sha256": digest(raw), "segments": segments, "snapshot": snapshot_path,
            "snapshot_sha256": digest((HERE / snapshot_path).read_bytes()),
            "training_examples_used": 0, "sample_content_used": False})
    config = (ROOT / "configs/default.yaml").read_text()
    reference = next(line.split(":", 1)[1].strip() for line in config.splitlines() if line.startswith("reference_graph:"))
    assert reference == "output/full.jsonl"
    system, count = extract_system_only(ROOT / reference)
    (HERE / "sources/system_template.txt").write_text(system + "\n", encoding="utf-8")
    registry.append({"id": "SRC-SYSTEM", "path": reference, "category": "规范定义",
        "purpose": "globally_uniform_system_template_only", "source_scope": "messages[0].content only",
        "container_split": "unconfirmed; not admitted as training or scene evidence",
        "source_sha256": digest((ROOT / reference).read_bytes()),
        "segments": [{"locator": "global_system_template", "sha256": digest(system.encode())}],
        "snapshot": "sources/system_template.txt", "snapshot_sha256": digest((system + "\n").encode()),
        "identical_system_messages_verified": count, "user_content_decoded": False,
        "sample_ids_decoded": False, "sample_content_used": False, "training_examples_used": 0,
        "isolation_basis": "graph_io.load_system_template requires one identical global template; extraction decodes only the first system object"})
    return registry, system


def build_entries(registry):
    sources = {source["id"]: source for source in registry}
    entries = []

    def add(num, title, kind, triggers, applies, evidence, steps, exceptions, missing, refs, deps=(), basis="definition_or_implementation"):
        resolved = []
        for source_id, locator in refs:
            source = sources[source_id]
            assert locator in {s["locator"] for s in source["segments"]}
            resolved.append({"source_id": source_id, "path": source["path"], "locator": locator, "category": source["category"]})
        entries.append({"id": f"RGQ-{num:03d}", "task_id": TASK, "title": title, "type": kind,
            "triggers": triggers, "applies_when": applies, "required_evidence": evidence,
            "steps": steps, "exceptions": exceptions, "if_missing": missing, "sources": resolved,
            "dependencies": [f"RGQ-{n:03d}" for n in deps], "basis": basis})

    system = ("SRC-SYSTEM", "global_system_template")
    graph = ("SRC-GRAPH", "validate_record")
    geometry = ("SRC-GEOMETRY", "build_edges")
    parser = ("SRC-PARSER", "parse_target_ids")
    tools = ("SRC-TOOLS", "Shared contract")

    add(1, "解析 query 与 E/V 双层图协议", "schema", ["TEXT", "节点", "关系边", "图", "query"],
        "接收当前题图文本时。", [{"field": "messages[1].content", "need": "JSON 字符串中的 query 和 TEXT；TEXT 的 E/V 为列表"}],
        ["如输入是完整图记录，解析 user.content 得到 query 与 TEXT。", "将 E 视为节点表、V 视为关系边表；保留原始节点 ID。", "只使用当前题事实，禁止把其他题或知识条目中的对象当作本题对象。"],
        ["直接提供 query + TEXT 时无需外层 messages。", "标准导出节点恰为 id/category/bbox；扩展字段不自动获得标准协议地位。"],
        ["结构无法解析时不能自行生成场景或目标；按输出契约处理信息不足，工程层应另行记录格式错误。"],
        [("SRC-GRAPH", "make_record"), graph, system])

    add(2, "以节点类别和任务映射限定对象类别", "terminology", ["船", "车", "飞机", "类别", "网球场", "体育场"],
        "query 指定目标或参照物类别时。", [{"field": "TEXT.E[].category", "need": "当前节点类别及已定义的 DIOR_CATEGORY_ZH 映射"}],
        ["按当前任务定义识别目标类别和参照物类别。", "使用源码中已定义的中英文类别映射；其他标签保留原值。", "类别证据必须绑定当前 E 中的节点 ID。"],
        ["不能把映射表外的词语自动当作已核实同义词。", "工具支持哪些类不等于当前 E 已观察到哪些对象。"],
        ["类别或别名无法按规范确定且会改变答案时，不能凭常识替换类别。"],
        [("SRC-GRAPH", "DIOR_CATEGORY_ZH"), ("SRC-GRAPH", "make_record"), tools], [1])

    add(3, "按图像像素坐标读取 bbox", "geometry", ["坐标", "边界框", "bbox", "位置"],
        "需要由框判断位置或距离时。", [{"field": "TEXT.E[].bbox", "need": "四个有限数 [xmin,ymin,xmax,ymax] 且正面积"}],
        ["图像左上角为原点，x 向右增大，y 向下增大。", "保持原像素坐标，不擅自归一化、交换轴或引入 +1 面积约定。", "用于几何计算前确认 xmin<xmax 且 ymin<ymax。"],
        ["E 中没有必填图像宽高字段，不从知识库假设固定图像大小。"],
        ["所需框缺失或非法时，该几何判断未知；不能虚构数值。"], [graph, system], [1])

    add(4, "从 bbox 计算中心", "geometry", ["中心", "最上", "最下", "最左", "最右"],
        "规则需要对象中心且有合法 bbox 时。", [{"field": "TEXT.E[].bbox", "need": "合法边界框；中心可由该字段推导"}],
        ["cx=(xmin+xmax)/2，cy=(ymin+ymax)/2。", "计算保留输入精度，不先取整。", "中心不依赖额外 center 字段。"],
        ["标准导出和严格 validator 不支持新增 center 字段；扩展输入中该字段与 bbox 的冲突优先级未定义，不纳入本条。"],
        ["没有合法 bbox 时不能推导中心；需要该中心且会改变答案时保持未知。"],
        [("SRC-GEOMETRY", "_center"), graph], [3])

    add(5, "按主体—关系—参照物读取有向边", "relation", ["关系", "参照", "left", "right", "above", "below", "inside", "同向", "异向"],
        "依据 V 中某条边判断关系时。", [{"field": "TEXT.V[]", "need": "[主体ID,关系,参照ID]；距离边第四项为数值"}],
        ["先绑定第一项主体和第三项参照，再解释第二项关系。", "边端点必须是当前 E 的不同节点。", "换向读取只能遵守该关系本身的规则，不能默认所有关系对称。"],
        ["语义朝向关系允许反向读取；inside 和中心到框距离没有此一般许可。"],
        ["边缺失表示没有这条已提供的边事实；是否能另由 bbox 推导需查对应几何规则。"], [graph, system], [1])

    definitions = [
        (6,"左侧","left","cx(subject) < xmin(reference)",["左侧","左边","左上方","左下方"]),
        (7,"右侧","right","cx(subject) > xmax(reference)",["右侧","右边","右上方","右下方"]),
        (8,"上方","above","cy(subject) < ymin(reference)",["上方","上面","左上方","右上方"]),
        (9,"下方","below","cy(subject) > ymax(reference)",["下方","下面","左下方","右下方"]),
    ]
    for number, title, relation, formula, triggers in definitions:
        add(number, f"{title}按主体中心与参照框边界判断", "spatial_filter", triggers,
            f"query 要求目标在参照物{title}时。", [{"field": f"TEXT.V[主体,'{relation}',参照] 或双方 TEXT.E[].bbox", "need": "对应方向边或可核查的合法框"}],
            [f"锁定主体和参照后检查 {formula}。", f"边存在时读取同方向事实；无边时可按同一公式从 bbox 计算。", "严格不等式边界取等时不满足该方向。"],
            ["不能改成两个中心之间的比较，也不要求主体整个框越过参照框。"],
            ["无方向边且所需框也缺失时，方向未知；若影响筛选则不能当作不满足排除。"],
            [geometry, graph, system], [4,5])

    add(10, "斜方位需要两个方向同时成立", "spatial_filter", ["左下方","左上方","右下方","右上方"],
        "query 包含斜方位时。", [{"field": "TEXT.V 对同一主体/参照的两条方向边，或双方 bbox", "need": "水平和垂直条件都能判定"}],
        ["左下=left 且 below；左上=left 且 above；右下=right 且 below；右上=right 且 above。", "两个条件必须对应同一主体和同一参照。", "一个条件不成立即可排除；一个成立而另一个未知时仍不能认定匹配。"],
        ["不能把两项条件当作或条件，也不能只检查其中一项。"],
        ["缺少的条件若能由合法 bbox 推导则补算；否则保留未知并检查其是否可能改变答案。"],
        [system, geometry], [6,7,8,9])

    add(11, "中心对框的方向关系不能机械取反", "relation", ["反向关系","主体","参照物","相对于"],
        "试图从 A 的方向边推断 B 的反向方向边时。", [{"field": "TEXT.E 中双方 bbox；或所需方向的直接 V 边", "need": "换向后的独立证据"}],
        ["方向比较使用主体中心和参照框边界，换向会交换不同的中心与框。", "A left B 不普遍保证 B right A；其他方向同理。", "换向后重新按所需方向公式核验或读取该方向直接边。"],
        ["不能把日常语言中的相对方向对称性直接套到该边界定义。"],
        ["只有原方向边且无法得到换向判断所需框时，不凭该边制造反向事实。"],
        [geometry, graph], [4,5], "logical_derivation_from_boundary_predicates")

    add(12, "先确定 query 指定的参照物", "reference", ["参照物","那辆","那艘","唯一","最上","最下","最左","最右"],
        "query 以某个对象作为相对位置或距离参照时。", [{"field": "query 与 TEXT.E", "need": "参照类别、query 给出的限定条件和当前候选节点"}],
        ["从 E 中完整列出符合参照类别和限定条件的节点。", "query 指定唯一对象时需据当前证据确定该对象，而不是选列表第一项。", "存在多个无法区分的参照，且不同参照可能改变答案时，不擅自选一个。"],
        ["知识库不提供任何场景专有的参照 ID。"],
        ["参照缺失或无法确定且会影响答案时，使用信息不足的输出约定。"],
        [system, ("SRC-GRAPH","make_record")], [2], "query_semantics_and_insufficient_information_contract")

    add(13, "极值位置参照按框中心选择", "reference", ["最上方","最下方","最左侧","最右侧","最上面","最下面"],
        "query 用极值位置限定参照物时。", [{"field": "参照类别的全部 TEXT.E[].bbox", "need": "该类别的中心坐标"}],
        ["最上/最下比较中心 cy 的最小/最大值；最左/最右比较中心 cx 的最小/最大值。", "只在 query 指定的参照类别及限定范围中比较。", "query 明确并列限定时执行该限定。"],
        ["未定义统一并列规则；不能以节点 ID 或 E/V 顺序破同分。"],
        ["并列或缺失中心可能改变参照及答案时，记录歧义并按信息不足约定处理。"],
        [system, ("SRC-GEOMETRY","_center")], [4,12])

    add(14, "距离任务排除参照物自身", "candidate_filter", ["距离","最近","最远","其他"],
        "距离题的参照和目标可能同类时。", [{"field": "TEXT.E[].id 与已确定的参照 ID", "need": "当前节点身份"}],
        ["从距离候选中排除与参照 ID 相同的节点。", "保留其他符合类别和方位的节点，不按 ID 字符串相似程度排除。"],
        ["中心到框距离为 0 的其他节点仍可能是合法候选；零距离不等于自身。"],
        ["参照身份不明确时先解决参照问题，不能把最近的对象默认当作参照。"], [system, geometry], [12])

    add(15, "完整枚举后再选 top-k", "procedure", ["最近","最远","top-k","最近的","最远的"],
        "query 要求按距离选择若干目标时。", [{"field": "TEXT.E 全部候选及所需 V/bbox", "need": "完整检查当前图中每个目标类别节点的可判定条件"}],
        ["遍历当前 E 中所有目标类别节点并排除参照自身。", "对每个候选核验 query 指定的全部条件，区分满足、不满足、未知。", "得到完整候选集合后再比较距离并截取 k 个。", "k 是返回数量，不是停止扫描条件；E/V 顺序与节点 ID 不提供距离优先级。"],
        ["若未知候选可能进入 top-k，不能仅从已知部分拼出确定答案。"],
        ["缺失证据无法按规范补算且可能改变结果时，按信息不足约定输出。"],
        [system, ("SRC-PLANNER","whole_prompt")], [2,14], "logical_requirement_of_top_k_over_all_matching_candidates")

    add(16, "按是否限定方位选择距离指标", "distance", ["最近","最远","距离","附近"],
        "当前任务 query 要求距离比较时。", [{"field": "query 的方位限定、TEXT.V 距离边或 E 中双方 bbox", "need": "确定参照、候选及适用指标"}],
        ["不限相对方位时使用 dist_center_px，即两中心欧氏距离。", "限定方位时使用候选中心到参照轴对齐框的最短欧氏距离 dist_box_px。", "读取距离时保持候选为主体、参照物为第三项。"],
        ["不能因两种距离常有相同排序而混用定义。", "附近等模糊词的半径阈值没有统一定义，不自创阈值。"],
        ["query 或规范无法确定所需距离条件时，不任意选择对答案有利的口径。"], [system], [5])

    add(17, "两中心欧氏距离", "distance", ["中心距离","两中心","dist_center_px"],
        "适用指标为 dist_center_px 时。", [{"field": "TEXT.V[候选,'dist_center_px',参照,数值] 或双方 bbox", "need": "对应中心距离"}],
        ["读取正确端点的 dist_center_px；无该边时由双方 bbox 计算中心。", "d=sqrt((cxA-cxB)^2+(cyA-cyB)^2)，单位像素。", "中心距离数值对称；不因此推断方向边或 dist_box_px 也对称。"],
        ["构图实现将距离边保留 6 位小数；不用显示取整后的值重排原始候选。"],
        ["没有距离边且无法得到双方中心时，该距离未知。"], [geometry, graph], [4,5])

    add(18, "候选中心到参照框的有向最短距离", "distance", ["框距离","边界框距离","dist_box_px"],
        "适用指标为 dist_box_px 时。", [{"field": "TEXT.V[候选,'dist_box_px',参照,数值] 或双方 bbox", "need": "候选中心和参照框"}],
        ["令候选中心为 (cx,cy)，参照框为 [xmin,ymin,xmax,ymax]。", "dx=max(xmin-cx,0,cx-xmax)，dy=max(ymin-cy,0,cy-ymax)，d=sqrt(dx^2+dy^2)。", "只能读取正确方向的距离边；反向距离比较的是另一个中心到另一个框，不可代替。"],
        ["该值不是框与框之间最短距离；候选中心落在参照框内时为 0。", "方位过滤与距离比较分别核验，不能只按距离挑邻近对象。"],
        ["缺边时可按同一定义从合法框补算；框也不足时保持未知。"], [geometry, graph, system], [4,5])

    for number, term, order in [(19,"最近","升序"),(20,"最远","降序")]:
        add(number, f"从完整合格候选中选择{term}的 k 个", "selection", [term,term+"的", "nearest" if number==19 else "farthest"],
            f"query 要求{term}的一个或多个目标时。", [{"field":"query、全部合格候选的 TEXT.V 距离或可推导 bbox", "need":"返回数量 k、正确距离指标和完整候选集合"}],
            ["由 query 确定 k，并完成全候选方位筛选。", f"按照适用距离{order}排列完整合格候选，再选择前 k 个。", "输出顺序仅在 query 明确要求时按指定顺序；集合正确性不能替代选取正确性。"],
            ["边界并列没有默认破同分规则。", "合格候选少于 k 的返回约定尚未明确，不把短列表当作完成了 k 目标请求。"],
            ["未知距离、边界并列或未知候选可能改变所选集合时，不做任意选择。"],
            [system], [15,16,17,18], "logical_derivation_of_distance_top_k")

    add(21, "缺少几何边时按合法框补算", "evidence", ["缺少关系","缺边","坐标","几何","bbox"],
        "所需几何边缺失、但 E 中有相关合法框时。", [{"field":"TEXT.E[].bbox", "need":"所需主体和参照的框；不依赖 V 必须非空"}],
        ["方向和两种距离按本任务公式从框推导。", "没有 V 或 V 为空不提供任何显式边事实，但不妨碍规范允许的 bbox 几何推导。", "把推导限制在几何关系，不扩展到语义包含和有向朝向。"],
        ["显式边与 bbox 矛盾时属于输入冲突；没有覆盖所有情况的通用优先级，记录为冲突。"],
        ["边和可推导几何同时缺失时保持未知；不能用常识或其他样本补齐。"], [system,geometry,graph], [3,4,5])

    add(22, "语义包含 inside 需要直接证据", "semantic_relation", ["里面","内部","包含","inside","场内"],
        "query 要求某对象位于另一个对象内部的语义关系时。", [{"field":"TEXT.V[目标,'inside',容器]", "need":"正确主体与容器的已提供语义包含边"}],
        ["确定目标节点和容器节点。", "仅由相应 inside 语义证据认定包含。", "inside 不能因换向读取而互换容器与目标。", "检查未确定的语义关系是否可能增加或删除答案对象。"],
        ["bbox 重叠、框内中心、mask 包含以及常识均不能建立语义 inside。", "当前几何构图器不生成 inside；无边不能作为已知不包含。"],
        ["所需 inside 证据缺失且影响答案时返回信息不足，不以几何包含代替，也不输出确定的空集合。"],
        [system, tools, ("SRC-README","partial_graph_limitation")], [5])

    add(23, "朝向比较需要已标注 heading 关系", "semantic_relation", ["同向","异向","朝向","same_heading","different_heading"],
        "query 按有向朝向比较对象时。", [{"field":"TEXT.V 的 same_heading/different_heading", "need":"相关对象对已明确标注的朝向关系"}],
        ["读取相关对象对的 same_heading 或 different_heading，允许反向读取。", "仅对直接已标注的对象对判断，不从其他对象对关系传递扩展。", "将缺少的一对朝向关系保留为未知，并判断其是否会改变答案。"],
        ["无向 OBB 长轴、bbox 形状或静态位置不提供头尾或运动方向。", "缺少 same_heading 不等于已知 different_heading，反之亦然。"],
        ["未知朝向对象对会改变答案时返回信息不足；知识库不能补造朝向边。"], [system,tools], [5])

    add(24, "可能改变答案的未知证据触发信息不足", "uncertainty", ["未知","缺失","缺少","没有证据","无法确定"],
        "当前事实不足以唯一确定所请求的答案集合时。", [{"field":"query 与相关 TEXT.E/V", "need":"可判定与未知的条件及未知条件对答案的影响"}],
        ["对每个必要判断区分已知成立、已知不成立和未知。", "先检查未知几何是否能按规范从现有 bbox 补算。", "若某种未知关系、参照或距离的不同可能取值会改变答案，就不能只输出已知部分。", "按协议返回 {\"target_ids\":null}，不把不确定包装成确定目标或空列表。"],
        ["与本题答案无关的缺失不自动导致 null。", "本条不把缺少检测解释为真实图像无对象。"],
        ["无法核实的事实继续保持未知，不用检索到的通用规则充当当前场景事实。"], [system,tools], [5])

    add(25, "最终答案只包含合法 target_ids", "output", ["输出","答案","标出","找到","找出","有哪些","target_ids"],
        "生成图问答最终答复时。", [{"field":"TEXT.E[].id 与已判定目标集合", "need":"本图存在的唯一节点 ID"}],
        ["仅输出一个 JSON 对象，唯一键为 target_ids。", "确定答案时值为节点 ID 字符串列表；每个 ID 必须在当前 E 中，且不得重复。", "信息不足时值为 null；确定无匹配时按空答案约定使用 []。", "不输出解释、额外字段或 Markdown 围栏。"],
        ["框、类别、规则 ID 和参照物 ID 不能替代目标 ID。", "某些实验的围栏剥离不是标准解析器的通用许可。"],
        ["不能为凑足数量编造 ID；判定不足时使用 null。"], [system,parser], [1])

    add(26, "区分已知无匹配与证据不足", "uncertainty", ["没有","无匹配","空列表","空答案","null","不足"],
        "考虑输出 [] 或 null 时。", [{"field":"query 与相关 TEXT.E/V", "need":"足够证据排除所有可能匹配，或明确的不可判定条件"}],
        ["仅在证据足以判断无匹配时返回 {\"target_ids\":[]}。", "候选可能满足但必要关系未知时返回 null。", "零次检测或 E 没有某类节点不能证明原始图像中该类不存在；遵守当前图协议而不夸大到真实世界。"],
        ["不能把语义边缺失直接转换为空列表。", "当前 E/V 没有统一的观测完整性字段；本条不增设此类必填字段。"],
        ["无法分清已知无匹配与可能漏证据时不声称场景为空。"], [system,tools], [24,25])

    add(27, "知识条目不能补齐场景检测事实", "scope", ["检测","漏检","图像","观测","事实"],
        "尝试用知识库或常识弥补上游事实不足时。", [{"field":"当前 TEXT.E/V", "need":"当前观察到的对象与关系；规则只提供解释和合法推导"}],
        ["将通用规则与本题对象/关系分开。", "不从其他题、知识库示例或工具能力列表引入本题节点。", "不从缺少检测推断真实场景一定不存在该对象。"],
        ["几何公式可从已有合法框推导相应数值；这不允许创建未观察到的对象。"],
        ["缺失对象或无法支持的语义关系仍是覆盖缺口，不能通过延长推理文本修复。"], [system,tools], [1])
    return entries


def synthetic_cases(system):
    geometry = module_from_file(ROOT / "src/rs_agent/geometry.py", "kb_synthetic_geometry")
    graph_io = module_from_file(ROOT / "src/rs_agent/graph_io.py", "kb_synthetic_graph_io")
    nodes = [
        {"id":"synth_far","category":"船","bbox":[10,170,20,180]},
        {"id":"synth_mid","category":"船","bbox":[50,150,60,160]},
        {"id":"synth_above","category":"船","bbox":[60,50,70,60]},
        {"id":"synth_near","category":"船","bbox":[80,125,90,135]},
        {"id":"synth_ref","category":"车","bbox":[100,100,120,120]},
    ]
    query = "找到那辆车左下方最近的两艘船。"
    record = graph_io.make_record("synthetic_complete",query,nodes,geometry.build_edges(nodes),system)
    graph_io.validate_record(record,200,200,system)
    payload = json.loads(record["messages"][1]["content"])
    complete = {"id":"synthetic_complete","origin":"hand_constructed; no sample source",**payload,
        "construction":"人工先排列远目标，再放中间目标与上方干扰，最近目标靠后；合格候选有三个而 k=2。",
        "required_rule_ids":["RGQ-010","RGQ-015","RGQ-016","RGQ-018","RGQ-019","RGQ-025"],
        "expected":{"handling":"determinate","target_ids":["synth_near","synth_mid"],
            "basis":"合法框、全部几何边和唯一参照足够；最近的两个不是最先出现的两个合格候选。"}}
    nodes2 = [
        {"id":"synth_stadium","category":"体育场","bbox":[30,30,160,160]},
        {"id":"synth_court_a","category":"网球场","bbox":[60,60,70,75]},
        {"id":"synth_court_b","category":"网球场","bbox":[100,100,110,115]},
    ]
    query2 = "把体育场里面的网球场标出来。"
    record2 = graph_io.make_record("synthetic_missing",query2,nodes2,geometry.build_edges(nodes2),system)
    graph_io.validate_record(record2,200,200,system)
    missing = {"id":"synthetic_missing","origin":"hand_constructed; no sample source",**json.loads(record2['messages'][1]['content']),
        "construction":"网球场框几何上被体育场框包围，但所有 inside 语义证据缺失；几何关系不能判定语义包含。",
        "required_rule_ids":["RGQ-022","RGQ-024","RGQ-025"],
        "expected":{"handling":"insufficient_evidence","target_ids":None,
            "basis":"给任一网球场增加 inside 语义事实会改变答案；当前证据不能确定包含，也不能确定无匹配。"}}
    return [complete,missing]


def main():
    manifest_path = HERE / "manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()).get("frozen"):
        raise FileExistsError("This version is frozen; create a new version directory")
    registry, system = source_registry()
    entries = build_entries(registry)
    assert len(entries) == 27
    write_jsonl("sources.jsonl",registry)
    write_jsonl("entries.jsonl",entries)
    write_json("retrieval_config.json",{
        "algorithm":"query_substring_phrase_score_v1", "seed_top_k":6,"trigger_length_cap":12,
        "seed_tie_break":"entry ID ascending (retrieval only; never a target tie rule)",
        "always_include":["RGQ-024","RGQ-025"],"expand_dependencies":True,
        "dependency_order":"declared order, depth-first, dependencies before dependent rule; deduplicate by stable ID",
        "hard_rule_cap":None,"text_assisted_ranking":False,"requires_evidence_present_for_hit":False,
        "serialization":"UTF-8 JSON; ensure_ascii=false; indent=2 for CLI; no source snippets in injected rule pack by default",
        "token_budget":"not calibrated; no silent rule truncation; future integration must measure tokens and fail explicitly on overflow"})
    conflicts = [
        {"id":"CONFLICT-001","topic":"README phase statement","sources":["SRC-README","SRC-PARSER"],
         "finding":"README 能力边界仍写当前不做下游问答，而 graph_qa 已提供独立图问答入口。",
         "impact":"阶段说明存在滞后；不收录不支持问答的判断。", "disposition":"quarantined_statement; code confirms a distinct downstream entry"},
        {"id":"CONFLICT-002","topic":"standard node vs optional center","sources":["SRC-GRAPH","SRC-GEOMETRY"],
         "finding":"标准 make_record 只输出 id/category/bbox，validate_record 严格限制这三个键。",
         "impact":"实验性 center 扩展不属于标准协议；其冲突优先级和验证策略没有全局定义。", "disposition":"center extension withheld; bbox-derived center admitted"},
        {"id":"CONFLICT-003","topic":"parser and fence tolerance","sources":["SRC-PARSER","SRC-SYSTEM"],
         "finding":"标准 parse_target_ids 严格 JSON；任何个别实验容错不构成标准许可。",
         "impact":"知识库保持严格 JSON 输出；不读取实验输出来扩展输出契约。", "disposition":"standard parser applies; experimental tolerances excluded"},
        {"id":"GAP-TIE","topic":"reference and top-k boundary ties","sources":["SRC-SYSTEM","SRC-GEOMETRY"],
         "finding":"无统一参照并列、top-k 边界并列或近似相等容差政策。构图排序不等于答案破同分规范。",
         "impact":"不能加入按 ID/E/V 顺序破同分、任意 epsilon 或返回全部并列者的规则。", "disposition":"tie-breaking conventions withheld"},
        {"id":"GAP-SHORT","topic":"fewer candidates than requested k","sources":["SRC-SYSTEM"],
         "finding":"没有明确规定合格候选不足 k 时返回全部已知者、null 还是其他行为。",
         "impact":"不把短列表完成 top-k 的策略写成确定规范。", "disposition":"withheld; requires task decision"},
        {"id":"GAP-CONTRADICTION","topic":"edge conflicts with bbox or duplicate semantic facts","sources":["SRC-GRAPH","SRC-SYSTEM"],
         "finding":"validator 会拒绝矛盾几何，但解码阶段没有覆盖全部冲突输入的证据优先级。",
         "impact":"不能声称一律信任边或一律忽略边。", "disposition":"general resolution policy withheld"},
    ]
    write_jsonl("conflicts.jsonl",conflicts)
    write_jsonl("selfcheck_cases.jsonl",synthetic_cases(system))
    manifest = {
        "task_id":TASK,"task":"遥感场景图 query + TEXT → target_ids", "kb_version":VERSION,
        "created_at_utc":datetime.now(timezone.utc).isoformat(),"repository_root":str(ROOT),"git_commit":None,
        "git_status_note":"workspace is not a Git repository; version is frozen by source and artifact SHA-256",
        "frozen":False,"entry_count":len(entries),"source_count":len(registry),
        "entries_sha256":digest((HERE/'entries.jsonl').read_bytes()),
        "retrieval_config_sha256":digest((HERE/'retrieval_config.json').read_bytes()),
        "source_registry":"sources.jsonl","sources":[{"id":s['id'],"path":s['path'],"sha256":s['source_sha256'],"purpose":s['purpose']} for s in registry],
        "data_split":{"basis":"src/rs_agent/data.py module_docstring and _test_root; configs/default.yaml test paths",
            "confirmed_training_sources":[],"training_examples_used":0,"validation_examples_used":0,"test_examples_used":0,
            "reference_container_split":"unconfirmed; only its uniform system protocol was isolated; no scene sample admitted"},
        "source_exclusions":["validation/test scene samples","dataset/**/ground_truth.jsonl","gold annotations and answer fields",
            "output/runs/** scene graphs, observations and traces","output/qa/** predictions and metrics","results/** experimental outputs, reasoning and analyses"],
        "reference_template_exception":{"path":"output/full.jsonl","scope":"uniform messages[0].content only",
            "user_content_decoded":False,"sample_ids_decoded":False,"requires_uniformity":True},
        "development_exposure":"The method was proposed after prior test observations; this is a development KB, not a claim of unseen-test design. No prior sample answer or reasoning is used as entry evidence.",
        "coverage":["protocol","category grounding","bbox centers","strict boundary directions","direction composition",
            "reference selection","complete candidate enumeration","self exclusion","distance mode and directed distance",
            "distance top-k","allowed geometric derivation","inside/heading evidence","uncertainty and strict output"],
        "coverage_gaps":"coverage_gaps.md","conflicts":"conflicts.jsonl","retrieval":{"entry":"retrieve.py","config":"retrieval_config.json",
            "seed_top_k":6,"dependency_expansion":True,"text_used_for_ranking":False,"hard_rule_cap":None},
        "effectiveness_claim":"No model inference or accuracy experiment performed; retrieval and synthetic selfchecks only",
        "runtime_dependencies":"Python standard library only; build selfchecks load pure geometry/graph_io code with bytecode writes disabled",
    }
    write_json("manifest.json",manifest)
    write_json("build_access_log.json",{
        "read_sources":[{"path":s['path'],"scope":s.get('source_scope','selected code/specification segments'),"purpose":s['purpose']} for s in registry],
        "data_files_read":[],"reference_template_container":"output/full.jsonl (system prefix only; container SHA-256 also computed)",
        "dataset_manifest_or_samples_opened":False,"gold_opened":False,"results_opened":False,
        "llm_requests":0,"network_requests":0,"training_runs":0,"writes_confined_to":str(HERE),
        "limitations":"Access log records this builder's explicit reads, not an OS-level audit or a claim that earlier conversation never saw tests."})
    print(json.dumps({"output_dir":str(HERE),"entries":len(entries),"sources":len(registry),"training_examples":0,"frozen":False},ensure_ascii=False))


if __name__ == "__main__":
    main()
