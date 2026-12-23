# ThinkGeo 随机十题：当前架构真实上游测试

**上游完成 5/10，生成 5 份 spatial_v2 图；全部主脑 JSON/grammar 正常结束的题数 10/10。**
本轮只运行真实 Qwen4 上游和既有 Python 构图，不调用下游模型。completed 表示已声明的取证需求通过程序检查，不等于题目答对。

## 抽样与固定设置

从当前 88 题中排除已测题号，在剩余 53 题中均匀无放回抽取 10 题，seed=3663506708459452795，没有按类别、难度或结果重抽。
见 [抽样依据及输入来源](selection.json)。模型输入仅含原始 question、原图、题号和尺寸；中文翻译、GT、参考工具轨迹只用于报告和生成后核对。
这 10 道题对应 10 幅不同原图。每题独立建立取证状态；本轮按题号抽样，不因共用图片而重抽，图像数与题目数分别记录。

![本轮原图总览](figures/selected_inputs_contact.png)

本轮保持当前上游、下游、提示词、工具阈值、实例关联和输出约束不变；不做离线测试、历史响应回放或全量评测，也不使用 GT 切片。
GPU3/6/0/1 承载 Qwen4 主干，GPU7/4 承载 n-gram 行分片，工具使用 GPU6。Planner 决策预览长边 1024，工具读取原图；上下文 16384 tokens，决策与感知输出上限各 1024，最多三次取证加一次只读判断。
新图使用 spatial_v2，答案协议沿用 spatial_answers_v2，共享校验实现保持原样。OBB 为 OpenRSD 缓存类别模式，长轴为无向属性。

## 小样本结果（n=10）

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 | JSON/grammar 正常结束 |
|---|---|---:|---|---|---|
| q0010 | failed | 0 | hbb_detect → perceive → finish → finish | False | True |
| q0080 | completed | 4 | hbb_detect → segment_objects → finish | True | True |
| q0081 | completed | 4 | hbb_detect → obb_detect → hbb_detect → finish | True | True |
| q0099 | failed | 10 | hbb_detect → perceive → finish → finish | False | True |
| q0129 | failed | 1 | hbb_detect → perceive → hbb_detect → finish | False | True |
| q0279 | completed | 3 | hbb_detect → perceive → finish | True | True |
| q0311 | failed | 2 | hbb_detect → perceive → finish → finish | False | True |
| q0328 | completed | 2 | hbb_detect → hbb_detect → segment_objects → finish | True | True |
| q0379 | completed | 1 | hbb_detect → finish | True | True |
| q0408 | failed | 6 | hbb_detect → segment_objects → finish → finish | False | True |

共取得 36 次真实主脑响应，其中 36 次正常结束且完成语法约束。该数字是响应格式统计，不是样本准确率。
该指标不等于全部字段和动作协议都通过。字段及证据语义继续由原生校验器判定；本轮无动作错误的题数为 3/10。
原生运行完整性校验：`{"passed": true, "errors": [], "cases": 10, "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}`。

各题失败原因、候选质量和原题证据覆盖情况见各题的人工复核小节；程序完成率不代表最终答案准确率。

## q0010

**Question（原文）**

> Could you identify the parking lot located south of the tennis courts and specify the directional orientation of its entrance using cardinal or intercardinal points (e.g., north, northwest, etc.)?

**中文翻译：**请识别位于网球场南侧的停车场，并用基本方位或复合方位（如北、西北等）说明其入口朝向。



![原图（1593×2734）](inputs/images/q0010.png)

