# Downstream Graph-Board 运行与设计说明

[下游入口](qwen4_architecture.md) · [执行器](../src/rs_agent/downstream.py) · [Graph-Board 实现](../src/rs_agent/downstream_core/graph_board.py)

策略 `D_graph_board` 通过已有下游入口启用。默认条件仍为 `C_optimized`。上游取证和构图保持不变。所有策略共用 `spatial_v2` 图与 `spatial_answers_v2` 答案校验。

```bash
./rs-downstream run --input path/to/selected.jsonl \
  --output-dir output/graph_board_001 --condition D_graph_board \
  --temperature 0 --no-thinking --locator-max-tokens 1024 --max-tokens 2048
```

使用新的空输出目录，输入只选少量代表题。`--locator-max-tokens` 分别限制选板和 Gate 两次生成。`--max-tokens` 限制最终回答。三轮单独检查上下文，整张图的提示长度不参与 D 的选路。B/C 的图规模阈值和 `--force-subgraph` 不改变 D 的行为。

## 1. 研究目标与边界

让 MLLM 根据问题选择关系类型、参照定位算子与行列关闭规则，使新问法也能通过行列筛选缩小关系集。评估时分别检查必要证据是否保留、最终提交的答案是否正确，以及包含规划在内的总输入是否减少。

Graph-Board 是已有图的逻辑索引。对象数为 N 时，每层逻辑上有 N × N 个位置，行表示主体，列表示参照。实现可按实际关系建稀疏索引，无需分配稠密矩阵。上游已经生成原始关系，本轮能减少的是下游呈现的关系及其输入开销。是否节省总 token 要靠实测。

只处理度量、方向、拓扑。模型理解题意并制定计划，程序执行[节点定位算子](../src/rs_agent/downstream_core/board_selectors.py)，展开集合、筛选原始边。关系比较与最终答题由模型完成。所有计划和审计只存在于下游执行记录中。

## 2. 调用流程

| 阶段 | 执行者 | 输入 | 输出 |
|---|---|---|---|
| 语义规划 | MLLM，第 1 次调用 | 原题、公共选板指导、三份知识库摘要 | 主体、参照、待比较关系，或 read、aggregate、edit 意图 |
| 节点定位 | Python | 完整 E、角色类别、属性筛选与定位算子 | 参照 ID、主体整类 ID、缺测与并列信息 |
| 读取知识库 | Python | 关系中的板名按首次出现顺序去重 | 仅载入选中项的 Markdown 正文 |
| 制定 Gate | MLLM，第 2 次调用 | 原题、原计划、定位记录、完整节点 E、选中的知识库正文 | 每块板的层和行列关闭规则。平移题同时给出编辑对象 ID 和位移，普通关系计划可附修订 |
| 展开行列 | Python | 原计划或显式修订后的计划、节点和 Gate 表达式 | 实际行列 ID 及关闭记录 |
| 组装子图 | Python | 原始图和 Gate 计划 | 各层原始边的并集及 Markdown 矩阵 |
| 执行可选工具 | Python | 工具参数、原始节点和已核验的候选范围 | 当前题的属性值或平移后计算结果 |
| 最终推理 | MLLM，第 2 或 3 次调用 | 原题、完整节点、图元数据、定位提示、选中关系的 Markdown 矩阵或工具结果、答案要求 | `spatial_answers_v2` 答案 |

**纯属性路径**　例如按掩码面积选最大飞机。选板模型声明仅需属性，跳过 Gate，保留完整 E 和元数据，令 V 为空，由最终模型作答。共两次模型调用。含面积条件的后续方位题仍需方向 Board。无法识别题型或缺少证据不能自动解释为纯属性题。

**多 Board 路径**　例如“找出面积最大建筑物右下方、距离它最近的两辆车”。第 1 次选方向和度量，程序先按真实掩码面积定位建筑。第 2 次在两个板上复用该角色。方向两层和距离层均保留全部候选车辆行及该建筑列。两个 Board 取原始边并集。最终模型判断右下方并按中心距离排序。Gate 不做方位淘汰、阈值淘汰或 Top-K。

## 3. 知识库与提示词

