# ThinkGeo 随机五题上游测试

抽样时间：2026-12-12T23:32:07.310157+08:00。从与 vis 对齐的 92 道题中先排除此前已测题，剩余 83 道，再无放回随机抽取五道；种子为 `3850931012333087342`，完整候选池与抽取顺序见 selection.json。抽样后未更换题目。

当前批次：2/5 上游完成，3/5 未完成。完成表示声明的取证需求及来源检查通过，不等价于需求规划、检测召回或最终答案正确。下游模型调用数为 0。

沿用 configs/react_extraction.yaml、GPU3/6/2/7、同一 Qwen4 Transformers BF16 实例及既有 HBB/OBB/SAM3 工具。源码、提示词、运行配置及默认阈值未人工修改；具体调用参数由 Planner 按现有协议选择并保存。失败结果保留部分证据，不补造图或强制成功。

首次加载在未开始任何题目前收到 SIGTERM（退出码 143），记录保留于 run_001；相同抽样、输入和配置在 run_002 重新执行。工具提交次数按原生计数器展示，参数被 Registry 拒绝的提交也可能计入，不能等同于成功的工具模型推理次数。每题成功保存的工具观测数另见 summary.json。

## 任务证据审查

本批 **2/5 completed、3/5 failed 是上游控制器状态，不是问答正确率**。两道 completed 也存在题目所需证据的缺口；本轮没有运行下游、补造属性或改写原生结果。

| 题号 | 原生状态 | 实际交付与问题 |
|---|---|---|
| q0051 | completed | 检出两座桥，但只交付 bbox，没有车道数。Planner 认为可在框内检查道路标线，但文本图没有桥面像素或车道数属性，尚不能交给下游直接回答。 |
| q0193 | failed | 首轮 OBB 的 categories 参数非法；剩余机会用于 HBB 和 SAM3，得到两架飞机及 1472、1548 px² 的真实面积，仍缺 axis_orientation_deg。即使有无向长轴，也不能直接视为从机尾指向机头的 360° 北向航向。 |
| q0297 | failed | HBB 只检出 4 个建筑。VLM 两次都看到垃圾候选且正常结束，但每个 detection 多了 visual_evidence 字段，严格校验拒绝整次观测；没有垃圾候选入库。两次视觉请求未带入此前的规范化错误，输出 token 完全相同，重复失败。 |
| q0420 | failed | 首轮 OBB 参数非法，第二轮修正后保留 26 个对象：3 艘船、19 个储罐、4 个港口候选。ship 的声明需求已齐全，但第 3/4 轮输入分别为 18372/18488 tokens，已超过 16384 上下文上限，无法让主脑继续判断 finish。 |
| q0432 | completed | 交付 7 个车辆框与有效无向长轴。轴线无法区分西北与东南；没有车头/车尾或运动证据。7 是候选数，不能作为“向西北行驶车辆数”的答案。 |

q0193、q0297 最终 finish 均为 evidence_sufficient=false，未提供新事实。通用失败文案提到“不能提供新事实”，实际分支是证据不足。q0420 的 context_limit 则发生在决策生成之前，不能解释为模型输出了坏 JSON；该题程序 missing_evidence=[]，失败原因是后续上下文无法送入模型。

q0297 的视觉输出为 250/1024 tokens（两次均 complete=true），本次不是输出预算截断。该题若将 centroid 理解为像素形状质心，当前 bbox 中点也不能等同于真实质心；是否沿用基准参考中的框中心定义应另行明确。本轮未替换问题定义或计算答案。

q0420 的方向判断需要区分无向轴与有向航向。不同有效轴向可支持“并非同向”的否定判断；平行轴本身不能证明船首朝向相同。本轮没有生成下游答案。

完整轨迹、原始响应及精确计数见 task_coverage_review.json。全部五题仍使用同一批固定抽样、源码和配置；没有按运行结果换题，也没有在本轮调整工具参数默认值、上下文上限或预算。

