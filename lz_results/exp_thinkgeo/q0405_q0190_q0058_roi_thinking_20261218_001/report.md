# ThinkGeo 上游复盘｜3 题 ZoomIn 自主选区复测

**3/3 题主动放大并成功构图，三次选区均完整覆盖参考区域。** q0190 在首轮就放大了右下停车场。q0405 在全图未检出飞机后放大了甲板。q0058 在已有 5 个车辆候选的情况下，仍主动放大住宅车道复查。三题的后续检测都实际使用了切片。本轮只运行上游，未进入下游。以下分类按本轮证据复核，不代表端到端答题准确率。

- **定位错误（1）**　[q0405 选区包含飞机，旋转框却覆盖了大片甲板](#q0405)
- **计数有差异（1）**　[q0190 找齐 8 辆清晰车辆，底边另有 1 个深色候选](#q0190)
- **证据不足（1）**　[q0058 定位到 3 辆参考车，未取得车型](#q0058)

**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。点击列名可查看原始决策记录。三题均未追加属性。q0405 和 q0058 第 4 轮均达到 4,096 个 token 上限，未生成有效决策，表中标为「未输出」。逐轮输入和思考 token 见各题折叠表。

**看图说明**　每题左侧为原图，右侧为动作结果，点击可放大。点击轮次可查看单轮图，点击表中「切片」可查看工具实际接收的无标注图。青框标出 ZoomIn 选区。q0405 的绿框为飞机参考框，黄框为 OBB 候选，白色虚线为无向长轴。另两题只标车辆候选，橙框为 HBB 检测结果，框号 05 对应对象 `o005`。q0190 的结果图展示放大后的停车场，粉框标出底边候选。

三题均取自 2026-12-18 的 Qwen4-35B-A3B [本轮复测](run_001/report.json)，共发起 14 次决策请求。**[项目校验](run_001/validation.json)未通过**，唯一报错为[下游文件检查](run_001/downstream_integrity.json)失败。运行期间共享工作区的下游源码、提示词和部分共用文件发生变化。各题的预算、原始观测与图转换校验均未报告其他错误。

<details>
<summary>运行配置、评分口径与原始记录</summary>

本轮输入为原图和原题，未向模型提供参考答案、参考框或预选切片。通过[提示词](planner_roi.txt)引导规划器检查小目标和漏检风险，未新增区域评估字段。仅规划器开启 `thinking=true`，推理强度为 `high`。原图决策预览长边上限为 1,024 像素，上下文上限为 24,576 个 token，单轮决策上限为 4,096 个 token，自主感知上限为 1,024 个 token。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。

每题最多 3 次取证、2 次独立放大和 1 次只读结束判断，不能连续放大。ZoomIn 始终从原图裁剪，按比例缩放，长边最多 1,024 像素，放大倍率不超过 4 倍。放大后规划器同时看到原图和最新切片。检测框映射回原图，属性识别按对象编号从原图裁剪。选区坐标依次为原图上的左、上、右、下边界，单位为像素。

选区覆盖率为参考框落在切片内的面积比例。q0405 和 q0058 按题库参考框逐个匹配，交并比（IoU）阈值为 0.5。q0190 用题库停车区域检查选区，另用[人工标记的 8 辆清晰车辆](../q0066_q0190_q0233_q0316_q0334/q0190_bottom_right_crop_001/manual_inventory.json)检查定位，近似框匹配阈值为 0.3，底边局部候选单列。所有匹配均为一对一。提示词、ZoomIn 和思考模式同时启用，本次无法分离各项改动的独立贡献。

沿用 `spatial_v2` 图协议与 `spatial_answers_v2` 答案协议。三张图的修订均为 `multi_measurement_center_v1`。8 个发生变化的受监控文件在启动时均与基线提交 `9698c87` 一致，见[文件及哈希](workspace_changes.json)。整体验收进程退出码为 1。

[原题与图片路径](inputs/inputs.jsonl) · [q0405 原图哈希](run_001/samples/thinkgeo_q0405/upstream/request.json) · [q0190 原图哈希](run_001/samples/thinkgeo_q0190/upstream/request.json) · [q0058 原图哈希](run_001/samples/thinkgeo_q0058/upstream/request.json) · [实验配置](config.yaml) · [运行配置](run_001/config.json) · [模型运行环境](run_001/runtime/runtime.json) · [源码哈希](run_001/source_sha256.json) · [上游状态](run_001/report.json) · [本轮空间图](run_001/graph.jsonl) · [逐题复核](run_001_review.json) · [执行日志](inference_001.log)

</details>

## q0405

**原题**　Identify the aircraft located on the flight deck and determine its heading direction in degrees relative to north.

**中文**　找出飞行甲板上的飞机，并确定其相对正北方向的航向角，单位为度。

<a href="inputs/images/q0405.png"><img src="inputs/images/q0405.png" alt="q0405 原图" width="33%"></a> <a href="action_views/q0405.png"><img src="action_views/q0405.png" alt="q0405 甲板选区、飞机参考框及明显偏大的旋转框" width="65%"></a>

- **参考答案**　飞机相对正北的航向角为 120°。
- **实际结果（定位错误）**　已构图。放大区域完整覆盖了飞机，但唯一候选框与参考框的 IoU 仅为 **0.0108**，未能可靠定位飞机。未进入下游。

**错误原因概述**

**选区找对了，局部 OBB 却把大片甲板框成了飞机。** 第 3 轮唯一候选的置信度为 0.1006，刚超过 0.10 的阈值。第 4 轮思考超限，最后一次取证机会用完。第 5 轮规划器接受了该候选。图中 31.37° 是这个误检框的无向长轴角，既不能代表飞机长轴，也不能区分机头与机尾。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0405/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0405_r1.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg` | 规划器判断甲板上的飞机较小。全图检测阈值为 0.15，[未检出飞机](run_001/samples/thinkgeo_q0405/upstream/round_01/observation.json)。 |
| [第 2 轮](action_views/q0405_r2.png) | `zoom_in` | `airplane` → `axis_orientation_deg`, `bbox` | 选取前部甲板 `[212, 65, 1019, 528]`，将 807×463 像素的区域放大为 [1,024×587 切片](run_001/samples/thinkgeo_q0405/upstream/round_02/zoom.png)。飞机参考框覆盖率为 100%。 |
| [第 3 轮](action_views/q0405_r3.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg` | 在切片上把阈值降至 0.10，得到 [01 号候选](run_001/samples/thinkgeo_q0405/upstream/round_03/observation.json)。映射回原图的框宽约 746 像素，参考框宽 76 像素。 |
| 第 4 轮 | 决策截断 | 未输出 | 思考达到输出上限，[未能提交动作](run_001/samples/thinkgeo_q0405/upstream/round_04/audit.json)，消耗最后一次取证机会。 |
| 第 5 轮 | `finish` | `airplane` → `axis_orientation_deg`, `bbox` | 只读判断确认已声明的框与长轴角均有来源，接受唯一候选并[构图](run_001/samples/thinkgeo_q0405/transition/graph.json)。 |

<details>
<summary>查看 01 号候选与飞机参考框的差异</summary>

| 对象 | 原图像素框 | 本轮证据 |
|---|---|---|
| 01 号候选 | `[273, 65, 1019, 528]` | [切片原始 OBB](run_001/samples/thinkgeo_q0405/upstream/round_03/raw_tool_observation.json) · [映射后的测量](run_001/samples/thinkgeo_q0405/upstream/round_03/observation.json) |
| 参考飞机 | `[459, 236, 535, 285]` | [定位复核](run_001_review.json) · [框与长轴对照](action_views/q0405_r3.png) |

</details>


<details>
<summary>逐轮查看图像输入、思考 token 与决策记录</summary>

| 轮次 | 规划器输入 | 思考 token | 记录 |
|---|---|---:|---|
| 第 1 轮 | 原图 | 432 | [决策记录](run_001/samples/thinkgeo_q0405/upstream/round_01/audit.json) |
| 第 2 轮 | 原图 | 985 | [决策记录](run_001/samples/thinkgeo_q0405/upstream/round_02/audit.json) |
| 第 3 轮 | 原图与切片 | 222 | [决策记录](run_001/samples/thinkgeo_q0405/upstream/round_03/audit.json) |
| 第 4 轮 | 原图与切片 | 4,096 | [生成截断](run_001/samples/thinkgeo_q0405/upstream/round_04/audit.json) |
| 第 5 轮 | 原图与切片 | 479 | [决策记录](run_001/samples/thinkgeo_q0405/upstream/round_05/audit.json) |

</details>

## q0190

**原题**　What is the count of dark-colored versus light-colored vehicles in the parking area located at the bottom right quadrant of the image?

**中文**　图像右下象限的停车区域里，深色车辆和浅色车辆各有多少辆？

<a href="inputs/images/q0190.png"><img src="inputs/images/q0190.png" alt="q0190 原图" width="33%"></a> <a href="action_views/q0190.png"><img src="action_views/q0190.png" alt="q0190 放大后的 9 个车辆候选及颜色，09 号位于图像底边" width="65%"></a>

- **参考答案**　深色车辆 5 辆，浅色车辆 3 辆。
- **实际结果（计数有差异）**　已构图。9 个车辆候选均取得颜色。按全部候选归组为 **6 深、3 浅**。仅统计与 8 辆清晰车辆匹配的候选，得到 **5 深、3 浅**，与参考一致。未进入下游。

**错误原因概述**

**多出的 1 个深色候选来自图像底边。** 第 2 轮 HBB 检出的 [09 号候选](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o009/crop.png)在原图只露出约 7 像素高，第 3 轮将其识别为深蓝色。现有证据无法确认该局部目标是否应单独计数。图中保留了全部 9 个候选，两种计数仅用于复核。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0190/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0190_r1.png) | `zoom_in` | `vehicle` → `bbox`, `color` | 首轮直接选取右下停车区 `[580, 687, 952, 881]`。将 372×194 像素的区域放大为 [1,024×534 切片](run_001/samples/thinkgeo_q0190/upstream/round_01/zoom.png)，停车区参考框覆盖率为 100%。 |
| [第 2 轮](action_views/q0190_r2.png) | `hbb_detect` | `vehicle` → `bbox`, `color` | [局部检测](run_001/samples/thinkgeo_q0190/upstream/round_02/observation.json)得到 9 个车辆候选。8 辆清晰车辆全部匹配，IoU 为 0.658 至 0.874。另检出储罐和网球场候选各 1 个。 |
| [第 3 轮](action_views/q0190_r3.png) | `perceive`（属性识别） | `vehicle` → `bbox`, `color` | 按原图坐标逐车取色，[9 条记录均通过校验](run_001/samples/thinkgeo_q0190/upstream/round_03/audit.json)。白色 3 个、黑色 1 个、深蓝色 4 个、深色 1 个。 |
| 第 4 轮 | `finish` | `vehicle` → `bbox`, `color` | 规划器确认已声明的车辆位置和颜色齐全，正常结束并[构图](run_001/samples/thinkgeo_q0190/transition/graph.json)。 |

<details>
<summary>逐车查看裁剪图、颜色识别与定位复核</summary>

| 车辆 | 车身颜色 | 清晰车辆匹配 IoU | 本轮证据 |
|---|---|---:|---|
| 03 | 白色 | 0.763 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o003/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o003/generation/response.json) |
| 04 | 白色 | 0.839 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o004/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o004/generation/response.json) |
| 05 | 白色 | 0.874 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o005/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o005/generation/response.json) |
| 06 | 黑色 | 0.850 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o006/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o006/generation/response.json) |
| 07 | 深蓝色 | 0.799 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o007/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o007/generation/response.json) |
| 08 | 深蓝色 | 0.765 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o008/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o008/generation/response.json) |
| 09 | 深蓝色 | **底边局部候选** | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o009/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o009/generation/response.json) |
| 10 | 深色 | 0.658 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o010/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o010/generation/response.json) |
| 11 | 深蓝色 | 0.759 | [裁剪图](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o011/crop.png) · [原始响应](run_001/samples/thinkgeo_q0190/upstream/round_03/perception/o011/generation/response.json) |

