# DIOR Spatial 五题复测 · downstream 自动路由

**运行完成情况**　5/5 题收到正常结束的最终回答，实际调用 Qwen4 共 8 次。使用固定标注图，仅运行下游 C_optimized。

**证据复核结论**　模型原始答案命中 5/5，图内证据校验通过 5/5，两项均通过 **5/5**。题库有 5 道参考答案标记为待人工复核。结果只代表这五道已选题。

## 分类索引

| 题型 | 实际路由 | 调用 | 答题图边数 | 输入 token | 结果 |
|---|---|---:|---:|---:|---|
| [篮球场距离排序](#q1) | 单参照筛选 | 2 | 448 → 21 | 14,761 | 命中并通过 |
| [服务区车辆计数](#q2) | 单参照筛选 | 2 | 713 → 6 | 15,944 | 命中并通过 |
| [飞机间距换算](#q3) | 候选配对 | 1 | 96 → 6 | 6,148 | 命中并通过 |
| [储罐面积差](#q4) | 全图直答 | 1 | 16 → 16 | 5,012 | 命中并通过 |
| [双参照船只定位](#q5) | 双参照筛选 | 2 | 70 → 6 | 7,974 | 命中并通过 |

**筛选开销**　五张答题图合计从 1,343 条边减少到 55 条，减少 95.9%。所有实际请求均保留原图完整节点与元数据。逐条复核保留的原始关系字典及顺序。

计入定位请求，实际输入 49,839 token，生成 2,203 token。按本轮分词器在选路前记录的完整图提示长度估计，五题全图各答一次需 69,910 个输入 token。实际输入较估算减少 28.7%。本轮只执行自动路由，未另跑全图对照组。

**读表说明**　原始结果保留模型给出的对象 ID 或数值。报告将 ID 映射到原始 HBB，无序框集合按完整坐标逐一比对。计数取无重复有效 ID 的个数。距离按题意比对两位小数和单位，面积差比对整数平方像素。通过证据校验指本轮状态为 `answered`。

**看图说明**　点击可放大原图与每轮动作图。动作图按原图像素坐标绘制，蓝色表示参照，绿色表示经校验的目标或操作数，橙色表示未通过校验的选择，灰色为其他节点。虚线表示其他可见测量对，实线突出模型所选对象与参照间的测量关系。图片仅用于复核。

<details>
<summary>运行配置与原始记录</summary>

2026 年 12 月 21 日，代码 [f56c0e37](https://github.com/ATequilaSunset/rs_agent_mvp/commit/f56c0e3746ec4343da5b6b9610fb9cb913c6c0bc)。六张 A100 分片加载 Qwen4-35B-A3B，关闭思考，温度 0，种子 42，上下文 40,960，定位和答题的生成上限分别为 1,024 与 2,048 token。未强制分步。模型加载约 206.1 秒，实际各次模型调用合计 346.6 秒。

首次启动（003）在第一题生成结束前中断，没有保存最终答案。以下统计仅覆盖重新启动的 004，未计入前一次进程的加载或调用时间。

模型读取英文原题和图数据。选题文件与最初抽样逐行校验一致。参考答案在推理完成后读取。未执行上游规划或重新检测，未使用历史答复。下游没有规划器的 `requirements` 字段，逐轮表以横线表示。

[启动参数](launch.json) · [选题清单](selection.json) · [实际输入](inputs.jsonl) · [设备配置](profile.yaml) · [加载记录](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [模型答案](run/answers.jsonl) · [评分明细](review.json)

</details>

<a id="q1"></a>

## 01 · 篮球场距离排序 · dior-center-15624

**原题**　Find the two basketball courts below and to the right of the leftmost basketball court that are closest to it.

**中文译文**　在最左侧的篮球场右下方，找出与它中心距离最近的 2 个篮球场。

| 原图 | 定位参照 | 回答原题 |
|---|---|---|
| <a href="images/15624.jpg"><img src="images/15624.jpg" alt="原图" width="270"></a> | <a href="views/01_round_1.svg"><img src="views/01_round_1.svg" alt="定位参照" width="270"></a> | <a href="views/01_round_2.svg"><img src="views/01_round_2.svg" alt="回答原题" width="270"></a> |

- **[参考答案](references/dior-center-15624.json)**　[211, 78, 337, 240]、[309, 101, 435, 263]
- **[模型输出](run/samples/0001_dior-center-15624/answer.json)**　 `o007`、 `o006`
- **实际结果（命中并通过）**　[211, 78, 337, 240]、[309, 101, 435, 263]

**报告复核**　定位轮确定参照 o008 的中心为 (178, 132)。答题轮保留另外 7 个球场到参照的方向与距离，共 21 条边。按 x > 178 且 y > 132 筛选，5 个候选符合方位。最近的 o007 与 o006 分别相距 99.724621 和 200.339711 像素，第三名 o005 为 301.478026 像素。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/samples/0001_dior-center-15624/steps.json) | [定位参照](views/01_round_1.svg) | — | 8 / 0 | 5,967 / 22 | 7.9 秒 | L1=o008 |
| [第 2 轮](run/samples/0001_dior-center-15624/steps.json) | [回答原题](views/01_round_2.svg) | — | 8 / 21 | 8,794 / 707 | 100.5 秒 | [211, 78, 337, 240]、[309, 101, 435, 263] |

<details>
<summary>模型解释、路由与原始记录</summary>

本题状态 `answered`，路径 `single_landmark`。可见所需关系 21/21，补回 0 条，原图缺测记录 0 条。 原始节点 8 个。选路前的全图提示长度为 20,545 token。

[路由与投影](run/samples/0001_dior-center-15624/prepared.json) · [模型配置](run/samples/0001_dior-center-15624/config.json) · [完整请求与原始响应](run/samples/0001_dior-center-15624/steps.json) · [答案校验](run/samples/0001_dior-center-15624/answer.json)

**模型解释原文**

o008 is the leftmost basketball court (center x=178, minimum). Courts below and to the right of o008 (center x&gt;178 and center y&gt;132) are o007, o006, o005, o004, o001. Ranking by dist_center_px from o008: o007 (99.72), o006 (200.34), o005 (301.48), o004 (402.62), o001 (503.04). The two nearest are o007 and o006.

</details>

<a id="q2"></a>

## 02 · 服务区车辆计数 · dior-spatial-SR31

**原题**　How many vehicles are in the service area at the lower left?

**中文译文**　左下方服务区内有多少辆车？

| 原图 | 定位参照 | 回答原题 |
|---|---|---|
| <a href="images/06113.jpg"><img src="images/06113.jpg" alt="原图" width="270"></a> | <a href="views/02_round_1.svg"><img src="views/02_round_1.svg" alt="定位参照" width="270"></a> | <a href="views/02_round_2.svg"><img src="views/02_round_2.svg" alt="回答原题" width="270"></a> |

- **[参考答案](references/dior-spatial-SR31.json)**　3 辆
- **[模型输出](run/samples/0002_dior-spatial-SR31/answer.json)**　 `o004`、 `o005`、 `o006`
- **实际结果（命中并通过）**　3 辆

**报告复核**　两处服务区的中心分别为 (378, 359) 和 (345.5, 517.5)。o002 的 x 更小、y 更大，符合左下描述。6 条车辆指向该区域的 center_in_mask 测量中，o004、o005、o006 为真，o007、o008、o009 为假。全部 6 条均进入模型引用，数量按入选车辆 ID 计算。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/samples/0002_dior-spatial-SR31/steps.json) | [定位参照](views/02_round_1.svg) | — | 10 / 0 | 6,741 / 22 | 5.5 秒 | L1=o002 |
| [第 2 轮](run/samples/0002_dior-spatial-SR31/steps.json) | [回答原题](views/02_round_2.svg) | — | 10 / 6 | 9,203 / 360 | 59.7 秒 | 3 辆 |

<details>
<summary>模型解释、路由与原始记录</summary>

本题状态 `answered`，路径 `single_landmark`。可见所需关系 6/6，补回 0 条，原图缺测记录 0 条。 原始节点 10 个。选路前的全图提示长度为 28,830 token。

[路由与投影](run/samples/0002_dior-spatial-SR31/prepared.json) · [模型配置](run/samples/0002_dior-spatial-SR31/config.json) · [完整请求与原始响应](run/samples/0002_dior-spatial-SR31/steps.json) · [答案校验](run/samples/0002_dior-spatial-SR31/answer.json)

**模型解释原文**

The lower-left service area is o002 (center [345.5,517.5], the service area with the lowest x and highest y center). Among all 6 vehicles, center_in_mask edges confirm that o004, o005, and o006 have their centers inside o002&#x27;s mask, while o007, o008, and o009 do not. Count = 3.

</details>

<a id="q3"></a>

## 03 · 飞机间距换算 · dior-spatial-C03

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance between the two airplanes with clearly visible red wing markings, in meters? Round to two decimal places.

**中文译文**　假设地面采样距离为 0.5 米/像素，两架机翼上有明显红色标记的飞机的中心相距多少米？结果保留两位小数。

| 原图 | 回答原题 |
|---|---|
| <a href="images/20899.jpg"><img src="images/20899.jpg" alt="原图" width="270"></a> | <a href="views/03_round_1.svg"><img src="views/03_round_1.svg" alt="回答原题" width="270"></a> |

- **[参考答案](references/dior-spatial-C03.json)**　150.03 米
- **[模型输出](run/samples/0003_dior-spatial-C03/answer.json)**　150.03 meter（操作数 o003、o004）
- **实际结果（命中并通过）**　150.03 米

**报告复核**　4 架飞机的 6 个无序对象对各保留一条中心距离边。模型完整引用 attributes.red_wing_markings_visible，只有 o003 与 o004 为真。图中这对飞机相距 300.050412 像素，乘以题给的 0.5 米/像素，得到 150.025206 米，按要求保留两位小数为 150.03 米。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/samples/0003_dior-spatial-C03/steps.json) | [回答原题](views/03_round_1.svg) | — | 4 / 6 | 6,148 / 364 | 61.9 秒 | 150.03 米 |

<details>
<summary>模型解释、路由与原始记录</summary>

本题状态 `answered`，路径 `candidate_pairs`。可见所需关系 6/6，补回 0 条，原图缺测记录 0 条。 原始节点 4 个。选路前的全图提示长度为 8,546 token。

[路由与投影](run/samples/0003_dior-spatial-C03/prepared.json) · [模型配置](run/samples/0003_dior-spatial-C03/config.json) · [完整请求与原始响应](run/samples/0003_dior-spatial-C03/steps.json) · [答案校验](run/samples/0003_dior-spatial-C03/answer.json)

**模型解释原文**

Only o003 and o004 have red_wing_markings_visible=true. The center-to-center pixel distance between them is 300.050412 px. Multiplying by the given GSD of 0.5 m/px yields 150.025206 m, rounded to 150.03 m.

</details>

<a id="q4"></a>

## 04 · 储罐面积差 · dior-spatial-SR01

**原题**　By how many square pixels is the lower storage tank larger than the upper storage tank?

**中文译文**　下方储罐的面积比上方储罐大多少平方像素？

| 原图 | 回答原题 |
|---|---|
| <a href="images/03308.jpg"><img src="images/03308.jpg" alt="原图" width="270"></a> | <a href="views/04_round_1.svg"><img src="views/04_round_1.svg" alt="回答原题" width="270"></a> |

- **[参考答案](references/dior-spatial-SR01.json)**　11953 平方像素
- **[模型输出](run/samples/0004_dior-spatial-SR01/answer.json)**　11953 pixel^2（操作数 o002、o001）
- **实际结果（命中并通过）**　11953 平方像素

**报告复核**　自动路由使用一次全图请求完成本题。按原图中心纵坐标，o002（699.5）在 o001（231.5）下方。图中两者的掩码面积分别为 17,027 和 5,074 平方像素。下方减上方等于 11,953 平方像素，与模型给出的操作数顺序及数值一致。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/samples/0004_dior-spatial-SR01/steps.json) | [回答原题](views/04_round_1.svg) | — | 2 / 16 | 5,012 / 283 | 49.9 秒 | 11953 平方像素 |

<details>
<summary>模型解释、路由与原始记录</summary>

本题状态 `answered`，路径 `full`。走全图路径。 原始节点 2 个。选路前的全图提示长度为 5,012 token。

[路由与投影](run/samples/0004_dior-spatial-SR01/prepared.json) · [模型配置](run/samples/0004_dior-spatial-SR01/config.json) · [完整请求与原始响应](run/samples/0004_dior-spatial-SR01/steps.json) · [答案校验](run/samples/0004_dior-spatial-SR01/answer.json)

**模型解释原文**

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 − 5074 = 11953 pixel².

</details>

<a id="q5"></a>

## 05 · 双参照船只定位 · dior-difficult-A2

**原题**　Use the rightmost boat in the upper half (center y < 400) and the bottommost boat in the entire image as references. Which other boat is at most 350 pixels from each reference? Use Euclidean distances between horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以上半幅（中心 y < 400）最右侧的船和全图最下方的船为参照。其余船中，哪艘船到两个参照的水平框中心欧氏距离均不超过 350 像素？返回其水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 定位参照 | 回答原题 |
|---|---|---|
| <a href="images/08776.jpg"><img src="images/08776.jpg" alt="原图" width="270"></a> | <a href="views/05_round_1.svg"><img src="views/05_round_1.svg" alt="定位参照" width="270"></a> | <a href="views/05_round_2.svg"><img src="views/05_round_2.svg" alt="回答原题" width="270"></a> |

- **[参考答案](references/dior-difficult-A2.json)**　[536, 409, 602, 471]
- **[模型输出](run/samples/0005_dior-difficult-A2/answer.json)**　 `o003`
- **实际结果（命中并通过）**　[536, 409, 602, 471]

**报告复核**　上半幅两艘船中，o002 的横坐标更大。全图最下方为 o005。答题图保留 3 个候选到两个参照的全部 6 条距离。o003 到参照分别为 306.622325 与 261.500478 像素，都不超过 350。o001 到 o005、o004 到 o002 则分别为 673.046247 和 537.901710 像素，超出阈值。这道题计入定位轮后，比本轮全图输入估算多用 997 个 token。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/samples/0005_dior-difficult-A2/steps.json) | [定位参照](views/05_round_1.svg) | — | 5 / 0 | 2,697 / 30 | 4.8 秒 | L1=o002、L2=o005 |
| [第 2 轮](run/samples/0005_dior-difficult-A2/steps.json) | [回答原题](views/05_round_2.svg) | — | 5 / 6 | 5,277 / 415 | 56.4 秒 | [536, 409, 602, 471] |

<details>
<summary>模型解释、路由与原始记录</summary>

本题状态 `answered`，路径 `multi_landmark`。可见所需关系 6/6，补回 0 条，原图缺测记录 0 条。 原始节点 5 个。选路前的全图提示长度为 6,977 token。

[路由与投影](run/samples/0005_dior-difficult-A2/prepared.json) · [模型配置](run/samples/0005_dior-difficult-A2/config.json) · [完整请求与原始响应](run/samples/0005_dior-difficult-A2/steps.json) · [答案校验](run/samples/0005_dior-difficult-A2/answer.json)

**模型解释原文**

L1 is o002 (rightmost ship with center y&lt;400, center x=537.5). L2 is o005 (bottommost ship, center y=701.5). Checking remaining ships: o001 is 673.05 px from o005 (&gt;350), o004 is 537.90 px from o002 (&gt;350). Only o003 satisfies both constraints: 306.62 px from o002 and 261.50 px from o005, both ≤350. Its HBB is [536,409,602,471].

</details>