第一轮始终加载 [selection.md](../knowledge_base/downstream/selection.md) 作为公共选板指导。其余三份 Markdown 在第一轮只暴露名称和首行摘要。执行器用固定映射读取文件，模型无须指定文件路径。现有知识库保留。

| 知识库文件 | 第一阶段可见的摘要 | 仅供 Gate 阶段的正文要点 |
|---|---|---|
| [`metric.md`](../knowledge_base/downstream/metric.md) | 中心距离、远近、距离阈值、两对象 OBB 长轴夹角 | 区分距离和夹角。无参照找最近一对时打开同类候选集合的行和列。不同参照保留各自身份与顺序。 |
| [`direction.md`](../knowledge_base/downstream/direction.md) | 对象之间的水平、垂直、组合方位 | 明确谁相对谁。选中水平层时保留左右两种实际观测，垂直层同理。单对象位置极值可直接读取 E。 |
| [`topology.md`](../knowledge_base/downstream/topology.md) | 中心落入区域、掩码整体包含、掩码相交等像素集合关系 | 区分中心落入和整个掩码被包含。列出实际启用的关系、所需证据与缺测规则。 |

以下为提示词要点。完整提示词与当前轮实际输入可在每道题的 `steps.json` 中查阅。

**选板提示词**

> 描述主体与参照，区分节点属性与对象间关系。只有还需比较两个对象的相对方位时才使用方向板。以每条关系声明所需的板，纯属性问题保持两个数组为空。若所需关系不在范围内，说明不支持。此阶段不选择对象，不计算答案。

**Gate 提示词**

> 哪些对象可以确定无需参与计算？只关闭有依据的行和列，其余全部保留。每块板独立选择层。不得根据待判断的方向、距离阈值、拓扑结果或排名关闭候选。

**最终推理提示词**

> 按原题逐一检查候选与参照。矩阵的行是主体，列是参照，单位以表头为准。缺测不能当作否定。仅引用可见节点与原始关系。提交前核对答案字段和解释是否一致。按现有答案协议提交，不能将方向文字写入对象 ID 列表。

## 4. Board 与 Gate

| Board | 层 | 原图中的证据 |
|---|---|---|
| 度量 | 距离 | `dist_center_px`，原图 HBB 中点欧氏距离，单位为像素 |
| 度量 | 长轴夹角 | `axis_angle_difference`，OBB 无向长轴夹角，单位为度 |
| 方向 | 水平 | `left`、`right` |
| 方向 | 垂直 | `above`、`below` |
| 拓扑 | 中心落入 | `center_in_mask`，目标中心相对区域掩码的有向布尔测量 |
| 拓扑 | 整体包含 | `mask_inside` 及对应原始交集面积，行是被包含对象 |
| 拓扑 | 相交 | `mask_intersects` 及对应原始交集面积，支持对称查询 |
| 拓扑 | 覆盖率 | `mask_coverage_fraction`，行对象为分母，列对象为覆盖物 |
| 拓扑 | 船与码头归属 | `berthed_at`，由船指向码头的原始布尔观测，保留视觉来源 |

面积和长轴长度属于节点属性。掩码面积筛选后使用同一对象的 HBB 判断位置和距离，使用 OBB 处理旋转几何。仅涉及位置或距离时不要求掩码。包含、相交保留 `intersection_area_px2` 和双方的 `attributes.area_px2`。交集为 0 是测量结果，缺失交集不是 0。对仅记录成立关系的图，不能把缺少关系标签当作否定。

### 通用模式

| 模式 | 开启的行 | 开启的列 | 例子 |
|---|---|---|---|
| 单参照 | 候选 ID | 一个参照 ID | 红车附近的飞机 |
| 多参照 | 候选 ID | 按题目顺序列出的多个参照 ID | 同时满足三个半径的飞机 |
| 集合参照 | 全部船 | 全部码头 | 按实际停靠数量选择码头或统计船数 |
| 候选配对 | 全部相关候选 ID | 同一组候选 ID | 中心距离最近的两辆车 |

全局同类两两比较也使用候选配对。同一层如有两组不同的行列范围，分别计算各组的行集合与列集合的笛卡尔积，再合并索引。先合并所有行和所有列会引入跨组无关边。过滤自环，保留题意需要的候选。多组之间不按边取交集。