</details>


<details>
<summary>逐轮查看图像输入、思考 token 与决策记录</summary>

| 轮次 | 规划器输入 | 思考 token | 记录 |
|---|---|---:|---|
| 第 1 轮 | 原图 | 1,677 | [决策记录](run_001/samples/thinkgeo_q0190/upstream/round_01/audit.json) |
| 第 2 轮 | 原图与切片 | 27 | [决策记录](run_001/samples/thinkgeo_q0190/upstream/round_02/audit.json) |
| 第 3 轮 | 原图与切片 | 147 | [决策记录](run_001/samples/thinkgeo_q0190/upstream/round_03/audit.json) |
| 第 4 轮 | 原图与切片 | 1,452 | [决策记录](run_001/samples/thinkgeo_q0190/upstream/round_04/audit.json) |

</details>

## q0058

**原题**　Identify every parked vehicle, classify each as sedan, SUV, or truck using detected regions.

**中文**　找出每一辆停放的车辆，并根据检测区域将其分别归为轿车、SUV 或卡车。

<a href="inputs/images/q0058.png"><img src="inputs/images/q0058.png" alt="q0058 原图" width="33%"></a> <a href="action_views/q0058.png"><img src="action_views/q0058.png" alt="q0058 住宅车道选区与 6 个车辆候选，05、06、07 号匹配参考车" width="65%"></a>

