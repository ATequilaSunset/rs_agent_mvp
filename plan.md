# RS Agent MVP 实施计划

日期：2026-11-20（Asia/Shanghai）  
项目根目录：`/data/lz/pythonProjects/RS_Agent_MVP`  
状态：最小 agent 已实现；39样本数据转换、三工具真实推理、固定10样本冒烟与全部39样本运行均已完成并通过工程校验。全量结果见 `output/runs/dior39_001/`，复现方式见 `README.md`。

## 1. 目标与已确认范围

建立一个最简、可实际执行的遥感图像 agent：由本地 Qwen3-32B 根据问题选择真实 YOLO 工具，读取观测并决定是否继续，最终生成与现有 `output/full.jsonl` 格式一致的图文本，保存完整执行记录。

| 项目 | 确定方案 |
| --- | --- |
| 数据范围 | 仅使用 `gold_category/test` 下现有的 39 个带问题与 GT 的样本 |
| 任务终点 | 构 graph；不执行后续问答、不输出 `target_ids` 答案 |
| graph 范围 | 默认采用前述建议：问题相关子图，保留参照物候选及全部目标候选，不提前按最近/最远或 top-k 筛出答案 |
| planner | `/data/lz/models/Qwen3-32B`，纯文本模型 |
| 执行方式 | 单 agent、有界的“规划—工具调用—观察—继续/结束”循环 |
| 工具 | HBB、OBB、Segment，使用现有官方预训练权重 |
| 数值与几何 | Python 确定性计算；LLM 不自由生成坐标、角度或几何事实 |
| 输出 | 严格保留参考文件的 `{id,messages}` 与内嵌 `query/TEXT/E/V` 结构 |
| 环境 | 用户分配 5 张 A100 40GB；planner 实际使用 `rs_agent` 环境及 GPU 0、1 |
| 验收 | 真实 planner 调用真实工具、生成有效 graph、保留可追溯执行记录 |

首版使用现成问题和权重，不补另外 11 张 test 图片的问题，不纳入 train，不增加训练、检索库、多 agent 或 GNN 环节。检测质量与类别覆盖如实报告，不设置准确率门槛。

## 2. 已核查的事实与部署前置条件

### 2.1 数据与参考格式

- 39 个问题：多目标多类 26 个，多目标单类 13 个；均能匹配原始图片。
- 问题全部属于距离 top-k：最近 20 个、最远 19 个；35 个带方位约束，4 个不限方位。
- 图片尺寸须实际读取：38 张为 800×800，`15776` 为 800×787。
- GT 包含答案目标、参照物的 HBB 及选择规则，没有全图 graph，也没有 mask、OBB、有向朝向或语义包含 GT。
- 对应 XML 可提供全图类别与 HBB，仅允许用于离线核查或评估。
- `output/full.jsonl` 共 16 行，各行均为 `id + messages`；两个消息依次为 system、user；16 行的 system 原文完全一致。
- 参考文件 SHA256：`e700ba89ce4a3e78cca02baf9da53a33dc2d52233b1d48dd7950355d8d75d066`。实施时保留原文件，并核对其未被改写。

### 2.2 运行环境

实际使用解释器：`/data/wgq/anaconda3/envs/rs_agent/bin/python`。原 `g_retriever` 环境保留；旧 `vllm` 环境的 CUDA 13 构建不用于当前服务。

| 组件 | 已验证结果 |
| --- | --- |
| Python | 3.10.22 |
| PyTorch / CUDA 构建版本 | 2.6.0+cu124 / 12.4 |
| torchvision / torchaudio | 0.21.0+cu124 / 2.6.0+cu124 |
| vLLM / Transformers | 0.8.5.post1 / 4.51.3 |
| OpenAI 客户端 | 1.109.1 |
| 驱动 | 550.163.01 |
| CUDA 实算 | GPU 0、1 上 FP32 和 BF16 矩阵计算均通过 |
| planner 服务 | `http://127.0.0.1:18000/v1`，模型名 `qwen3-32b` |
| 实际生成 | 关闭 thinking 并启用 JSON 输出约束，动作严格解析通过 |