上游状态：**failed**；对象数：0；类别：`{}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["tenniscourt", "parking_lot"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["tenniscourt", "parking_lot"], "fallback_reason": "HBB valid call returned no detections for both tenniscourt and parking_lot"} | observed |
| 3 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3680 | 80 | True | True |
| round_02 | 4037 | 106 | True | True |
| round_03 | 4377 | 95 | True | True |
| round_04 | 4583 | 101 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "parking_lot", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}, {"code": "category_evidence_missing", "category": "tenniscourt", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 与 VLM 对 tenniscourt、parking_lot 均为空，未取得候选。原始输入与题库指定文件 P1492.png 字节一致；目视却主要为机场停机坪和飞机，没有清楚看到题目中的网球场及停车场，疑似题图不一致，应先核对数据来源，不能只归为感知能力不足。需求也只声明两类 bbox，没有入口朝向属性。第三轮在两次实际取证后选择 evidence_sufficient=false 的 finish，被拒后耗尽机会，第四轮仍失败。历史参考停车场框未传入推理，未据此切换图片或补框。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0010_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The entrance of the parking lot located south of the tennis courts is oriented towards the east."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0010/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0010/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0010.json)


## q0080

**Question（原文）**

> Identify the largest baseball fields and describe the orientation (north-south or east-west) of the home plate on the field.

**中文翻译：**识别面积最大的棒球场，并说明场上本垒的朝向是南北向还是东西向。

largest 按场地面积最大翻译，原题的 home plate 方位含义保持原样，未改写为整个场地轴向。

![原图（1536×1280）](inputs/images/q0080.png)

上游状态：**completed**；对象数：4；类别：`{"baseballfield": 4}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → segment_objects → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["baseballfield"]} | observed |
| 2 | segment_objects | {"categories": ["baseballfield"]} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3930 | 65 | True | True |
| round_02 | 4790 | 91 | True | True |
| round_03 | 6185 | 92 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：执行 HBB → SAM3，得到 4 个 baseballfield 标签及真实面积，但目视 o003、o004 分别覆盖田径场内场和跑道整体，不是棒球场；其面积 125667、180113 像素远大于两个真实棒球场的 15223、22844 像素，按当前标签直接选最大会选错目标。需求只有 bbox/area_px2，没有本垒朝向证据。另有原题/参考口径差异：原题要求南北或东西向，参考却答西北；不能把这一差异直接视为模型方位计算错误。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0080_objects.png)



![本轮真实分割掩码叠加，白框标出对象范围](figures/thinkgeo_q0080_masks.png)

题库参考（仅生成后核对，未传入模型）：`["The home plate of the largest baseball diamond is oriented approximately northwest."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0080/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0080/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0080.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0080/transition/graph.json)


## q0081

**Question（原文）**

> Are all the planes of same length?

**中文翻译：**所有飞机的长度都相同吗？



![原图（985×769）](inputs/images/q0081.jpg)

上游状态：**completed**；对象数：4；类别：`{"airplane": 4}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → obb_detect → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["airplane"]} | ValueError: requirements must be a nonempty list |
| 2 | obb_detect | {"categories": ["airplane"], "conf": 0.3} | ValueError: Duplicate requirement category |
| 3 | hbb_detect | {"categories": ["airplane"]} | observed |
| 4 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3789 | 47 | True | True |
| round_02 | 3968 | 99 | True | True |
| round_03 | 4167 | 68 | True | True |
| round_04 | 5554 | 75 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：首轮空 requirements、第二轮重复 airplane 需求均被拒，第三轮 HBB 检出 4 架飞机，第四轮 finish；OBB 动作没有实际执行。四个位置与参考基本对应，最终只有 bbox，没有真实 OBB 轴或机身端点。参考本身以外接框尺寸给出 84/69/96/94 像素；本轮可提供外接框几何近似，但不能把它表述为精确机身长度。本轮没有下游长度比较答案。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0081_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The airplanes do not have the same length. Their lengths are 84, 69, 96, and 94 pixels respectively."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0081/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0081/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0081.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0081/transition/graph.json)


## q0099

**Question（原文）**

> Which category has the more count, soccerball-field or baseball diamond?

**中文翻译：**足球场和棒球场这两类中，哪一类的数量更多？



![原图（1628×1988）](inputs/images/q0099.png)