- **参考答案**　1 辆轿车、2 辆 SUV。
- **实际结果（证据不足）**　已构图。05、06、07 号候选分别匹配 3 辆参考车，另有 3 个候选未匹配。全图检测已找齐参考车，放大复查没有增加匹配数。未取得逐车车型。未进入下游。

**错误原因概述**

**规划器只要求车辆框，当前车辆归并策略也不区分轿车、SUV 和卡车。** 第 3 轮局部复查后共保留 6 个车辆候选，其中 09、21 号均靠近右下边缘。第 4 轮思考超限，未提交新动作。第 5 轮只读判断依据车辆框结束，仍无法交付逐车分类。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0058/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0058_r1.png) | `hbb_detect` | `vehicle` → `bbox` | 全图检测阈值为 0.15。[5 个车辆候选](run_001/samples/thinkgeo_q0058/upstream/round_01/observation.json)已覆盖 3 辆参考车，另检出 3 个篮球场候选和 1 个房屋候选。 |
| [第 2 轮](action_views/q0058_r2.png) | `zoom_in` | `vehicle` → `bbox` | 规划器考虑到车道上的小目标可能漏检，选取 `[150, 12, 600, 600]`，覆盖原图面积的 73.5%。[784×1,024 切片](run_001/samples/thinkgeo_q0058/upstream/round_02/zoom.png)完整包含 3 个参考框。 |
| [第 3 轮](action_views/q0058_r3.png) | `hbb_detect` | `vehicle` → `bbox` | 阈值降至 0.12，[局部检测](run_001/samples/thinkgeo_q0058/upstream/round_03/observation.json)得到 6 个车辆和 12 个房屋候选。与全图结果合并后保留 6 个车辆候选，仍匹配 3 辆参考车。 |
| 第 4 轮 | 决策截断 | 未输出 | 思考达到输出上限，[未能提交动作](run_001/samples/thinkgeo_q0058/upstream/round_04/audit.json)，消耗最后一次取证机会。 |
| 第 5 轮 | `finish` | `vehicle` → `bbox` | 只读判断确认车辆框需求已满足，按 `vehicle` 粗类[构图](run_001/samples/thinkgeo_q0058/transition/graph.json)，没有轿车、SUV 或卡车的分类记录。 |

