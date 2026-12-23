# ThinkGeo 随机十题：当前架构真实上游测试

**上游完成 7/10，生成 7 份 spatial_v2 图；全部主脑 JSON/grammar 正常结束的题数 10/10。**
本轮只运行真实 Qwen4 上游和既有 Python 构图，不调用下游模型。completed 表示已声明的取证需求通过程序检查，不等于题目答对。

## 抽样与固定设置

从当前 92 题中排除已测题号，在剩余 65 题中均匀无放回抽取 10 题，seed=5670207140520644046，没有按类别、难度或结果重抽。
见 [抽样依据及输入来源](selection.json)。模型输入仅含原始 question、原图、题号和尺寸；中文翻译、GT、参考工具轨迹只用于报告和生成后核对。
这 10 道题对应 10 幅不同原图。每题独立建立取证状态；本轮按题号抽样，不因共用图片而重抽，图像数与题目数分别记录。

![本轮原图总览](figures/selected_inputs_contact.png)

本轮保持当前上游、下游、提示词、工具阈值、实例关联和输出约束不变；不做离线测试、历史响应回放或全量评测，也不使用 GT 切片。
GPU3/6/0/1 承载 Qwen4 主干，GPU7/4 承载 n-gram 行分片，工具使用 GPU6。Planner 决策预览长边 1024，工具读取原图；上下文 16384 tokens，决策与感知输出上限各 1024，最多三次取证加一次只读判断。
新图使用 spatial_v2，答案协议沿用 spatial_answers_v2，共享校验实现保持原样。OBB 为 OpenRSD 缓存类别模式，长轴为无向属性。

## 小样本结果（n=10）

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 | JSON/grammar 正常结束 |
|---|---|---:|---|---|---|
| q0017 | failed | 14 | hbb_detect → perceive → finish → finish | False | True |
| q0027 | completed | 2 | hbb_detect → finish | True | True |
| q0056 | completed | 3 | hbb_detect → perceive → finish | True | True |
| q0058 | completed | 1 | hbb_detect → finish | True | True |
| q0163 | completed | 1 | hbb_detect → segment_objects → finish | True | True |
| q0202 | failed | 0 | hbb_detect → hbb_detect → hbb_detect → finish | False | True |
| q0285 | failed | 0 | hbb_detect → perceive → finish → finish | False | True |
| q0312 | completed | 1 | hbb_detect → perceive → finish | True | True |
| q0409 | completed | 3 | hbb_detect → hbb_detect → hbb_detect → finish | True | True |
| q0413 | completed | 2 | hbb_detect → hbb_detect → hbb_detect → finish | True | True |

共取得 33 次真实主脑响应，其中 33 次正常结束且完成语法约束。该数字是响应格式统计，不是样本准确率。
该指标不等于全部字段和动作协议都通过。字段及证据语义继续由原生校验器判定；本轮无动作错误的题数为 6/10。
原生运行完整性校验：`{"passed": true, "errors": [], "cases": 10, "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}`。

各题失败原因、候选质量和原题证据覆盖情况见各题的人工复核小节；程序完成率不代表最终答案准确率。

## q0017

**Question（原文）**

> Count empty versus occupied parking slots in the image.

**中文翻译：**统计图像中空闲停车位和已占用停车位各有多少个。



![原图（600×600）](inputs/images/q0017.png)

上游状态：**failed**；对象数：14；类别：`{"vehicle": 14}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle", "parking_slot"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["parking_slot"], "fallback_reason": "HBB有效调用未检出parking_slot类别，需要自身视觉能力补检停车位"} | observed |
| 3 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3095 | 74 | True | True |
| round_02 | 7510 | 89 | True | True |
| round_03 | 7777 | 90 | True | True |
| round_04 | 7981 | 92 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "parking_slot", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 检出 14 辆车，与参考中的 14 个已占用车位数量相符，但 parking_slot 在 HBB 和 VLM 补检中均为空，没有取得空车位几何，不能统计参考中的 27 个空位。第三轮在两次实际取证后就选择 evidence_sufficient=false 的 finish，拒绝后消耗第三次机会；第四轮仍不足而失败。结束错误文案提及“不能提供新事实”，实际轨迹没有补写事实，直接原因是证据不足的 finish 不被当前执行器接受。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0017_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There are 14 occupied parking slots and 27 empty parking slots in the image."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0017/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0017/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0017.json)


## q0027

**Question（原文）**

> Check if the garbage is dumped within an eco-sensitive agricultural zone (with a 50m buffer), assuming 0.5m GSD. If yes, then it is restricted for dumping.

**中文翻译：**假设地面采样距离（GSD）为 0.5 米/像素，检查垃圾是否倾倒在生态敏感农业区域及其 50 米缓冲区内；如果是，则该处禁止倾倒。



![原图（1024×1024）](inputs/images/q0027.jpg)

上游状态：**completed**；对象数：2；类别：`{"agricultural_zone": 1, "garbage": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["garbage", "agricultural_zone"]} | observed |
| 2 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3784 | 80 | True | True |
| round_02 | 4624 | 87 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：程序只声明 garbage 与 agricultural_zone 的 bbox，HBB 返回两类完全相同的框 [4.49,154.66,411.97,797.33]。可视化显示该框覆盖左侧大水塘；参考垃圾位于另一处 [586,649,699,719]，本轮垃圾定位明显不符。两类共用同一框还会产生虚假的零中心距离。没有农田边界掩码或实际缓冲区证据，completed 不能证明垃圾位于农业敏感区或其 50 米缓冲范围内。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0027_objects.png)



