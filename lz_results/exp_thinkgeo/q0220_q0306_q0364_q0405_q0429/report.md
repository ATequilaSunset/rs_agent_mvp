# ThinkGeo 新抽取五题：真实上游测试

**上游完成 2/5，生成 2 份 spatial_v2 图；原生校验通过：True。**
本轮只运行真实 Qwen4 上游与既有 Python 构图，不调用下游模型。
完成表示模型声明的对象事实通过程序检查，不等同于原题全部取证需求或答案正确。

## 固定配置与抽样

物理 GPU3/6/2/1 承载主模型，GPU7/4 承载 n-gram 分片。Planner 决策图长边最多 1024 像素，小图不放大；
HBB、OpenRSD、SAM3 等继续读取原始图片。上下文预算 16,384，decision_tokens/perception_tokens 均为 1,024，最多三次取证机会。
本轮没有调整代码、工具类别、提示词、阈值、实例关联或下游。OBB 为 OpenRSD 的缓存类别模式；无向轴不能当作有向航向。

从当前 92 题中排除历史已测题号，在剩余 75 题里均匀无放回抽 5 题；
seed=6767760551606209713，没有按类别、难度或结果重抽。
见 [selection.json](selection.json)、[实验配置](config.yaml)、[中文翻译](translations.json)。
推理输入只包含原题 question、原图、题号和尺寸；中文翻译、题库 GT 和参考轨迹只用于本报告，不传给模型。
q0429 原文的 “filed” 按原样保留，中文按语境译为“场”。

## 执行摘要

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 |
|---|---|---:|---|---|
| q0220 | failed | 1 | hbb_detect → perceive → finish → finish | False |
| q0306 | completed | 2 | obb_detect → finish | True |
| q0364 | failed | 4 | hbb_detect → perceive → perceive → finish | False |
| q0405 | failed | 0 | invalid_output → obb_detect → hbb_detect → finish | False |
| q0429 | completed | 1 | hbb_detect → hbb_detect → perceive → finish | True |

首次 run_001 的启动会话在权重加载约 39% 时以 143（SIGTERM）结束，尚未开始任何题目，没有模型异常堆栈；终止发起方不明。
确认进程及显存释放后，以相同配置和同一组题启动独立进程组 run_002；没有更换题目或修改参数。
两次记录均保留：[首次中断](startup_interruption_run_001.json)、[最终执行](execution_run_002.json)。

## q0220

**Question（原文）**

> Can you check if there's anyone currently in the swimming pool?

**中文翻译**

你能检查一下游泳池里现在是否有人吗？

**原图**（1280×659）

![thinkgeo_q0220 原图](inputs/images/q0220.png)

上游状态：**failed**；对象数：1；类别统计：`{"swimming_pool": 1}`；构图通过：False。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["swimming_pool", "person"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["person"], "fallback_reason": "HBB detect for person returned no detections; need to verify with self-perception whether any person is visible in the image, particularly in or near the swimming pool"} | observed |
| 3 | finish | — | ValueError: finish rejected: [{'code': 'category_evidence_missing', 'category': 'person', 'searches': [{'observation_id': 'obs_01', 'tool': 'hbb_detect', 'status': 'no_detections'}, {'observation_id': 'vlm_002', 'tool': 'vlm_perception', 'status': 'no_detections'}]}] |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

执行不足/错误：

- ValueError: finish rejected: [{'code': 'category_evidence_missing', 'category': 'person', 'searches': [{'observation_id': 'obs_01', 'tool': 'hbb_detect', 'status': 'no_detections'}, {'observation_id': 'vlm_002', 'tool': 'vlm_perception', 'status': 'no_detections'}]}]
- ValueError: finish must only declare evidence sufficiency, not supply new facts

语义与目视复核：HBB 检出 1 个泳池，HBB 与 VLM 补检均未检出 person。person 被列为必需类别，当前证据完成规则不接受用空检测完成该类别，第三轮 finish 因缺失 person 被拒绝。第四轮 evidence_sufficient=false 的 finish 再次违反结束约定。主要阻塞是负例题与现有类别完成条件的衔接，不是上下文超长；原图中泳池很小，不能仅靠未检出就证实无人。

