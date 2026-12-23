# Qwen4 下游运行与审计

[项目架构与运行示例](../README.md) · [Graph-Board 设计与算子](downstream_graph_board.md) · [空间测量](spatial_operator_rules.md)

## 统一入口

[独立命令](../src/rs_agent/downstream_cli.py)、[端到端编排](../src/rs_agent/extraction_pipeline.py)和 Python 的 `run_query` 共用[下游执行器](../src/rs_agent/downstream.py)。唯一策略为 `D_graph_board`，可以省略 `--condition`。显式指定旧策略会报错。图规模不再决定是否规划，也不再接受强制筛边或节点数、边数路由阈值参数。

独立运行由命令行管理本地 Qwen4 的加载和释放，多题共用模型。端到端运行借用上游实例，模型生命周期由外层管理。两种入口都将原题和已校验的空间图交给下游。只有单题工具会根据图中保存的掩码路径访问对应像素数据。

```mermaid
flowchart TD
    I["query + TEXT"] --> V["输入校验"]
    V --> S["board_selection 读取原题与知识库摘要"]
    S -->|需要关系| R["按 E 定位参照，加载所选板知识"]
    R --> G["board_gating 提交行列关闭规则或修订"]
    G --> P["按 V 的原始下标投影"]
    S -->|纯节点属性| P
    P -->|缺少必要测量| N["needs_evidence"]
    P -->|证据齐全| T{"调用单题工具？"}
    T -->|是| U["执行 read、edit 或 aggregate"]
    T -->|否| M["准备 Markdown 矩阵或节点属性"]
    M --> A["answer"]
    U --> A
    A --> C["空间答案校验并保存证据"]
```

## 代码调用顺序

1. `execute_record` 读取 `query` 和 `TEXT`，调用共享校验器。通过后进入 `_infer`，每题都先调用 `_plan_boards`。
2. [选板](../src/rs_agent/downstream_core/graph_board.py)读取完整的 `selection.md` 和各板文件的首行摘要。首轮只做题意规划，不传入节点与关系。
3. 需要关系时，[定位算子](../src/rs_agent/downstream_core/board_selectors.py)从节点属性解析角色。Gate 模型读取完整节点和所选板说明，提出关闭规则。修订不能替换已确定的参照或已观测的主体类别集合。平移题由模型在这一步确定移动 ID。
4. `project` 按各板实际行列抽取原始关系及依赖边，保留原顺序，调用共享图校验器。多板共用同一份投影图。纯属性题的 V 可为空。
5. [工具调度](../src/rs_agent/downstream_core/board_tools.py)根据计划执行单题计算。答题提示包含原问题、完整节点和元数据。普通关系使用 Markdown 表格，工具题使用工具调用及结果，避免将编辑前的距离误作当前距离。
6. [答案校验器](../src/rs_agent/spatial_downstream.py)对照投影图检查提交。结构或证据不合格会保留原始响应和失败阶段，不自动重试。

## 检查一次运行

| 检查对象 | 记录 | 复核重点 |
| --- | --- | --- |
| 入口 | `config.json`、`summary.json` | `condition` 为 `D_graph_board`。属性题的 `route` 可为 `attribute_only` |
| 参照 | `prepared.json → board_plan` | 比较 `semantic_plan`、`resolution`、`revision`、`bindings`，按原题顺序核对每个角色 |
| 候选 | `board_plan.gates`、`exclusions` | 查看行列关闭依据。独立列出应保留的对象对，检查有无漏筛 |
| 原始边 | `projection_audit`、`TEXT_star` | `retained_edge_indices` 对应原始 V，`missing_in_source` 记录缺失测量。一个单元格可能依赖多条边 |
| 模型实际输入 | `steps.json` | 查看选板、Gate 与答题轮的 messages、响应、耗时和解码方式。纯属性题跳过 Gate |
| 最终提交 | `answer.json` | 对照 `raw_answer`、`target_ids`、数值单位、证据和反馈。程序接受和参考答案命中分别记录 |

上下文按调用逐次检查。默认每轮规划最多生成 1,536 token，答题最多 4,096，输入与预留生成合计不得超过 40,960。比较开销时累计所有实际模型请求，单独记录加载时间。关系边数下降不能直接推导出总耗时或总 token 下降。
