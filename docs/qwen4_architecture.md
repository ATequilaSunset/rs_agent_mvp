# RS Agent 上下游共享 Qwen4

端到端入口只加载一次 Qwen4-35B-A3B。上游完成图像规划和视觉取证，Python 构图并独立复核。检查通过后，下游用同一份权重开启纯文本会话，只接收原始问题和完整的 `spatial_v2` 图。上游的图像、历史消息和生成缓存不进入答案请求。

## Exp9 分步问答

![Exp9 分步推理](diagrams/qwen4_exp9.png)

[SVG 矢量图](diagrams/qwen4_exp9.svg) · [可编辑源文件](diagrams/qwen4_exp9.dot)

[原 Exp9 架构图与运行入口](../wrj_experiments/exp9_spatial_roles/README.md) 对应固定图下游实验。简单图直接作答。复杂图根据原任务解析结果选择单地标、多地标、依赖地标或属性任务分支。定位和回答使用同一个 Qwen4 实例，分别校验角色绑定与最终证据。该入口保留原来的 B/C 投影和共享定位规则。

## 通用端到端入口的全图问答

![Qwen4 下游问答](diagrams/qwen4_downstream.png)

[SVG 矢量图](diagrams/qwen4_downstream.svg) · [PNG 图片](diagrams/qwen4_downstream.png) · [可编辑 Graphviz 源文件](diagrams/qwen4_downstream.dot)

下游默认启用思考。分词器先按本地 Qwen4 模板计算输入长度，预留的输出额度同时包含思考和最终答案。模板已填入思考起始标记，解析器按结束标记的控制 token 分离两部分。关闭思考时模板已填入空思考区，直接读取答案。生成被截断或思考区没有闭合时，即使文本中含有 JSON 也不能作为有效答案。

| 阶段 | 模型输入 | 默认上下文上限 | 默认单次输出上限 | 思考 |
| --- | --- | ---: | ---: | --- |
| 规划与视觉取证 | 图像和当前任务 | 16,384 | 1,024 | 关闭 |
| 全图问答 | 原问题和完整图 | 40,960 | 4,096 | 开启 |

超过 4,096 tokens 的纯文本输入按块预填充，同一请求内的缓存延续到下一块，完整的图仍参与推理。正常结束的答案由 `spatial_answers_v2` 校验器核对。模型选择的对象、参照物和测量必须来自输入图。完整图放不下时返回 `context_error`，保留原始证据并跳过生成。答案通过校验仅表示与图内声明的证据一致。

默认工作流将计数题作为对象筛选处理。答案给出满足条件的对象 ID，数量取列表长度。若题目还限定了位置等条件，而图中缺少相应证据，模型应返回 `answer=null` 并说明原因。此时状态为 `needs_evidence`，不能按零个对象处理。

对单参照物的中心方位对象筛选题，若模型把方向边的主客体写反，校验器先根据题目和可见节点独立核对唯一参照物、目标类别、方位和完整集合或距离排名。核对一致且图中双向事实齐全时，从当前可见的原始边重新取证，所有引用再次经过同一个校验器。原始答案和目标 ID 保留，`direction_evidence_audit` 记录变化。参见[小样本回归记录](../qwen4_experiments/phase1_fixed_graph/README.md)。

**读结果时还要检查题目条件。** `answered` 表示引用的图内事实和已声明的关系通过检查，`question_semantics_certified=false` 表示题意仍需复核。实测中，`q0329` 询问路上的车辆数。模型列出了 16 个车辆 ID，证据仅为车辆类别。图中没有道路实体或车辆与道路的关系，无法据此确认有多少辆车在路上。

## 系统框架

![系统框架图](diagrams/qwen4_architecture.png)

[SVG 矢量图](diagrams/qwen4_architecture.svg) · [PNG 图片](diagrams/qwen4_architecture.png) · [Graphviz 可编辑源文件](diagrams/qwen4_architecture.dot)

## Mermaid 可编辑版本