宿主可见8张 A100，项目仍遵守用户提供的5张可用资源范围。当前仅占用空闲物理卡0、1；启动时卡2、7上已有其他计算任务。沙箱无法访问驱动时，GPU 验证及服务启动使用获准的宿主执行环境。

部署采用 Qwen 服务与 agent/YOLO 执行进程分离。planner 使用 BF16、TP=2、8192上下文、单并发、eager模式，后台服务实测每卡占用约36171 MiB。工具后续选择其他空闲卡，三个YOLO模型串行、按需加载并复用。实际 PID、GPU 与端口记录在 `output/planner/launch.json`；端口8000已有服务，当前使用18000。

模型17个分片与707个张量索引一致，tokenizer离线加载通过。安装记录见 `pip-install-retry.log`，CUDA与服务验证结果分别为 `output/planner/cuda_check.json`、`output/planner/service_check.json`。后续已完成YOLO依赖安装和39样本agent闭环：Ultralytics 8.4.216，工具使用独立物理GPU 3，planner继续使用GPU 0、1。

## 3. 最小架构

```text
inputs.jsonl: image + question
              |
              v
  Qwen planner <---- skill.md + 工具参数/类别说明
      |   ^
      |   +--------- 结构化 observation / 错误反馈
      v
  动作校验与工具注册表
      |
      +---- hbb_detect ------ yolo26x.pt
      +---- obb_detect ------ yolo26x-obb.pt
      +---- segment_objects - yolo26x-seg.pt
      |
      v
  类别归一化 -> 对象融合 -> 原图坐标下的几何计算
      |
      v
  问题相关子图 -> 参考格式导出 -> 格式与证据校验
      |
      +---- graph.jsonl
      +---- trace / 原始观测 / 扩展测量 / 运行报告
```

Qwen 只能看到问题、图片路径与尺寸、工具说明和工具观测，路径本身不构成视觉证据。图节点必须来源于真实检测；几何模块只处理实际观测到的对象。构图与格式导出由代码完成，planner 的结束动作不允许携带自行编造的节点或边。

### 3.1 执行循环与边界

1. 加载单条输入、运行配置、`skill.md` 及模型实际支持的类别说明。
2. planner 每轮返回一个 JSON 动作：调用一个工具，或结束构图；记录服务实际返回的完整响应。
3. 校验动作名和参数。权重、设备及当前图片由执行器绑定，planner 不能任意改换模型或输入文件。
4. 调用真实工具，保存原始结果和测量文件，再将完整对象清单或明确标记的摘要反馈给 planner。mask 数组不直接放入上下文。
5. planner 决定补充哪种测量或结束。结束时由代码融合已有观测、选择对象范围、计算关系并导出。
6. 格式错误反馈给 planner 修正；工具错误明确回传。失败和超时仍保存已有记录，不能以模拟结果补齐。

默认 `max_rounds=8`、`max_tool_calls=5`，同一参数的重复调用上限为 2；所有修正均受总轮数约束。服务与工具调用设置可配置超时。达到上限但未正常结束，记录失败或未完成状态，不自动计为通过。

禁止在未发生任何真实工具调用时结束为成功。三种工具按需调用，不要求每题全部调用。首版关闭 Qwen 的 thinking 模式，采用固定 seed 和显式采样参数，验证每次动作可解析；这只提供运行条件可复现性，不承诺 GPU 推理逐位一致。

planner 请求使用 `response_format={"type":"json_object"}` 和 `chat_template_kwargs={"enable_thinking":false}`；已实测可消除 Markdown 代码围栏，具体 action 名称和参数仍由应用层 schema 校验。

动作协议拟定为：

```json
{"action":"call_tool","name":"hbb_detect","arguments":{"conf":0.25,"imgsz":800}}
```