题库参考（仅运行后复核，未传入推理）：`["There is no one currently in the swimming pool."]`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

![thinkgeo_q0220 上游全部候选；绿色 OBB 为无向几何框](figures/thinkgeo_q0220_objects.png)

[状态](run_002/samples/thinkgeo_q0220/upstream/status.json) · [完整轨迹](run_002/samples/thinkgeo_q0220/upstream/trace.json) ·
[对象/属性](objects/thinkgeo_q0220.json)


## q0306

**Question（原文）**

> Are both airplanes in the same direction?

**中文翻译**

这两架飞机的朝向是否一致？

**原图**（966×753）

![thinkgeo_q0306 原图](inputs/images/q0306.jpg)

上游状态：**completed**；对象数：2；类别统计：`{"airplane": 2}`；构图通过：True。
实际轨迹：**obb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["airplane"]} | observed |
| 2 | finish | — | finish 接受 |

执行不足/错误：

无执行错误记录。

语义与目视复核：OpenRSD 检出两架飞机并完成构图，轴角约 33.77°、34.51°，无向轴差约 0.75°。这只能支持长轴近似平行，不能区分机头同向与反向；参考答案为不同向。o001 长宽比约 1.009，tool_axis_ambiguous=true，当前既定策略仍将其作为 valid 无向测量。程序完成不能证明已解决原题的机头朝向语义；本轮保留此前暂不处理航向的边界。

题库参考（仅运行后复核，未传入推理）：`["No, both airplanes are not facing the same direction."]`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

![thinkgeo_q0306 上游全部候选；绿色 OBB 为无向几何框](figures/thinkgeo_q0306_objects.png)

[状态](run_002/samples/thinkgeo_q0306/upstream/status.json) · [完整轨迹](run_002/samples/thinkgeo_q0306/upstream/trace.json) ·
[对象/属性](objects/thinkgeo_q0306.json) · [spatial_v2 图](run_002/samples/thinkgeo_q0306/transition/graph.json)


## q0364

**Question（原文）**

> Assuming each house has a parking spot in the image, how many free parking spots are available?

**中文翻译**

假设图像中每栋房屋都配有一个停车位，目前有多少个空闲停车位？

**原图**（1280×685）

![thinkgeo_q0364 原图](inputs/images/q0364.png)

上游状态：**failed**；对象数：4；类别统计：`{"vehicle": 4}`；构图通过：False。
实际轨迹：**hbb_detect → perceive → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["house", "vehicle"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["house"], "fallback_reason": "HBB有效调用未检出house类别"} | ValueError: Duplicate JSON key: bbox_1000 |
| 3 | perceive | {"mode": "detect", "categories": ["house"], "fallback_reason": "HBB有效调用未检出house类别，需使用自身视觉能力补检"} | ValueError: Duplicate JSON key: bbox_1000 |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

执行不足/错误：

- ValueError: Duplicate JSON key: bbox_1000
- ValueError: Duplicate JSON key: bbox_1000
- ValueError: finish must only declare evidence sufficiency, not supply new facts

语义与目视复核：HBB 仅交付 4 个 vehicle，未检出 house。两次 VLM 房屋补检均正常结束并生成 391 tokens，但内容和 token IDs 完全相同。输出包含重复 bbox_1000 键，顶层还是数组而非要求的 detections/visual_evidence 对象，且一项含 bbox_2d 字段；解析器首先在重复键处拒绝，房屋没有进入 extraction results。它是结构化交付失败，不能等同于模型没有看见房屋；重复调用同一输入并未修复格式。

题库参考（仅运行后复核，未传入推理）：`["There are 2 free parking spots available in the image."]`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

![thinkgeo_q0364 上游全部候选；绿色 OBB 为无向几何框](figures/thinkgeo_q0364_objects.png)

[状态](run_002/samples/thinkgeo_q0364/upstream/status.json) · [完整轨迹](run_002/samples/thinkgeo_q0364/upstream/trace.json) ·
[对象/属性](objects/thinkgeo_q0364.json)


## q0405

**Question（原文）**

> Identify the aircraft located on the flight deck and determine its heading direction in degrees relative to north.

**中文翻译**

找出位于飞行甲板上的飞机，并确定其相对于正北方向的航向角（单位：度）。

