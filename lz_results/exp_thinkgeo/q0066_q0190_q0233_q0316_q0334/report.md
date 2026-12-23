# ThinkGeo 随机五题：当前架构真实上游测试

**上游完成 3/5，生成 3 份 spatial_v2 图；全部主脑 JSON/grammar 正常结束的题数 5/5。**
本轮只运行真实 Qwen4 上游和既有 Python 构图，不调用下游模型。completed 表示已声明的取证需求通过程序检查，不等于题目答对。

## 抽样与固定设置

从当前 92 题中排除已测题号，在剩余 70 题中均匀无放回抽取 5 题，seed=14122599361460235545，没有按类别、难度或结果重抽。
见 [抽样依据及输入来源](selection.json)。模型输入仅含原始 question、原图、题号和尺寸；中文翻译、GT、参考工具轨迹只用于报告和生成后核对。
这 5 道题对应 4 幅不同原图：q0190 与 q0316 都使用 P0660.png，问题不同，各自建立独立取证状态。本轮按题号抽样，没有因为共用图片而重抽，不能将其当作 5 幅独立图像的结果。

![本轮原图总览](figures/selected_inputs_contact.png)

本轮保持当前上游、下游、提示词、工具阈值、实例关联和输出约束不变；不做离线测试、历史响应回放或全量评测，也不使用 GT 切片。
GPU3/6/0/1 承载 Qwen4 主干，GPU7/4 承载 n-gram 行分片，工具使用 GPU6。Planner 决策预览长边 1024，工具读取原图；上下文 16384 tokens，决策与感知输出上限各 1024，最多三次取证加一次只读判断。
新图使用 spatial_v2，答案协议沿用 spatial_answers_v2，共享校验实现保持原样。OBB 为 OpenRSD 缓存类别模式，长轴为无向属性。

## 小样本结果（n=5）

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 | JSON/grammar 正常结束 |
|---|---|---:|---|---|---|
| q0066 | completed | 4 | hbb_detect → perceive → finish | True | True |
| q0190 | failed | 0 | hbb_detect → hbb_detect → perceive → finish | False | True |
| q0233 | completed | 10 | hbb_detect → perceive → perceive → finish | True | True |
| q0316 | failed | 2 | hbb_detect → perceive → finish → finish | False | True |
| q0334 | completed | 7 | obb_detect → perceive → finish | True | True |

共取得 18 次真实主脑响应，其中 18 次正常结束且完成语法约束。该数字是响应格式统计，不是样本准确率。
该指标不等于全部字段和动作协议都通过：例如 q0190 首轮输出空 requirements，grammar 虽完成，仍被程序拒绝。字段及证据语义继续由原生校验器判定；本轮无动作错误的题数为 2/5。
原生运行完整性校验：`{"passed": true, "errors": [], "cases": 5, "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}`。

主要观察：q0190 为空车辆证据，q0316 缺游乐场证据；q0334 的重复类别需求被拒后恢复，但最终仍缺有向航向和飞机细分类别。q0233 虽 completed，10 米范围所需的 GSD 未在 question 中提供，且环岛存在范围不同的两个候选。详细复核与参考差异见各题小节。

## q0066

**Question（原文）**

> How far are the excavators from the container? GSD = 0.015 m/px

**中文翻译：**挖掘机距离集装箱有多远？地面采样距离（GSD）＝0.015 米/像素。



![原图（4592×3072）](inputs/images/q0066.jpg)