| 题号 | 中文题意 | 上游状态 | 保留候选 | 取证机会 | 主脑决策请求 | 视觉生成 | 工具提交 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| q0051 | 判断图中所有桥梁各自的车道数量。 | completed | 2 | 1 | 2 | 0 | 1 |
| q0193 | 检测跑道上最大的飞机，并估计其相对于正北方向的尾部至机头朝向角，单位为度。 | failed | 2 | 3 | 4 | 0 | 3 |
| q0297 | 检测图中的生活垃圾及距其最近的建筑物，并按 0.5 米/像素估计两者质心之间的距离。 | failed | 4 | 3 | 4 | 2 | 1 |
| q0420 | 检测水中的所有船只，判断它们相对于图像北向是否朝向相同。 | failed | 26 | 3 | 4 | 0 | 2 |
| q0432 | 图中有多少辆汽车正向西北方向行驶？ | completed | 7 | 2 | 3 | 0 | 2 |

主脑决策请求次数包含被上下文上限拒绝、未进入生成的请求；真实后端生成次数另见 `backend_generation_requests`。工具提交次数也包含参数校验拒绝的提交；成功保存的工具观测另见 `successful_tool_observations`。

![运行汇总](figures/summary.png)

独立校验覆盖预算、原始观测与图像/裁剪来源、内在测量、声明需求完成及确定性 spatial_v2 转换；失败样本的合法失败轨迹也属于校验范围。此项校验不代表问答准确率。

## q0051

**原问题：** Determine the number of lanes for all bridges in the image.

**中文翻译：** 判断图中所有桥梁各自的车道数量。

![完整原图](inputs/images/q0051.jpg)

**实际轨迹：** hbb_detect → finish

**声明的取证需求：**

```json
[
  {
    "category": "bridge",
    "attributes": [
      "bbox"
    ]
  }
]
```

状态：`completed`；类别计数：`{"bridge": 2}`；构图：True。

| 轮次 | 动作 | 实际结果 | Planner 理由 |
|---|---|---|---|
| 1 | hbb_detect | observed | Need to detect all bridges in the image to count their lanes. |
| 2 | finish | finish accepted | HBB detected two bridges with bboxes. The question asks for lane counts which can be determined by visually inspecting the road markings within the bridge bboxes. No additional attributes like mask or color are needed for lane counting. |