上游状态：**failed**；对象数：10；类别：`{"baseballfield": 10}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["soccerball-field", "baseballfield"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["soccerball_field"], "fallback_reason": "HBB detect for soccerball-field returned no detections; using self-perception to check for soccer fields"} | observed |
| 3 | finish | — | ValueError: finish rejected: [{'code': 'category_evidence_missing', 'category': 'soccerball_field', 'searches': [{'observation_id': 'obs_01', 'tool': 'hbb_detect', 'status': 'no_detections'}, {'observation_id': 'vlm_002', 'tool': 'vlm_perception', 'status': 'no_detections'}]}] |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3880 | 79 | True | True |
| round_02 | 7126 | 111 | True | True |
| round_03 | 7412 | 86 | True | True |
| round_04 | 7678 | 108 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "soccerball_field", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 检出 10 个棒球场，soccerball_field 在 HBB 与 VLM 补检中均为空。第三轮尝试证据充分的 finish 被程序按缺类拒绝，第四轮证据不足仍失败。参考轨迹实际有 1 个足球场框和 11 个棒球场框，因此本例不能将足球空检测解释为零，棒球场召回也比参考少一个。该题也暴露计数任务中空检测与可靠缺席证据的区分问题，但本次直接阻塞是参考足球场没有被取证。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0099_objects.png)



题库参考（仅生成后核对，未传入模型）：`["baseball diamond"]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0099/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0099/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0099.json)


## q0129

**Question（原文）**

> How many red cars are within 20 meters of the roundabout?

**中文翻译：**环岛周围 20 米范围内有多少辆红色汽车？

原题没有给出 GSD；翻译及模型输入不额外补充尺度。

![原图（1178×1232）](inputs/images/q0129.png)

上游状态：**failed**；对象数：1；类别：`{"roundabout": 1}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["car", "roundabout"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["car"], "fallback_reason": "HBB有效调用未检出car类别，需要用自身视觉能力补检"} | observed |
| 3 | hbb_detect | {"categories": ["vehicle"], "conf": 0.1, "max_det": 300} | ValueError: HBB categories must belong to declared requirements |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 4046 | 78 | True | True |
| round_02 | 4639 | 102 | True | True |
| round_03 | 4918 | 107 | True | True |
| round_04 | 5143 | 96 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "car", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 仅检出环岛，未检出 car；VLM 补检 car 仍为空，未执行颜色取证。第三轮改用 vehicle、conf=0.1，但未在需求中声明 vehicle，且粗类不能代替 car 细类，被执行器拒绝；这次请求没有实际送入 HBB。最终没有汽车或颜色证据。另原题未给 GSD，不能偷偷用参考尺度完成 20 米范围判断。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0129_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There is 1 red car within 20 meters of the roundabout."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0129/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0129/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0129.json)


## q0279

**Question（原文）**

> What is the distance between the domestic garbage and the waterbody (75,387) in the image, using 1 meter per pixel (GSD)?

**中文翻译：**采用每像素 1 米的地面采样距离（GSD），图中生活垃圾与水体参考点 (75,387) 之间的距离是多少？



![原图（1024×1024）](inputs/images/q0279.jpg)

上游状态：**completed**；对象数：3；类别：`{"domestic_garbage": 2, "waterbody": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["domestic garbage", "waterbody"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["domestic garbage", "waterbody"], "fallback_reason": "HBB valid call returned no detections for both domestic garbage and waterbody"} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 4098 | 76 | True | True |
| round_02 | 4453 | 100 | True | True |
| round_03 | 5291 | 78 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：HBB 对两类均为空，VLM 补检获得 2 个 domestic_garbage 候选及 1 个 waterbody 框。o001 与参考垃圾位置相近；额外的 o002 可能带来目标选择歧义，需要目视核实其类别。题目已给水体参考点 (75,387)，后续应使用这个坐标，不能直接以整条水体框的中心替代。按本轮 o001 外接框中心到该点做生成后诊断约 50.54 米，接近参考 49.5 米；o002 对应约 480.05 米。未把参考位置用于候选筛选，也未调用下游作答。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0279_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The distance between the domestic garbage and the waterbody is approximately 49.5 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0279/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0279/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0279.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0279/transition/graph.json)


