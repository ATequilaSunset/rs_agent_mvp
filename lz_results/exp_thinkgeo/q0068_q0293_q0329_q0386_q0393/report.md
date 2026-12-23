# ThinkGeo 随机五题上游测试

抽样时间：2026-12-12T20:35:20.044056+08:00。从清理后且与 vis 对齐的 92 道题中无放回随机抽取；种子为 `16283651958896678073`，完整候选池与抽取顺序见 selection.json。抽样后未更换题目。

当前批次：3/5 上游完成，2/5 未完成。完成表示声明的取证需求及来源检查通过，不等价于需求规划、检测召回或最终答案正确。下游模型调用数为 0。

沿用 configs/react_extraction.yaml、GPU3/6/2/7、同一 Qwen4 Transformers BF16 实例及既有 HBB/OBB/SAM3 工具。源码、提示词、运行配置及默认阈值未人工修改；具体调用参数由 Planner 按现有协议选择并保存。失败结果保留部分证据，不补造图或强制成功。

<!-- task-review-start -->
## 任务证据审查：不能把 completed 当作答对

| 题目 | 程序状态 | 事后审查 |
| --- | --- | --- |
| q0068 | completed | 获得 5 架飞机的 bbox、真实 mask 和像素面积。尚未显式测量翼尖端点/翼展；不能直接视为已正式回答翼展。 |
| q0293 | completed | 获得 6 架飞机，与参考总数一致；但没有跑道几何/对象证据，无法从交付图直接验证“同一跑道”。这是需求规划遗漏的风险。 |
| q0329 | failed | 首次 HBB 空检测；视觉补检在 384 token 上限处截断；Planner 最后自行改用 vehicle/car、conf=0.1 重试，仅得 1 个候选，明确判断道路车辆证据不全。 |
| q0386 | completed | 获得 2 架飞机和像素距离。首轮 JSON 多了一个右花括号被拒，消耗一次机会，后续恢复。另有题目/参考单位冲突，见下文。 |
| q0393 | failed | 检出 1 个泳池；SAM3 框绑定未通过，随后颜色取证因未声明该属性被拒。掩码与面积仍未知，且没有有效形状取证。 |

q0329、q0393 的最后一次判断都为 `finish` 且 `evidence_sufficient=false`。当前通用错误文案提到“不能提供新事实”，但两次结束决策均未提供新事实；实际被拒原因是未声明证据充分。q0329 虽然程序 `missing_evidence=[]`，MLLM 仍根据原图判断检测召回明显不足，最终没有强制成功。两次错误与不足均保留原始轨迹。

q0393 的第二轮把 `above-ground swimming pool` 原始文本传给分割框绑定，HBB 实际类别为规范化的 `above_ground_swimming_pool`，因此先被拒绝绑定；同时 SAM3 的已配置词表确实不含该类别。第三轮要求 `color`，但需求中只有 bbox/mask/area，因此在调用模型前就被拒绝；颜色也不能替代形状。该题没有有效的属性视觉生成请求，不能据此断言 Qwen4 自身不能识别椭圆。

### 离线数值诊断（不是下游作答）

- q0068：顶部大飞机候选为 o003，mask 外接框横向宽度 334 像素。在机翼近似水平这一假设下，横向跨度约为 46.93 米，数值接近参考 47 米。当前图未交付可验证的机翼方向或翼尖端点，此计算只说明 bbox 代理在该样本上接近参考，不能证明完整翼展测量正确；可视化中的掩码边缘也应独立评估。
- q0386：交付图的中心距离为 226.612391 像素。原题写的是 **0.6 px/meter（像素/米）**，按字面应除以 0.6，得到约 **377.69 米**；参考却使用乘以 0.6 的算式，按本次框会得到约 **135.97 米**，接近参考 137 米。这是题目单位与参考算式的冲突，不应直接作为上游定位错误。原问题、翻译和参考均原样保存，未自动修正。

原始状态仍为 3 completed、2 failed；本审查没有重写结果、补充模型请求或以参考答案反向修改需求。详见 `task_coverage_review.json`。

<!-- task-review-end -->

| 题号 | 中文题意 | 上游状态 | 保留候选 | 取证机会 | 主脑生成 | 视觉生成 | 工具调用 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| q0068 | 确定图像顶部那架大飞机的翼展，以米为单位并四舍五入到最近的整数。地面采样距离为 0.1405 米/像素。 | completed | 5 | 2 | 3 | 0 | 2 |
| q0293 | 检测跑道上的飞机，并判断它们是否位于同一条跑道上。 | completed | 6 | 1 | 2 | 0 | 1 |
| q0329 | 图中当前道路上有多少辆汽车？ | failed | 1 | 3 | 4 | 1 | 2 |
| q0386 | 定位场景中的飞机并估计它们之间的距离。题目给定 GSD 为 0.6 像素/米。 | completed | 2 | 2 | 3 | 0 | 1 |
| q0393 | 检测所有地上式游泳池，并推断它们的形状：矩形、椭圆形或圆形。 | failed | 1 | 3 | 4 | 0 | 1 |

![运行汇总](figures/summary.png)

独立校验覆盖预算、原始观测与图像/裁剪来源、内在测量、声明需求完成及确定性 spatial_v2 转换；失败样本的合法失败轨迹也属于校验范围。此项校验不代表问答准确率。

## q0068

**原问题：** Determine the wingspan of the large airplane located at the top of the image, in meters, rounded to the nearest integer. Use a ground sampling distance (GSD) of 0.1405 meters per pixel.