```json
{"action":"finish","scope":{"categories":["vehicle","baseballfield"]}}
```

`scope` 只声明从问题中解析的类别范围，不返回答案 ID。结束前校验其覆盖问题中的目标类和参照类，不得用空 scope 或无关类别丢弃已检测到的相关对象。类别解析有歧义或范围无法可靠验证时，保留较宽的已检测对象集合，并记录限制；不得使用 GT 参照物框消除歧义。几何模块对保留节点计算全部符合定义的基础边，避免遗漏候选对象之间的必要关系。

## 4. 数据整理

源目录仅遍历：

```text
/data/lz/DIOR/samples_650/gold_category/test/
  multiple_objects_multiple_classes/*.json
  multiple_objects_single_class/*.json
```

按分组与图片编号匹配 `images_category/test` 下的原图，例如 `multiple_objects_multiple_classes/12746.json` 对应同组 `12746.jpg`。不使用带框的可视化图片。图片编号保留为字符串，避免丢失前导零。

目标目录：

```text
dataset/DIOR_650/
  images/<原分组>/<image_id>.jpg
  inputs.jsonl
  ground_truth.jsonl
  manifest.json
  smoke_ids.json
```

- 将这 39 张原始图片复制至目标目录，使用相对路径引用，不修改源数据。
- `inputs.jsonl` 仅含 `sample_id、image、question、image_size`；问题保留原文，尺寸从原图读取。
- `ground_truth.jsonl` 独立保存原有 `answer、landmark、selection_rule、coordinate_system、sources` 及关联 ID。
- agent 数据加载器只读取 inputs；GT、XML、参照物坐标、答案目标及现有示例 graph 不进入 planner 或工具输入。
- `manifest.json` 保存源路径、样本数、分组、尺寸、校验值与转换配置，供离线核查。
- 首先固定选择 10 个样本做冒烟测试，再执行全部 39 个。冒烟清单使用 seed=42，覆盖两个分组、最近/最远、答案数量 1/2/3；纳入全部 4 个不限方位问题及非正方形图片 `15776`，在 manifest 中记录最终选中 ID。

数据转换验收：39 条唯一输入、39 张可读取图片、39 条可关联 GT；question 与源文件一致；图片实际尺寸正确。转换可重复运行，遇到已有但内容不同的目标文件时报告冲突。

## 5. 工具契约与 skill.md

实现阶段在根目录创建小写文件名 `skill.md`，作为运行时工具使用说明。每个工具均包含用户要求的 `name、description、when to use、plan`，并补充输入、输出和能力边界。程序中的参数 schema 为校验依据，文档与注册表逐项保持一致。

| name | description / when to use | plan：执行步骤 |
| --- | --- | --- |
| `hbb_detect` | 轴对齐目标检测；需要类别、位置、尺寸或距离关系时使用，且请求类别应受模型能力支持 | 读取原图 → 加载 `yolo26x.pt` → 推理 → 获取原图像素框与类别/置信度 → 校验并返回 |
| `obb_detect` | 旋转框目标检测；需要长轴角度、旋转外接框，或其类别体系更适合任务时使用 | 读取原图 → 加载 `yolo26x-obb.pt` → 推理 → 获取四角点/旋转框 → 归一到原图与统一角度定义 → 返回观测 |
| `segment_objects` | 实例分割；需要轮廓、mask 面积或形状测量且模型支持该类别时使用 | 读取原图 → 加载 `yolo26x-seg.pt` → 推理 → 将 mask 对齐原图 → 保存 mask/轮廓 → 返回引用、面积及对象框 |

固定权重根目录：`/data/lz/models/yolo26`。每个工具返回统一 observation：工具名、图片尺寸、实际模型信息、支持类别、检测对象、耗时、警告及错误状态。对象保留原始类别 ID/名称、规范类别、置信度、原图 HBB，OBB/Segment 增加各自测量及文件引用。