题库参考（仅生成后核对，未传入模型）：`["Yes, the garbage is within 50 meters of an agricultural zone. Dumping in this area is restricted."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0027/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0027/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0027.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0027/transition/graph.json)


## q0056

**Question（原文）**

> what's the distance between the orange excavators using gsd 0.8?

**中文翻译：**采用 GSD＝0.8，橙色挖掘机之间的距离是多少？

原文只写 gsd 0.8，未显式写单位；翻译保留该信息，不向模型补充单位。

![原图（1372×941）](inputs/images/q0056.png)

上游状态：**completed**；对象数：3；类别：`{"excavator": 3}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["excavator"]} | observed |
| 2 | perceive | {"mode": "attributes", "object_ids": ["o001", "o002", "o003"], "attributes": ["color"], "fallback_reason": "HBB does not provide color attribute"} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3444 | 61 | True | True |
| round_02 | 4625 | 90 | True | True |
| round_03 | 4889 | 55 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：交付 3 个挖掘机候选并逐个识别颜色，结果为 yellow、orange、red；参考轨迹列出 5 个候选，其中右侧两台均标为 orange。本轮少检了参考中的两台黄色机械，且将右侧一台参考橙色目标标为 red。严格按 orange 筛选只剩一个对象，不能直接形成题目要求的“两台橙色挖掘机”距离。右侧机械的颜色命名与参考存在差异，不能据程序完成认定目标筛选正确。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0056_objects.png)

![实际属性取证裁剪（含失败尝试），显示当前入库属性](figures/thinkgeo_q0056_perception_crops_01.png)