**中文翻译：** 确定图像顶部那架大飞机的翼展，以米为单位并四舍五入到最近的整数。地面采样距离为 0.1405 米/像素。

![完整原图](inputs/images/q0068.png)

**实际轨迹：** hbb_detect → segment_objects → finish

**声明的取证需求：**

```json
[
  {
    "category": "airplane",
    "attributes": [
      "area_px2",
      "bbox",
      "mask"
    ]
  }
]
```

状态：`completed`；类别计数：`{"airplane": 5}`；构图：True。

![全部已规范化候选](figures/thinkgeo_q0068_objects.png)

![真实掩码事后放大](figures/thinkgeo_q0068_mask_zooms.png)

**参考答案（仅推理结束后离线查看）：**

```text
The wingspan of the large airplane located at the top of the image is approximately 47 meters.
```

原始记录：`run_001/samples/thinkgeo_q0068/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0293

**原问题：** Detect the planes on the runway, and are they on the same runway?

**中文翻译：** 检测跑道上的飞机，并判断它们是否位于同一条跑道上。

![完整原图](inputs/images/q0293.png)

**实际轨迹：** hbb_detect → finish

**声明的取证需求：**

```json
[
  {
    "category": "airplane",
    "attributes": [
      "bbox"
    ]
  }
]
```

状态：`completed`；类别计数：`{"airplane": 6}`；构图：True。

![全部已规范化候选](figures/thinkgeo_q0293_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
There are 6 planes in total, and 2 of them are on the same runway.
```

原始记录：`run_001/samples/thinkgeo_q0293/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0329

**原问题：** How many cars are currently on the road in this image?

**中文翻译：** 图中当前道路上有多少辆汽车？

![完整原图](inputs/images/q0329.png)

**实际轨迹：** hbb_detect → perceive:detect（拒绝/异常） → hbb_detect → finish（拒绝/异常）

**声明的取证需求：**

```json
[
  {
    "category": "vehicle",
    "attributes": [
      "bbox"
    ]
  }
]
```

状态：`failed`；类别计数：`{"vehicle": 1}`；构图：False。

**失败记录：** ValueError: finish must only declare evidence sufficiency, not supply new facts

![全部已规范化候选](figures/thinkgeo_q0329_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
There are 2 cars currently on the road in this image.
```

原始记录：`run_001/samples/thinkgeo_q0329/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0386

**原问题：** Locate and estimate the distance between aircrafts in the scene. Assuming GSD 0.6px/meter

**中文翻译：** 定位场景中的飞机并估计它们之间的距离。题目给定 GSD 为 0.6 像素/米。

![完整原图](inputs/images/q0386.png)

**实际轨迹：** invalid_output（拒绝/异常） → hbb_detect → finish

**声明的取证需求：**

```json
[
  {
    "category": "airplane",
    "attributes": [
      "bbox",
      "center"
    ]
  }
]
```

状态：`completed`；类别计数：`{"airplane": 2}`；构图：True。

![全部已规范化候选](figures/thinkgeo_q0386_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
The estimated distance between the two aircrafts is approximately 137 meters.
```

原始记录：`run_001/samples/thinkgeo_q0386/upstream/`；只有 completed 样本有 `transition/graph.json`。

## q0393

**原问题：** Detect every above-ground swimming pool, infer its shape (rectangular, oval, or circular).

**中文翻译：** 检测所有地上式游泳池，并推断它们的形状：矩形、椭圆形或圆形。

![完整原图](inputs/images/q0393.png)

**实际轨迹：** hbb_detect → segment_objects（拒绝/异常） → perceive:attributes（拒绝/异常） → finish（拒绝/异常）

**声明的取证需求：**

```json
[
  {
    "category": "above_ground_swimming_pool",
    "attributes": [
      "area_px2",
      "bbox",
      "mask"
    ]
  }
]
```

状态：`failed`；类别计数：`{"above_ground_swimming_pool": 1}`；构图：False。

**失败记录：** ValueError: finish must only declare evidence sufficiency, not supply new facts

**缺失证据：**

```json
[
  {
    "code": "attribute_missing",
    "object_id": "o001",
    "attribute": "area_px2",
    "status": "unknown"
  },
  {
    "code": "attribute_missing",
    "object_id": "o001",
    "attribute": "mask",
    "status": "unknown"
  }
]
```

![全部已规范化候选](figures/thinkgeo_q0393_objects.png)

**参考答案（仅推理结束后离线查看）：**

```text
There is 1 above-ground swimming pool, and its shape is oval.
```

原始记录：`run_001/samples/thinkgeo_q0393/upstream/`；只有 completed 样本有 `transition/graph.json`。

## 文件与解释范围

- `selection.json`：随机种子、全部候选题号、抽样顺序、问题和图片哈希。
- `inputs/`：仅含公开 question、图像和 ID 的推理输入；`provenance/ThinkGeoBench.snapshot.json` 为不进入模型的标注归档。
- `run_001/`、`inference.log`：原始运行配置、请求/响应、工具观测、裁剪、完整轨迹、结果和失败记录。
- `summary.json`、`independent_validation.json`、`objects.csv`：机器可读汇总、来源与预算校验、全部对象属性。
- `figures/`：每题完整候选图及适用的掩码/属性裁剪；不只展示正确候选。
- `offline_reference.json`：推理结束后读出的参考信息，不用于规划或格式修正。

本轮只运行上游及独立过渡层，未进行下游作答。问题是否得到充分且准确的取证，需要结合真实图像、声明需求及工具能力另行审查；程序不能独立保证 MLLM 没有遗漏某个必要属性。