```mermaid
flowchart TB
    I["输入：遥感原图 + 自然语言问题"]

    subgraph UP["① 上游：Qwen4 多模态 ReAct 取证"]
        P["Qwen4-35B-A3B 规划器<br/>读取图像、需求、当前证据、工具能力与预算"]
        A{"选择动作"}
        H["hbb_detect · LAE-DINO<br/>开放词汇水平框 / 中心"]
        O["obb_detect · OpenRSD<br/>缓存类别旋转框 / 无向轴"]
        S["segment_objects · SAM3<br/>HBB 框引导的掩膜 / 面积"]
        V["perceive · 同一个 Qwen4 实例<br/>对象裁剪属性取证 / 整图补检"]
        E["证据状态 ExtractionState<br/>全部候选、稳定对象 ID、逐属性来源、未知与冲突"]
        F{"finish 检查<br/>模型确认 + 程序证据校验"}
        R["extraction_results.json<br/>规范化对象事实"]
        X["上游失败<br/>保存部分证据与审计"]

        P --> A
        A -->|call_tool| H
        A -->|call_tool| O
        A -->|call_tool| S
        H -.->|SAM3 前置：真实 HBB 观测| S
        A -->|perceive| V
        H --> E
        O --> E
        S --> E
        V --> E
        E -->|观测与缺失证据反馈| P
        A -->|finish| F
        E -.->|校验对象事实| F
        F -->|通过| R
        F -->|未通过且有剩余预算| P
        F -->|预算耗尽仍未通过| X
    end

    subgraph TRANS["② 独立 Python 构图层"]
        T["extractions_to_graph<br/>确定性计算几何与空间关系"]
        G["完整 spatial_v2 图<br/>E：对象、测量、外观属性与来源<br/>V：方位、距离、轴关系及可用的掩膜关系"]
        T --> G
    end

    subgraph DOWN["③ 下游空间问答"]
        D["Qwen4-35B-A3B · 复用上游实例<br/>问题 + 完整空间图 → 参照绑定与答案推理"]
        C["答案与图内证据校验"]
        Y["spatial_answers_v2<br/>对象集合 / 布尔值 / 数值<br/>或证据不足、弃答状态"]
        D --> C --> Y
    end

    I --> P
    R --> T
    G --> D
    I -.->|原问题| D

    classDef model fill:#e8edff,stroke:#4f62c0,color:#172554;
    classDef tool fill:#e5f5f0,stroke:#2c8c78,color:#134e4a;
    classDef data fill:#f1f5f9,stroke:#64748b,color:#0f172a;
    classDef gate fill:#fff4d9,stroke:#b68b32,color:#713f12;
    classDef failure fill:#fff0f0,stroke:#bd6262,color:#7f1d1d;
    class P,V,D model;
    class H,O,S tool;
    class I,E,R,T,G,C,Y data;
    class A,F gate;
    class X failure;
```

## 读图说明

- 取证动作 `call_tool` 与 `perceive` 共用最多 3 次的预算。第三次取证后，只允许再做一次只读决策检查；一次批量取证可能包含多次模型生成。
- `perceive` 与规划复用 `Qwen4Backend`。工具可提供的证据优先由工具获取；有效 HBB 未检出后，可按约束回退到整图视觉补检。对象属性取证使用执行器绑定的裁剪图。
- 已声明类别有候选时，Planner 可在同一轮把遗漏的外观属性追加到 `requirements`，并用 `perceive` 的 `attributes` 模式对这些 ID 取证。执行器按更新后的需求校验每个对象和属性。只读轮不能追加或取证。
- 部件颜色按类别在 `extraction.PART_COLOR_REGIONS` 注册。目前支持飞机机尾。取证时以 `part_colors.tail` 为单个属性名，按飞机 ID 保存颜色、可见依据和来源。构图后可引用 `attributes.part_colors.tail`。机身仍用 `fuselage_color`。部件不可辨时保留未知，不能用主体颜色补值。
- SAM3 需要真实 HBB 观测。Qwen4 补检框不冒充 HBB 来源；模型不能凭视觉观测编造掩膜面积或长轴。
- 上游保留全部候选和对象事实。空间关系由独立 Python 层生成；关系是否可用取决于实际测量证据。图协议与答案协议沿用 `spatial_v2`、`spatial_answers_v2`。
- 当前新端到端入口将完整图交给下游，`TEXT_star` 保留完整 `spatial_v2`。图中未加入独立地标实验的路由或子图投影。
- 图中的失败分支概括预算耗尽后的阻断；后端运行错误等异常也可能使上游提前失败。失败样本不进入构图与下游。

## 与代码的对应