## q0311

**Question（原文）**

> Is any of the basketball court occupied?

**中文翻译：**是否有篮球场正在被使用？



![原图（726×590）](inputs/images/q0311.jpg)

上游状态：**failed**；对象数：2；类别：`{"basketballcourt": 2}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["basketballcourt", "person"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["person"], "fallback_reason": "HBB有效调用未检出person，需用自身视觉能力补检"} | observed |
| 3 | finish | — | ValueError: finish rejected: [{'code': 'category_evidence_missing', 'category': 'person', 'searches': [{'observation_id': 'obs_01', 'tool': 'hbb_detect', 'status': 'no_detections'}, {'observation_id': 'vlm_002', 'tool': 'vlm_perception', 'status': 'no_detections'}]}] |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3454 | 77 | True | True |
| round_02 | 4334 | 97 | True | True |
| round_03 | 4609 | 72 | True | True |
| round_04 | 4861 | 96 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "person", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 检出 2 个篮球场，位置与参考对应；同时把 person 声明为必须类别。HBB 与 VLM 对 person 均为空，第三轮即使声明 evidence_sufficient=true，也因缺 person 被拒。参考为两场均无人使用；更合适的证据应是对每个球场取 occupied/empty 等可见状态，而不是要求无人场景必须出现 person。空检测本身也不能直接证明无人，当前没有实际执行场地占用状态属性取证。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0311_objects.png)



题库参考（仅生成后核对，未传入模型）：`["No, none of the basketball courts are occupied."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0311/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0311/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0311.json)


## q0328

**Question（原文）**

> Identify and detect the two large circular storage tanks, measure their diameters using the GSD, assuming 0.6m/px

**中文翻译：**识别并检测两个大型圆形储罐，假设 GSD 为 0.6 米/像素，测量它们的直径。



![原图（600×600）](inputs/images/q0328.png)

上游状态：**completed**；对象数：2；类别：`{"storagetank": 2}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → hbb_detect → segment_objects → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["storagetank"]} | ValueError: Duplicate requirement category |
| 2 | hbb_detect | {"categories": ["storagetank"]} | observed |
| 3 | segment_objects | {"categories": ["storagetank"]} | observed |
| 4 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3424 | 94 | True | True |
| round_02 | 3616 | 68 | True | True |
| round_03 | 4544 | 83 | True | True |
| round_04 | 4947 | 79 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：首轮把同一个 storagetank 类别重复声明，被拒；随后 HBB 检出两个储罐、SAM3 得到两个独立掩码，最终只读 finish 通过。位置与参考两罐对应。以真实 mask 外接框横向宽度作生成后直径诊断为 83.4、81.6 米，参考使用其检测框横向宽度得到 85.2、84.0 米；以等面积圆换算又约为 80.32、78.39 米，说明直径口径与边界会影响结果，不能混用。原生图仍保留像素框和真实掩码，没有将诊断数值回填为模型答案。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0328_objects.png)



![本轮真实分割掩码叠加，白框标出对象范围](figures/thinkgeo_q0328_masks.png)

题库参考（仅生成后核对，未传入模型）：`["The diameters of the two storage tanks are approximately 84.0 meters and 85.2 meters respectively."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0328/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0328/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0328.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0328/transition/graph.json)


## q0379

**Question（原文）**

> Estimate the straight-line distance between the domestic garbage region and the main road reference point (717, 642), assuming a ground sampling distance (GSD) of 0.5 meters per pixel.

**中文翻译：**假设地面采样距离（GSD）为 0.5 米/像素，估算生活垃圾区域与主路参考点 (717,642) 之间的直线距离。



![原图（1024×1024）](inputs/images/q0379.jpg)