题库参考（仅生成后核对，未传入模型）：`["The distance between the two orange excavators is approximately 116 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0056/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0056/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0056.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0056/transition/graph.json)


## q0058

**Question（原文）**

> Identify every parked vehicle, classify each as sedan, SUV, or truck using detected regions.

**中文翻译：**识别每一辆停放的车辆，并利用检测区域将其分别分类为轿车、SUV 或卡车。



![原图（600×600）](inputs/images/q0058.png)

上游状态：**completed**；对象数：1；类别：`{"vehicle": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle"]} | observed |
| 2 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3099 | 50 | True | True |
| round_02 | 3571 | 53 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：只声明 vehicle[bbox]，没有要求或取得 sedan/SUV/truck 细分类别证据。HBB 仅检出图像右下边缘的 1 个局部车辆候选；参考中三辆主要车辆位于住宅车道，均未被这些输出框覆盖。Planner 在第一次检测后直接 finish，没有识别明显召回不足，也没有执行区域属性分类。此例同时暴露漏检和任务需求规划遗漏。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0058_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The vehicle types identified are: Sedan, SUV, and SUV."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0058/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0058/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0058.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0058/transition/graph.json)


## q0163

**Question（原文）**

> Segment a single vehicle in the image and a ground sampling distance of 0.1403 m/pixel, compute its real-world area in square meters (from pixel count) and then solve for its average width in meters assuming its length is twice its width.

**中文翻译：**分割图像中的一辆车。给定地面采样距离为 0.1403 米/像素，根据像素数计算其实际面积（平方米），然后假设车长是车宽的两倍，求其平均宽度（米）。



![原图（1164×1327）](inputs/images/q0163.png)

上游状态：**completed**；对象数：1；类别：`{"vehicle": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → segment_objects → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle"]} | observed |
| 2 | segment_objects | {"categories": ["vehicle"]} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3672 | 68 | True | True |
| round_02 | 4227 | 70 | True | True |
| round_03 | 4537 | 70 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：真实执行 HBB → SAM3 → finish，交付 1 个车辆对象、原始二值掩码及实测面积 669 像素；掩码和来源通过共享校验。从局部可视化看掩码覆盖建筑旁车辆。参考像素数为 409，本轮比参考高约 63.6%；没有参考逐像素掩码，不能仅凭面积差判断具体边界错误或同一实例是否完全一致。以题目 GSD=0.1403 米/像素作生成后诊断换算，面积约 13.1687 平方米、按长=2宽得到宽约 2.5660 米，与参考约 8.0508 平方米、2.0063 米存在差异。这不是下游模型结果。见[掩码局部图](figures/thinkgeo_q0163_mask_detail.png)、[原图掩码叠加](figures/thinkgeo_q0163_mask_overlay.png)及[测量核对](q0163_measurement_diagnostic.json)。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0163_objects.png)



题库参考（仅生成后核对，未传入模型）：`[" Real-world area ≈ **8.0508 m sq**.\n Average width ≈ **2.0063 m**."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0163/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0163/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0163.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0163/transition/graph.json)


## q0202

**Question（原文）**

> How many cars are within 20 meters of the truck (gsd = 0.3)?

**中文翻译：**卡车周围 20 米范围内有多少辆汽车？GSD＝0.3。

原文只写 gsd=0.3，未显式写单位；模型输入保留原文。

![原图（1280×685）](inputs/images/q0202.png)

上游状态：**failed**；对象数：0；类别：`{}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → hbb_detect → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["car", "truck"]} | ValueError: Duplicate requirement category |
| 2 | hbb_detect | {"categories": ["car", "truck"]} | ValueError: Duplicate requirement category |
| 3 | hbb_detect | {"categories": ["car", "truck"]} | ValueError: Duplicate requirement category |
| 4 | finish | — | ValueError: requirements must be a nonempty list |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3284 | 69 | True | True |
| round_02 | 3464 | 74 | True | True |
| round_03 | 3647 | 74 | True | True |
| round_04 | 3830 | 67 | True | True |

程序仍缺的证据：`[{"code": "requirements_missing"}, {"code": "valid_observation_missing"}]`。

语义与目视复核：三轮均分别声明 car 与 truck，现有规范化层把两者合并为同一 vehicle 类别，normalize_requirements 因重复类别拒绝整个决策。三次取证机会全耗在需求校验，没有实际调用 HBB，最终 requirements 仍为空，第四轮 finish 再因空需求失败。主要阻塞在类别归一化及 Planner 未修正冲突，不是检测模型没有看见卡车或汽车，也不是 JSON 解析失败。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0202_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There is one car within 20 meters of the truck."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0202/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0202/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0202.json)


## q0285

**Question（原文）**

> Calculate the centroid-based distance between the construction waste region and the main road reference point (442, 352), assuming a ground sampling distance (GSD) of 0.5 meters per pixel.

**中文翻译：**假设地面采样距离为 0.5 米/像素，计算建筑废弃物区域的质心与主路参考点 (442,352) 之间的距离。



![原图（1024×1024）](inputs/images/q0285.jpg)

上游状态：**failed**；对象数：0；类别：`{}`；构图通过：False；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["construction waste region"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["construction waste region"], "fallback_reason": "HBB valid call for construction waste region returned no detections"} | observed |
| 3 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |
| 4 | finish | — | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3784 | 64 | True | True |
| round_02 | 4044 | 80 | True | True |
| round_03 | 4308 | 65 | True | True |
| round_04 | 4493 | 73 | True | True |

程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "construction_waste_region", "searches": [{"observation_id": "obs_01", "tool": "hbb_detect", "status": "no_detections"}, {"observation_id": "vlm_002", "tool": "vlm_perception", "status": "no_detections"}]}]`。

语义与目视复核：HBB 对 construction waste region 空检测，随后 VLM 补检仍为空，未取得建筑废弃物区域。第三、四轮 evidence_sufficient=false 的 finish 均被拒。题目给了主路参考点 (442,352)，但本轮没有形成可用于距离测量的废弃物质心。另一个潜在需求问题是只声明 bbox/center，真正的区域质心不一定等于 bbox 中心；若后续取得候选，仍需确认所用质心定义。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0285_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The estimated distance from the construction waste to the main road reference point is approximately 85.19 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0285/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0285/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0285.json)


## q0312

**Question（原文）**

> In this aerial image, how many beach-volleyball (sand) courts are visible?

**中文翻译：**这幅航拍图中可以看到多少个沙滩排球场（沙地球场）？



![原图（969×801）](inputs/images/q0312.png)

