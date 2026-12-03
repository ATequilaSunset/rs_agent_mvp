# 遥感智能体项目学习指南

> 更新日期：2026 年 11 月 30 日。面向“兼顾基础与代码、按层次跳读”的学习方式。
>
> 项目根目录：`/data/lz/pythonProjects/RS_Agent_MVP`。当前代码基线：`2414792`。
>
> 本指南解释现有代码、保存的实验及明确的迁移规划。它是学习材料，不是下游知识库条目，也不会作为一整段提示注入模型。

## 阅读目录

- [一 先建立项目全貌](#一-先建立项目全貌)
- [二 前置知识和学习顺序](#二-前置知识和学习顺序)
- [三 Python 数据与运行环境](#三-python-数据与运行环境)
- [四 从机器学习到 Transformer 和 LLM](#四-从机器学习到-transformer-和-llm)
- [五 感知工具究竟提供什么](#五-感知工具究竟提供什么)
- [六 上游 Agent 如何选择工具](#六-上游-agent-如何选择工具)
- [七 坐标 方位 距离和场景图](#七-坐标-方位-距离和场景图)
- [八 中心点分支如何完成推理](#八-中心点分支如何完成推理)
- [九 完整空间图分支如何完成推理](#九-完整空间图分支如何完成推理)
- [十 答案和反馈能证明什么](#十-答案和反馈能证明什么)
- [十一 固定流程 知识库 技能和训练](#十一-固定流程-知识库-技能和训练)
- [十二 Hermes 在整体项目中的位置](#十二-hermes-在整体项目中的位置)
- [十三 如何理解数据集 实验和指标](#十三-如何理解数据集-实验和指标)
- [十四 从哪些代码和产物开始读](#十四-从哪些代码和产物开始读)
- [十五 不启动模型的动手练习](#十五-不启动模型的动手练习)
- [十六 分阶段学习计划](#十六-分阶段学习计划)
- [十七 自测题与参考答案](#十七-自测题与参考答案)
- [十八 术语速查与进一步阅读](#十八-术语速查与进一步阅读)

---

## 一 先建立项目全貌

### 1.1 项目解决什么问题

输入一张遥感图像和自然语言问题，系统先获得可用的图像观测，再将观测组织成结构化场景图，最后依据问题选择对象或判断对象关系。

例如：“找到最上方飞机左下方最近的两辆车。”至少包含四个问题：

1. 图中哪些预测对象是飞机，哪些是车？
2. “最上方飞机”对应当前图中的哪个对象？
3. 哪些车满足“左下方”？
4. 在满足方位的车中，最近的两个是谁？

检测器主要提供第一步所需的对象观测。几何程序把框变成中心、距离、夹角等数值。下游按其分支完成参照定位、条件组合与回答。三者的错误来源不同，需要分别观察。

### 1.2 当前主链路

```mermaid
flowchart TD
    Q["问题 query 和原图"] --> P["上游 Planner"]
    P --> T["感知工具 HBB OBB 分割"]
    T --> P
    T --> O["真实 observation"]
    O --> G["确定性构图和来源校验"]
    G --> C["中心分支 从 query 和 E 绑定角色并生成 TEXT*"]
    G --> S["spatial_v2 分支 保留完整检测图"]
    C --> L["独立下游 Qwen"]
    S --> L
    L --> V["输出协议和证据校验"]
    V --> A["有效答案 或结构化反馈"]
```

这两条下游分支是按输入图协议分流，不是同一题必定执行两次，也不是已经进行了“双视图训练”。

当前直接调用 Qwen 的上游 Planner 是纯文本规划器：它读问题、图片路径或句柄、工具能力和观测摘要；实际像素由工具读取。下游也主要读取 `query + TEXT*`。因此，“传过图片路径”不等于这次 Qwen 请求已经看见图像。

### 1.3 谁提供事实 谁作判断

| 模块 | 输入 | 主要输出 | 应承担的职责 |
|---|---|---|---|
| Planner | 问题、工具能力、既有观测和执行反馈 | 工具动作或 finish | 选择下一步感知动作 |
| 感知工具 | 原图、合法检测参数 | 类别、框、分数、OBB 或 mask | 产生真实模型观测 |
| 构图程序 | 保存的 observation | E、V、来源与质量信息 | 计算和编码测量，不编造对象 |
| 中心分支预处理 | query、当前 E 和 V | 参照绑定、全部类别候选、TEXT* | 按有限语法组织相关证据 |
| spatial 分支预处理 | query、完整 spatial 图 | 未裁剪的完整图 | 校验协议，保持图内容 |
| 下游 LLM | query、TEXT*、任务规范与流程 | 对象选择或关系判断 | 在当前证据上解释问题并生成答案 |
| 答案校验器 | 模型原输出、当前图与适用规则 | 接受、拒绝或证据不足 | 核对其支持范围内的约束，不偷偷改答案 |
| 离线评分器 | 预测及独立 gold | 准确率、P/R/F1 等 | 衡量表现，不把 gold 传回推理输入 |

**先分清“提供事实、计算测量、解释问题、验证结果、比较 gold”五种职责，再读实现细节。**

### 1.4 已实现能力与规划内容

| 状态 | 内容 |
|---|---|
| 已有实现和运行记录 | 原 Planner 工具循环；LAE-DINO HBB、YOLO OBB/实例分割；确定性构图；中心与 spatial 两条下游；真实端到端入口；原始请求、响应、反馈和产物审计 |
| 已有基础验证 | Hermes 本地部署、原生工具调用协议和客户端联通 |
| 迁移方案待完成 | Hermes 实际接管 RS 工具选择、接收上游反馈、原生复盘修改运行技能、下一题加载新技能 |
| 研究设想或需要额外定义 | 双视图训练；任意多参照关系的统一校验；“之间”“附近”等关系的任务口径；面积比较所需的测量与评测材料 |

Hermes 的阶段边界见[上游迁移方案](../../hermes-agent/hermes_upstream_migration_plan.md)。框架拥有某项功能、仓库里写了计划、业务链路通过真实验证，是三种不同状态。

**本节自检：** 面对一个错误答案，能否先说清它可能发生在感知、构图、参照绑定、选择还是评分阶段？

## 二 前置知识和学习顺序

### 2.1 按四层逐步学习

| 层次 | 要掌握的知识 | 达到什么程度即可继续 |
|---|---|---|
| 第一层 数据与程序 | Python 函数、字典、列表、JSON/JSONL、路径、异常、进程 | 能追踪一个对象从函数参数进入返回值，再保存到文件 |
| 第二层 图像与几何 | HBB、OBB、mask、坐标系、中心、欧氏距离、角差、IoU | 能手算三个对象的方位、距离和一个角差 |
| 第三层 模型与智能体 | 训练/推理、Transformer、token、thinking、Planner、工具调用 | 能区分模型提出动作和程序实际执行动作 |
| 第四层 系统与实验 | 场景图、grounding、规则检索、证据验证、评测、技能更新 | 能解释一项实验测了什么、没有测什么，怎样复现证据 |

第一轮先建立可检查的数据流。Transformer 内部结构、检测器训练损失和优化方法，可以在读懂接口后继续深入。

### 2.2 最小数学知识

- **向量：** 二维中心 `(cx, cy)` 可看作位置向量；相减得到相对位移。
- **距离：** 用平方、开方计算欧氏距离；注意对象中心到中心与中心到框不是同一种距离。
- **不等式：** 左右、上下采用严格比较，等于边界时不属于对应严格方位。
- **角度：** 区分 degree 与 radian，以及有向角和无向轴角。
- **集合：** “目标选全”是集合问题；“最近到最远”另外包含顺序要求。
- **概率和统计：** 分数与真实概率、样本结果与总体能力、相关变化与因果解释需要分开。

### 2.3 学习时始终追问六个问题

1. 这个值来自工具、程序推导、模型生成，还是 gold？
2. 它使用原图坐标还是缩放后的坐标？
3. ID 属于哪一次运行的哪张图？
4. 缺少这项证据，会不会改变答案？
5. 通过的究竟是格式、事实一致性、规则约束，还是 gold 评分？
6. 此次“学习”改变的是文本文件，还是神经网络参数？

## 三 Python 数据与运行环境

### 3.1 函数调用和异常

读代码时先看入口，再看它调用的函数，不必按文件顺序从头读到底。

```text
runner.main
  → run_sample
      → planner.next_action
      → registry.call
      → export_observations
  → run_query
      → prepare_query_graph
      → build_request
      → 模型请求
      → decode_response
```

函数定义表示“程序具备这段逻辑”，真实 trace 才说明本次是否执行了它。Python 的 traceback 表示程序调用出错的位置，和 LLM 返回的思考文本无关。

### 3.2 字典 JSON 和 JSONL

Python 字典是内存对象，JSON 是可保存或传输的文本，JSONL 则约定每一行一个完整 JSON 对象。序列化细节可查 [Python 官方 JSON 文档](https://docs.python.org/3/library/json.html)。

```python
import json

payload = {"query": "示例问题", "TEXT": {"E": [], "V": []}}
text = json.dumps(payload, ensure_ascii=False)  # 字典 → 文本
restored = json.loads(text)                    # 文本 → 字典
```

项目部分图文件采用双层结构：

```json
{
  "id": "sample_demo",
  "messages": [
    {"role": "system", "content": "任务协议"},
    {"role": "user", "content": "{\"query\":\"示例问题\",\"TEXT\":{\"E\":[],\"V\":[]}}"}
  ]
}
```

读取一条记录后，还要对 `messages[1].content` 再解码一次。转义引号是“字符串里装 JSON”的正常结果。

```python
record = json.loads(one_jsonl_line)
user_payload = json.loads(record["messages"][1]["content"])
query = user_payload["query"]
TEXT = user_payload["TEXT"]
```

### 3.3 环境 客户端和服务端

| 概念 | 本项目中的例子 | 需要理解的区别 |
|---|---|---|
| Python 环境 | RS 的 `rs_agent` 环境、LAE 的 `lae` 环境 | 依赖和解释器不同，不宜为了一个 import 强行混装 |
| 模型服务进程 | vLLM 加载 Qwen 权重并提供 HTTP 接口 | 真正持有模型、使用 GPU |
| 客户端进程 | Planner、downstream CLI、Hermes 客户端 | 组织消息和参数，向已有服务发请求 |
| 检测 worker | LAE-DINO 独立 worker | 加载感知模型，和语言模型服务分开 |
| 配置 | YAML、命令行参数、模型/词表路径 | 描述本次如何运行，不等于模型权重 |

使用 OpenAI-compatible SDK 只是采用兼容的通信接口。项目默认服务地址是本机回环地址，并不意味着请求发往 OpenAI 云端。

### 3.4 单位与版本也是数据

读实验时同时记录解释器、模型路径、模型版本、输入哈希、提示词、随机种子、上下文、输出预算、图协议和参数配置。把客户端 `model` 字符串换掉，不会自动替换服务端加载的权重。

**本节自检：** 你能否分别找到输入字典、发出的 JSON 请求、服务端原响应、解析后的答案？

## 四 从机器学习到 Transformer 和 LLM

### 4.1 训练 推理与参数冻结

- **训练：** 给定数据和损失，计算梯度并更新可训练参数，通常产生新的 checkpoint。
- **推理：** 使用已有参数计算输出，正常情况下不更新模型权重。
- **冻结：** 某些参数不参与更新；即便一个模块被冻结，训练其他模块时仍可能需要梯度经过它。
- **微调：** 在已有模型上用特定数据继续训练部分或全部参数。

损失函数衡量预测和监督的差异；反向传播按链式法则计算梯度；优化器依据梯度和学习率更新参数。分类损失、框坐标损失和重叠损失关注的误差不同。看到 loss 数字并不自动证明目标模块已被训练，还应核对可训练参数、优化器、梯度和保存的 checkpoint。

本项目当前的提示词、知识库条目和技能文本修改，不属于上述权重训练。未来讨论双视图或专家训练时，应另行确定训练数据、损失、更新对象和冻结范围。

### 4.2 Transformer 的最小理解

Transformer 通过注意力等结构处理输入序列，让当前位置结合其他位置的信息生成表示。其基础来源是 [Attention Is All You Need](https://arxiv.org/abs/1706.03762)。

常见注意力公式为：

$$
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V
$$

第一轮只需理解：Q 用来寻找相关信息，K 用来匹配，V 提供被组合的信息。公式中的 V 是 value 矩阵，**与本项目 `TEXT.V` 的关系边列表不是同一个概念**。

Transformer 是网络结构类别，不专指聊天机器人；语言模型和检测器都可以使用它。

### 4.3 LLM token 与上下文

LLM 按输入 token 生成后续 token。一个 token 不固定等于一个汉字或一个单词。system、user、工具历史和检索规则，都会经过 chat template 编码进入模型。

至少要区分：

- `max_model_len`：本次服务允许的上下文长度。
- `input_tokens`：实际编码后的输入长度。
- `max_tokens`：本次请求允许生成的输出上限。
- `finish_reason`：生成为什么结束；`stop` 和 `length` 的含义不同。
- `usage`：服务实际报告的 token 用量。

本地实验中，思考和最终输出共同占用生成预算。长思考可能压缩最终答案的可用空间。完整输入加输出预算超限时，当前下游返回 `context_error`，不靠静默删掉证据来继续回答。

生成还受 temperature、top_p、top_k 等采样参数影响。temperature 调整概率分布，top_p/top_k 约束采样候选。生成参数中的 top_k 和知识检索的 seed_top_k 是两个独立概念。比较实验时需要固定并记录适用的采样参数、seed、模型和软件环境。

### 4.4 thinking 的作用与边界

Qwen3 支持 thinking/non-thinking，具体方式见 [Qwen3 官方说明](https://qwenlm.github.io/blog/qwen3/)。

当前代码中：

- 上游 `Planner.next_action` 显式设置 `enable_thinking=False`。
- 独立下游默认 `thinking=True`，可用参数关闭。
- 模型服务的 reasoning parser 将外显思考和最终内容拆分保存。
- 请求配置、`reasoning_content`、`finish_reason` 应结合查看。

外显思考有助于发现“混用了对象坐标”等可核查矛盾，但它不是模型内部机制的完整记录。思考更长、token 更多，不能单独证明推理更正确。

### 4.5 vLLM 和模型部署

vLLM 负责模型加载、推理调度、缓存与 HTTP 服务；Qwen 是被加载的模型。可先看 [vLLM 官方 Online Serving 文档](https://docs.vllm.ai/en/latest/serving/online_serving/)建立服务端与客户端的概念。

更长上下文需要服务端实际配置和足够资源。KV cache 是为生成保存的中间状态，和模型权重不同，也会占显存。

本项目旧下游验证使用过 40,960 上下文。Hermes 预部署记录使用 65,536、YaRN 和每卡 3 GiB CPU offload，属于新的运行条件，不能当作旧实验参数原封不动。最新官网参数也要与本地 vLLM `0.8.5.post1` 实现核对。

服务窗口、客户端预算和阶段内部预算也应区分：现有旧 Planner 还有自己的 8,192 token 预算逻辑，下游默认按 40,960 检查。服务部署成 65,536，不会自动修改这两段程序的预算。

**本节自检：** “提示更长”“开启 thinking”“增加窗口”“更新权重”分别改变了什么？

## 五 感知工具究竟提供什么

### 5.1 HBB OBB 和 mask

| 输出 | 主要表达 | 适合支持的证据 | 不能直接保证 |
|---|---|---|---|
| HBB 水平框 | 与图像轴平行的 `xmin,ymin,xmax,ymax` | 粗位置、框中心、水平范围 | 真实轮廓、可靠长轴、头尾 |
| OBB 旋转框 | 四角点或等价旋转矩形 | 旋转范围、长短边、无向长轴 | 船头、运动方向、真实像素面积 |
| 实例 mask | 对象像素掩码 | 轮廓、按约定计算的面积 | 语义包含、未检出对象不存在 |

OBB 背景可查 [Ultralytics 官方文档](https://docs.ultralytics.com/tasks/obb)。具体长轴应按本地输出和角点重算，不能仅凭字段名称假设某个宽度始终是长边。

实例分割和语义分割也不同：前者区分同类的不同实例；后者通常给像素类别，未必区分实例。

### 5.2 当前工具后端

| 工具名 | 当前后端 | 重要约定 |
|---|---|---|
| `hbb_detect` | 本地 LAE-DINO Swin-T LAE-1M | 独立 LAE 环境；固定带版本 DIOR 20 类词表；当前接受 `conf/max_det` |
| `obb_detect` | 本地 YOLO OBB | 输出 OBB 角点、外接 HBB 和轴测量；覆盖类别以实际 checkpoint 能力表为准 |
| `segment_objects` | 本地 YOLO 实例分割 | 保存 mask、轮廓及相应测量 |

LAE-DINO 所在的遥感开放词汇检测方向，见 [Locate Anything on Earth](https://arxiv.org/abs/2408.09110)。开放词汇能力的研究背景，不等于本地每个调用都使用任意词表；当前 HBB 适配器使用固定 DIOR 词表契约。

配置与工具实现见 [default.yaml](../configs/default.yaml)、[ToolRegistry](../src/rs_agent/tools.py)、[LAE 后端](../src/rs_agent/lae_dino.py)。

### 5.3 检测结果里的类别编号不是通用编号

检测器返回的 raw class ID 依赖本次模型和词表。例如一个模型中的 class 3，不能直接对应另一个模型中的 class 3。

因此需要保存原类别、映射后的规范类别、词表版本和来源。`car/vehicle/汽车/车`、`储罐/储油罐` 等别名也应按显式映射处理。

### 5.4 confidence 阈值与完整性

confidence 是模型分数，不等于经过校准的真实正确概率。提高阈值通常改变保留的预测集合，也可能丢掉真实目标；降低阈值会增加候选，也可能增加误检。

LAE 适配器明确按 `score > conf` 过滤。可视化阈值与实际导出过滤不是天然同一件事，应检查实际保存的 observation。

“没有检测到”可能来自类别不支持、遮挡、目标太小、阈值、模型误差等原因，不能自动推出真实图像里不存在。

### 5.5 检测器里的 query 与用户 query

[DETR 原论文](https://arxiv.org/abs/2005.12872)把检测组织为对象集合预测，使用学习到的 object queries 和匹配监督。

这里的 object query 是检测网络中的表示，不是用户输入的“哪两辆车最近”。用户 query 用于任务表达；检测 query 用于模型内部对象预测。两个词相同，所处层次不同。

### 5.6 读检测器内部时先认清这几层

```text
图像预处理 → backbone 特征提取 → neck 多尺度与通道适配
           → 编码和检测查询处理 → head 输出类别与框 → 恢复原图坐标
```

backbone 把像素转为特征；neck 整理不同尺度和通道；检测 head 输出预测。多尺度有助于在不同空间分辨率上处理目标，但不能保证小目标一定检出。LAE-DINO 还包含文本编码与图文交互，不能把这条概念链当作所有检测器完全相同的内部实现。

当前绑定的 [LAE 模型配置](../../LAE-DINO/mmdetection_lae/configs/lae_dino/lae_dino_swin-t_pretrain_LAE-1M.py) 中可找到 SwinTransformer、ChannelMapper、BERT、encoder、decoder 和 bbox_head。配置文件的原始 `load_from` 和工具运行时显式加载的 checkpoint 也要区分，实际权重以运行器与保存记录为准。

若继续阅读 [LAE-DINO 背景压缩专家方案](../../LAE-DINO/plan.md)，还需理解张量 `[B,C,H,W]`、空间与通道、多尺度特征、mask 对齐、残差和冻结梯度。该方向是否已接入 RS 主链路，应另看实际配置、checkpoint 和调用记录，不能仅凭存在一个研究方案判断。

**本节自检：** 为什么回答长轴平行题时，HBB 检测成功仍可能证据不足？

## 六 上游 Agent 如何选择工具

### 6.1 一次工具循环

```text
问题与工具能力
  → Planner 生成动作
  → 执行器检查工具名、参数、预算
  → 真实工具处理图像
  → 保存完整 observation
  → 向 Planner 返回观测摘要或执行错误
  → 继续调用，或 finish
```

Agent 是“模型决策＋程序执行＋反馈”的循环。模型提出动作，执行器决定动作是否合法并实际执行。仅输出一句“我使用了检测器”，不是调用发生的证据。

当前原 Planner 使用文本 JSON 动作，例如：

```json
{"action":"call_tool","name":"obb_detect","arguments":{}}
```

Hermes 迁移则计划使用其原生工具循环，复用当前感知后端，而不把整个旧 Planner 藏进一个黑盒工具。

### 6.2 预算与错误反馈

当前 [默认配置](../configs/default.yaml)允许最多 8 轮、5 次感知调用；[spatial 配置](../configs/spatial_v2.yaml)将感知调用预算设为 1。它们是配置值，不是所有实验的固定规则。

一次工具调用可能失败。失败应保存真实原因，并在预算允许时由规划器选择后续动作。失败不应伪装成“成功但检测到 0 个对象”。

完整 observation 用于构图和审计；发给 Planner 的可能只是摘要，摘要少显示了对象不等于构图只用了这些对象。

### 6.3 构图模式与工具选择不同

legacy 模式可以处理融合后的多工具观测；当前 spatial 模式只消费最新成功的 OBB 观测。

因此，工具成功执行和该图模式获得足够测量是两回事。spatial 模式下只调用 HBB，并不自动获得 OBB 长轴。首轮仅一次感知调用的配置，也不会自动补检。

### 6.4 从哪里读代码

按顺序读 [Planner](../src/rs_agent/planner.py)、[run_sample](../src/rs_agent/agent.py)、[ToolRegistry](../src/rs_agent/tools.py)，再看 [skill.md](../skill.md) 中约定的工具用途和参数。

注意：Planner 当前关闭 thinking，和下游默认开启 thinking 是不同阶段的设置。

## 七 坐标 方位 距离和场景图

### 7.1 坐标约定

当前任务使用原图像素，原点在左上角，x 向右增大，y 向下增大。

对于 `bbox=[xmin,ymin,xmax,ymax]`：

```text
cx = (xmin + xmax) / 2
cy = (ymin + ymax) / 2
width  = xmax - xmin
height = ymax - ymin
```

当前中心口径使用框中点，不是分割 mask 的质心。缩放图坐标、裁剪图坐标、归一化坐标都必须先按契约恢复，不能与原图像素混算。

### 7.2 场景图 E 和 V

本项目将 E 用作实体列表，V 用作关系列表。它与某些图论教材用 V 表示顶点、E 表示边的习惯不同，应以接口为准。

中心接口的最小输入示例：

```json
{
  "query": "标出那架飞机左下方的所有车。",
  "TEXT": {
    "E": [
      {"id":"ref","category":"飞机","bbox":[80,80,120,120]},
      {"id":"target_a","category":"车","bbox":[90,100,100,110]}
    ],
    "V": []
  }
}
```

`V=[]` 在这个中心接口里允许存在，因为已观察对象的方位和中心距离可以按明确的 `center_v1` 规范从 E 推导。它不允许补出没有被观察到的对象或未定义语义关系。

关系：

```json
["target_a","left","ref"]
```

含义是“target_a 在 ref 左侧”，不是反过来。距离关系有第四个数值：

```json
["target_a","dist_center_px","ref",7.0710678118654755]
```

### 7.3 两种方位定义必须分别理解

参照框为 `[80,80,120,120]`，中心为 `(100,100)`；候选中心为 `(95,105)`。

| 规则 | 判断方式 | 这个例子的结果 |
|---|---|---|
| 中心左侧 | `95 < 100` | 成立 |
| 中心下方 | `105 > 100` | 成立 |
| 旧框边界左侧 | `95 < 80` | 不成立 |
| 旧框边界下方 | `105 > 120` | 不成立 |

因此，它按中心规则在左下方，但没有越过参照框的左边和下边。差异来自定义，不能通过换一个字段名消除。

当前 [geometry.build_edges](../src/rs_agent/geometry.py) 与 spatial 图中的方向边仍使用框边界规则；中心分支另外从 E 构建中心方位。

此外，中心规则的 `left(a,b)` 可推出 `right(b,a)`；框边界规则受双方框大小影响，不能无条件这么反推。

### 7.4 两种距离

中心欧氏距离：

$$
d_{\mathrm{center}}=\sqrt{(cx_a-cx_b)^2+(cy_a-cy_b)^2}
$$

主体中心到参照框的最短距离：

```text
dx = max(ref_xmin - cx_a, 0, cx_a - ref_xmax)
dy = max(ref_ymin - cy_a, 0, cy_a - ref_ymax)
d_box = sqrt(dx*dx + dy*dy)
```

上例 `d_center≈7.071`，但主体中心在参照框内部，所以 `d_box=0`。`dist_box_px` 不是两个框之间的最短距离，而且一般具有方向性。

### 7.5 先筛方位 再排序

设参照中心 `(100,100)`，候选都是车：

| ID | 中心 | 中心距离 | 是否满足左下方 |
|---|---|---:|---|
| target_a | (95,105) | 7.071 | 是 |
| target_b | (70,130) | 42.426 | 是 |
| target_c | (120,130) | 36.056 | 否 |

问“左下方最近的两辆车”，应先得到 `a,b`，再按距离排序为 `a,b`。不能先从所有车中取最近两个 `a,c`，再发现 c 方位不符。

“左下方”表示两个严格中心不等式同时成立，不要求恰好落在 45°方向。

### 7.6 ID 来源与对象融合

`o001` 是当前图内的编号，不是跨运行的永久身份。GT XML 顺序编号与检测后排序编号可能不同，同一个 ID 字符串不能直接跨图比较。

legacy 融合按同类对象、跨工具 IoU 关联，保留来源测量；不把框坐标取平均，也不把同一工具输出的不同实例随意合并。spatial 当前采用单次 OBB 测量来源，不能套用“所有工具已融合”的解释。

**本节自检：** 同一个候选为何可以满足中心左下方，却没有对应的上游旧方向边？

## 八 中心点分支如何完成推理

### 8.1 输入和协议路由

没有显式 `schema_version` 的原 E/V 输入继续进入中心分支；`schema_version="spatial_v2"` 进入完整图分支。未知的显式版本会被拒绝，不会自动降级。

`center_v1` 是这条下游采用的几何契约，不意味着给旧输入随便加 `schema_version="center_v1"` 就符合当前路由。当前路由见 [downstream.prepare_query_graph](../src/rs_agent/downstream.py)。

### 8.2 程序预处理做了哪些事

1. 验证 ID、类别、bbox 和给定中心，使用规范的 bbox 中点。
2. 从 query 解析参照类别、参照极值或唯一性、目标类别、方向、所有/近远和 k。
3. 仅从当前 E 绑定参照，不读取 `task.reference_id` 或答案。
4. 保留全部 E；候选只按目标类别枚举并排除参照自身。
5. 为全部候选生成到参照的中心方向和中心距离，并记录推导来源。

此时还没有按方位、距离或 top-k 预选最终答案。相关实现见 [query_graph.py](../src/rs_agent/query_graph.py)。

### 8.3 TEXT* 为什么能减少干扰

假设图中有 n 个对象，全量两两关系的规模约随 `n(n-1)` 增长。一个参照、m 个候选的相关关系只需覆盖这 m 个对象对。

TEXT* 保留全部实体，但将关系集中到当前问题需要的候选—参照对。它降低了关系阅读负担，同时依赖程序正确理解参照。参照绑定是否正确应单独验证。

对于当前支持的有限语法，未知条件、歧义参照、“附近”“之间”等未定义关系会明确拒绝，而不是删掉难懂部分继续回答。

### 8.4 模型生成与后验检查

模型返回：

```json
{"target_ids":["target_a","target_b"]}
```

程序随后检查：ID、类别候选、方位、所有集合、所需数量、近远顺序、全局 top-k 和截断位置的距离并列。

这里的时间顺序很重要：投影阶段不选答案；模型回答之后，校验器才重算适用条件，检查模型选择。发生冲突时保留原始选择并拒绝，不把计算出的正确集合悄悄替换为模型答案。

这也意味着，当前简单几何题存在确定性程序解法。保留 LLM 的实验价值在于研究语言理解、组合推理与未来更丰富的任务；应把“LLM 原始正确率”和“系统拦截错误后的输出状态”分别报告。

### 8.5 中心分支的保证范围

在程序已正确解析的有限题型内，可以检查完整的已观察候选集合和排序。即使检查通过，也不能发现图外漏检对象，或证明检测类别与真实图像一致。

## 九 完整空间图分支如何完成推理

### 9.1 新增哪些信息

`spatial_v2` 的 E 包含基础字段以及：

- `attributes`：confidence、OBB 角点、无向长轴、长短边、长宽比和轴状态。
- `provenance`：工具与原始观测标识。

V 使用结构化关系对象，例如以下**手算示意**：

```json
{
  "source":"object_a",
  "relation":"axis_angle_difference",
  "target":"object_b",
  "value":2.0,
  "unit":"degree",
  "symmetric":true
}
```

这是关系片段，不是可直接提交验证器的完整图。完整结构还要求 schema、E 和 metadata。实际构造见 [spatial_graph.py](../src/rs_agent/spatial_graph.py)。

metadata 明确记录方向规则、距离规则、轴约定和容差。**该分支保留的方位边仍采用框边界语义，不因为节点带 center 就自动变成中心规则。**

### 9.2 无向长轴如何理解

长轴不包含头尾，按 180°周期表示。两个轴的夹角为：

```text
delta = abs(theta_a - theta_b) % 180
axis_angle = min(delta, 180 - delta)  # 范围 [0,90]
```

`1°` 与 `179°` 的无向夹角是 `2°`，不是 `178°`。在当前默认 10°平行容差下，属于近似平行，但不能推出船头同向。

当前默认配置：

| 项目 | 默认值 | 含义 |
|---|---:|---|
| 最小轴长宽比 | 1.5 | 过于接近正方形的轴可能不可靠 |
| 平行容差 | 10° | 夹角 ≤10° |
| 垂直容差 | 10° | 90°−夹角 ≤10° |

轴状态 `ambiguous` 表示轴不明确；`missing` 表示缺少必要测量；二者都不能直接当作“不平行”。只应检查与本题实际比较有关的对象，不能因无关对象轴不明确就放弃整题。

### 9.3 TEXT* 在这里为何等于原图

当前 [prepare_full_graph](../src/rs_agent/spatial_downstream.py) 校验后复制完整图，不预绑定参照，不按问题裁剪节点、属性或关系。

LLM 读取原始问题和完整图，自行完成定位、候选筛选和关系判断。这扩大了可表达的问题范围，也增加了模型阅读负担和出错空间。

接口不再强制只有一个参照，但这不表示已经实现了任意多参照语义解析器，或“之间”等关系的完备校验。

### 9.4 输出不只有目标 ID

当前模型格式必含 `answer_type、answer、evidence、reason`，可带 `reference_ids、relation`：

- `objects`：返回对象 ID 列表，证据不足为 null。
- `boolean`：当前支持声明的平行/垂直判断，返回 true、false 或 null。
- `evidence`：引用当前图里实际存在的节点属性或边事实。
- `reason`：简要解释选择与不确定性，不等于完整思考日志。

证据中的属性路径应与数据结构一致，例如 `attributes.axis_orientation_deg`，不能把嵌套属性任意改成顶层字段。

### 9.5 当前能校验什么

当前校验器检查 ID 存在、引用属性/边的数值与单位、参与对象的轴可靠性，以及声明的平行/垂直结论和容差是否一致。

它明确标记：

```text
validation_scope = graph_facts_and_declared_axis_relation
question_semantics_certified = False
selection_completeness = not_certified
```

因此，一份选择可能引用了真实坐标和夹角，仍然定位错参照或遗漏候选。

构造一个反例：问题指定“最左侧船”，模型却选择右侧船作为参照，再引用右侧船与某目标的真实平行角差。引用事实可以完全真实，问题仍可能答错。这是解释校验范围的人工反例，不对应某张评测图片。

### 9.6 两分支差异小结

| 项目 | 中心分支 | spatial 分支 |
|---|---|---|
| 参照绑定 | 有限语法下由程序绑定 | LLM 自行定位 |
| 图关系处理 | 从 E 构建相关中心关系 | 完整图保持 |
| 主要测量 | 中心方位、中心距离 | 原有几何、OBB 长轴、夹角 |
| 模型格式 | `target_ids` | 对象/布尔、证据、解释 |
| 完整性和排名硬检查 | 对支持题型可做 | 一般题意与选择完备性未认证 |
| 现有中心知识库 | 可选 | 不允许直接复用 |
| JSON 围栏 | 严格中心输出不做围栏修复 | 当前可剥单个整体 JSON 围栏作为传输包装 |

spatial 的围栏处理不修补内容、ID或证据数值；原始响应仍应保存。具体兼容行为以 [decoder](../src/rs_agent/spatial_downstream.py) 为准。

## 十 答案和反馈能证明什么

### 10.1 四种结果要分开

| 结果 | 表示什么 | 不代表什么 |
|---|---|---|
| API 正常返回 | 服务完成了一次响应 | JSON 一定合法或答案正确 |
| 图/协议校验通过 | 格式、已检查测量和来源符合约定 | 对象已检全、类别都正确 |
| `answered` 且证据一致 | 通过此分支实际实现的检查 | 任意题意均正确、一般候选都选全 |
| 独立 gold 评测正确 | 在指定匹配与指标下符合参考标注 | 所有新样本都会正确 |

### 10.2 [] null false 不要混淆

- 中心 `{"target_ids":[]}`：声明当前证据支持没有合格目标。
- 中心 `{"target_ids":null}`：没有给出可用目标集合。
- spatial `answer=null`：证据不足等不确定状态。
- spatial 布尔 `answer=false`：对当前比较关系给出否定判断，不是“未知”。
- 非 stop 或格式非法：有效选择不可用，即使原字符串里看起来有 ID。

### 10.3 常见状态与后续处理

| 状态 | 常见含义 | 阅读什么证据 |
|---|---|---|
| `ready` | 离线准备成功 | prepare、bindings、TEXT* |
| `needs_evidence` | 必要观测缺失或参照歧义 | feedback 所需类别、属性、关系 |
| `unsupported_query / unsupported_relation` | 超出当前解析/校验范围 | 原 query、协议与未解析条件 |
| `invalid_input` | 输入结构或图证据冲突 | raw_input、原 V、测量来源 |
| `invalid_response` | 输出格式/ID等不合约 | 原最终文本、finish_reason |
| `answer_conflict` | 模型选择或声明违反已实现检查 | raw 答案、校验项、引用证据 |
| `excluded_ambiguous_axis` | 本题必要对象长轴不明确 | OBB、长宽比、axis_status |
| `context_error / api_error` | 预算或服务问题 | request、generation、trace |

中心 null 还可能记录为 `abstained`；spatial null 通常进入 `needs_evidence`。不同分支状态应结合具体记录解释。

### 10.4 当前反馈还没有自动变成重检

当前下游保存结构化 `stage/code/message/details`。原上游可以在本题预算内处理工具失败；下游报错并不自动触发上游重新规划，也不自动修改技能。

模型输出冲突时，`raw_target_ids` 或 `raw_answer` 保留原内容，有效 `target_ids` 不会偷偷换成代码计算出的答案。这样才能分清“模型答错”和“系统拒绝了错误”。

### 10.5 看日志的顺序

1. `raw_input.json`：当时实际输入是什么。
2. `prepare.json / TEXT_star.json`：下游收到的证据怎样组织。
3. `request.json`：实际给模型的提示和参数。
4. `response.json / llm_thinking.txt / llm_final_answer.txt`：模型实际返回什么。
5. `answer.json / feedback.json`：程序接受或拒绝了什么。
6. `summary/report/validation`：这次运行的范围与结论。

“实际发生了调用”要看执行模式、调用计数和原始响应。`replay_only=true` 表示回放，不是新生成。

## 十一 固定流程 知识库 技能和训练

### 11.1 A B C 具体是什么

| 实验条件 | 模型接收什么 | 改变的部分 |
|---|---|---|
| A baseline | 基础任务规范＋query＋TEXT | 无额外流程或规则包 |
| B workflow | 基础规范＋固定流程＋query＋TEXT | 增强操作顺序与检查提醒 |
| C knowledge | 基础规范＋检索规则＋query＋TEXT | 按 query 选择通用判定规则 |

A 本身已有几何、候选和输出规范，不能叫“没有规则的 LLM”。

中心 B 固定流程原文：

> 确定参照物；检查当前图中所有目标类别候选，排除参照自身；逐一核验全部条件并区分未知；按任务规定的距离指标比较完整合格集合后选择所需数量。任何可能改变答案的未知证据不得当作不满足。输出前检查目标 ID 和答案格式。

它被追加到 system 的 `<fixed_workflow>` 中，是给模型的提示，不是 Python 强制执行的逐步算法。当前空间分支有另一份适用的[空间流程](../prompts/downstream_spatial_workflow.txt)。

### 11.2 知识库保存规则 不保存当前答案

当前中心知识库包含条目、关键词、适用条件、所需证据、步骤、例外、缺证处理和来源。事实仍由本次 TEXT 提供。

当前检索器使用 query 关键词匹配、种子选择与依赖展开；它不是默认使用 embedding 向量库。种子 top-k=6 也不意味着最终只注入 6 条规则。

参见 [中心知识库](../knowledge_base/rs_graph_qa/v0.2.0_center/manifest.json)、[检索实现](../knowledge_base/rs_graph_qa/v0.2.0_center/retrieve.py)。当前 spatial 分支拒绝直接使用该中心知识库。

更一般的检索增强生成，可读 [RAG 原论文](https://arxiv.org/abs/2005.11401)。原论文使用神经检索和训练；“本项目轻量规则检索不改模型权重”不应扩展为“所有 RAG 都不训练”。

### 11.3 六种变化不是同一种学习

| 变化 | 改变什么 | 合适的验收证据 |
|---|---|---|
| 修改 prompt/B 流程 | 当前请求文本 | 请求快照、同输入对照 |
| 修改 KB 条目或检索 | 可检索规则与注入内容 | 版本/来源、命中记录、独立测试 |
| 修改 Hermes skill | 跨任务可加载的操作经验 | 实际技能 diff、写入路径、下一题加载哈希 |
| 改几何程序 | 数值处理或确定性规则 | 规范、数值测试、来源追踪 |
| 微调或训练 | 神经网络参数 | 损失、梯度、优化器、checkpoint、独立评测 |
| 增加 thinking 或上下文 | 推理生成方式或资源预算 | 实际参数、token、结束状态、配对结果 |

### 11.4 双视图训练应该如何理解

“两条图协议”不等于“双视图训练”。双视图研究需要先明确两个视图分别是什么、如何对齐，以及一致性或监督损失是什么。

例如图像观测与结构化图可以作为一种研究设想，但这不是已确定的实施定义。还要明确更新上游模型参数、可检索文本还是其他模块，并建立训练/开发/测试划分。当前系统没有因为保存了两种图就自动更新权重。

## 十二 Hermes 在整体项目中的位置

### 12.1 拟迁移的是上游决策循环

Hermes 第一阶段目标是接管上游工具选择和执行反馈处理，继续复用现有感知模型、确定性构图与校验。下游继续独立消费场景图。

```mermaid
flowchart LR
    Q["任务和图像"] --> H["Hermes 上游规划 计划接入"]
    K["上游 SKILL.md"] --> H
    H --> T["现有 RS 感知工具"]
    T --> G["确定性构图和校验"]
    G --> D["现有独立下游"]
    T -.-> F["上游轨迹和校验反馈"]
    G -.-> F
    F -.-> R["Hermes 原生复盘 计划接入"]
    R -.-> K
```

图中表示 RS 目标架构，不表示这条业务闭环已经验收。当前预部署与业务迁移的区别，以[迁移计划](../../hermes-agent/hermes_upstream_migration_plan.md)第 2、3、7 节为准。

### 12.2 技能更新怎样才算生效

一轮可审计的技能学习应能展示：

```text
任务执行前技能路径和哈希
  → 真实上游执行轨迹
  → 结构化反馈
  → 原生复盘完成
  → 实际技能操作与 diff
  → 下一题新会话加载更新后的技能
```

只改了仓库种子文件，不能证明运行 profile 读取了它。复盘也允许“不改”：没有可泛化经验时，不需要为了证明学习而强行修改。

同一题执行中技能快照固定，前一题复盘完成后，下一题再加载新的有效副本。这样能明确每题依据的是哪一版策略。

### 12.3 第一阶段的学习边界

当前规划只使用上游工具轨迹、执行错误与构图校验反馈；不将下游结果接入复盘，也不训练 LLM、检测器或分割器参数。

首批计划为 66 题：50 道中心方位题、10 道位置方位题、6 道长轴或混合题。面积比较题暂缓，需另行准备测量口径与评测材料。66 是计划批次，不是已经完成的准确率结果。

本地 Hermes 官方说明可进一步读 [skills](../../hermes-agent/website/docs/user-guide/features/skills.md) 和 [memory](../../hermes-agent/website/docs/user-guide/features/memory.md)。框架能力和本项目实际接入证据应分别理解。

### 12.4 工具调用协议也发生变化

旧 Planner 生成动作 JSON，项目执行器解释动作；Hermes 拟使用原生工具调用循环。迁移时需要保留参数、预算、真实来源和导出约束，而不是伪造一份旧 Planner 轨迹来通过原校验器。

## 十三 如何理解数据集 实验和指标

### 13.1 三类实验分别测什么

| 实验 | 输入图的来源 | 主要回答的问题 |
|---|---|---|
| GT 图下游对照 | 正确标注对象，按规定生成图 | 在理想对象证据下，模型怎样筛选/判断 |
| 检测端到端 | 原图经过真实 Planner 和工具 | 感知、构图、下游组合后表现如何 |
| 适应或技能学习 | 前题经历可能影响后题技能 | 策略是否更新、生效，后续行为如何变化 |

只有对象节点覆盖答案，也未必足以解题：参照物、类别绑定和必要关系仍可能不够。

### 13.2 本项目历史结果怎样阅读

| 记录 | 实际结果 | 结论范围 |
|---|---|---|
| 50 题 GT 中心图 A/B/C | A 48/50，B 50/50，C 50/50 | 同批 GT、单参照中心任务、单 seed 的配对结果；未显示 C 相对 B 额外准确率收益 |
| 11/27 下游交付 | 50 题接口回归、76 项历史工程测试、2 次真实模型调用、52 份历史响应回放 | 验证新入口和校验行为；不是重新执行 50 次模型生成 |
| 更早的 39 题检测图问答 | 5/39 集合完全正确，12.82% | 旧检测条件下端到端结果，与 GT 中心 50 题不同口径 |
| spatial 运行报告 | 有真实感知与下游调用记录，也有证据不足/轴不明确等状态 | 工程闭环或图内一致性结果，不自动成为完整准确率评测 |

对应材料：

- [50 题对照报告](../results/exp_downstream/kb_center50_001/analysis.md)
- [11/27 下游交付](../results/downstream_pipeline/step3_20261127/index.html)
- [旧 39 题汇总](../output/qa/dior39_qwen3_001/summary.json)
- [spatial 运行目录](../results/spatial_pipeline)

76 是历史版本的测试数量，不是当前代码永远只有 76 项测试，也不是 76 个模型样本。接口检查、回放和真实生成要分别计数。

### 13.3 ID 集合评分与 IoU 匹配

同一份冻结 GT 图里的节点 ID，可以直接与该图的 gold ID 比较。检测图与 GT XML 分别编号时，应通过类别、框和匹配规则建立对应，不能直接比较 `o001` 字符串。

当前旧对象评测采用同类别、连续坐标 IoU≥0.5 的一对一匹配，先最大化匹配数，再优化总 IoU。实现见 [evaluation.py](../src/rs_agent/evaluation.py)。

IoU：

```text
IoU = 交集面积 / 并集面积
```

框 A 为 `[0,0,10,10]`，B 为 `[5,0,15,10]`：交集为 50，并集为 150，IoU=1/3。连续坐标面积不额外加 1。

### 13.4 主要指标

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2*TP / (2*TP + FP + FN)
```

假设 gold 有两个目标，预测也有两个，但只匹配上一个：

- TP=1，FP=1，FN=1。
- Precision=Recall=F1=0.5。
- 数量正确，但答案集合不完全正确。

还要区分：

- **集合完全正确：** 无多选、无漏选。
- **距离顺序正确：** 在目标正确的基础上满足指定排序。
- **micro：** 汇总所有样本 TP/FP/FN 后计算。
- **macro：** 先算每题指标再平均。
- **覆盖率：** 输入图里是否存在足够的参考对象，不是下游已答对。
- **拒绝率与有效输出率：** 系统在哪些题上不提供可用答案，需要和准确率一起看。

当前旧 `evaluation.py` 按无序对象集合评分，不能直接证明中心题的排序正确或 spatial 布尔题正确；后两者要用适用的评分协议。

### 13.5 失败分母和后验校验

API 失败、截断、格式非法、null、答案冲突不能被悄悄移出测试分母。若另报“有效响应中的准确率”，必须同时报告全量结果和有效率。

校验器拒绝错答能改变系统输出风险，但不等于模型本次原回答变对。应保留原始输出，区分原模型结果、校验后结果和拒绝状态。

### 13.6 数据划分与逐题学习

训练集用于参数或规则开发，开发集用于选择方案，测试集用于最终独立评价。已有 test/gold、预测和评测结果不应反向成为当前冻结 KB 的建库输入。

接口回归可以使用测试输入检验协议与几何，不等于把答案用于建规则。另一方面，没有 GT 也不代表样本从未被系统见过：如果在这批任务上逐题复盘更新 skill，应记录为适应学习过程，另用未参与更新的数据检验泛化。

### 13.7 怎样把问题变成可解释的实验

| 想回答的问题 | 对照应重点保持什么 | 需要单独识别的影响 |
|---|---|---|
| 关系裁剪是否有效 | 同一批对象、query、几何口径、生成参数 | 参照预绑定带来的额外提示，与V数量减少的影响 |
| 知识库是否有增益 | 同一份TEXT、相同模型和评分协议 | 规则内容、长度、组织方式和检索选择，不能只把差异归因于“有检索” |
| 错误来自检测还是推理 | 同一题分别使用GT对象与真实检测对象 | 目标覆盖、参照覆盖、构图正确性与模型选择错误 |
| Hermes技能更新是否有价值 | 固定技能基线、可比较的任务顺序与预算 | 技能真正生效、跨题暴露、策略变化及独立泛化效果 |

先写出假设、只改变哪些条件、用什么指标判定，再运行实验。50题中B/C同为满分说明本批没有观察到C的额外准确率收益；它既不能证明所有知识库都无用，也不支持宣称本知识库已经优于固定流程。

## 十四 从哪些代码和产物开始读

### 14.1 三轮代码阅读路线

第一轮只追踪入口和数据流；第二轮检查几何和验证；第三轮深入模型后端与策略学习。

| 顺序 | 文件与入口 | 阅读目标 |
|---|---|---|
| 1 | [run_end_to_end.py](../scripts/run_end_to_end.py)、[run_spatial_end_to_end.py](../scripts/run_spatial_end_to_end.py) | 一张图和问题如何串起上游、图校验、下游与报告 |
| 2 | [cli.py](../src/rs_agent/cli.py) 的 `run` | 配置、环境、批量输入与落盘 |
| 3 | [planner.py](../src/rs_agent/planner.py) 的 `next_action` | 模型动作、参数与上下文预算 |
| 4 | [agent.py](../src/rs_agent/agent.py) 的 `run_sample/export_observations` | 工具循环、错误反馈、图协议选择 |
| 5 | [tools.py](../src/rs_agent/tools.py) 的 `ToolRegistry` | 真实工具能力、调用与观测 |
| 6 | [geometry.py](../src/rs_agent/geometry.py)、[graph_io.py](../src/rs_agent/graph_io.py) | legacy 融合、ID、方向距离、消息封装 |
| 7 | [spatial_graph.py](../src/rs_agent/spatial_graph.py) | OBB 来源、属性、夹角和 metadata |
| 8 | [downstream.py](../src/rs_agent/downstream.py) 的 `run_query/_execute` | 协议分流、提示构造、单次调用、结果保存 |
| 9 | [query_graph.py](../src/rs_agent/query_graph.py) | 中心绑定、相关图、完整集合和排序后验检查 |
| 10 | [spatial_downstream.py](../src/rs_agent/spatial_downstream.py) | 完整图、typed 答案、证据真实性和轴关系校验 |
| 11 | [evaluation.py](../src/rs_agent/evaluation.py)、[中心50分析脚本](../scripts/analyze_center50_experiment.py) | 不同任务采用什么评分规则 |
| 12 | [Hermes 迁移方案](../../hermes-agent/hermes_upstream_migration_plan.md) | 哪部分要替换，哪些硬契约继续复用 |

深入 LAE 时再读 [lae_dino.py](../src/rs_agent/lae_dino.py) 和 [lae_worker.py](../src/rs_agent/lae_worker.py)。验证观测来源与轨迹时读 [validation.py](../src/rs_agent/validation.py)。

### 14.2 每次追一个对象

选择当前运行的一个 ID，按以下顺序寻找它：

```text
原始 detection/source_id
  → observation
  → measured node/融合来源
  → graph.E
  → graph.V 的主体或参照
  → TEXT*
  → LLM 原始选择或引用证据
  → answer 中的有效对象/拒绝原因
```

若追踪途中 ID 变了，确认发生了哪一步编号或匹配，不靠名称猜对象对应。

### 14.3 推荐先查看的产物

先看[下游交付图文入口](../results/downstream_pipeline/step3_20261127/index.html)，再打开其中的 prepare、request、response 和 answer。随后对照[中心50对照入口](../results/exp_downstream/kb_center50_001/index.html)。

spatial 示例可读 [SR10 检测链路报告](../results/spatial_pipeline/sr10_spatial_v2_001/report.json) 与 [SR10 GT OBB 对照](../results/spatial_pipeline/sr10_gt_obb_spatial_v2_001/report.json)。二者的感知来源不同，不能只看最终状态混为同一实验。

## 十五 不启动模型的动手练习

以下步骤是离线学习路径，不会因为执行 prepare 就发模型请求。需要在项目根运行，使用项目现有 Python 环境。

### 15.1 查看接口

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B \
  -m rs_agent.downstream_cli --help
```

先认清 `prepare / run / replay`：准备请求、真实调用、回放保存响应。后两者不能互相冒充。

### 15.2 亲手构建一个中心问题

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B - <<'PY'
from rs_agent.query_graph import prepare_query_graph, check_answer

TEXT = {
    "E": [
        {"id":"ref", "category":"飞机", "bbox":[80,80,120,120]},
        {"id":"a", "category":"车", "bbox":[90,100,100,110]},
        {"id":"b", "category":"车", "bbox":[65,125,75,135]},
        {"id":"c", "category":"车", "bbox":[115,125,125,135]}
    ],
    "V": []
}
p = prepare_query_graph("找到那架飞机左下方最近的两辆车。", TEXT)
print(p["status"])
print(p["bindings"])
print(p["TEXT_star"]["V"])
print(check_answer(["a", "b"], p)["status"])
print(check_answer(["a", "c"], p)["status"])
PY
```

预期：准备为 `ready`，候选仍有 a、b、c；后两行分别为 `consistent` 和 `answer_conflict`。这个练习没有调用 LLM；手动提供的 ID 只用于理解校验。

### 15.3 查看一次真实准备结果

```bash
study_run_dir=$(mktemp -d /tmp/rs-study.XXXXXX)
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B \
  -m rs_agent.downstream_cli prepare \
  --input examples/downstream/query.json \
  --output-dir "$study_run_dir/prepare"
```

打开生成的 `bindings.json、TEXT_star.json、request.json`。说明参照由谁绑定、V 保留了哪些候选、模型是否已被调用。新目录可避免覆盖已有实验。

### 15.4 查看一个被拒绝的问题

```bash
study_between_dir=$(mktemp -d /tmp/rs-between.XXXXXX)
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B \
  -m rs_agent.downstream_cli prepare \
  --input examples/downstream/unsupported_between.json \
  --output-dir "$study_between_dir/result"
```

预期状态是 `unsupported_query`，退出码非 0，同时有反馈记录。这里没有将未定义的“之间”偷偷转换成一条普通左/右关系。

该例走中心接口；spatial 将更自由的语义交给 LLM，也仍不意味着拥有通用“之间”规则与完备校验。

### 15.5 运行定向的离线测试

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B \
  -m unittest discover -s tests -p test_query_graph.py -v
```

读一个测试的输入、期望和失败条件。测试用于发现实现是否遵守契约，并非在计算模型准确率。

### 15.6 验证 50 题接口

```bash
study_contract_dir=$(mktemp -d /tmp/rs-contract.XXXXXX)
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -B \
  scripts/check_downstream_contract.py \
  --output "$study_contract_dir/report.json"
```

这是 query/TEXT 的绑定与几何接口回归，不读取 gold 来构造请求、不发模型请求。它通过，也不等于已经重新生成了 50 份模型答案。

真正运行模型时，另按 [README](../README.md) 的服务和调用说明执行；本指南不把启动服务作为理解接口的前提。

## 十六 分阶段学习计划

| 阶段 | 建议学习量 | 具体任务 | 完成标志 |
|---|---|---|---|
| 第一步 看懂流程 | 1 次集中阅读 | 第 1、2、14 节；画出数据流与职责 | 能说清图像、图、答案由谁生成 |
| 第二步 掌握几何 | 1–2 次练习 | 第 5、7、8、9 节；手算距离与角差 | 能解释两协议为什么会判断不同 |
| 第三步 追踪运行 | 1–2 次练习 | 第 3、6、10、15 节；跟踪一个对象ID | 能从反馈找到原始事实和模型输出 |
| 第四步 理解实验 | 1 次阅读＋复核 | 第 13 节；重算一个指标例子 | 不再混用工程成功率与准确率 |
| 第五步 理解增强 | 1–2 次阅读 | 第 4、11、12 节；对照 B/KB/skill/训练 | 能给每种变化选择合适对照实验 |
| 第六步 进入研究 | 按课题安排 | 选择一个瓶颈，提出单变量实验 | 明确假设、输入、测量、数据划分和验收 |

建议学习笔记采用五栏：“术语—自己的解释—对应文件—一个手算例子—尚不明确的问题”。

进入研究时先决定要改哪类误差：检测漏检、参照定位、关系口径、候选漏选、输出格式还是工具策略。一次改动跨越多个环节时，要保留能够分离其贡献的对照。

## 十七 自测题与参考答案

先独立回答，再展开参考答案。

<details>
<summary>题 1 中心方位与框边界</summary>

参照框 `[80,80,120,120]`，目标中心 `(95,105)`。目标属于中心左下方吗？是否越过参照框左、下边界？两种距离是多少？

**参考：** 中心左下方成立，因为 `95<100` 且 `105>100`；框边界左、下都不成立。中心距离约 7.071，中心到框距离为 0。

</details>

<details>
<summary>题 2 最近两个目标</summary>

使用第 7.5 节的三辆车，为什么不能返回 a、c？TEXT* 应否预先删除 c？

**参考：** c 不满足左下方；应先按方向得到 a、b，再排序。中心预处理保留全部类别候选及其关系，不按方位或 top-k 提前挑答案，因此不会先删除 c。

</details>

<details>
<summary>题 3 无向长轴</summary>

轴角 179°和 1°，平行容差10°。能判断什么？若其中对象轴不明确，又应如何处理？

**参考：** 无向夹角2°，可按该容差判断长轴近似平行；不能推出头尾或运动同向。必要对象轴不明确时应报告相应不确定性，不直接判为不平行。

</details>

<details>
<summary>题 4 证据真实但选错参照</summary>

LLM 给出图中真实存在的两个对象和真实夹角，但把“最左船”定位成右侧船。引用事实通过，能否认定答对？

**参考：** 不能。事实一致性不自动证明 query grounding 正确。spatial 当前不认证任意题意和选择完备性；中心有限题型则有单独的程序参照绑定与后验检查。

</details>

<details>
<summary>题 5 数量正确是否足够</summary>

gold两个目标，预测两个，仅匹配一个。TP/FP/FN、P/R/F1及集合完全正确性是什么？

**参考：** TP=1、FP=1、FN=1；三个指标均0.5。数量正确，集合不完全正确。

</details>

<details>
<summary>题 6 50份回放与50次真实生成</summary>

replay显示50条answered、model_call_count=0，是否说明新提示又取得50/50准确率？

**参考：** 不说明。它只验证保存响应在当前检查中的状态，没有重新生成，更不是新提示条件下的模型准确率实验。

</details>

<details>
<summary>题 7 知识库和训练</summary>

修改一条规则并注入请求、Hermes改SKILL.md、优化器更新checkpoint，三者改变什么？

**参考：** 分别改变检索到的请求上下文、跨任务操作经验文本、神经网络参数。其验收证据和数据划分应分别设计。

</details>

<details>
<summary>题 8 工具成功但图证据不足</summary>

spatial_v2任务只完成HBB调用，返回很多对象；能否认定已获得平行判断证据？

**参考：** 不能。当前spatial图消费OBB观测，平行判断需要可靠长轴及夹角。工具成功、产生对象和取得所需测量是不同条件。

</details>

<details>
<summary>题 9 如何扩展两个船之间的车</summary>

增加一个between关键词是否足够？

**参考：** 不够。需要明确两个参照的绑定或候选对、输出契约，以及“之间”的几何定义和边界处理，再建立测量、证据组织与校验。自由问法能被LLM尝试解释，不等于这些条件已被系统统一保证。

</details>

## 十八 术语速查与进一步阅读

### 18.1 术语速查

| 术语 | 本项目中的含义 |
|---|---|
| query | 用户自然语言问题；不等于 DETR object query 或注意力 Q |
| observation | 一次真实工具执行产生的观测 |
| grounding | 把语言中的对象描述绑定到当前图实例 |
| E / V | 本项目实体列表 / 关系列表 |
| TEXT / TEXT* | 输入场景图 / 下游实际使用的图；spatial中两者内容相同 |
| HBB / OBB | 水平框 / 旋转框 |
| mask | 像素级掩码 |
| provenance | 测量或对象的来源记录 |
| axis | 不含头尾的长轴 |
| schema / protocol | 数据字段、数值含义、方向和状态等接口契约 |
| prompt | 本次请求给模型的文本与行为规范 |
| workflow B | 固定操作流程提示 |
| KB | 当前为冻结的通用判定规则集合 |
| RAG | 检索外部信息后用于生成的范式，本项目采用较轻量的规则检索形式 |
| skill | 可复用操作程序/经验文本；与模型权重不同 |
| profile | Hermes隔离运行配置、技能与状态的作用域 |
| checkpoint | 模型参数等训练状态的保存产物 |
| token / context | 分词器单位 / 模型本次可处理的上下文 |
| reasoning / content | 服务拆分的外显思考 / 最终输出 |
| replay / live | 回放保存响应 / 真实调用模型 |
| gold / GT | 独立参考标注；可用于评测或按规定用于训练，不应混入当前推理输入 |
| validation / evaluation | 实现契约和证据检查 / 按参考标准衡量任务表现 |
| seed | 控制部分随机过程的种子；单seed不证明稳定泛化 |

### 18.2 官方资料与原论文

按学习需要查阅，不必一次读完。公开资料解释一般原理，本项目的具体能力以本地代码、配置和运行记录为准。

| 优先级 | 资料 | 阅读目的 |
|---|---|---|
| 入门 | [Python JSON 官方文档](https://docs.python.org/3/library/json.html) | 理解序列化、loads/dumps和文件读取 |
| 入门 | [Ultralytics OBB 官方文档](https://docs.ultralytics.com/tasks/obb) | 认识旋转框、角点和输出表示 |
| 入门 | [Qwen3 官方说明](https://qwenlm.github.io/blog/qwen3/) | 理解thinking、消息与生成方式 |
| 进阶 | [Attention Is All You Need](https://arxiv.org/abs/1706.03762) | Transformer、注意力、编码器/解码器 |
| 进阶 | [DETR](https://arxiv.org/abs/2005.12872) | 对象集合预测、object queries与匹配 |
| 项目相关 | [Locate Anything on Earth](https://arxiv.org/abs/2408.09110) | LAE-DINO的遥感开放词汇检测背景 |
| 工程 | [vLLM Online Serving](https://docs.vllm.ai/en/latest/serving/online_serving/) | 服务端、兼容接口和部署分工 |
| 研究 | [RAG](https://arxiv.org/abs/2005.11401) | 检索记忆与生成相结合的原始研究 |

Hermes本地资料：[迁移方案](../../hermes-agent/hermes_upstream_migration_plan.md)、[技能说明](../../hermes-agent/website/docs/user-guide/features/skills.md)、[记忆与复盘说明](../../hermes-agent/website/docs/user-guide/features/memory.md)。

### 18.3 最终应形成的理解

能从一张图和一个问题出发，指出每一步事实的来源、数据格式、执行模块、可能出错的位置和可用验证证据；能够区分当前实现、已保存实验结论与尚待实施的研究方案。掌握这些后，才有依据决定下一次应改工具、图协议、推理提示、知识库、技能还是模型参数。