### 船与码头的集合筛选

首轮可选用已有的 `berth_rank`（哪个码头停靠船最多）或 `berth_count`（全部码头共停靠多少船）算子。模型输出例如 `{"operation":"berth_rank"}`。执行器把船集合展开为主体，把全部码头作为集合角色 R1，绑定结果存入 `set_bindings`。普通单参照仍须唯一。船组排列、紧凑度等问题不属于这两项操作。

第二轮按需加载拓扑知识库，模型应提交如下 Gate。程序保留全部船与码头，禁止修订为单个参照或替换成距离层。

```json
{"revision":null,"gates":[{"board":"topology","layers":["berthed_at"],"close_rows":"none","close_columns":"none"}]}
```

1. 在集合范围内，按原图水平框 IoU 大于零筛出候选。仅有一个候选的船计入对应码头的几何候选数。零候选与多候选的船分别保留，均不强制分配。查看 `prepared.json` 的 `projection_audit.berth_candidates` 和 `board_markdown`。
2. 对照完整的船和码头集合检查原始 `berthed_at` 观测。保留真值、假值以及几何候选范围外的实测边。缺测与实测为假分别显示，缺测时返回 `needs_evidence`。诊断中的 `candidate_leaders` 列出唯一几何候选数最多的码头，`unobserved_pairs` 记录缺测对数。几何候选不写入 V，也不作为正式停靠数量。
3. 观测齐全时，由模型提交对象 ID，复用已有空间算子核对每艘船的唯一归属、去重计数或排名和证据引用。多个冲突的正观测不能用于确认归属。

### 运行时数据边界

1. 沿用 [spatial_graph.py](../src/rs_agent/spatial_graph.py) 的图校验。按对象 ID、关系名和端点索引原 V 的下标。计划只包含选择指令，不生成新的图、答案协议或边编码。
2. 按每组行列选择原边。对称关系允许反向检索，保留原字典中的端点顺序。方向边和中心落入边按原始方向查找。保留已有中心距离检索约定，不写入合成反向边。
3. 汇总必要的依赖边，按原 V 的下标去重并按原序输出。仅替换 V，保留 E、属性、来源、单位、对称性、`schema_version` 和 `metadata`。用共用图校验器校验子图。D 不使用 B/C 的基于模板的候选绑定与补边逻辑。
4. Markdown 仅用于向模型展示。按层分表，表头保留原关系名与单位，测量值不预先舍入。每个显示位置可追溯到原始关系下标，反向展示的对称测量保留真实端点供引用。区分未开启、自身、缺测、实测 false 和数值 0。水平或垂直坐标相等可从 E 核实，不补造方向边。
5. 使用 [spatial_downstream.py](../src/rs_agent/spatial_downstream.py) 对照实际可见子图验证模型提交的答案。记录原始回答、校验结果与后续实验评分。校验不擅自修改提交值，也不根据参考答案纠错。

## 5. 三参照飞机定位示例

以下展示 DIOR Spatial Difficult 的 q0019（`dior-difficult-SC-M01`）可对应的理想 Gate。示例由设计者编写，实际输出以每次运行的记录为准。

**选板**　度量 Board。**模式**　多参照。**层**　中心距离。三个参照依次为最左、最右和最上方飞机。候选集合包含全部其余飞机。

第一轮语义计划只使用角色名。这里的三个极值均为参照的定位描述，三项距离关系只需加载一次度量知识库。

```json
{
  "target": {"category": "airplane", "description": "other airplanes"},
  "references": [
    {"role_id": "R1", "category": "airplane", "description": "leftmost", "operators": [{"op": "leftmost"}]},
    {"role_id": "R2", "category": "airplane", "description": "rightmost", "operators": [{"op": "rightmost"}]},
    {"role_id": "R3", "category": "airplane", "description": "topmost", "operators": [{"op": "topmost"}]}
  ],
  "relations": [
    {"board": "metric", "subject": "target", "reference": "R1", "description": "at most 425 pixels"},
    {"board": "metric", "subject": "target", "reference": "R2", "description": "at most 400 pixels"},
    {"board": "metric", "subject": "target", "reference": "R3", "description": "at most 425 pixels"}
  ]
}
```