上游状态：**completed**；对象数：1；类别：`{"beach_volleyball_court": 1}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → perceive → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["beach-volleyball court"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["beach_volleyball_court"], "fallback_reason": "HBB有效调用未检出沙滩排球场地，使用自身视觉能力补检"} | observed |
| 3 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3488 | 58 | True | True |
| round_02 | 3747 | 90 | True | True |
| round_03 | 4161 | 64 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：HBB 未检出沙滩排球场，VLM 补检后仅交付整块沙地区域的一个框 [509.69,0,823.65,165.01]，并将其类别命名为 beach_volleyball_court。框位置覆盖参考沙地区域，但参考在区域内计数为 3 个球场。本轮没有取得每个球场的独立实例或内部边界，把承载多个场地的区域当成一个场地，属于对象粒度错误，不能直接用节点数回答 3 个球场。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0312_objects.png)



题库参考（仅生成后核对，未传入模型）：`["There are 3 beach-volleyball courts visible in the image."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0312/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0312/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0312.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0312/transition/graph.json)


## q0409

**Question（原文）**

> What is the distance between the cars traveling on the southbound road, using GSD 0.3?

**中文翻译：**采用 GSD＝0.3，南行道路上行驶的汽车之间的距离是多少？

原文只写 GSD 0.3，未显式写单位；模型输入保留原文。

![原图（1280×659）](inputs/images/q0409.png)

上游状态：**completed**；对象数：3；类别：`{"vehicle": 3}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → hbb_detect → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["car"]} | observed |
| 2 | hbb_detect | {"categories": ["vehicle"]} | observed |
| 3 | hbb_detect | {"categories": ["vehicle"], "conf": 0.05} | observed |
| 4 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3252 | 68 | True | True |
| round_02 | 3507 | 67 | True | True |
| round_03 | 3742 | 89 | True | True |
| round_04 | 4780 | 69 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：通过 car、vehicle、低阈值 vehicle 三次 HBB 请求最终保留 3 辆车，位置与参考三个车辆框对应。但需求只有 bbox/center，没有逐车南行/北行属性，也没有南行道路区域；参考中只有两辆是南行目标。因此交付图虽具备位置和像素距离，仍缺少选择正确车辆对的证据，不能认为已回答 141 米。第三次调用使用 conf=0.05，是 Planner 本轮选择的参数，实验没有改动默认阈值。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0409_objects.png)



题库参考（仅生成后核对，未传入模型）：`["The distance between the two southbound cars is approximately 141 meters."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0409/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0409/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0409.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0409/transition/graph.json)


## q0413

**Question（原文）**

> Is there any small-vehicle going towards northbound?

**中文翻译：**是否有小型车辆朝北行驶？



![原图（948×934）](inputs/images/q0413.png)

上游状态：**completed**；对象数：2；类别：`{"vehicle": 2}`；构图通过：True；所有主脑 JSON/grammar 正常结束：True。
实际轨迹：**hbb_detect → hbb_detect → hbb_detect → finish**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle"]} | ValueError: requirements must be a nonempty list |
| 2 | hbb_detect | {"categories": ["vehicle"]} | ValueError: requirements must be a nonempty list |
| 3 | hbb_detect | {"categories": ["vehicle"]} | observed |
| 4 | finish | — | finish 接受 |

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
| round_01 | 3600 | 47 | True | True |
| round_02 | 3779 | 47 | True | True |
| round_03 | 3958 | 57 | True | True |
| round_04 | 4735 | 66 | True | True |

程序仍缺的证据：`[]`。

语义与目视复核：前两轮 requirements=[] 被拒并消耗机会，第三轮才声明 vehicle[bbox] 并成功 HBB 检出 2 辆车，第四轮 finish。参考有 5 个小型车辆框，本轮仅覆盖主路右侧两辆，没有取得其余环岛车辆，也没有取得任何逐车有向朝向或行驶证据。空 requirements 的内容问题在语法约束下仍会发生；最终 bbox 需求齐全不能证明“无车朝北”的否定结论。

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓](figures/thinkgeo_q0413_objects.png)



题库参考（仅生成后核对，未传入模型）：`["No, there is no small-vehicle going towards northbound."]`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态](run_001/samples/thinkgeo_q0413/upstream/status.json) · [完整轨迹](run_001/samples/thinkgeo_q0413/upstream/trace.json) · [对象与属性](objects/thinkgeo_q0413.json) · [spatial_v2 图](run_001/samples/thinkgeo_q0413/transition/graph.json)


## 完整记录

- [结构化摘要](summary.json)、[简表](summary.csv)、[原生报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [中文翻译](translations.json)、[生成后参考核对](reference_review.json)、[人工复核](manual_review.json)。
- [配置](config.yaml)、[真实日志](inference_run_001.log)、[执行记录](execution_run_001.json)、[显存监控](gpu_monitor_run_001.json)。
- [源码与历史产物保护检查](preservation_checks.json)、[模型运行配置](run_001/runtime/runtime.json)。

十题均已运行。批处理退出码 1 表示其中有样本未完成，不是模型加载失败；未补测旧响应或替换失败题目。模型退出后本轮显存占用已释放，见 [启动前](gpu_before_run_001.json) 与 [结束后](gpu_after_run_001.json)。