![全部已规范化候选](figures/thinkgeo_q0051_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
Both bridges in the image have 2 lanes each.
```

原始记录：`run_002/samples/thinkgeo_q0051/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0193

**原问题：** Detect the largest plane on the runway, and estimate the orientation (tail-to-nose heading in degrees relative to the north).

**中文翻译：** 检测跑道上最大的飞机，并估计其相对于正北方向的尾部至机头朝向角，单位为度。

![完整原图](inputs/images/q0193.jpg)

**实际轨迹：** obb_detect（拒绝/异常） → hbb_detect → segment_objects → finish（拒绝/异常）

**声明的取证需求：**

```json
[
  {
    "category": "airplane",
    "attributes": [
      "area_px2",
      "axis_orientation_deg",
      "bbox"
    ]
  }
]
```

状态：`failed`；类别计数：`{"airplane": 2}`；构图：False。

| 轮次 | 动作 | 实际结果 | Planner 理由 |
|---|---|---|---|
| 1 | obb_detect（拒绝/异常） | ValueError: Unsupported arguments for obb_detect: ['categories'] | Need to detect all airplanes to find the largest one and measure its orientation. OBB provides axis_orientation_deg and bbox for area estimation. |
| 2 | hbb_detect | observed | Need to detect all airplanes first. HBB provides bbox for area estimation and is required before SAM3 segmentation for area_px2. |
| 3 | segment_objects | observed | Need mask and area_px2 for both detected airplanes to determine the largest one. SAM3 is now available since HBB has already detected airplanes. |
| 4 | finish（拒绝/异常） | ValueError: finish must only declare evidence sufficiency, not supply new facts | Budget exhausted (read_only=true). Area evidence obtained for both airplanes (o001: 1472 px², o002: 1548 px²), but axis_orientation_deg remains unknown for both due to OBB call failure in round 1. Cannot acquire orientation evidence. |

**失败记录：** ValueError: finish must only declare evidence sufficiency, not supply new facts

**缺失证据：**

```json
[
  {
    "code": "attribute_missing",
    "object_id": "o001",
    "attribute": "axis_orientation_deg",
    "status": "unknown"
  },
  {
    "code": "attribute_missing",
    "object_id": "o002",
    "attribute": "axis_orientation_deg",
    "status": "unknown"
  }
]
```

![全部已规范化候选](figures/thinkgeo_q0193_objects.png)

![真实掩码事后放大](figures/thinkgeo_q0193_mask_zooms.png)

**参考答案（仅推理结束后离线查看）：**

```text
The largest airplane on the runway has an orientation of approximately 45 degrees clockwise from the north (tail-to-nose heading).
```

原始记录：`run_002/samples/thinkgeo_q0193/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0297

**原问题：** Detect the domestic garbage and the nearest building structure in the image, and estimate the centroid-to-centroid distance between them assuming a GSD of 0.5 meters per pixel.

**中文翻译：** 检测图中的生活垃圾及距其最近的建筑物，并按 0.5 米/像素估计两者质心之间的距离。

![完整原图](inputs/images/q0297.jpg)

**实际轨迹：** hbb_detect → perceive:detect（拒绝/异常） → perceive:detect（拒绝/异常） → finish（拒绝/异常）

**声明的取证需求：**

```json
[
  {
    "category": "building_structure",
    "attributes": [
      "bbox"
    ]
  },
  {
    "category": "domestic_garbage",
    "attributes": [
      "bbox"
    ]
  }
]
```

状态：`failed`；类别计数：`{"building_structure": 4}`；构图：False。

| 轮次 | 动作 | 实际结果 | Planner 理由 |
|---|---|---|---|
| 1 | hbb_detect | observed | Need to detect domestic garbage and building structure candidates to find the nearest pair and calculate distance. |
| 2 | perceive:detect（拒绝/异常） | ValueError: VLM detection contains forbidden fields | HBB对domestic_garbage返回no_detections，需要用自身视觉检测能力补充检出该类别候选 |
| 3 | perceive:detect（拒绝/异常） | ValueError: VLM detection contains forbidden fields | HBB未检出domestic garbage，round 2因错误消耗，用自身视觉检测能力补检该类别 |
| 4 | finish（拒绝/异常） | ValueError: finish must only declare evidence sufficiency, not supply new facts | Budget exhausted (read_only=true). HBB detected 4 building_structure candidates but returned no_detections for domestic_garbage. Two subsequent self-perception detect attempts for domestic_garbage failed with errors, consuming all budget. No domestic_garbage candidates were successfully obtained. Cannot compute centroid-to-centroid distance without both object categories. |

**失败记录：** ValueError: finish must only declare evidence sufficiency, not supply new facts

**缺失证据：**

```json
[
  {
    "code": "category_evidence_missing",
    "category": "domestic_garbage",
    "searches": [
      {
        "observation_id": "obs_01",
        "tool": "hbb_detect",
        "status": "no_detections"
      }
    ]
  }
]
```

![全部已规范化候选](figures/thinkgeo_q0297_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
The estimated distance between the domestic garbage and the nearby building is approximately 141.65 meters based on centroid positions.
```

原始记录：`run_002/samples/thinkgeo_q0297/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0420

**原问题：** Detect all vessels in the water, are they on same direction with respect to the north side?

**中文翻译：** 检测水中的所有船只，判断它们相对于图像北向是否朝向相同。

![完整原图](inputs/images/q0420.jpg)

**实际轨迹：** obb_detect（拒绝/异常） → obb_detect → context_limit（拒绝/异常） → context_limit（拒绝/异常）

**声明的取证需求：**

```json
[
  {
    "category": "ship",
    "attributes": [
      "axis_orientation_deg",
      "bbox"
    ]
  }
]
```

状态：`failed`；类别计数：`{"harbor": 4, "ship": 3, "storagetank": 19}`；构图：False。

| 轮次 | 动作 | 实际结果 | Planner 理由 |
|---|---|---|---|
| 1 | obb_detect（拒绝/异常） | ValueError: Unsupported arguments for obb_detect: ['categories'] | Question asks about vessel direction relative to north. Need to detect all ships and obtain their axis orientation to determine heading. |
| 2 | obb_detect | observed | Previous OBB call failed due to invalid argument 'categories'. Retrying with no arguments to detect ships and obtain axis_orientation_deg. |
| 3 | context_limit（拒绝/异常） | ValueError: Full multimodal context exceeds budget; candidates were not truncated |  |
| 4 | context_limit（拒绝/异常） | ValueError: Full multimodal context exceeds budget; candidates were not truncated |  |

**失败记录：** ValueError: Full multimodal context exceeds budget; candidates were not truncated

![全部已规范化候选](figures/thinkgeo_q0420_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
No, the detected ships are oriented at 90 , 180, and 150 relative to the north, so they are not aligned in the same direction.
```

原始记录：`run_002/samples/thinkgeo_q0420/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0432

**原问题：** How many cars are moving northwest in the image?

**中文翻译：** 图中有多少辆汽车正向西北方向行驶？

![完整原图](inputs/images/q0432.png)

**实际轨迹：** obb_detect（拒绝/异常） → obb_detect → finish

**声明的取证需求：**

```json
[
  {
    "category": "vehicle",
    "attributes": [
      "axis_orientation_deg",
      "bbox"
    ]
  }
]
```

状态：`completed`；类别计数：`{"vehicle": 7}`；构图：True。

| 轮次 | 动作 | 实际结果 | Planner 理由 |
|---|---|---|---|
| 1 | obb_detect（拒绝/异常） | ValueError: Unsupported arguments for obb_detect: ['categories'] | Need to detect vehicles and obtain their axis orientation to determine movement direction (northwest). |
| 2 | obb_detect | observed | Previous call failed due to invalid argument 'categories'. Calling obb_detect with no arguments to detect vehicles and obtain their axis_orientation_deg, which is required to determine movement direction. |
| 3 | finish | finish accepted | All 7 vehicle candidates have been detected with valid axis_orientation_deg and bbox from obb_detect. No missing evidence. Downstream can determine which vehicles are moving northwest based on orientation angles. |

![全部已规范化候选](figures/thinkgeo_q0432_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
There are 3 cars moving northwest in the image.
```

原始记录：`run_002/samples/thinkgeo_q0432/upstream/`；只有 completed 样本有 `transition/graph.json`。

## 文件与解释范围

- `selection.json`：随机种子、全部候选题号、抽样顺序、问题和图片哈希。
- `inputs/`：仅含公开 question、图像和 ID 的推理输入；`provenance/ThinkGeoBench.snapshot.json` 为不进入模型的标注归档。
- `run_002/`、`inference_run_002.log`：原始运行配置、请求/响应、工具观测、裁剪、完整轨迹、结果和失败记录。
- `summary.json`、`independent_validation.json`、`objects.csv`：机器可读汇总、来源与预算校验、全部对象属性。
- `figures/`：每题完整候选图及适用的掩码/属性裁剪；不只展示正确候选。
- `offline_reference.json`：推理结束后读出的参考信息，不用于规划或格式修正。

本轮只运行上游及独立过渡层，未进行下游作答。问题是否得到充分且准确的取证，需要结合真实图像、声明需求及工具能力另行审查；程序不能独立保证 MLLM 没有遗漏某个必要属性。


[结构化任务证据审查](task_coverage_review.json) · [独立校验](independent_validation.json) · [运行命令与两次启动记录](run_command.json)