默认置信度 0.25、`max_det=300`，HBB/Segment 输入尺度 800，OBB 输入尺度 1024；以实际版本支持和真实推理验证为准。缩放、padding 均须还原到原图坐标；达到检测数量上限时记录截断风险，不静默丢失对象。

工具启动时读取实际 `model.names` 和任务类型，输出类别覆盖报告。通过配置显式维护原始类别到内部标准类别、中文导出类别的映射；只做可信映射，不能按数字 class ID 跨模型对应。词表外类别、低置信度漏检和零检测均不等价于场景中不存在该对象。禁止把类别文字提示当成闭集 YOLO 的开放词汇能力。

## 6. 对象融合与几何规则

### 6.1 对象与属性

- 同一图片的全部观测统一为原图像素坐标和规范类别。
- 单工具结果先去除明确重复检测；跨工具采用“类别兼容 + HBB IoU”进行确定性一对一关联，初始阈值 0.5，配置可调。
- 不能仅凭框重叠融合类别不同的对象，也不能把三个工具的结果直接拼成三份重复节点。
- 同一对象优先保留 HBB 工具的框；缺失时使用 OBB 四角点的轴对齐包围框，再缺失时使用分割结果框。保留所有原始测量和被采用来源，以便追查不同工具的边界差异。
- 融合后按规范类别、中心 x/y、框坐标及稳定来源次序排序，分配 `o001、o002…`；不使用 GT ID。
- 主图节点保持 `id、category、bbox`；中心、宽高、面积、置信度、OBB 角度、mask 引用和融合来源写独立扩展测量文件，通过同一对象 ID 关联。bbox 本身表达位置与尺寸，避免改变指定的主文件协议。
- OBB 长轴方向统一为从图像 x 正方向顺时针计量的 `[0,180)` 度，修正宽高交换问题。它是无向轴，不是飞机头向、船首方向或运动方向；没有可靠测量时不赋值。

### 6.2 与参考格式一致的关系

设主体 A 的中心为 `(cx_A,cy_A)`，参照对象 B 的框为 `[xmin_B,ymin_B,xmax_B,ymax_B]`：

| 关系 | 确定性定义 |
| --- | --- |
| `[A,left,B]` | `cx_A < xmin_B` |
| `[A,right,B]` | `cx_A > xmax_B` |
| `[A,above,B]` | `cy_A < ymin_B` |
| `[A,below,B]` | `cy_A > ymax_B` |
| `[A,dist_center_px,B,d]` | A 与 B 框中心的欧氏距离 |
| `[A,dist_box_px,B,d]` | A 中心到 B 的 HBB 的最短欧氏距离 |

其中 `dx=max(xmin_B-cx_A,0,cx_A-xmax_B)`，`dy=max(ymin_B-cy_A,0,cy_A-ymax_B)`，`dist_box_px=sqrt(dx²+dy²)`。该距离通常有向且不对称。斜方位用两条基础边共同表达，不新增方位关系名。

每个有序对象对独立判断，不从 `A left B` 无条件补 `B right A`；在尺寸差异较大时，两者不必同时成立。排除自身边，坐标有限且有序，关系排序稳定，计算保留精度、导出统一小数精度。

### 6.3 无证据关系与格式限制

- `inside` 保持参考文件中的语义包含含义；框或 mask 的几何包含不能直接生成该边。
- `same_heading/different_heading` 保持有可靠证据的朝向关系含义；不能用 OBB 无向长轴或缺失边自动生成。
- 首版的几何包含测量、长轴夹角可保存为扩展测量，不混入上述语义边。
- 未知属性不编造，未知关系不生成边；支持范围、缺失原因及关系覆盖状态写 sidecar。
- 原始 E/V 协议没有完整的逐对 unknown 编码。特别是 `inside` 在原 system 中按完整关系事实解释：本项目产物只能声明为“观测到的部分场景图”，不能宣称未出现的语义关系为假。未来若用于 inside 问答，必须先补充可靠证据或修订协议；本阶段只构图。

