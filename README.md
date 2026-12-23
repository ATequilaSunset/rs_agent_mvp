# RS Agent MVP

RS Agent 从遥感图像中提取可追溯的对象证据，再根据问题在空间图上推理。给定一张图和一个问题，系统可以返回对象 ID 与定位框、带单位的数值或布尔判断，并保存模型请求、工具观测、关系选择和答案校验记录。

**下游统一使用 Graph-Board（`D_graph_board`）。** 独立命令、Python 接口和端到端流程走同一条路径。运行时省略 `--condition` 即可。历史实验中的全图、地标邻接和模板筛边策略已退出运行入口，旧结果保留在原目录。

[运行示例](#运行示例) · [上游取证](#上游取证) · [空间图](#空间图) · [Graph-Board 推理](#graph-board-推理) · [结果复核](#结果复核) · [源码导航](#源码导航)

## 架构总览

```mermaid
flowchart TD
    A["遥感原图 + question"] --> B["上游 Qwen4 多模态规划"]
    B --> C["检测、分割或视觉观察"]
    C --> D["整合对象 ID、属性和测量来源"]
    D -->|证据不足且还有预算| B
    D -->|允许结束| E["Python 构图与校验"]
    E --> F["query + spatial_v2"]
    G["已有固定图"] --> F
    F --> H["下游 Qwen4 选板与语义计划"]
    H -->|需要成对关系| I["定位参照、制定 Gate"]
    I --> J["投影原始关系、检查缺测"]
    H -->|仅需节点属性| K["保留完整节点"]
    J --> L["准备矩阵或执行单题工具"]
    K --> L
    L --> M["文本模型作答"]
    M --> N["spatial_answers_v2 校验与审计"]
```

系统把工作分给三个相互独立的环节。

| 环节 | 输入与输出 | 应当在这里排查的问题 |
| --- | --- | --- |
| 上游取证 | 图像和原题 → 带稳定 ID 的对象与观测 | 目标有没有检出，类别、外观和测量是否属于同一实例 |
| 确定性构图 | 对象观测 → 完整的 `spatial_v2` | 几何与像素集合如何计算，来源、方向和单位是否正确 |
| 下游问答 | 原题和固定图 → `spatial_answers_v2` 及检查结果 | 参照是否正确、必要关系是否齐全、提交答案是否符合约束 |

默认端到端流程在同一进程中加载一次 Qwen4-35B-A3B。上游使用视觉输入，下游复用模型做文本推理，二者通过原题与已校验的图交接。下游不重新检测图像。需要像素运算的工具可按节点记录读取已存在的掩码。独立下游也可以直接接收标注图，便于单独研究推理阶段。

## 运行示例

### 环境和配置

从仓库根目录运行。项目要求 Python 3.10 或以上，建议使用独立环境。当前服务器可使用 `/data/wrj/sr_harness/bin/python`。新环境需先配置与本机 GPU 匹配的 PyTorch 和 CUDA，再安装项目与本地 Qwen4 依赖。

```bash
python -m pip install -e '.[qwen4]'
```

安装后可使用 `rs-downstream` 和 `rs-upstream`。源码入口 `./rs-downstream` 优先使用 `RS_AGENT_PYTHON`，其次使用上述服务器解释器，找不到时回退到 `python3`。下文以当前服务器为例，其他机器需替换路径。

```bash
export RS_AGENT_PYTHON=/data/wrj/sr_harness/bin/python
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
BENCH=/data/lz/Bench/DIOR_Spatial_difficult_1220
SAMPLE=dior-difficult-SC-M04
PROFILE=configs/react_extraction_ngram_sharded.yaml
```

| 配置文件 | 用途 |
| --- | --- |
| [spatial_v2.yaml](configs/spatial_v2.yaml) | 基础工具路径、实例关联阈值和空间测量策略 |
| [react_extraction.yaml](configs/react_extraction.yaml) | 四卡 Qwen4、OpenRSD 和下游生成预算，独立上游默认使用 |
| [react_extraction_ngram_sharded.yaml](configs/react_extraction_ngram_sharded.yaml) | 端到端和独立下游默认使用，四张卡放主模型，末两张卡分别保存 n-gram 表的行分片 |
| [react_extraction_zoom_thinking.yaml](configs/react_extraction_zoom_thinking.yaml) | 可选的局部放大和上游规划思考配置 |

配置按 `base_config` 继承。启动前核对模型目录、`physical_gpus` 顺序、工具卡与空闲显存。默认模型目录为 `/data/Qwen4-35B-A3B`。上游还依赖 LAE-DINO、OpenRSD、SAM3 的代码、权重、独立 Python 环境和词表或 support 文件。安装本包不会下载这些资源。仅跑固定图下游时无需启动感知工具。

### 方式一 · 固定图问答

适合验证下游。以下命令只运行 q0022，直接从题库读取原题和标注图。

```bash
./rs-downstream run \
  --input "$BENCH/graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl" \
  --sample-id "$SAMPLE" --output-dir output/board_q0022_001 \
  --config "$PROFILE" --no-thinking --temperature 0 \
  --locator-max-tokens 1024 --max-tokens 2048
```

独立下游接受单个 JSON、JSON 数组或 JSONL。每题包含 `query` 和对象形式的 `TEXT`，建议提供唯一的 `sample_id`。也能直接读取上游导出的 `graph.jsonl` 消息封装。多题可重复传入 `--sample-id`，按文件顺序运行。省略它会读取全部记录，研究迭代时请显式选择少量样本。每次使用新建或空的输出目录。

### 方式二 · 从原图端到端运行

公开输入文件每行一个 JSON 对象。图片路径相对于输入文件，且必须位于数据集目录内。可选的 `image_size` 应与原图一致。例如下面是一行自备数据的格式。

```json
{"sample_id":"example-01","image":"images/scene.jpg","question":"Which ship is closest to the leftmost ship?","image_size":{"width":800,"height":800}}
```

```bash
"$RS_AGENT_PYTHON" scripts/run_spatial_end_to_end.py \
  --input-jsonl "$BENCH/inputs.jsonl" --sample-id "$SAMPLE" \
  --config "$PROFILE" --output-dir output/e2e_q0022_001 --no-thinking
```

端到端入口每次选一题。加 `--upstream-only` 可在取证和构图复核后结束。若取证失败，先检查 `acquisition/`，该题不会进入下游。端到端的 `--no-thinking` 仅控制下游，输出和上下文预算分别由 `--downstream-max-tokens`、`--downstream-max-model-len` 覆盖。

### 方式三 · 分两次运行

适合需要固定检测结果、反复改进下游的场景。第一条命令单独构图，第二条命令对同一份图做真实问答。

```bash
"$RS_AGENT_PYTHON" -m rs_agent.upstream_cli \
  --config "$PROFILE" --input-jsonl "$BENCH/inputs.jsonl" \
  --sample-id "$SAMPLE" --output-dir output/acquisition_001

./rs-downstream run --input output/acquisition_001/graph.jsonl \
  --sample-id "$SAMPLE" --output-dir output/qa_001 --no-thinking
```

独立上游的 `graph.jsonl` 在输出目录根部，端到端入口的同名文件在 `acquisition/` 下。标注图与自动取证图可能包含不同对象和证据，二者的结果应分开解读。

## 上游取证

[ReAct 循环](src/rs_agent/upstream.py)将原图、问题、当前需求、候选对象、工具能力与剩余预算交给规划模型。规划模型更新 `requirements`，选择 `call_tool`、`perceive` 或 `finish`。默认最多执行三次取证动作，随后只允许只读检查。批量获取多个对象的属性可以占用一次动作，实际视觉请求数另行统计。启用放大配置时，另有最多两次局部查看机会。

| 动作 | 负责的观测 | 约束 |
| --- | --- | --- |
| `hbb_detect` | LAE-DINO 水平框、类别和位置 | 显式提供本轮所需英文类别。再次检测时要包含仍需保留的类别 |
| `obb_detect` | OpenRSD 旋转框和四点几何 | 可用类别受本地 support 缓存限制 |
| `segment_objects` | SAM3 原图掩码、面积和范围 | 使用真实 HBB 引导，按掩码或面积需求调用 |
| `perceive` | 颜色、形状等外观，或在受限条件下补检 | 补检框保留视觉模型来源，不能代替实测掩码或旋转几何 |
| `zoom_in` | 按原图区域或对象裁剪局部视图 | 仅在启用放大时可选，坐标需映射回原图 |

[取证状态](src/rs_agent/extraction.py)按类别和空间匹配关联观测，为对象分配 ID，逐项记录测量、来源、缺测与冲突。车辆别名归并见[车辆类别策略](docs/vehicle_category_policy.md)。模型声明完成后，程序还会核对证据需求。未解决的冲突不能进入构图层。取证阶段保留候选集合，最终目标选择留给下游。

## 空间图

[构图过渡层](src/rs_agent/extraction_graph.py)调用[共享构图与校验器](src/rs_agent/spatial_graph.py)生成 `spatial_v2`。本项目约定 **E 是对象列表，V 是关系列表**。

| 字段 | 内容 |
| --- | --- |
| `schema_version` | 固定为 `spatial_v2` |
| `E` | 节点 ID、类别、水平框、中心、属性、测量及来源 |
| `V` | 原始关系字典，记录源对象、目标对象、关系和相应的测量值、单位、对称性与来源 |
| `metadata` | 图像信息、几何约定、构图策略及可追溯信息 |

- **位置与距离**用原图坐标，原点在左上角，x 向右、y 向下。距离 `dist_center_px` 是两个 HBB 中点的欧氏距离。缺少 HBB 时优先使用 OBB 外接框或已观测的水平框。题目明确给出正值 GSD 时，可将像素距离乘以米/像素换算为米。
- **长轴与夹角**由 OBB 四点计算。长轴没有首尾之分，不能据此推出车辆行进方向。平行、垂直的判定容差见 `spatial_policy`。
- **面积与区域**使用掩码像素集合。按面积确定目标后，沿用同一 ID 的 HBB 或 OBB 做后续几何计算。掩码外接框单独保存，掩码重心不参与距离计算。
- **语义归属**要求实测证据。船与码头的框相交只用于候选筛选，实际停靠计数依赖 `berthed_at`。缺测与明确观测为假必须区分。

## Graph-Board 推理

Graph-Board 在已有空间图上组织关系。对 N 个对象，每层可视为一张 N × N 的逻辑表，**行是主体，列是参照**。例如方向板的第 i 行、第 j 列描述对象 i 相对对象 j 的方位。Gate 从原始关系中选择答题所需的范围，减少模型需要阅读的关系数量。它不减少上游已经完成的构图工作，也不保证总 token 一定下降。

### 从题目到答案

| 阶段 | 模型看到什么 | 模型与程序分别做什么 |
| --- | --- | --- |
| 1. `board_selection` | 原题与[选板摘要](knowledge_base/downstream/selection.md) | 模型提出主体类别、参照角色、定位算子与关系层，或声明工具意图。此时没有对象 ID |
| 2. `board_gating` | 原题、完整节点、语义计划、节点定位结果和所选板的详细知识 | 程序按算子定位参照。模型提出有依据的行列关闭规则，必要时在本轮修订计划。纯属性题跳过此轮 |
| 3. 投影与工具 | 程序读取原始关系 | 展开实际行列，检查必要测量，合并多块板选中的原始边。按需执行单题工具 |
| 4. `answer` | 原题、完整节点与元数据、定位提示、Markdown 矩阵或工具结果 | 模型比较候选、组合约束，提交对象、数值或布尔答案及证据 |
| 5. 校验 | 程序读取实际提交和投影图 | 校验结构、对象 ID、引用值、单位和受支持的计算，保存结果与诊断 |

一般关系题有三次模型调用，分别为选板、Gate 和答题。程序投影与校验不增加模型调用。仅用节点即可回答的题仍执行选板，记录为 `attribute_only`。需要多个空间关系时，各板分别决定保留范围，取并集生成一份 `TEXT_star`。只有 `V` 被筛选，原始关系按下标去重并保持顺序，完整 `E`、测量来源、单位、对称性、版本与元数据保留。

### 三种关系板

| Board | 可用关系 | 常见问题 |
| --- | --- | --- |
| [度量 metric](knowledge_base/downstream/metric.md) | HBB 中心距离、OBB 无向长轴夹角 | 最近对象、多参照半径交集、近似等距、长轴夹角最小 |
| [方向 direction](knowledge_base/downstream/direction.md) | 水平左/右、垂直上/下 | 某参照物左侧且距另一参照物最近的对象，可联合度量板 |
| [拓扑 topology](knowledge_base/downstream/topology.md) | 中心落入、整体包含、相交、覆盖率、停靠归属 | 区域内车辆、被覆盖比例、各码头停靠船数 |

程序在各角色类别内默认保留所有候选。参照角色可用 `leftmost`、`topmost`、分排、分列、长轴方向、实测面积等算子定位。定位最左参照的条件只用于参照，不能据此把主体也缩成最左的一个。Gate 支持单参照、多参照、集合对集合、同类两两比较。若题目要求唯一绑定而出现未消除的并列，或必要关系缺测，系统记录证据不足。

### 示例 · 三个参照物如何形成一张表

DIOR Spatial Difficult 的 q0022 要找出一台风机，它离最左、最上、最下风机的距离分别不超过 650、550、650 像素。题中有 8 个风机节点。程序按原图 HBB 中心解析三个参照，题目中的“其他”排除了它们自身，留下 5 个候选。

| 候选 | 最左 o004 ≤ 650 | 最上 o001 ≤ 550 | 最下 o008 ≤ 650 |
| --- | ---: | ---: | ---: |
| o002 | 374.94 | 189.65 | 707.26 |
| **o003** | **186.98** | **378.15** | **601.44** |
| o005 | 716.97 | 522.66 | 559.56 |
| o006 | 623.42 | 594.90 | 376.01 |
| o007 | 549.34 | 694.79 | 185.95 |

这 15 个距离格包含超出阈值的观测，模型据此逐行检查三个条件。只有 `o003` 满足全部上限，映射回原图的 HBB 为 `[134, 444, 162, 469]`。表中数值仅为展示而舍入，复核使用原始测量。此例说明固定图上的推理过程，无法据此判断上游实际检出率。

### 单题工具

- **`read`** 读取候选节点的白名单属性，例如颜色、中心、长轴长度与掩码面积。模型可据完整候选列表比较极值。
- **`edit`** 处理假设平移。模型先声明意图，再根据对象列表选定唯一 ID。工具只按 ID 平移临时视图中的 HBB 中心，更新与该对象相关的距离，保留其他对象对的原始距离。原图和输入图不变。
- **`aggregate`** 执行已定义的集合运算，例如分组计数、数量差、半图占比、象限统计、覆盖率、紧凑分组和区域四连通。程序依据同一份投影重新核对工具结果。像素运算需要可访问且与记录一致的原分辨率掩码。

[Graph-Board 详细设计](docs/downstream_graph_board.md)给出了算子、Gate 表达式、修订约束和工具参数。

## 结果复核

### 先看路径和状态，再核对答案

单题单次运行的下游记录直接写入输出目录。端到端运行时使用其 `downstream/` 子目录。多题独立运行时，各题明细位于 `samples/<序号>_<sample_id>/`。

| 文件 | 可以回答的问题 |
| --- | --- |
| `report.json`（端到端根目录） | 上游是否完成，是否调用下游，最终状态是什么 |
| `acquisition/samples/<id>/upstream/` | 查看 `requirements.json`、`trace.json`、`status.json`、逐轮观测和提取结果，定位取证缺口 |
| `acquisition/samples/<id>/transition/graph.json` | 构图后、筛选前有哪些对象和原始边 |
| `config.json`、`summary.json` | 实际策略、运行参数、调用次数、题目状态和 token 统计 |
| `prepared.json` | `board_plan` 记录语义计划、绑定与 Gate。检查 `projection_audit`、`TEXT_star`、`board_markdown` 和可选的 `tool_result` |
| `steps.json` | 每轮模型实际收到的内容、响应、状态和调用耗时 |
| `answer.json`、`answers.jsonl` | 单题的原始提交、结构化结果和校验反馈，以及批次答案汇总 |

`answered` 表示提交通过已实现的程序检查。还需对照题意、候选覆盖和参考答案判断是否答对。定位题检查最终提交 ID 对应的原图框，计数题检查成员集合及去重数量。解释里提及的对象不能替代正式提交。

| 状态或现象 | 优先检查 |
| --- | --- |
| `needs_evidence` | 先看参照是否唯一，再看原图是否存在必要测量、掩码是否可读、投影是否保留必要关系 |
| `invalid_semantic_plan`、`invalid_revision`、`invalid_gates` | 对照 `steps.json` 与选板、修订及关闭规则，不会自动切回全图 |
| `excluded_ambiguous_axis` | 参与比较的对象是否有有效 OBB 和可靠长轴 |
| `answer_conflict` | 对照原始提交与引用边，检查端点、单位、操作数和计算结果 |
| `context_overflow` | 分轮检查输入 token 与预留生成预算。系统不会静默截断证据 |

独立下游默认上下文 40,960 token，选板和 Gate 每轮分别预留 1,536，答题预留 4,096。可用 `--max-model-len`、`--locator-max-tokens` 和 `--max-tokens` 调整。思考默认开启。本地 Qwen4 加 `--no-thinking` 时会尝试用 XGrammar 约束规划和答案结构，实际解码方式以每轮响应记录为准。结构合法仍需证据验证。

## 源码导航

| 阅读目标 | 入口 |
| --- | --- |
| 端到端编排与模型生命周期 | [运行脚本](scripts/run_spatial_end_to_end.py) · [阶段交接](src/rs_agent/extraction_pipeline.py) · [Qwen4 文本客户端](src/rs_agent/qwen4_downstream.py) · [n-gram 分片](src/rs_agent/ngram_sharding.py) |
| 上游规划与感知 | [上游命令](src/rs_agent/upstream_cli.py) · [多模态规划](src/rs_agent/multimodal_planner.py) · [取证循环](src/rs_agent/upstream.py) · [工具](src/rs_agent/tools.py) |
| 图与答案协议 | [空间图](src/rs_agent/spatial_graph.py) · [答案校验](src/rs_agent/spatial_downstream.py) · [空间算子](src/rs_agent/spatial_operators.py) |
| 下游调度与提示 | [命令行](src/rs_agent/downstream_cli.py) · [执行器](src/rs_agent/downstream.py) · [Graph-Board](src/rs_agent/downstream_core/graph_board.py) · [知识库](knowledge_base/downstream/) |
| 参照定位与工具 | [定位算子](src/rs_agent/downstream_core/board_selectors.py) · [工具调度](src/rs_agent/downstream_core/board_tools.py) · [集合计算](src/rs_agent/downstream_core/board_aggregates.py) · [掩码计算](src/rs_agent/downstream_core/board_masks.py) |

进一步阅读 [下游运行与审计](docs/qwen4_architecture.md)、[空间算子规则](docs/spatial_operator_rules.md)及[项目实验约定](AGENTS.md)。每轮只改动上游或下游一方，使用少量代表题真实推理。历史记录保留原始条件与结果，当前样本的复核结论单独记录。