**原图**（1414×1098）

![thinkgeo_q0405 原图](inputs/images/q0405.png)

上游状态：**failed**；对象数：0；类别统计：`{}`；构图通过：False。
实际轨迹：**invalid_output → obb_detect → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | invalid_output | — | JSONDecodeError: Extra data: line 1 column 261 (char 260) |
| 2 | obb_detect | {"categories": ["airplane"], "conf": 0.3} | observed |
| 3 | hbb_detect | {"categories": ["airplane"], "conf": 0.2} | observed |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

执行不足/错误：

- JSONDecodeError: Extra data: line 1 column 261 (char 260)
- ValueError: finish must only declare evidence sufficiency, not supply new facts

语义与目视复核：首轮决策多了一个右花括号，导致 JSON Extra data，先消耗了一次机会。随后 OpenRSD 和 HBB 的 airplane 调用参数均被接受，但当前调用均为空检测。预算耗尽后没有机会执行 VLM 补检，最终没有对象交付；原图甲板上可见飞机。直接失败链路是格式错误、两次未检出与预算耗尽；即使以后检出，当前 OBB 无向轴也不能直接交付题目要求的相对北向航向。

题库参考（仅运行后复核，未传入推理）：`["The aircraft is oriented on a heading of 120 degrees relative to north."]`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

本题未得到可交付的候选对象，保留原图与失败记录。

[状态](run_002/samples/thinkgeo_q0405/upstream/status.json) · [完整轨迹](run_002/samples/thinkgeo_q0405/upstream/trace.json) ·
[对象/属性](objects/thinkgeo_q0405.json)


## q0429

**Question（原文）**

> Is the match going on in the soccer filed?

**中文翻译**

足球场上是否正在进行比赛？

**原图**（1070×707）

![thinkgeo_q0429 原图](inputs/images/q0429.jpg)

上游状态：**completed**；对象数：1；类别统计：`{"soccer_field": 1}`；构图通过：True。
实际轨迹：**hbb_detect → hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["groundtrackfield"]} | ValueError: HBB categories must belong to declared requirements |
| 2 | hbb_detect | {"categories": ["soccer_field"]} | observed |
| 3 | perceive | {"mode": "attributes", "object_ids": ["o001"], "attributes": ["visible_condition"], "fallback_reason": "现有工具不提供 visible_condition 属性"} | observed |
| 4 | finish | — | finish 接受 |

执行不足/错误：

- ValueError: HBB categories must belong to declared requirements

语义与目视复核：首轮声明 soccer_field，却传入 groundtrackfield，因不是已声明需求类别而被拒绝；第二轮正确改用 soccer_field 并得到 1 个场地。随后 VLM 只给出 visible_condition=good，可见依据是白线清晰、维护良好、无明显损坏。该属性描述场地物理状况，没有交付是否有人比赛/比赛进行状态的证据。虽然程序接受 finish 并构图，原题语义取证仍不足，不能把它计为已答对比赛是否进行。

题库参考（仅运行后复核，未传入推理）：`["No, there does not appear to be a match going on in the soccer field."]`。
本轮没有调用下游模型，没有生成原题最终答案或测得答案准确率。

![thinkgeo_q0429 上游全部候选；绿色 OBB 为无向几何框](figures/thinkgeo_q0429_objects.png)

[状态](run_002/samples/thinkgeo_q0429/upstream/status.json) · [完整轨迹](run_002/samples/thinkgeo_q0429/upstream/trace.json) ·
[对象/属性](objects/thinkgeo_q0429.json) · [spatial_v2 图](run_002/samples/thinkgeo_q0429/transition/graph.json)

## 完整记录

- [结构化摘要](summary.json)、[原生运行报告](run_002/report.json)、[原生验证](run_002/validation.json)。
- [全部对象及自身属性](objects.json)、[运行后参考核对](reference_review.json)、[人工复核](manual_review.json)。
- [推理日志](inference_run_002.log)、[显存时间序列](gpu_monitor_run_002.json)、[Qwen4 放置与分片](run_002/runtime/runtime.json)。
- [源码与历史产物保护检查](preservation_checks.json)：本轮仅新增实验目录，保持既有图/答案协议及共享校验器，未修改上下游或历史结果。