| 模块 | 当前实现 |
| --- | --- |
| 新端到端入口 | [`scripts/run_spatial_end_to_end.py`](../scripts/run_spatial_end_to_end.py) |
| Qwen4 上游配置 | [`configs/react_extraction.yaml`](../configs/react_extraction.yaml) |
| Qwen4 加载与生成 | [`src/rs_agent/vlm_backend.py`](../src/rs_agent/vlm_backend.py) |
| 多模态规划与视觉取证 | [`src/rs_agent/multimodal_planner.py`](../src/rs_agent/multimodal_planner.py) |
| 取证循环、预算与 finish 校验 | [`src/rs_agent/upstream.py`](../src/rs_agent/upstream.py) |
| 候选实例及属性证据状态 | [`src/rs_agent/extraction.py`](../src/rs_agent/extraction.py) |
| 独立构图与共享空间关系实现 | [`src/rs_agent/extraction_graph.py`](../src/rs_agent/extraction_graph.py)、[`src/rs_agent/spatial_graph.py`](../src/rs_agent/spatial_graph.py) |
| 下游纯文本生成与控制 token 解析 | [`src/rs_agent/qwen4_downstream.py`](../src/rs_agent/qwen4_downstream.py) |
| 模型生命周期与阶段交接 | [`src/rs_agent/extraction_pipeline.py`](../src/rs_agent/extraction_pipeline.py) |
| 下游推理与答案校验 | [`src/rs_agent/downstream.py`](../src/rs_agent/downstream.py)、[`src/rs_agent/spatial_downstream.py`](../src/rs_agent/spatial_downstream.py) |

## 独立地标实验

[`run_landmark_experiment.py`](../wrj_scripts/run_landmark_experiment.py) 委托 [地标实验入口](../wrj_scripts/run_landmark_roles_experiment.py) 读取已生成的图。独立进程按需加载一个本地实例供同一批样本使用。全图路径只做答案推理，地标路径先定位参照物，再用保留完整节点和原始关系字典的投影图作答，两个阶段共用同一实例。具体命令见 [地标实验说明](../wrj_scripts/README.md)。

![独立地标实验的三条推理路径](diagrams/qwen4_landmark.png)

[SVG 矢量图](diagrams/qwen4_landmark.svg) · [PNG 图片](diagrams/qwen4_landmark.png) · [可编辑 Graphviz 源文件](diagrams/qwen4_landmark.dot)

## 部署和输出

端到端和独立下游默认使用 [六卡配置](../configs/react_extraction_ngram_sharded.yaml)。GPU `3,6,2,1` 承载视觉编码器和解码器，GPU `7,4` 承载 n-gram 表的两个行分片。可通过 `--config configs/react_extraction.yaml` 选择原四卡配置。两种配置均使用本地 `/data/Qwen4-35B-A3B` 和 Transformers BF16。独立上游命令的默认部署配置不变。

端到端记录位于输出根目录下的 `runtime/`、`acquisition/` 和 `downstream/`。主报告的 `downstream_model_calls` 统计问答次数。取证报告中的 `downstream_called=false` 只描述取证阶段。可用 `downstream/context_audit.json` 核对预算，用 `downstream/answer.json` 查看结果和证据。

## 重新生成图片

```bash
neato -n2 -Tsvg docs/diagrams/qwen4_exp9.dot -o docs/diagrams/qwen4_exp9.svg
neato -n2 -Tpng -Gdpi=128 docs/diagrams/qwen4_exp9.dot -o docs/diagrams/qwen4_exp9.png
neato -n2 -Tsvg docs/diagrams/qwen4_downstream.dot -o docs/diagrams/qwen4_downstream.svg
neato -n2 -Tpng -Gdpi=160 docs/diagrams/qwen4_downstream.dot -o docs/diagrams/qwen4_downstream.png
neato -n2 -Tsvg docs/diagrams/qwen4_landmark.dot -o docs/diagrams/qwen4_landmark.svg
neato -n2 -Tpng -Gdpi=160 docs/diagrams/qwen4_landmark.dot -o docs/diagrams/qwen4_landmark.png
dot -Tsvg docs/diagrams/qwen4_architecture.dot -o docs/diagrams/qwen4_architecture.svg
dot -Tpng -Gdpi=160 docs/diagrams/qwen4_architecture.dot -o docs/diagrams/qwen4_architecture.png
```