程序得到 R1 = o001、R2 = o008、R3 = o005，此时八架飞机均在主体范围内。第二轮接收第一轮计划和定位记录，提交下面的表达式。

```json
{
  "revision": null,
  "gates": [
    {
      "board": "metric",
      "layers": ["dist_center_px"],
      "close_rows": "explicit_other_references",
      "close_columns": "non_references"
    }
  ]
}
```

**最终模型可见的关系矩阵示例**　`dist_center_px`，单位 `pixel`。下表省略完整 E 与元数据，实际请求保留。题目中的三个上限由最终模型判断，矩阵不预先标注通过或失败。

| 主体 / 参照 | o001 | o008 | o005 |
|---|---:|---:|---:|
| o002 | 157.77278 | 459.539171 | 354.11933 |
| o003 | 312.00641 | 335.229026 | 262.023377 |
| o004 | 475.151555 | 276.27251 | 219.989204 |
| o006 | 246.5 | 455.081586 | 599.554001 |
| o007 | 382.936679 | 230.262893 | 502.38755 |

该计划对应 5 × 3 个距离测量。原图有 8 个节点、196 条边。这个例子用于说明展示范围，不能据此认定 MLLM 能自动选对这 15 条边，也不能用边数代替端到端 token 开销。

## 6. 算子、计划修订与候选覆盖

### 定位只读取节点

普通关系题的主体只有 category 和 description。选板阶段看不到节点，不能提交主体 ID、filters 或 operators。模型为每个参照指定英文单数类别、描述、有序的 operators 和可选的 filters。程序复用类别映射与已有极值计算，先按类别取候选，再按属性等值筛选，最后依次执行算子。filters 支持 subtype、color、part_colors.top。卡车参照应使用 vehicle 与 subtype=truck，不能将全部车辆都当成卡车。缺测、空集合和单一定位出现并列时，保留详细原因与可用的候选信息。

| 算子 | 规则 |
|---|---|
| unique | 末步确认有且仅有一个对象 |
| top_row、bottom_row | 在当前候选中按 HBB 中心 y 选最上排或最下排 |
| left_column、right_column | 在当前候选中按 HBB 中心 x 选最左列或最右列 |
| horizontal_axis、vertical_axis | 按有效 OBB 长轴与水平或竖直方向的无向夹角筛选 |
| leftmost、rightmost、topmost、bottommost | HBB 中心 x 最小、x 最大、y 最小、y 最大 |
| top_left、top_right、bottom_left、bottom_right | 同时满足筛选集合内两个坐标极值，交集不唯一时报告歧义 |
| largest_area、smallest_area | 实测掩码面积的最大或最小值 |

例如“上排水平目标中最靠左的一个”可用以下序列。相邻步骤共用上一步留下的候选，保留 E 的原始顺序。中间极值可保留并列项，最终参照仍须唯一确定。

```json
{"role_id":"R1","category":"tenniscourt","description":"上排水平场地中靠左者","operators":[{"op":"top_row"},{"op":"horizontal_axis"},{"op":"leftmost"}]}
```

**分组依据**　选最外排或列时，以该轴极端中心坐标为锚点。分排容差为当前候选 HBB 高度中位数的一半，分列用宽度中位数的一半。只按中心与锚点的差筛选，避免相邻项逐个串起不同行。该启发式适用于图像坐标中的近似水平排和竖直列。明显倾斜的排列、间距过小或尺度差异过大时仍有误分风险。resolution 内每步保留 ids，分排分列另记 anchor_px、radius_px 和轴编号。

**长轴依据**　沿用 horizontal_count 的有效性与阈值常量。要求 axis_status 为 valid，长短轴比至少 1.5，无向水平或垂直偏差至多 10°。所需的轴测量缺失时不猜测方向。单对象方向只用于定位，对象间夹角保留原始 axis_angle_difference 边供答题。