上游状态：**completed**；对象数：4；类别：`{"excavator": 2, "container": 2}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["excavator", "container"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["container"], "fallback_reason": "HBB有效调用未检出container，需要自身视觉补检"} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3393 | 69 | True | True |
| round_02 | 4247 | 85 | True | True |
| round_03 | 4877 | 68 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：HBB 检出 2 个 excavator 候选；VLM 在原图补检得到 2 个 container 候选，输出与坐标均被接受。题库参考集装箱位置对应本轮 o004 附近，未用参考结果选择或删除候选。局部图中 o002 覆盖相邻机械，实例边界比参考框更宽，中心距离仍需定位质量复核。该题提供的 GSD 保留在原题中；本轮只交付位置证据，没有生成米制答案。另见[机械与集装箱局部候选图](figures/q0066_detections_detail.png)。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0066_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The excavators are approximately 11.41 meters away from the container."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0066/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0066/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0066.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0066/transition/graph.json)


## q0190

**Question（原文）**

> What is the count of dark-colored versus light-colored vehicles in the parking area located at the bottom right quadrant of the image?

**中文翻译：**图像右下象限的停车区域内，深色车辆与浅色车辆各有多少辆？



![原图（1160×881）](inputs/images/q0190.png)

上游状态：**failed**；对象数：0；类别：`{}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle"], "conf": 0.2, "max_det": 300} | ValueError: requirements must be a nonempty list |
| 2 | hbb_detect | {"categories": ["vehicle"], "conf": 0.2, "max_det": 300} | observed |
| 3 | perceive | {"mode": "detect", "categories": ["vehicle"], "fallback_reason": "HBB valid call returned no detections for vehicle category"} | observed |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3492 | 64 | True | True |
| round_02 | 3667 | 77 | True | True |
| round_03 | 3912 | 72 | True | True |
| round_04 | 4146 | 72 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "vehicle", "searches": [{"observation_id": "obs_02", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：首轮输出 requirements=[]，虽然 JSON 正常且 grammar 终止，仍被需求校验拒绝并消耗一次机会。第二轮恢复 vehicle[bbox,color] 并调用 HBB，但为空检测；第三轮 VLM 补检也返回空列表，未取得任何车辆、更未执行颜色属性取证。原图右下可见停车车辆，参考为 5 深色、3 浅色，不能将空列表解释为没有车辆。最终 evidence_sufficient=false 的 finish 被既有执行器拒绝。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0190_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There are 5 dark-colored vehicles and 3 light-colored vehicles in the bottom right parking area."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0190/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0190/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0190.json)


## q0233

**Question（原文）**

> How many black cars (black small-vehicles) are located within a 10m radius of the roundabout?

**中文翻译：**环岛周围 10 米半径范围内有多少辆黑色小型车辆？



![原图（693×890）](inputs/images/q0233.png)

上游状态：**completed**；对象数：10；类别：`{"roundabout": 2, "vehicle": 8}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["roundabout", "car"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["vehicle"], "fallback_reason": "HBB detect with 'car' returned no detections; trying 'vehicle' category via self-perception"} | observed |
| 3 | perceive | {"mode": "attributes", "object_ids": ["o003", "o004", "o005", "o006", "o007", "o008", "o009", "o010"], "attributes": ["color"], "fallback_reason": "现有工具不提供颜色属性"} | observed |
| 4 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3333 | 72 | True | True |
| round_02 | 4189 | 107 | True | True |
| round_03 | 6371 | 120 | True | True |
| round_04 | 6710 | 92 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：交付 2 个 roundabout 候选和 8 个 vehicle 候选，8 辆车均完成颜色取证。但两个 roundabout 框分别覆盖外围环形道路和中心岛，目视对应同一个环岛的不同范围，不应当作两个独立环岛。颜色值混有 dark blue、dark、black、red、white，不能直接保证与题目 black 的分类一致。原题未给 GSD；参考轨迹却使用 0.132580884824 米/像素，并以扩展矩形区域计数，因此 10 米圆形范围的尺度与判定口径仍存在证据缺口。参考尺度未写入本轮输入、对象或图。程序完成仅说明已声明的 bbox/color 需求齐全，未证明原题计数正确。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0233_objects.png)

![实际属性取证裁剪（含失败尝试），显示当前入库属性](figures/thinkgeo_q0233_perception_crops_01.png)

题库参考（仅生成后核对，未传入模型）：`["There are 3 black small-vehicles located within a 10m radius of the roundabout."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0233/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0233/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0233.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0233/transition/graph.json)


## q0316

**Question（原文）**

> Given a ground sampling distance (GSD) of 0.1257 meters/pixel, determine the center-to-center distance (in meters, rounded to the nearest whole number) between the playground with blue slides and the nearest swimming pool.

**中文翻译：**给定地面采样距离（GSD）为 0.1257 米/像素，确定带有蓝色滑梯的游乐场与最近的游泳池之间的中心到中心距离，单位为米，并四舍五入到整数。



![原图（1160×881）](inputs/images/q0316.png)

上游状态：**failed**；对象数：2；类别：`{"swimming_pool": 2}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["playground", "swimming_pool"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["playground"], "fallback_reason": "HBB detect with playground category returned no detections"} | observed |
| 3 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3517 | 79 | True | True |
| round_02 | 4389 | 87 | True | True |
| round_03 | 4624 | 84 | True | True |
| round_04 | 4792 | 85 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "playground", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 取得两个大泳池，但未取得 playground；随后 VLM 对 playground 的补检也为空，距离参照对象缺失。原图左上可见蓝色滑梯游乐区域，空检测不能证明不存在。题库参考另列了一个小圆形泳池，本轮也未检出。第三轮在只用了两次有效取证时就宣称预算耗尽并尝试 evidence_sufficient=false 的 finish，被拒后消耗第三次机会，第四轮仍失败。需求只声明 bbox/center，没有取得蓝色滑梯的属性确认。题目 GSD 为 0.1257 米/像素，而参考算式使用 0.125；本轮未自动改动题意或尺度。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0316_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The center-to-center distance between the playground with blue slides and the nearest swimming pool is approximately 41 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0316/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0316/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0316.json)


## q0334

**Question（原文）**

> Out of all planes head towards east belong to same categories?

**中文翻译：**所有朝东的飞机是否都属于同一类别？

原题语法不完整；按询问所有朝东飞机是否属于同一类别翻译。模型输入保留原文，未作改写。

![原图（1280×659）](inputs/images/q0334.png)

上游状态：**completed**；对象数：7；类别：`{"airplane": 7}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**obb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["airplane"], "conf": 0.3} | observed |
| 2 | perceive | {"mode": "attributes", "object_ids": ["o001", "o002", "o003", "o004", "o005", "o006", "o007"], "attributes": ["fuselage_color"], "fallback_reason": "现有工具不提供机身颜色属性，问题涉及类别归属可能需要颜色区分"} | ValueError: Duplicate requirement category |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3219 | 75 | True | True |
| round_02 | 7402 | 162 | True | True |
| round_03 | 7650 | 68 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：OpenRSD 检出 7 架飞机，位置覆盖原图可见飞机，与参考总数一致。第二轮把 airplane 拆成两个重复类别需求，尝试新增 fuselage_color，先被需求归一化拒绝；没有实际执行属性视觉生成。第三轮恢复原有 bbox/axis 需求并 finish。最终只有统一的 airplane 类别和无向长轴，没有飞机细分类别、机头/机尾证据；机身颜色本身也不能证明商用/军用等类别。o003、o006 的 tool_axis_ambiguous=true，当前策略仍将其轴标为 valid。此前约定暂不处理的有向航向限制仍存在，不能把该题 completed 当作已解决“朝东且同类”。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0334_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There are two planes heading east with different areas (5476 and 3496), so they likely belong to different categories."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0334/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0334/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0334.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0334/transition/graph.json)


## 完整记录

- [结构化摘要](summary.json)、[简表](summary.csv)、[原生报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [中文翻译](translations.json)、[生成后参考核对](reference_review.json)、[人工复核](manual_review.json)。
- [配置](config.yaml)、[真实日志](inference_run_001.log)、[执行记录](execution_run_001.json)、[显存监控](gpu_monitor_run_001.json)。
- [源码与历史产物保护检查](preservation_checks.json)、[模型运行配置](run_001/runtime/runtime.json)。

五题均已运行。批处理退出码 1 表示其中有样本未完成，不是模型加载失败；未补测旧响应或替换失败题目。模型退出后本轮显存占用已释放，见 [启动前](gpu_before_run_001.json) 与 [结束后](gpu_after_run_001.json)。
