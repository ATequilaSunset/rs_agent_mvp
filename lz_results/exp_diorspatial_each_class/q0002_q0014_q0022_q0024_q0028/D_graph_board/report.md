# DIOR Spatial 五题复测 · D_graph_board

**运行完成情况**　处理 5/5 题。3 题收到正常结束的最终响应，选板、Gate 和回答共调用 Qwen4 13 次。没有自动重试或全图回退。

**证据复核结论**　选板集合吻合 3/5，保留必要测量 9/25。模型提交内容与参考答案相符 2/5，通过现有校验 2/5，两项同时通过 **2/5**。题库中 5 道参考答案待人工复核。

**两次 Gate 失败来自同一处不一致。** q0014 和 q0028 的选板轮都增加了方向板，具体计划却只提交度量板。q0028 还选错了参照。三份实际生成的子图均保留了本题所需的全部测量。q0024 的失败发生在答题输出阶段。

## 分类索引

| 题号 | 问法 | 模型选板 | 原始边 → 保留边 | 必要测量 | 校验状态 | 复核 |
|---|---|---|---:|---:|---|---|
| [q0002 · C32](#q0002) | 最近车辆对 | metric | 1,818 → 6 | 3/3 | `answered` | 命中并通过 |
| [q0014 · C29](#q0014) | 长轴无向夹角 | metric、direction | 163 → — | 0/1 | `invalid_gates` | 未完成 |
| [q0022 · C48](#q0022) | 最小储罐相对方位 | direction | 160 → 2 | 2/2 | `answered` | 命中并通过 |
| [q0024 · C46](#q0024) | 60 米内是否有飞机 | metric | 568 → 4 | 4/4 | `invalid_response` | 未命中 |
| [q0028 · SC-M01](#q0028) | 三参照飞机定位 | metric、direction | 196 → — | 0/15 | `invalid_gates` | 未完成 |

## 子图和调用成本

共 3 题生成投影，合计 2,546 → 12 条原始边，减少 99.53%。需要关系证据的 5 题中，3 题保留所有必要测量。纯属性题不计入测量保留率。

全流程实际输入 49,756 token，生成 2,263 token。执行 Gate 和答题时各读取一次完整节点，边数缩减比例不能直接换算为输入节省比例。本次只运行 D。

| 题号 | 选板输入 | Gate 输入 | 答题输入 | 总输入 | 总生成 | 调用耗时 |
|---|---:|---:|---:|---:|---:|---:|
| q0002 | 266 | 7,150 | 11,138 | 18,554 | 673 | 91.1 秒 |
| q0014 | 289 | 3,193 | — | 3,482 | 60 | 8.7 秒 |
| q0022 | 282 | 2,980 | 6,364 | 9,626 | 475 | 61.9 秒 |
| q0024 | 283 | 5,082 | 8,830 | 14,195 | 960 | 121.0 秒 |
| q0028 | 329 | 3,570 | — | 3,899 | 95 | 12.4 秒 |

**读表说明**　选板按集合完全相等计分。必要测量按题意与原始图独立列出，距离和对称夹角按无序对象对计数，方向分水平与垂直两项。边数按原始 V 字典计数，同一距离可能有两条有向记录。校验状态来自程序，语义复核以实际提交为准，解释不能替换错误的答案字段。

**本轮口径**　无有效投影的题目按零项保留计入测量分母，边缩减只统计已投影题。q0022 遵循对象回答约定，按主体和参照 ID、明确的文字方向与原图一致性合并评定。它没有独立的结构化方向值。若要求直接读取结构化目标框或方向结果，只有 q0002 达标。此处的结果只针对五道题，不能推断总体准确率。主进程在写完五题后因存在失败状态返回退出码 1。

**看图说明**　点击图片放大。Gate 图按原图节点顺序展示，绿色为已开启组合，橙色为未执行的提案，灰蓝对角线为自身。多板自上而下排列。复核图在图像坐标系中标出蓝色参照和绿色复核目标，圆环标记模型提交的对象。模型只接收文本。

<details>
<summary>运行配置、输入与原始记录</summary>

取自 `/data/lz/Bench/DIOR_Spatial_each_class/graphs/inputs.jsonl`，按题库顺序补足四位编号。使用 `f56c0e37` 基础上的本地改动，权重 Qwen4-35B-A3B，六张 A100，温度 0、种子 42、关闭思考。上下文上限 40,960，选板和 Gate 每轮最多生成 1,024，最终回答最多生成 2,048 token。权重加载 263.6 秒，模型调用共 295.1 秒。仅运行下游，固定 `spatial_v2` 标注图并使用原 `spatial_answers_v2` 校验器。

已逐项核对原始输入、Markdown 摘要和按需加载的正文、完整节点与元数据、保留边字典及原始顺序。表中 requirements 按真实请求顺序展示，缺少该字段时用横线表示。题库参考记录仅用于报告复核。

[抽样清单](selection.json) · [原始输入](inputs.jsonl) · [启动与源码哈希](launch.json) · [设备](profile.yaml) · [日志](inference.log) · [运行信息](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [原始答案](run/answers.jsonl) · [计分依据](review_criteria.json) · [评分明细](review.json)

</details>

<a id="q0002"></a>

## q0002 · 最近车辆对 · C32

**原题**　Mark the two vehicles with the shortest center-to-center distance in the image.

**中文译文**　标出图中中心距离最短的两辆车。

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/12091.jpg"><img src="images/12091.jpg" width="307" alt="q0002 原图"></a> | <a href="views/q0002_gate.svg"><img src="views/q0002_gate.svg" width="307" alt="q0002 Gate 行列"></a> | <a href="views/q0002.svg"><img src="views/q0002.svg" width="307" alt="q0002 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C32.json)**　`[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[模型提交](run/samples/0001_dior-spatial-C32/steps.json)**　`o008`、`o010`，对应 `[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[实际结果](run/samples/0001_dior-spatial-C32/answer.json)**　模型选中的两个水平框均与参考框一致，校验通过。

**报告复核**　按车辆类别取全部三辆车，核对其 HBB 中心两两欧氏距离。`o008–o010` 为 320.14 像素，`o009–o010` 为 357.90 像素，`o008–o009` 为 387.62 像素。第一对最短。每对距离在输入中分别有正反两条边。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0001_dior-spatial-C32/steps.json) | 选择 Board | — | 266 / 8 | 5.0 秒 | metric |
| [第 2 轮](run/samples/0001_dior-spatial-C32/steps.json) | 制定 Gate | — | 7,150 / 60 | 9.9 秒 | metric 3 × 3 |
| [第 3 轮](run/samples/0001_dior-spatial-C32/steps.json) | 回答原题 | — | 11,138 / 605 | 76.2 秒 | o008、o010 |

**[投影记录](run/samples/0001_dior-spatial-C32/prepared.json)**　metric · candidate_pair · dist_center_px，行 o008, o009, o010，列 o008, o009, o010。

### metric / dist_center_px (pixel)

| 主体 / 参照 | o008 | o009 | o010 |
|---|---|---|---|
| o008 | 自身 | 387.623851 | 320.136299 |
| o009 | 387.623851 | 自身 | 357.90292 |
| o010 | 320.136299 | 357.90292 | 自身 |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0001_dior-spatial-C32/prepared.json) · [完整请求与响应](run/samples/0001_dior-spatial-C32/steps.json) · [答案与状态](run/samples/0001_dior-spatial-C32/answer.json) · [配置](run/samples/0001_dior-spatial-C32/config.json)

**模型解释原文**

There are three vehicles: o008, o009, o010. Pairwise center-to-center distances are: o008–o009 = 387.62 px, o008–o010 = 320.14 px, o009–o010 = 357.90 px. The two shortest distances are o008–o010 (320.14 px) and o009–o010 (357.90 px). The two vehicles involved in these shortest distances are o008 and o010 (o010 appears in both shortest pairs, and o008 is the closest to o010).

</details>

<a id="q0014"></a>

## q0014 · 长轴无向夹角 · C29

**原题**　What is the undirected angle between the OBB long axes of the topmost truck and the overpass? Use the 0–90 degree angle and round to two decimal places.

**中文译文**　最上方卡车与立交桥的旋转框长轴无向夹角是多少？取 0° 至 90° 的夹角，保留两位小数。

| 原图 | 被拒绝的 Gate 提案 | 提交与复核 |
|---|---|---|
| <a href="images/18655.jpg"><img src="images/18655.jpg" width="307" alt="q0014 原图"></a> | <a href="views/q0014_gate.svg"><img src="views/q0014_gate.svg" width="307" alt="q0014 被拒绝的 Gate 提案"></a> | <a href="views/q0014.svg"><img src="views/q0014.svg" width="307" alt="q0014 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C29.json)**　85.99°。
- **[模型提交](run/samples/0002_dior-spatial-C29/steps.json)**　只返回了选板与 Gate 提案，未生成最终角度。
- **[实际结果](run/samples/0002_dior-spatial-C29/answer.json)**　第 2 轮提交与选板不一致，停止在 Gate 检查阶段。

**错误原因概述**　第 1 轮同时选择了度量板和方向板。最上方车辆可由节点中心定位，夹角只需度量板。第 2 轮仅给出三辆车到立交桥的夹角计划，遗漏已选的方向板。程序按严格策略拒绝整组计划，没有补全或回退。未生成可用子图，未调用最终答题模型。

**报告复核**　按 HBB 中心找到最上方车辆 `o001`，读取它与立交桥 `o004` 的 OBB 长轴方向角 51.16299° 和 137.15408°，取角差与补角的较小值，得到 85.99°。该值只用于复核。现有校验器另有数值角度单位限制，本题没有运行到该阶段。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0002_dior-spatial-C29/steps.json) | 选择 Board | — | 289 / 10 | 1.5 秒 | metric、direction |
| [第 2 轮](run/samples/0002_dior-spatial-C29/steps.json) | 制定 Gate | — | 3,193 / 50 | 7.2 秒 | invalid_gates |

**[投影记录](run/samples/0002_dior-spatial-C29/prepared.json)**　无有效 Gate。

**未执行的 Gate 原文**

```json
{"gates":[{"board":"metric","layers":["axis_angle_difference"],"mode":"single_reference","rows":["o001","o002","o003"],"columns":["o004"]}]}
```

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0002_dior-spatial-C29/prepared.json) · [完整请求与响应](run/samples/0002_dior-spatial-C29/steps.json) · [答案与状态](run/samples/0002_dior-spatial-C29/answer.json) · [配置](run/samples/0002_dior-spatial-C29/config.json)

```json
[
  {
    "stage": "downstream",
    "code": "invalid_gates",
    "message": "Every selected board must have a gate",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>

<a id="q0022"></a>

## q0022 · 最小储罐相对方位 · C48

**原题**　In which direction is the center of the storage tank with the smallest instance-mask area relative to the center of the leftmost white-topped storage tank?

**中文译文**　实例掩码面积最小的储罐中心位于最左侧白色顶部储罐中心的哪个方向？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/12996.jpg"><img src="images/12996.jpg" width="307" alt="q0022 原图"></a> | <a href="views/q0022_gate.svg"><img src="views/q0022_gate.svg" width="307" alt="q0022 Gate 行列"></a> | <a href="views/q0022.svg"><img src="views/q0022.svg" width="307" alt="q0022 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C48.json)**　右下方（`right_below`）。
- **[模型提交](run/samples/0003_dior-spatial-C48/steps.json)**　主体 `o003`，参照 `o001`，在 `reason` 中明确回答 “right and below”。
- **[实际结果](run/samples/0003_dior-spatial-C48/answer.json)**　主体、参照、方向均正确，节点证据通过校验。方向只出现在解释中，系统没有单独写出结构化的 `direction` 值。

**报告复核**　最小储罐的实例掩码面积为 19,003 平方像素，最左侧白顶储罐的中心为 (99.5, 240)。主体中心 (709.5, 324.5) 与参照的坐标差为 (+610, +84.5) 像素。两个方向层各保留一条实际观测。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0003_dior-spatial-C48/steps.json) | 选择 Board | — | 282 / 8 | 1.4 秒 | direction |
| [第 2 轮](run/samples/0003_dior-spatial-C48/steps.json) | 制定 Gate | — | 2,980 / 40 | 5.5 秒 | direction 1 × 1 |
| [第 3 轮](run/samples/0003_dior-spatial-C48/steps.json) | 回答原题 | — | 6,364 / 427 | 55.1 秒 | o003 相对 o001 在右下方 |

**[投影记录](run/samples/0003_dior-spatial-C48/prepared.json)**　direction · single_reference · horizontal, vertical，行 o003，列 o001。

### direction / horizontal

| 主体 / 参照 | o001 |
|---|---|
| o003 | right |

### direction / vertical

| 主体 / 参照 | o001 |
|---|---|
| o003 | below |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0003_dior-spatial-C48/prepared.json) · [完整请求与响应](run/samples/0003_dior-spatial-C48/steps.json) · [答案与状态](run/samples/0003_dior-spatial-C48/answer.json) · [配置](run/samples/0003_dior-spatial-C48/config.json)

**模型解释原文**

White-topped storage tanks are o001 (center x=99.5) and o002 (center x=319.5); the leftmost is o001. Among all five storage tanks, o003 has the smallest instance-mask area (19003 px²). Comparing o003 center (709.5, 324.5) to o001 center (99.5, 240.0): x is greater (right) and y is greater (below), so o003 is to the lower-right of o001. The direction matrix confirms o003 is right and below o001.

</details>

<a id="q0024"></a>

## q0024 · 60 米内是否有飞机 · C46

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, is there an airplane center within 60 meters of the red vehicle center?

**中文译文**　假设地面采样距离为 0.5 米/像素，有没有飞机中心距红色车辆中心不超过 60 米？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/17390.jpg"><img src="images/17390.jpg" width="307" alt="q0024 原图"></a> | <a href="views/q0024_gate.svg"><img src="views/q0024_gate.svg" width="307" alt="q0024 Gate 行列"></a> | <a href="views/q0024.svg"><img src="views/q0024.svg" width="307" alt="q0024 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C46.json)**　是（`true`）。
- **[模型提交](run/samples/0004_dior-spatial-C46/steps.json)**　同一响应中先提交 `false`，又提交 `true`，两个 JSON 之间有自然语言。
- **[实际结果](run/samples/0004_dior-spatial-C46/answer.json)**　原始响应结束，未产生唯一有效的答案。

**错误原因概述**　选板与 Gate 均正确。答题轮给出两个相互矛盾的对象，校验器在第一份 JSON 后遇到额外文本，解析终止。系统没有采纳第二份回答。当前失败发生在格式解析阶段，尚未触发已有的距离阈值布尔校验限制。

**报告复核**　选中红车 `o006` 与所有四架飞机。60 米对应 120 像素，飞机 `o004` 距红车 108.706026 像素，即 54.35 米。其余三架均超过 60 米。第二份 JSON 的结论正确，但两份不能合并计分。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0004_dior-spatial-C46/steps.json) | 选择 Board | — | 283 / 8 | 1.4 秒 | metric |
| [第 2 轮](run/samples/0004_dior-spatial-C46/steps.json) | 制定 Gate | — | 5,082 / 55 | 8.7 秒 | metric 4 × 1 |
| [第 3 轮](run/samples/0004_dior-spatial-C46/steps.json) | 回答原题 | — | 8,830 / 897 | 110.9 秒 | 两份互相矛盾的 JSON |

**[投影记录](run/samples/0004_dior-spatial-C46/prepared.json)**　metric · single_reference · dist_center_px，行 o001, o002, o003, o004，列 o006。

### metric / dist_center_px (pixel)

| 主体 / 参照 | o006 |
|---|---|
| o001 | 299.080675 |
| o002 | 368.788896 |
| o003 | 256.827763 |
| o004 | 108.706026 |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0004_dior-spatial-C46/prepared.json) · [完整请求与响应](run/samples/0004_dior-spatial-C46/steps.json) · [答案与状态](run/samples/0004_dior-spatial-C46/answer.json) · [配置](run/samples/0004_dior-spatial-C46/config.json)

```json
[
  {
    "stage": "spatial_evidence",
    "code": "invalid_final_JSON",
    "message": "模型输出未通过答案协议校验。",
    "details": {
      "error": "Extra data: line 3 column 1 (char 1208)"
    }
  }
]
```

</details>

<a id="q0028"></a>

## q0028 · 三参照飞机定位 · SC-M01

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 被拒绝的 Gate 提案 | 提交与复核 |
|---|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" width="307" alt="q0028 原图"></a> | <a href="views/q0028_gate.svg"><img src="views/q0028_gate.svg" width="307" alt="q0028 被拒绝的 Gate 提案"></a> | <a href="views/q0028.svg"><img src="views/q0028.svg" width="307" alt="q0028 提交与复核"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　`[363, 288, 519, 429]`。
- **[模型提交](run/samples/0005_dior-difficult-SC-M01/steps.json)**　提交了度量 Gate，但方向 Gate 缺失，未生成最终定位框。
- **[实际结果](run/samples/0005_dior-difficult-SC-M01/answer.json)**　严格校验拒绝计划，未进入最终答题。

**错误原因概述**　第 1 轮选中度量、方向两块板，第 2 轮只提交度量 Gate。该 Gate 还把全部 8 架飞机放在行上，列为 `o001、o005、o004`，漏掉了真正最右侧的 `o008`。程序因缺少方向 Gate 拒绝执行。即便忽略多选的板，错误参照仍会使距离约束不完整。

**报告复核**　按 HBB 中心读取最左、最右和最上方飞机，依次为 `o001`、`o008` 和 `o005`。剔除参照后，应保留 5 × 3 个候选距离。报告独立核对发现，只有 `o003` 的三项距离 312.01、335.23、262.02 像素均在 425、400、425 的上限内。下表为原图复核值，未提供给本次答题模型。

| 候选 | 最左 o001 | 最右 o008 | 最上 o005 |
|---|---:|---:|---:|
| o002 | 157.77 | **459.54** | 354.12 |
| o003 | 312.01 | 335.23 | 262.02 |
| o004 | **475.15** | 276.27 | 219.99 |
| o006 | 246.50 | **455.08** | **599.55** |
| o007 | 382.94 | 230.26 | **502.39** |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0005_dior-difficult-SC-M01/steps.json) | 选择 Board | — | 329 / 10 | 1.5 秒 | metric、direction |
| [第 2 轮](run/samples/0005_dior-difficult-SC-M01/steps.json) | 制定 Gate | — | 3,570 / 85 | 10.9 秒 | invalid_gates |

**[投影记录](run/samples/0005_dior-difficult-SC-M01/prepared.json)**　无有效 Gate。

**未执行的 Gate 原文**

```json
{"gates":[{"board":"metric","layers":["dist_center_px"],"mode":"multi_reference","rows":["o001","o002","o003","o004","o005","o006","o007","o008"],"columns":["o001","o005","o004"]}]}
```

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0005_dior-difficult-SC-M01/prepared.json) · [完整请求与响应](run/samples/0005_dior-difficult-SC-M01/steps.json) · [答案与状态](run/samples/0005_dior-difficult-SC-M01/answer.json) · [配置](run/samples/0005_dior-difficult-SC-M01/config.json)

```json
[
  {
    "stage": "downstream",
    "code": "invalid_gates",
    "message": "Every selected board must have a gate",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>