**先后顺序**　最上方卡车和桥的夹角、与桥夹角最小的车都保留车辆整类行。前者由答题阶段先根据节点属性定位卡车，后者比较全部车的角度。区域内面积最大的车需先判断包含，再对合格车辆比较面积。纯属性题仍跳过 Gate。程序内部的工具参数不受普通关系题的主体语法限制。

### Gate 表达式

每块板提交一项，包含 board、layers、close_rows、close_columns。行列在各自角色类别范围内默认全开。程序一次展开，模型没有写入任意 ID 列表的接口。主体类别由语义计划给定，参照类别由该板所有关系引用的角色确定。类别、关系或层选错仍可能丢失证据。

- `close_rows=none` 保留主体整类。使用 `explicit_other_references` 时，还需要题干明确询问其他对象或明确排除参照、参照均已唯一绑定，且没有集合或配对需求。只关闭绑定 ID 与主体行的交集。文字依据采取保守匹配，无法确认时整类保留。未识别的措辞可能留下额外行。
- `close_columns=none` 保留该板参照的整类列。`non_references` 关闭该板已定位参照之外的列。程序按角色顺序汇总全部参照，同一 ID 只展示一次。并列或缺测不能作为排除依据。若无法确定必要的唯一参照，记录原因并停止答题。
- 同集合配对按完整主体集合展开两轴。集合停靠使用所有船与码头。一个对象的行被关闭不影响其参照列。多板投影取原始边并集，答题提示的 `target_candidates` 来自全部实际行的并集。
- 打开的关系缺测时报告证据不足。此举不会改变行列选择，不会补边或再次请求模型。

| 板 | 可选层名 |
|---|---|
| `metric` | `dist_center_px`、`axis_angle_difference` |
| `direction` | `horizontal`、`vertical` |
| `topology` | `center_in_mask`、`mask_inside`、`mask_intersects`、`mask_coverage_fraction`、`berthed_at` |

**组合示例**　“在完全位于上方服务区的车辆中，哪辆离下方服务区最近？”两个板共用候选车辆行，拓扑板的列为上方服务区，度量板的列为下方服务区。各自的行列独立生效。最终模型先根据交集和车辆掩码面积判断完整包含，再比较符合条件的车辆到下方服务区的中心距离。

### 修订与核验

第二轮默认提交 `"revision": null`。可用 `{"reason":"修订依据","plan":完整计划}` 补充遗漏参照或修订无法定位的类别。必须保留选板集合及原先各板与角色之间的比较，不可更换已观测的主体集合或已成功绑定的参照。工具与集合操作禁止修订。修订在同一次 Gate 调用中完成。

查看 `prepared.json` 的 `board_plan`。semantic_plan 是原计划，resolution 记录 Gate 开始时的整类主体范围和参照定位。revision、gate_expressions 是第二轮提案，effective_plan、effective_resolution 记录生效计划与定位。bindings、gates、exclusions 分别记录绑定、实际行列、相对各角色类别关闭的 ID。原始输出在 steps.json。projection_audit.retained_edge_indices 对应原 V 下标，TEXT_star 为子图，board_markdown 为实际关系表。

只有节点定位返回错误时，Gate 的生成约束才提供 `needs_evidence` 分支。定位成功时须提交关闭规则，无法确认关行或关列的依据就用 `none`。所需关系是否实测由读取 V 的投影阶段判定。提示词、XGrammar 和运行时结构检查使用相同条件。

结构错误记为 invalid_semantic_plan、invalid_revision 或 invalid_gates。无法解除并列或缺少必要测量时记为 needs_evidence。没有自动重试或全图回退。

**规划输出**　下游本地 Qwen4 在 D 策略、关闭思考时，对选板与 Gate 分别应用 XGrammar 的 JSON Schema。使用分词器提供的原始词表，编译器按客户端缓存，每次调用重建匹配器。约束只限定可生成的结构和算子名，仍需执行角色与证据校验。解码器状态见 steps.json 的 response.planning_decoder。规划约束初始化不可用时记录 prompt_only 和 grammar_error，按提示词生成，不自动重试。