上游状态：**completed**；对象数：1；类别：`{"domestic_garbage": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["domestic garbage"]} | observed |
| 2 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 4103 | 63 | True | True |
| round_02 | 4607 | 63 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：一次 HBB 得到垃圾区域并 finish，位置接近参考，但本轮框下边界到 y=637.78，参考到 y=589，范围偏大使中心下移。以本轮框中心到题给参考点 (717,642)、GSD=0.5 做生成后核对约 109.31 米，参考为 117.3 米。该差异对应定位范围/中心差异，未通过修改尺度或参考点来校准。本轮没有下游距离答案。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0379_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The estimated distance from the domestic garbage to the main road reference point is approximately 117.3 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0379/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0379/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0379.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0379/transition/graph.json)


## q0408

**Question（原文）**

> Determine the length of the longest pier in meters rounded to a whole number, assuming all piers are aligned parallel to the x-axis. Use a ground sampling distance (GSD) of 0.1347 meters per pixel.

**中文翻译：**假设所有码头都平行于 x 轴，采用 0.1347 米/像素的地面采样距离，确定最长码头的长度（米），并四舍五入到整数。



![原图（885×1115）](inputs/images/q0408.png)

上游状态：**failed**；对象数：6；类别：`{"pier": 6}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → segment_objects → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["pier"]} | observed |
| 2 | segment_objects | {"categories": ["pier"]} | observed |
| 3 | finish | — | ValueError: finish rejected: [{'code': 'attribute_missing', 'object_id': 'o001', 'attribute': 'area_px2', 'status': 'unknown'}, {'code': 'attribute_missing', 'object_id': 'o001', 'attribute': 'mask', 'status': 'unknown'}] |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3884 | 65 | True | True |
| round_02 | 5156 | 85 | True | True |
| round_03 | 6918 | 109 | True | True |
| round_04 | 7197 | 117 | True | True |

程序仍缺的证据：`[{"code": "attribute_missing", "object_id": "o001", "attribute": "area_px2", "status": "unknown"}, {"code": "attribute_missing", "object_id": "o001", "attribute": "mask", "status": "unknown"}]`。

语义与目视复核：HBB 初检 3 框，其中 2 框指向同一长码头；SAM3 实际返回 5 个码头掩码。现有同类一对一 IoU 关联只给重复 HBB 框之一绑定了掩码，另一个 o001 保留且 mask/area_px2 未知，最终得到 6 个候选并阻塞 finish，不能说五个真实码头都未分割。原题假定码头沿 x 轴，横向跨度本可作为长度证据，但 Planner 预先承诺全部候选的 mask/area，之后不能删需求规避失败。掩码还可能覆盖岸上连接段，长度终点需明确；只用已分割最大横向跨度作诊断约 68.56 米，参考约 67 米，不是本轮下游答案。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0408_objects.png)



![本轮真实分割掩码叠加，白框标出对象范围](figures/thinkgeo_q0408_masks.png)

题库参考（仅生成后核对，未传入模型）：`["The length of the longest pier is approximately 67 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0408/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0408/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0408.json)


## 完整记录

- [结构化摘要](summary.json)、[简表](summary.csv)、[原生报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [中文翻译](translations.json)、[生成后参考核对](reference_review.json)、[人工复核](manual_review.json)、[生成后测量诊断](measurement_diagnostics.json)。
- [配置](config.yaml)、[真实日志](inference_run_001.log)、[执行记录](execution_run_001.json)、[显存监控](gpu_monitor_run_001.json)。
- [源码与历史产物保护检查](preservation_checks.json)、[模型运行配置](run_001/runtime/runtime.json)。

十题均已运行。本轮批处理退出码为 1；逐题完成状态和运行完整性分别列出；未补测旧响应或替换失败题目。模型退出后本轮显存占用已释放，见 [启动前](gpu_before_run_001.json) 与 [结束后](gpu_after_run_001.json)。