## 7. 严格兼容的主输出与执行记录

### 7.1 主输出

每个输入导出一行，顶层只保留 `id、messages`；messages 恰好为原样 system 与 user。`user.content` 必须是 JSON 字符串，解析后恰好为 `query、TEXT`，TEXT 中为 `E、V`。

```json
{"id":"dior-12746-distance_top_k","messages":[{"role":"system","content":"<从参考文件复制的完整system原文>"},{"role":"user","content":"{\"query\":\"<原问题>\",\"TEXT\":{\"E\":[{\"id\":\"o001\",\"category\":\"<中文类别>\",\"bbox\":[10,20,30,40]}],\"V\":[]}}"}]}
```

上例仅示意序列化结构，内容与坐标不参与测试推理。实施时从参考首行提取完整 system，校验全部参考行一致，并原样保存为导出模板。该 system 的 `target_ids` 指令仅作为未来图解码器的输入契约保留；运行时 planner 使用另一个专用 system，不执行此解码任务，也不追加 assistant 答案。

输出文件位于 `output/runs/<run_id>/graph.jsonl`，按输入顺序排列。原 `output/full.jsonl` 继续作为格式参考。

### 7.2 sidecar 与可追溯性

```text
output/runs/<run_id>/
  graph.jsonl
  run_config.json
  environment.json
  sample_status.jsonl
  tool_capabilities.json
  measured_nodes.jsonl
  traces/<sample_id>.json
  observations/<sample_id>/...
  tool_checks/...
  report.json
```

trace 包含每轮实际请求与响应、解析动作、执行参数、完整观测文件引用、模型与权重标识、时间、耗时、重试、融合映射、终止原因和错误。大数组保存到观测文件，用引用和校验值关联。所谓完整记录指实际可观测的服务与工具 I/O，不要求额外生成模型内部推理。

`sample_status.jsonl` 独立记录执行是否正常完成、节点/边数量、空检测、类别不支持、属性未知及失败原因。空图、部分图与执行失败分别报告。保留配置和 skill/template 校验值、包版本、GPU 信息、seed 与采样参数；逐样本落盘，首版通过新的run-id重新执行并保留旧运行，不自动复用已有结果。将来增加断点续跑时须核对配置和输入校验值。

## 8. 拟建目录与职责

```text
RS_Agent_MVP/
  plan.md
  README.md
  skill.md
  pyproject.toml
  requirements-runtime.txt
  requirements-planner.txt
  configs/
    default.yaml
    category_map.yaml
  prompts/
    planner_system.txt
    graph_decoder_system.txt
  src/rs_agent/
    cli.py                 # prepare / preflight / check-tools / run / validate
    data.py                # 只读运行输入，转换时分离 GT
    planner.py             # 本地服务客户端与动作解析
    agent.py               # 有界循环、状态与错误处理
    tools.py               # 三工具适配与注册表
    geometry.py            # 对象融合与确定性关系
    graph_io.py            # E/V 构图、双层 JSON 导出及校验
    trace.py               # 运行记录与大观测文件引用
  scripts/
    serve_planner.sh
    smoke.sh
  tests/
    test_geometry.py
    test_graph_contract.py
    test_fusion.py
  dataset/DIOR_650/...
  output/full.jsonl         # 既有格式参考
  output/runs/...
```

文件按实际职责保持精简，不为三个工具各建一个 LLM agent。使用类型明确的数据结构和轻量参数校验；CLI 只提供完成本任务所需的入口。

## 9. 实施顺序与检查点