**答题输出**　同一配置下，答题轮用独立的 XGrammar 约束生成一个 `spatial_answers_v2` 对象。三种答案类型均按 `answer_type`、`reason`、`answer` 的顺序开头，后接对应的计算、参照及证据字段。XGrammar 按属性插入顺序编译，构造请求时须保留该顺序。共享校验器核对原始 JSON 字段顺序、非空说明及原有证据规则。空集合与证据不足仍分别用 `[]` 和 `null` 表达。强制顺序不能保证集合完整或结论正确。答题约束初始化失败会记录该次调用失败，不降级或重试。思考模式、远端客户端及其他策略保持原有路径。

检查 `steps.json` 答题轮的 `request.extra_body.answer_schema`、`response.answer_decoder` 和原始 `message.content`。通过顺序检查的记录在 `answer.json` 中标明 `reason_before_answer`。原始输出未被重排。

**响应包装**　选板和 Gate 共用严格提取器。允许纯 JSON、单个代码块，或普通说明后唯一的末尾 JSON 对象（可带代码围栏）。若前缀包含其他对象、数组、反引号，或有重复字段、未消费的后缀、截断和非有限数值，则拒绝。接受说明前缀时记录 selection_transport_warning 或 transport_warning，完整原文保留在 steps.json。前缀不进入最终推理。

**角度答案**　共用 spatial_answers_v2 数值校验支持 unit=degree 与 calculation.operation=axis_angle_difference。引用所选两对象间的原始 OBB 无向夹角边，按 [0, 90] 度检查，允许与原值相差至多 0.005°。夹角最小的车辆仍用 objects 提交。校验角度数值不等于证明提交对象在全体候选中排名正确。

## 7. 单题工具

首轮可选择一次 [read、edit 或 aggregate](../src/rs_agent/downstream_core/board_tools.py)。程序按类别展开候选。平移题由模型在看到候选后指定单个 ID。参数见 `prepared.json` 中的 `board_plan.tool_call`，工具结果见 `tool_result`。这两个字段仅供下游运行记录使用。答案校验从本题子图重新计算并核对，记录 `answer.json` 的 `tool_audit`。工具不接收模型指定的文件路径，不修改节点或关系。

### read

```json
{"tool":"read","category":"airplane","attribute":"attributes.axis_length_px","mode":"max"}
```

按类别返回全部候选 ID 和原始属性值，跳过关系 Gate。可读 `category`、`center`、`bbox` 以及 `attributes` 下的 `heading`、`color`、`axis_length_px`、`axis_orientation_deg`、`area_px2`、`bridge_side`、`green_infield_visible`、`infield_shape`。缺测或长轴不可靠时停止。一般属性使用 `values`。长轴长度还支持 `min` 和 `max`，模型从完整列表选择操作数，校验器检查它是否为实际极值。

长轴长度通过已有数值答案的 `unit="pixel"` 与 `calculation={"operation":"axis_length_px","operand_ids":["对象ID"]}` 提交。该操作只接受一个对象，要求引用实际长轴测量。题目要求两位小数时按两位小数核对。

节点证据使用从节点根开始的路径。对于省略 `attributes.` 的单段属性名，只有白名单中、根层无同名字段、且该节点直接观测到非空值的路径才可补全。仍检查值和类型。原始提交见 `raw_answer`，发生补全时另记 `attribute_path_audit`。不搜索嵌套字段，不依据答案猜测对象。

### edit

以“最左的车辆向上平移 80 像素后，有多少辆车与其他车辆相距不超过 100 像素”为例，三轮调用如下。

1. **声明意图**。首轮仅看到原题和规划说明。模型保留待移动对象的完整描述，给出计数类别和半径。该记录保存为 `board_plan.edit_intent`。

```json
{"tool":"edit","category":"vehicle","description":"最左的车辆","radius_px":100}
```

2. **绑定对象与制定 Gate**。模型从原题、E 和候选 HBB 中心中选定一个 ID，给出依据，再提交平移操作及全组距离 Gate。工具只接收 `tool_call`，只按 ID 平移。图像 x 向右、y 向下。若无法确定唯一对象，模型可以返回 `needs_evidence`。

```json
{
  "edit_reason":"o003 的中心 [85,200] 在全部车辆中 x 最小",
  "tool_call":{"tool":"edit","object_id":"o003","operation":"translate","delta_x":0,"delta_y":-80},
  "revision":null,
  "gates":[{"board":"metric","layers":["dist_center_px"],"close_rows":"none","close_columns":"none"}]
}
```