<details>
<summary>逐车对照全图检测、局部复查和最终匹配</summary>

| 车辆 | 全图初检框 | 局部复查框（映射回原图） | 与参考车匹配的 IoU |
|---|---|---|---:|
| 05 | `[224, 75, 242, 95]` | `[224, 75, 242, 95]` | 0.654 |
| 06 | `[244, 55, 259, 71]` | `[244, 55, 259, 72]` | 0.580 |
| 07 | `[281, 262, 295, 278]` | `[282, 262, 295, 278]` | 0.657 |
| 08 | `[307, 49, 320, 63]` | `[307, 49, 321, 62]` | 未匹配 |
| 09 | `[586, 516, 600, 539]` | `[586, 515, 600, 532]` | 未匹配 |
| 21 | 未检出 | `[594, 519, 600, 541]` | 未匹配 |

坐标四舍五入到原图整数像素，IoU 用未取整的坐标计算。未匹配表示未与题库的 3 个参考框配对。可对照[全图检测](run_001/samples/thinkgeo_q0058/upstream/round_01/observation.json)、[切片原始检测](run_001/samples/thinkgeo_q0058/upstream/round_03/raw_tool_observation.json)与[合并后对象](run_001/samples/thinkgeo_q0058/upstream/extraction_results.json)。

</details>


<details>
<summary>逐轮查看图像输入、思考 token 与决策记录</summary>

| 轮次 | 规划器输入 | 思考 token | 记录 |
|---|---|---:|---|
| 第 1 轮 | 原图 | 706 | [决策记录](run_001/samples/thinkgeo_q0058/upstream/round_01/audit.json) |
| 第 2 轮 | 原图 | 2,643 | [决策记录](run_001/samples/thinkgeo_q0058/upstream/round_02/audit.json) |
| 第 3 轮 | 原图与切片 | 433 | [决策记录](run_001/samples/thinkgeo_q0058/upstream/round_03/audit.json) |
| 第 4 轮 | 原图与切片 | 4,096 | [生成截断](run_001/samples/thinkgeo_q0058/upstream/round_04/audit.json) |
| 第 5 轮 | 原图与切片 | 289 | [决策记录](run_001/samples/thinkgeo_q0058/upstream/round_05/audit.json) |

</details>