| 阶段 | 实施工作 | 完成条件 |
| --- | --- | --- |
| A：环境预检 | 核查 GPU 可见性与空闲显存，导出现有环境清单，解决 planner 与工具依赖兼容 | 明确可用解释器、GPU 映射与锁定版本；不得把 GPU 不可见记为测试通过 |
| B：数据转换 | 复制39张图、分离 inputs/GT、生成 manifest 与固定 smoke 清单 | 39 个输入全匹配，包含正确的非正方形尺寸，无 GT 进入运行输入 |
| C：工具与 skill | 注册三工具、统一观测、实际加载权重并核对类别，编写 skill.md | 三工具各至少一次真实推理成功，结果与限制可解析、可追踪 |
| D：几何与导出 | 类别映射、融合、原图坐标、关系计算与参考格式导出 | 通过关键几何反例、融合检查及双层 JSON round-trip |
| E：planner 闭环 | 启动本地 Qwen 服务，运行单样本与有界循环 | trace 证明动作来自真实 Qwen，随后执行真实工具并正常结束构图 |
| F：冒烟与全集 | 先运行固定10样本，修复阻断问题，再执行全部39样本 | 满足下述验收标准，导出运行报告和可复现命令 |

已实现的命令（包装脚本绑定解释器、Python路径与工具GPU）：

```bash
bash scripts/run_agent.sh preflight --config configs/default.yaml
bash scripts/run_agent.sh prepare --config configs/default.yaml
bash scripts/serve_planner.sh
bash scripts/run_agent.sh check-tools --config configs/default.yaml
bash scripts/run_agent.sh run --config configs/default.yaml --split smoke
bash scripts/run_agent.sh run --config configs/default.yaml --split all
bash scripts/run_agent.sh validate --run-dir output/runs/<run_id>
```

包装脚本默认使用 `rs_agent` 解释器。服务绑定本机地址，客户端只访问本地模型；GPU命令须在宿主可见GPU的会话执行。planner服务已于2026-11-21按用户要求停止，后续运行前需重新启动；具体参数、命令与输出路径见 README。

## 10. 验收标准

### 10.1 必须通过

1. 数据转换精确产出 39 条输入，编号、原图、原问题、尺寸均可核对；agent 不读取答案、GT 参照物框或 XML。
2. 三个工具分别完成至少一次真实模型推理，保留加载信息、`model.names`、输入与输出记录；接口检查不能替代 agent 测试。
3. 先完成10个冒烟样本，再使全部39个样本完成真实 planner 驱动的流程。每个样本至少有一条真实 Qwen 动作和一次真实工具调用，有正常终止记录及可解析 graph。
4. 全量主输出恰好39行，ID唯一；保持参考 system 原文、消息角色与顺序、字符串化 user.content、E/V 节点和边约定。所有边端点存在，框坐标有限且有序并处于真实图像范围，距离为有限非负数。
5. 数值坐标和关系可追溯至观测与几何计算；没有以 GT、模拟数据、参考示例图或 LLM 猜测填充输出。
6. 支持的语义不足、漏检和空检测独立报告，不能据此编造节点或关系。单样本空检测可形成合法空图，但若整批仅有空图，则不认为已验证有效构图链路，须定位原因。
7. 每个样本的 graph、trace、原始观测和扩展测量可关联，报告包含总数、正常完成数、失败数、空图数、类别限制、节点/边数、工具使用分布与耗时。超时、异常或未正常结束的样本不计通过。

### 10.2 有必要的最小验证

- 几何反例：中心位于参照框内部时不产生 left/right；边界相等时不满足严格外侧；`dist_box_px(A,B)` 与反向距离可不同；斜方位需同时满足两项；两种距离使用正确；非正方形图像坐标正确。
- 关系证据：几何包含不产生语义 inside，无向轴相近不产生 same_heading，缺测量不产生 different_heading。
- 融合：兼容类别的同一对象共用 ID，类别不兼容对象不融合，关联为一对一，输出顺序确定。
- 协议：主文件与内层 content 均可解析，往返序列化保留语义，系统模板一致，导出与现有读取方式兼容。
- 集成：至少保留一个实际非空 graph 的人工核查记录，确认坐标来自工具且与原图一致。