3. **核对与作答**。程序检查 ID 属于候选集合，位移、方向和计数半径符合原题。Gate 保留全组行列，含移动对象。单题临时视图只替换指定对象的 HBB 中心。距离计算更新涉及该 ID 的配对，其他配对复用原始 `dist_center_px`。答题轮获得原始节点、编辑记录、更新距离及各对象的最近邻距离，按含边界半径提交所有合格 ID 和原始中心证据。校验器从原图投影重算，核对集合并去重计数。

原始子图和 `board_markdown` 保留移动前的测量，临时结果仅保存在 `tool_result`，不写回图。当前支持一次水平或竖直平移，不更新掩码或 OBB。ID 合法与计算正确不能证明定位符合题意，复测时需独立核对模型选中的 ID。

### aggregate

首轮可按[选板说明](../knowledge_base/downstream/selection.md)调用[集合算子](../src/rs_agent/downstream_core/board_aggregates.py)。模型指定类别和操作，程序在原始节点上解析完整候选集合。只有依赖成对测量的操作需要关系板。工具结果单独交给答题模型，校验器从本题子图重新执行操作并核对证据。图和答案继续使用 `spatial_v2` 与 `spatial_answers_v2`。

| 操作 | 输入范围与边界 | 答案及校验 |
|---|---|---|
| `count_difference` | 两个不相交的已观测类别 | 第一类数量减第二类，单位 count，引用两类全部节点的 category |
| `group_count` | 按桥侧、颜色或朝向分组 | 提交全部成员及分组属性，在 counts 记录每组和总数 |
| `half_share` | 原图中线划分 HBB 中心，线上归右或下 | 指定半图数量除以总数，单位 fraction |
| `quadrant_max` | 按显式坐标或原图中心分四区，边界同上 | 提交获胜区所有对象，记录 quadrant 与 counts。并列时停止 |
| `visible_shape` | 恰有一个绿色内场可见 | 引用可见标记和内场形状，记录 attribute |
| `axis_length_difference_px` | 恰有两个同类对象且均有可靠 OBB | 对原始长轴长度求绝对差，再按题设精度舍入，单位 pixel |
| `coverage` | 拓扑板单参照，保留原始有向覆盖率及其交集面积边 | 操作数依次为分母对象、覆盖物，单位 fraction。提交原始小数，换算成百分数后核对到小数点后两位 |
| `compact_groups` | 度量板同类配对，保留中心距与长轴夹角 | 按题设百分点容差返回所有符合条件的完整组 |
| `connected` | 单一区域掩码及原图两个整数坐标 | 两点必须落在同一非零四连通分量才返回 true |

[掩码工具](../src/rs_agent/downstream_core/board_masks.py)只读取节点记录的原分辨率掩码，核对哈希、面积和范围。船排分组目前采用几何启发式。两个对象需满足图中平行角容差，HBB 中心距不超过较大短轴长度的两倍，中心位移在各自长轴上的投影均不超过各自长轴的一半。对相邻关系取至少两个成员的连通组。紧凑度取组内掩码并集像素面积除以其凸包面积，每个像素视为单位方格。船排错位、尺度差异大或不同船排靠得很近时可能出现误分组。该计算不产生实际停靠归属。

## 8. 验证建议

只做少量固定图真实推理。保持原题、固定图、模型、温度和上下文预算一致。可选最近对象对、三参照距离、方向与距离组合、中心落入、掩码包含或相交、纯属性题，按实际样本可用性取舍。若原图没有所需测量，单记证据不足。历史报告仅用于定位问题，不回放模型输出。

分别记录选板结果、每个 Gate 的行列、原边下标、实际可见矩阵、各次请求输入输出 token 和耗时。统计必要证据保留率时，由独立复核确定所需证据集合，不能仅用模型自行选择的集合做分母。配对题需覆盖参与比较的全部候选对。纯属性题无关系边需求，单列处理。另报投影保真性、边缩减率、模型提交答案命中率和整题通过率。
