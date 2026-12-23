# downstream 架构与运行说明

[项目入口](../README.md) · [空间测量规则](spatial_operator_rules.md) · [执行器](../src/rs_agent/downstream.py) · [策略与定位](../src/rs_agent/downstream_core/)

上游提供原题和已校验的 `spatial_v2` 图。下游只读取文本，不调用感知工具。独立运行时由 CLI 加载本地 Qwen4 并负责释放。端到端运行时借用上游的实例，模型生命周期由外层管理。

```mermaid
flowchart TD
    I["query + TEXT"] --> V["spatial_v2 校验与中心距离检查"]
    V -->|D| D["模型按摘要分解主体、参照和关系"]
    D -->|纯属性| T["完整 E 与元数据，关系用 Markdown 展示"]
    D -->|选中 Board| B["主体同类行全开，按需加载知识库并定位参照"]
    B --> G["模型选择关闭规则，程序一次生成行列范围"]
    G -->|结构合法且证据齐全| T
    G -->|无效或缺测| N
    T --> M
    V -->|A/B/C| P["解析角色、约束、算子和答案类型"]
    P --> R{"按策略和上下文预算选择路径"}
    R -->|全图| F["保留原图"]
    R -->|需要参照| L["模型从完整节点定位地标"]
    L --> K{"绑定是否唯一且符合题意"}
    K -->|通过| S["按地标或任务筛选原始 V"]
    R -->|全局或属性问题| S
    S --> C{"核对候选、关系和测量依赖"}
    C -->|漏筛| H["补回原始关系并复核"]
    H --> C
    C -->|原图缺测| N["记录证据不足"]
    K -->|未通过| N
    F --> M["模型回答原题"]
    C -->|通过| M
    M --> A["spatial_answers_v2 证据与题意复核"]
    A --> O["逐题记录与批次汇总"]
    N --> O
```

## 同一入口的四种策略

| 参数 | 参照定位 | 答题图 |
| --- | --- | --- |
| `A_full` | 在答题时同时完成 | 原始全图 |
| `B_landmark` | 有参照时单独定位 | 保留与任一已核验地标相连的全部边。无地标时保留全图 |
| `C_optimized`，默认 | 与 B 相同 | 按候选类别、角色、算子和测量依赖筛边。只读属性时 V 可以为空 |
| [`D_graph_board`](downstream_graph_board.md) | 语义计划决定选板，按序执行分排、长轴和极值等节点算子，第二轮可修订并提交行列集合 | 合并原始关系边。答题时展示完整节点 JSON 与 Markdown 矩阵 |

默认 B/C 在节点超过 15、边超过 200、全图加输出预算超限或包含排序、多角色、多约束、候选两两比较等任务时启动筛选。可用 `--max-nodes` 和 `--max-edges` 调整。简单小图可以直接回答。小图中两个参照独立定位、只需比较二者测量值时，自动模式直接作答，省去重复发送完整节点的开销。`--force-subgraph` 强制 B/C 对小图也执行筛选，A 始终保留全图。无法解析的普通问题自动走全图或标明 `full_fallback`，强制模式逐题返回 `unsupported_query`。不得以截断上下文或换一种距离定义代替所需证据。

同题的 B 和 C 只有在完整定位请求相同时才共享本轮定位调用。每种策略单独向模型请求最终答案。定位失败将终止该题对应策略，其他题继续执行。定位输入不含原问题、最终任务或答案，只给角色规则、各类候选 ID 和 V 为空的完整节点图。缺失或冲突的绑定不会被程序改为另一个 ID。

D 以 `board_plan.semantic_plan` 在两轮之间传递关系计划，以 `board_plan.bindings` 记录算子定位的对象。选板和修订都不能指定主体过滤器或定位算子。Gate 按每块板的关系汇总列，关闭记录见 `board_plan.exclusions`。答题提示读取实际行的并集。纯属性问题跳过 Gate。不触发模板路由或跨策略共享定位。非法 Gate 直接记录失败，缺测时保留诊断。运行时请核对 `prepared.json` 中的 `board_plan`、`board_markdown` 和 `projection_audit`。

## 证据如何保留

- [问题解析](../src/rs_agent/downstream_core/planner.py) 与[英文语法](../src/rs_agent/downstream_core/english.py) 只读取题面和可选的答案类型。支持有限的中文模板、英文方向排序、区域计数、属性选对后换算距离、上下目标面积差和双参照阈值等问法。自由表述可能需要全图直答。
- [定位校验](../src/rs_agent/downstream_core/locator.py) 先应用显式半幅坐标条件，再计算指定方向的极值。角落描述要求两轴指向同一唯一对象。相互依赖的角色按依赖次序核验。
- [子图筛选](../src/rs_agent/downstream_core/projection.py) 保留所有 E、属性、来源、schema 和 metadata。只取原 V 中的字典，索引基于中心距离检查后的输入，按源顺序排列。按角色排除参照自身，不预选胜出者。方向保留候选的真实符号，距离只用 `dist_center_px`。包含和重叠需要实测交集和面积，服务区计数使用目标到区域的 `center_in_mask`，停靠只用实测 `berthed_at`。
- [共享校验](../src/rs_agent/spatial_downstream.py) 检查 ID、引用值、单位和算术。[题意校验](../src/rs_agent/downstream_core/claims.py) 再按已识别计划核对参照、操作数、筛选、阈值和排序。面积使用真实掩码像素，按面积选出的对象用同一 ID 的 HBB 中心继续求距或定位。计数从模型给出的对象 ID 列表长度得到。观测缺失与空集合有不同含义。

## 如何复查一次运行

输入是单个 JSON、数组或 JSONL。每项包含 `query` 和 `TEXT`，可加 `sample_id` 及 `answer_kind`。也支持现有上游 `graph.jsonl` 的单条用户消息封装。可以重复传入 `--sample-id` 选择少量题目，按输入文件中的顺序执行。指定的题号不存在或重复出现时，会在加载权重前报错。输出目录须为空。预留答案 4096、定位 1536、总上下文 40960 token。每次请求独立预算。

```bash
./rs-downstream run --input path/to/selected.jsonl --output-dir output/downstream_001 \
  --condition A_full --condition B_landmark --condition C_optimized --force-subgraph
```

| 文件 | 重点字段 |
| --- | --- |
| `summary.json` | 各题路径、状态、实际调用数、各策略独立计算的提示 token 总数 |
| `answers.jsonl` | 各题各策略的答案，按输入顺序追加 |
| `prepared.json` | 题面计划、定位审计、答题图 TEXT_star、保留边索引、补回记录、源图缺测 |
| `steps.json` | 按调用次序保存请求、原始响应、耗时、token 与共享来源 |
| `answer.json` | 模型原始答案、证据、校验状态及错误反馈 |
| `config.json` | 本次策略、模型与生成参数，排除 API 密钥 |

对照时从 `summary.json` 的 `output_dir` 进入各题目录。只有 `answered` 提供通过当前检查的结果。统计准确率时再与参考答案比较。原始回答正确但证据错误应单列。真实调用的成本请按 `steps[].model_called` 汇总，策略间比较则计入每组完整的定位和答题成本。