这些验证针对会改变科学结论或破坏接口的关键语义，不为文档和简单封装增加形式化测试。准确率、mask质量或朝向质量不作为本阶段通过门槛；没有对应 GT 的指标不报告为已验证。

## 11. 参考项目的使用边界

| 来源 | 本项目借鉴内容 |
| --- | --- |
| 本地 `/data/lz/pythonProjects/SkillEarth` | `inference/inference_oea.py` 的单步规划、工具分发、observation 回传和 trace；skill 的四项组织方式 |
| [ThinkGeo](https://github.com/mbzuai-oryx/ThinkGeo/tree/main) | 有限步工具交互与执行过程评估 |
| [RS-Agent](https://github.com/IntelliSensing/RS-Agent) | Controller + Toolkit 分工及遥感工具分类 |
| [EarthAgent](https://earth-insights.github.io/EarthAgent/) | 感知与后续分析之间的任务依赖 |
| [CangLing](https://cangling-agent.github.io/) | 将工具步骤与流程知识显式化 |
| [G-Retriever](https://github.com/XiaoxinHe/G-Retriever) | 文本图表示与未来图问答接口；当前阶段不引入其图检索或训练 |
| [GeoVis](https://github.com/Zhang-Peirong/GeoVis) | 原图坐标与缩放坐标的一致性 |
| [GeoMMAgent](https://github.com/Shihao-Cheng/GeoMMAgent) | 规划、执行和结果检查的职责分离 |

技术核对依据：[Ultralytics YOLO26](https://docs.ultralytics.com/models/yolo26/)、[OBB 定义](https://docs.ultralytics.com/tasks/obb/)、[Ultralytics 依赖声明](https://github.com/ultralytics/ultralytics/blob/main/pyproject.toml)、[Qwen vLLM 部署](https://qwen.readthedocs.io/en/latest/deployment/vllm.html)，以及本地模型 README/config。所列项目用于设计参考，实施不直接搬入其整套服务或依赖。

## 12. 实施完成后的交付物

- 可执行的最小 agent、三个真实 YOLO 工具适配及参数配置。
- 包含三工具 `name / description / when to use / plan` 的 `skill.md`。
- 整理后的39样本 img+question 数据、独立 GT、manifest 及固定冒烟清单。
- 可激活的运行环境说明、锁定依赖、Qwen 本地服务启动与运行命令。
- 符合 `output/full.jsonl` 协议的39条 graph、完整执行记录与运行报告。
- README 说明哪些能力已实测、哪些样本存在类别或观测不足，以及后续朝向/语义包含能力需要补充的证据。

## 13. 后续图文本问答与 gold 评估（2026-11-21）

应用户新增要求，将 `output/runs/dior39_001/graph.jsonl` 的39条原始messages完整送入Qwen3-32B解码，严格提取target_ids，再通过输入图映射类别、bbox与数量；原图文件不修改，不重跑检测，也不将GT加入模型请求。

本次临时服务使用30720上下文以容纳最长28710-token输入，BF16、TP=2、单并发、temperature=0、seed=42、关闭thinking，输出上限512且约束JSON对象。评分在全部模型回复保存后执行：同类别、连续坐标IoU≥0.5、最大匹配基数优先的一对一匹配；39题按无序集合比较，null和失败样本保留在全量分母。

结果位于 `output/qa/dior39_qwen3_001/`：逐题 `comparisons.csv/jsonl`、原始输出与提取变量 `predictions.jsonl`、完整请求/响应 `traces/`、汇总 `summary.json` 及输入完整性校验。共20条有效目标列表、19条null、0条服务/上下文/解析失败；答案集合正确5/39（12.82%），目标级micro P/R/F1为21.88%/10.45%/14.14%。输入图仅覆盖35/67个gold答案目标，完整答案节点覆盖19/39题，此覆盖上界不保证参照物和推理证据齐全。

32项回归测试通过。评估后已停止本次临时Qwen服务并释放GPU显存；运行及只重算评分的命令见README。
