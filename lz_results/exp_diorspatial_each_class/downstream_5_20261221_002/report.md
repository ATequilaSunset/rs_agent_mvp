# DIOR Spatial · downstream 五题固定图对照

**运行完成情况**　5 道英文原题 × 3 种策略，有 15/15 份最终答复正常结束。实际发起 19 次 Qwen4 调用，实际请求的输入合计 166,095 token。仅使用固定标注图。

**证据复核结论**　模型原始答案命中 14/15，11/15 通过图内校验，同时满足两项的有 11/15。C 组相较 A 组，答题图总边数减少 97.1%，计入定位后的总输入减少 26.0%。这五题固定选取，同题不同组相互关联，不能外推全题库准确率。

| 策略 | 正常结束 | 原始答案命中 | 证据通过 | 命中且通过 | 答题图总边数 | 输入 token | 生成 token |
|---|---:|---:|---:|---:|---:|---:|---:|
| A_full | 5/5 | 4/5 | 3/5 | 3/5 | 1,343 | 69,868 | 2,835 |
| B_landmark | 5/5 | 5/5 | 3/5 | 3/5 | 420 | 62,242 | 2,706 |
| C_optimized | 5/5 | 5/5 | 5/5 | 5/5 | 39 | 51,673 | 2,185 |

## 分类索引

[两题自动路由复测](#followup) · [本轮推理命令](commands.txt)

- [距离排序选目标 · dior-center-15624](#item-1)　A 待复核　B 待复核　C 通过
- [单项计数 · dior-spatial-SR31](#item-2)　A 通过　B 通过　C 通过
- [中心距离 · dior-spatial-C03](#item-3)　A 待复核　B 待复核　C 通过
- [面积、交集与面积差 · dior-spatial-SR01](#item-4)　A 通过　B 通过　C 通过
- [双参照定位 · dior-difficult-A2](#item-5)　A 通过　B 通过　C 通过

**读表说明**　A 使用全图，B 保留所有地标邻接关系，C 按任务保留原始关系。B、C 对相同定位请求共用本轮真实响应。各组 token 独立计入完整的定位和答题开销。答题边数不包含定位轮，关系覆盖率只看该题所需的观测。全图和只依赖节点的题不计算覆盖比例。

**评分口径**　模型按协议给出对象 ID 或数值。报告在推理结束后把 ID 映射到原图 HBB，无序定位比较完整框集合，计数比较唯一 ID 数量，面积差比较精确整数，米制距离按题意保留两位小数。证据通过要求状态为 answered。原始答复即使被拒绝也独立列出，不补写模型遗漏的证据。

**看图说明**　点击原图或各策略的动作图可放大。动作图按真实 HBB 坐标绘制，蓝圈表示参照，绿色框表示通过校验的模型对象或操作数，橙框表示未通过校验的模型选择。虚线表示模型引用的对象对，灰框表示其他节点。动作图不参与推理。

<details><summary>运行配置与原始记录</summary>

2026 年 12 月 21 日。主改造提交 00a127ba。首轮通过 Python 模块运行，使用五题公开输入。运行中补充的上游消息封装和命令行选题功能未在首轮覆盖。模型为本机 Qwen4-35B-A3B，六卡分片，温度 0，种子 42，关闭思考。上下文预算 40,960，定位 1,024，答题 2,048。B、C 开启强制筛选。上游没有重新运行，表中 requirements 的横线表示下游本轮没有此字段。没有加载历史模型答复。

[选样清单](../downstream_5_20261221_001/selection.json) · [五题输入](../downstream_5_20261221_001/inputs.jsonl) · [模型配置](profile.yaml) · [运行环境](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [原始答案](run/answers.jsonl) · [复核记录](review.json)

</details>

<a id="item-1"></a>
## 01 · 距离排序选目标 · dior-center-15624

**原题**　Find the two basketball courts below and to the right of the leftmost basketball court that are closest to it.

**中文译文**　在最左侧的篮球场右下方，找出与它中心距离最近的 2 个篮球场。

| 原图 | A 全图 | B 地标 | C 任务筛选 |
|---|---|---|---|
| <a href="images/15624.jpg"><img src="images/15624.jpg" width="200" alt="原图"></a> | <a href="views/01_A.svg"><img src="views/01_A.svg" width="200" alt="A_full"></a> | <a href="views/01_B.svg"><img src="views/01_B.svg" width="200" alt="B_landmark"></a> | <a href="views/01_C.svg"><img src="views/01_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　[211, 78, 337, 240]、[309, 101, 435, 263]（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](run/samples/0001_dior-center-15624/A_full/prepared.json) | 448 | 全图 | 20,545 | o001、o002 | [needs_evidence](run/samples/0001_dior-center-15624/A_full/answer.json) | 未命中 |
| [B_landmark](run/samples/0001_dior-center-15624/B_landmark/prepared.json) | 112 | 21/21 | 17,329 | o007、o006 | [needs_evidence](run/samples/0001_dior-center-15624/B_landmark/answer.json) | 命中 |
| [C_optimized](run/samples/0001_dior-center-15624/C_optimized/prepared.json) | 21 | 21/21 | 14,761 | o007、o006 | [answered](run/samples/0001_dior-center-15624/C_optimized/answer.json) | 命中 |

**报告复核**　最左的 o008 中心为 (178, 132)。先保留 x > 178 且 y > 132 的候选。o007、o006 的距离为 99.724621、200.339711 像素。C 组保留 7 名候选各两条方向边和一条距离边。

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 8 节点，448 边 | 20,545 / 663 | o001、o002 | [第 1 轮](run/samples/0001_dior-center-15624/A_full/steps.json) |
| B / 1 | 参照定位 | — | 8 节点，0 边 | 5,967 / 22 | L1=o008 | [第 1 轮](run/samples/0001_dior-center-15624/B_landmark/steps.json) |
| B / 2 | 回答原题 | — | 8 节点，112 边 | 11,362 / 653 | o007、o006 | [第 2 轮](run/samples/0001_dior-center-15624/B_landmark/steps.json) |
| C / 1 | 参照定位（共用 B） | — | 8 节点，0 边 | 5,967 / 22 | L1=o008 | [第 1 轮](run/samples/0001_dior-center-15624/C_optimized/steps.json) |
| C / 2 | 回答原题 | — | 8 节点，21 边 | 8,794 / 707 | o007、o006 | [第 2 轮](run/samples/0001_dior-center-15624/C_optimized/steps.json) |

**模型 ID 对应的原图定位框**　o001 → [602, 177, 728, 339]，o002 → [637, 29, 763, 191]，o006 → [309, 101, 435, 263]，o007 → [211, 78, 337, 240]

**错误原因概述**

- A 组　下游作答时把 o002 的 y=110 误判为大于参照的 132，漏掉更近的合格对象。还把参照写在方向关系的 source，引用了图中不存在的方向边，选框与证据均未通过。
- B 组　定位轮正确找到 o008，作答轮也选对了两个目标。引用方向时把参照写成 source，例如声称 o008 在 o007 右边。方向与实测相反，校验拒绝了答案。

<details><summary>查看模型解释、校验反馈和请求配置</summary>

**A_full**　[生成配置](run/samples/0001_dior-center-15624/A_full/config.json) · [原始对话](run/samples/0001_dior-center-15624/A_full/steps.json) · [证据审计](run/samples/0001_dior-center-15624/A_full/prepared.json)

The leftmost basketball court is o008 (center x=178, minimum among all courts). Courts below and to the right of o008 (cx&gt;178 and cy&gt;132) are o001 (dist 503.04 px) and o002 (dist 522.46 px). Courts o003–o007 are either above o008 or not below it. The two nearest qualifying courts are o001 and o002.

```json
[
  {
    "stage": "spatial_evidence",
    "code": "relation_missing",
    "message": "图中缺少模型引用的关系证据。"
  }
]
```

**B_landmark**　[生成配置](run/samples/0001_dior-center-15624/B_landmark/config.json) · [原始对话](run/samples/0001_dior-center-15624/B_landmark/steps.json) · [证据审计](run/samples/0001_dior-center-15624/B_landmark/prepared.json)

o008 is the leftmost basketball court (center x=178, minimum). Courts below and to the right of o008 (center x&gt;178 and center y&gt;132) are o007 (274,159), o006 (372,182), o005 (470,207), o004 (568,232), and o001 (665,258). o002 (700,110) and o003 (604,84) are excluded as they are above o008. Ranking by dist_center_px from o008: o007=99.72, o006=200.34, o005=301.48, o004=402.62, o001=503.04. The two nearest are o007 and o006.

```json
[
  {
    "stage": "spatial_evidence",
    "code": "relation_missing",
    "message": "图中缺少模型引用的关系证据。"
  }
]
```

**C_optimized**　[生成配置](run/samples/0001_dior-center-15624/C_optimized/config.json) · [原始对话](run/samples/0001_dior-center-15624/C_optimized/steps.json) · [证据审计](run/samples/0001_dior-center-15624/C_optimized/prepared.json)

o008 is the leftmost basketball court (center x=178, minimum). Courts below and to the right of o008 (center x&gt;178 and center y&gt;132) are o007, o006, o005, o004, o001. Ranking by dist_center_px from o008: o007 (99.72), o006 (200.34), o005 (301.48), o004 (402.62), o001 (503.04). The two nearest are o007 and o006.

</details>

<a id="item-2"></a>
## 02 · 单项计数 · dior-spatial-SR31

**原题**　How many vehicles are in the service area at the lower left?

**中文译文**　左下方服务区内有多少辆车？

| 原图 | A 全图 | B 地标 | C 任务筛选 |
|---|---|---|---|
| <a href="images/06113.jpg"><img src="images/06113.jpg" width="200" alt="原图"></a> | <a href="views/02_A.svg"><img src="views/02_A.svg" width="200" alt="A_full"></a> | <a href="views/02_B.svg"><img src="views/02_B.svg" width="200" alt="B_landmark"></a> | <a href="views/02_C.svg"><img src="views/02_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　3（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](run/samples/0002_dior-spatial-SR31/A_full/prepared.json) | 713 | 全图 | 28,830 | o004、o005、o006（3 个） | [answered](run/samples/0002_dior-spatial-SR31/A_full/answer.json) | 命中 |
| [B_landmark](run/samples/0002_dior-spatial-SR31/B_landmark/prepared.json) | 147 | 6/6 | 19,988 | o004、o005、o006（3 个） | [answered](run/samples/0002_dior-spatial-SR31/B_landmark/answer.json) | 命中 |
| [C_optimized](run/samples/0002_dior-spatial-SR31/C_optimized/prepared.json) | 6 | 6/6 | 15,944 | o004、o005、o006（3 个） | [answered](run/samples/0002_dior-spatial-SR31/C_optimized/answer.json) | 命中 |

**报告复核**　参照 o002 在两个服务区中同时满足中心 x 最小且 y 最大。6 条从车辆指向 o002 的 center_in_mask 记录中，o004、o005、o006 为真，另外 3 条为假。C 组完整保留这 6 条记录。

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 10 节点，713 边 | 28,830 / 742 | o004、o005、o006（3 个） | [第 1 轮](run/samples/0002_dior-spatial-SR31/A_full/steps.json) |
| B / 1 | 参照定位 | — | 10 节点，0 边 | 6,741 / 22 | L1=o002 | [第 1 轮](run/samples/0002_dior-spatial-SR31/B_landmark/steps.json) |
| B / 2 | 回答原题 | — | 10 节点，147 边 | 13,247 / 711 | o004、o005、o006（3 个） | [第 2 轮](run/samples/0002_dior-spatial-SR31/B_landmark/steps.json) |
| C / 1 | 参照定位（共用 B） | — | 10 节点，0 边 | 6,741 / 22 | L1=o002 | [第 1 轮](run/samples/0002_dior-spatial-SR31/C_optimized/steps.json) |
| C / 2 | 回答原题 | — | 10 节点，6 边 | 9,203 / 360 | o004、o005、o006（3 个） | [第 2 轮](run/samples/0002_dior-spatial-SR31/C_optimized/steps.json) |

<details><summary>查看模型解释、校验反馈和请求配置</summary>

**A_full**　[生成配置](run/samples/0002_dior-spatial-SR31/A_full/config.json) · [原始对话](run/samples/0002_dior-spatial-SR31/A_full/steps.json) · [证据审计](run/samples/0002_dior-spatial-SR31/A_full/prepared.json)

The lower-left service area is o002 (center [345.5, 517.5]), identified as the expressway-service-area with the lowest center x and highest center y among the two service areas. Using center_in_mask relations, vehicles o004, o005, and o006 have their centers inside o002&#x27;s mask (all true), while o007, o008, and o009 are outside (all false). Count = 3.

**B_landmark**　[生成配置](run/samples/0002_dior-spatial-SR31/B_landmark/config.json) · [原始对话](run/samples/0002_dior-spatial-SR31/B_landmark/steps.json) · [证据审计](run/samples/0002_dior-spatial-SR31/B_landmark/prepared.json)

The lower-left service area is o002 (center [345.5, 517.5], the leftmost and lowest expressway-service-area). Among all 6 vehicles (o004–o009), center_in_mask edges confirm that o004, o005, and o006 have their centers inside o002&#x27;s mask (value=true), while o007, o008, and o009 do not (value=false). Therefore 3 vehicles are in the lower-left service area.

**C_optimized**　[生成配置](run/samples/0002_dior-spatial-SR31/C_optimized/config.json) · [原始对话](run/samples/0002_dior-spatial-SR31/C_optimized/steps.json) · [证据审计](run/samples/0002_dior-spatial-SR31/C_optimized/prepared.json)

The lower-left service area is o002 (center [345.5,517.5], the service area with the lowest x and highest y center). Among all 6 vehicles, center_in_mask edges confirm that o004, o005, and o006 have their centers inside o002&#x27;s mask, while o007, o008, and o009 do not. Count = 3.

</details>

<a id="item-3"></a>
## 03 · 中心距离 · dior-spatial-C03

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance between the two airplanes with clearly visible red wing markings, in meters? Round to two decimal places.

**中文译文**　假设地面采样距离为 0.5 米/像素，两架机翼上有明显红色标记的飞机的中心相距多少米？结果保留两位小数。

| 原图 | A 全图 | B 地标 | C 任务筛选 |
|---|---|---|---|
| <a href="images/20899.jpg"><img src="images/20899.jpg" width="200" alt="原图"></a> | <a href="views/03_A.svg"><img src="views/03_A.svg" width="200" alt="A_full"></a> | <a href="views/03_B.svg"><img src="views/03_B.svg" width="200" alt="B_landmark"></a> | <a href="views/03_C.svg"><img src="views/03_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　150.03 m（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](run/samples/0003_dior-spatial-C03/A_full/prepared.json) | 96 | 全图 | 8,504 | 150.03 meter（o003、o004） | [needs_evidence](run/samples/0003_dior-spatial-C03/A_full/answer.json) | 命中 |
| [B_landmark](run/samples/0003_dior-spatial-C03/B_landmark/prepared.json) | 96 | 6/6 | 8,504 | 150.03 meter（o003、o004） | [needs_evidence](run/samples/0003_dior-spatial-C03/B_landmark/answer.json) | 命中 |
| [C_optimized](run/samples/0003_dior-spatial-C03/C_optimized/prepared.json) | 6 | 6/6 | 6,106 | 150.03 meter（o003、o004） | [answered](run/samples/0003_dior-spatial-C03/C_optimized/answer.json) | 命中 |

**报告复核**　o003 与 o004 的 attributes.red_wing_markings_visible 为真。两者中心距离为 300.050412 像素。乘以 0.5 米/像素得到 150.025206 米，按题意舍入为 150.03 米。题目没有固定地标，B 组与 A 组答题图相同，C 组保留四架飞机的六对距离。

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 4 节点，96 边 | 8,504 / 346 | 150.03 meter（o003、o004） | [第 1 轮](run/samples/0003_dior-spatial-C03/A_full/steps.json) |
| B / 1 | 回答原题 | — | 4 节点，96 边 | 8,504 / 346 | 150.03 meter（o003、o004） | [第 1 轮](run/samples/0003_dior-spatial-C03/B_landmark/steps.json) |
| C / 1 | 回答原题 | — | 4 节点，6 边 | 6,106 / 364 | 150.03 meter（o003、o004） | [第 1 轮](run/samples/0003_dior-spatial-C03/C_optimized/steps.json) |

**错误原因概述**

- A 组　下游作答时选对飞机并完成换算，但在节点证据中把属性路径写成 red_wing_markings_visible，缺少 attributes. 前缀。提示中也使用了短名，可能造成误导。校验器无法按该路径查到节点属性，原始数值命中，整题未通过。
- B 组　下游作答时选对飞机并完成换算，但在节点证据中把属性路径写成 red_wing_markings_visible，缺少 attributes. 前缀。提示中也使用了短名，可能造成误导。校验器无法按该路径查到节点属性，原始数值命中，整题未通过。

<details><summary>查看模型解释、校验反馈和请求配置</summary>

**A_full**　[生成配置](run/samples/0003_dior-spatial-C03/A_full/config.json) · [原始对话](run/samples/0003_dior-spatial-C03/A_full/steps.json) · [证据审计](run/samples/0003_dior-spatial-C03/A_full/prepared.json)

Only o003 and o004 have red_wing_markings_visible=true. The dist_center_px edge between them is 300.050412 pixels. Multiplying by the given GSD of 0.5 m/pixel yields 150.025206 m, rounded to 150.03 m.

```json
[
  {
    "stage": "spatial_evidence",
    "code": "attribute_missing",
    "message": "图中缺少模型引用的实体属性。"
  }
]
```

**B_landmark**　[生成配置](run/samples/0003_dior-spatial-C03/B_landmark/config.json) · [原始对话](run/samples/0003_dior-spatial-C03/B_landmark/steps.json) · [证据审计](run/samples/0003_dior-spatial-C03/B_landmark/prepared.json)

Only o003 and o004 have red_wing_markings_visible=true. The dist_center_px edge between them is 300.050412 pixels. Multiplying by the given GSD of 0.5 m/pixel yields 150.025206 m, rounded to 150.03 m.

```json
[
  {
    "stage": "spatial_evidence",
    "code": "attribute_missing",
    "message": "图中缺少模型引用的实体属性。"
  }
]
```

**C_optimized**　[生成配置](run/samples/0003_dior-spatial-C03/C_optimized/config.json) · [原始对话](run/samples/0003_dior-spatial-C03/C_optimized/steps.json) · [证据审计](run/samples/0003_dior-spatial-C03/C_optimized/prepared.json)

Only o003 and o004 have red_wing_markings_visible=true. The pixel center-to-center distance between them is 300.050412 px. Multiplying by the given GSD of 0.5 m/px yields 150.025206 m, rounded to 150.03 m.

</details>

<a id="item-4"></a>
## 04 · 面积、交集与面积差 · dior-spatial-SR01

**原题**　By how many square pixels is the lower storage tank larger than the upper storage tank?

**中文译文**　下方储罐的面积比上方储罐大多少平方像素？

| 原图 | A 全图 | B 地标 | C 任务筛选 |
|---|---|---|---|
| <a href="images/03308.jpg"><img src="images/03308.jpg" width="200" alt="原图"></a> | <a href="views/04_A.svg"><img src="views/04_A.svg" width="200" alt="A_full"></a> | <a href="views/04_B.svg"><img src="views/04_B.svg" width="200" alt="B_landmark"></a> | <a href="views/04_C.svg"><img src="views/04_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　11953 px²（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](run/samples/0004_dior-spatial-SR01/A_full/prepared.json) | 16 | 全图 | 5,012 | 11953 pixel^2（o002、o001） | [answered](run/samples/0004_dior-spatial-SR01/A_full/answer.json) | 命中 |
| [B_landmark](run/samples/0004_dior-spatial-SR01/B_landmark/prepared.json) | 16 | 只需节点 | 7,314 | 11953 pixel^2（o002、o001） | [answered](run/samples/0004_dior-spatial-SR01/B_landmark/answer.json) | 命中 |
| [C_optimized](run/samples/0004_dior-spatial-SR01/C_optimized/prepared.json) | 0 | 只需节点 | 6,888 | 11953 pixel^2（o002、o001） | [answered](run/samples/0004_dior-spatial-SR01/C_optimized/answer.json) | 命中 |

**报告复核**　下方 o002 与上方 o001 的实际掩码面积分别为 17,027 与 5,074 平方像素，差为 11,953。C 组可以仅凭 E 作答。强制定位使总输入比 A 多 1,876 token，简单小图适合直接回答。

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 2 节点，16 边 | 5,012 / 283 | 11953 pixel^2（o002、o001） | [第 1 轮](run/samples/0004_dior-spatial-SR01/A_full/steps.json) |
| B / 1 | 参照定位 | — | 2 节点，0 边 | 2,283 / 25 | L1=o002、L2=o001 | [第 1 轮](run/samples/0004_dior-spatial-SR01/B_landmark/steps.json) |
| B / 2 | 回答原题 | — | 2 节点，16 边 | 5,031 / 283 | 11953 pixel^2（o002、o001） | [第 2 轮](run/samples/0004_dior-spatial-SR01/B_landmark/steps.json) |
| C / 1 | 参照定位（共用 B） | — | 2 节点，0 边 | 2,283 / 25 | L1=o002、L2=o001 | [第 1 轮](run/samples/0004_dior-spatial-SR01/C_optimized/steps.json) |
| C / 2 | 回答原题 | — | 2 节点，0 边 | 4,605 / 240 | 11953 pixel^2（o002、o001） | [第 2 轮](run/samples/0004_dior-spatial-SR01/C_optimized/steps.json) |

<details><summary>查看模型解释、校验反馈和请求配置</summary>

**A_full**　[生成配置](run/samples/0004_dior-spatial-SR01/A_full/config.json) · [原始对话](run/samples/0004_dior-spatial-SR01/A_full/steps.json) · [证据审计](run/samples/0004_dior-spatial-SR01/A_full/prepared.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 − 5074 = 11953 pixel².

**B_landmark**　[生成配置](run/samples/0004_dior-spatial-SR01/B_landmark/config.json) · [原始对话](run/samples/0004_dior-spatial-SR01/B_landmark/steps.json) · [证据审计](run/samples/0004_dior-spatial-SR01/B_landmark/prepared.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 - 5074 = 11953 pixel².

**C_optimized**　[生成配置](run/samples/0004_dior-spatial-SR01/C_optimized/config.json) · [原始对话](run/samples/0004_dior-spatial-SR01/C_optimized/steps.json) · [证据审计](run/samples/0004_dior-spatial-SR01/C_optimized/prepared.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), L2 (upper storage tank) is o001 with center y=231.5 (min y). Area difference = 17027 - 5074 = 11953 pixel^2.

</details>

<a id="item-5"></a>
## 05 · 双参照定位 · dior-difficult-A2

**原题**　Use the rightmost boat in the upper half (center y < 400) and the bottommost boat in the entire image as references. Which other boat is at most 350 pixels from each reference? Use Euclidean distances between horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以上半幅（中心 y < 400）最右侧的船和全图最下方的船为参照。其余船中，哪艘船到两个参照的水平框中心欧氏距离均不超过 350 像素？返回其水平框 [xmin, ymin, xmax, ymax]。

| 原图 | A 全图 | B 地标 | C 任务筛选 |
|---|---|---|---|
| <a href="images/08776.jpg"><img src="images/08776.jpg" width="200" alt="原图"></a> | <a href="views/05_A.svg"><img src="views/05_A.svg" width="200" alt="A_full"></a> | <a href="views/05_B.svg"><img src="views/05_B.svg" width="200" alt="B_landmark"></a> | <a href="views/05_C.svg"><img src="views/05_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　[536, 409, 602, 471]（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](run/samples/0005_dior-difficult-A2/A_full/prepared.json) | 70 | 全图 | 6,977 | o003 | [answered](run/samples/0005_dior-difficult-A2/A_full/answer.json) | 命中 |
| [B_landmark](run/samples/0005_dior-difficult-A2/B_landmark/prepared.json) | 49 | 6/6 | 9,107 | o003 | [answered](run/samples/0005_dior-difficult-A2/B_landmark/answer.json) | 命中 |
| [C_optimized](run/samples/0005_dior-difficult-A2/C_optimized/prepared.json) | 6 | 6/6 | 7,974 | o003 | [answered](run/samples/0005_dior-difficult-A2/C_optimized/answer.json) | 命中 |

**报告复核**　中心 y < 400 的两艘船为 o001、o002，其中 o002 最靠右。全图最下方为 o005。排除两个参照后，o003 到二者的中心距离分别为 306.622325 和 261.500478 像素，均不超过 350。o001 到 o005、o004 到 o002 超过阈值。

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 5 节点，70 边 | 6,977 / 801 | o003 | [第 1 轮](run/samples/0005_dior-difficult-A2/A_full/steps.json) |
| B / 1 | 参照定位 | — | 5 节点，0 边 | 2,697 / 30 | L1=o002、L2=o005 | [第 1 轮](run/samples/0005_dior-difficult-A2/B_landmark/steps.json) |
| B / 2 | 回答原题 | — | 5 节点，49 边 | 6,410 / 614 | o003 | [第 2 轮](run/samples/0005_dior-difficult-A2/B_landmark/steps.json) |
| C / 1 | 参照定位（共用 B） | — | 5 节点，0 边 | 2,697 / 30 | L1=o002、L2=o005 | [第 1 轮](run/samples/0005_dior-difficult-A2/C_optimized/steps.json) |
| C / 2 | 回答原题 | — | 5 节点，6 边 | 5,277 / 415 | o003 | [第 2 轮](run/samples/0005_dior-difficult-A2/C_optimized/steps.json) |

**模型 ID 对应的原图定位框**　o003 → [536, 409, 602, 471]

<details><summary>查看模型解释、校验反馈和请求配置</summary>

**A_full**　[生成配置](run/samples/0005_dior-difficult-A2/A_full/config.json) · [原始对话](run/samples/0005_dior-difficult-A2/A_full/steps.json) · [证据审计](run/samples/0005_dior-difficult-A2/A_full/prepared.json)

L1: Among ships with center y &lt; 400 (o001 center_y=124.5, o002 center_y=135.0), o002 has the largest center x (537.5), making it the rightmost. L2: o005 has the largest center y (701.5), making it the bottommost. Checking remaining ships against both references with max 350 px: o003 is 306.62 px from o002 and 261.50 px from o005, both ≤ 350. o001 is 314.68 px from o002 but 673.05 px from o005 (&gt;350), excluded. o004 is 537.90 px from o002 (&gt;350), excluded. Only o003 satisfies both constraints. Its HBB is [536, 409, 602, 471].

**B_landmark**　[生成配置](run/samples/0005_dior-difficult-A2/B_landmark/config.json) · [原始对话](run/samples/0005_dior-difficult-A2/B_landmark/steps.json) · [证据审计](run/samples/0005_dior-difficult-A2/B_landmark/prepared.json)

L1 is o002 (rightmost ship with center y&lt;400, center x=537.5). L2 is o005 (bottommost ship, center y=701.5). Checking remaining ships: o001 is 314.68px from o002 (≤350) but 673.05px from o005 (&gt;350), fails. o004 is 256.60px from o005 (≤350) but 537.90px from o002 (&gt;350), fails. o003 is 306.62px from o002 (≤350) and 261.50px from o005 (≤350), satisfying both constraints. Unique match is o003.

**C_optimized**　[生成配置](run/samples/0005_dior-difficult-A2/C_optimized/config.json) · [原始对话](run/samples/0005_dior-difficult-A2/C_optimized/steps.json) · [证据审计](run/samples/0005_dior-difficult-A2/C_optimized/prepared.json)

L1 is o002 (rightmost ship with center y&lt;400, center x=537.5). L2 is o005 (bottommost ship, center y=701.5). Checking remaining ships: o001 is 673.05 px from o005 (&gt;350), o004 is 537.90 px from o002 (&gt;350). Only o003 satisfies both constraints: 306.62 px from o002 and 261.50 px from o005, both ≤350. Its HBB is [536,409,602,471].

</details>

<a id="followup"></a>
## 单列复测 · 属性引用与简单小图路由

**运行完成情况**　仅选 C03、SR01 两道原题，三组分别调用 Qwen4，正常结束 6/6。使用相同的固定图、权重、温度、种子和生成上限，关闭强制分步，启用自动路由。

**证据复核结论**　6/6 命中参考且通过证据校验。复测只反映这两处改动，首轮统计保持原样。

<details><summary>复测配置与原始记录</summary>

[执行汇总](followup/summary.json) · [运行环境](followup/runtime/runtime.json) · [答案原文](followup/answers.jsonl) · [推理命令](commands.txt)

C03 的任务提示现在给出完整的 attributes.red_wing_markings_visible 路径。SR01 在小图中仅需比较两个独立定位实体的面积，自动路由直接发送完整图。核验逻辑与首轮一致。没有修改标注或上游。

</details>

### dior-spatial-C03 · [首轮结果](#item-3)

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance between the two airplanes with clearly visible red wing markings, in meters? Round to two decimal places.

**中文译文**　假设地面采样距离为 0.5 米/像素，两架机翼上有明显红色标记的飞机的中心相距多少米？结果保留两位小数。

| 原图 | A | B | C |
|---|---|---|---|
| <a href="images/20899.jpg"><img src="images/20899.jpg" width="200" alt="原图"></a> | <a href="views/followup_03_A.svg"><img src="views/followup_03_A.svg" width="200" alt="A_full"></a> | <a href="views/followup_03_B.svg"><img src="views/followup_03_B.svg" width="200" alt="B_landmark"></a> | <a href="views/followup_03_C.svg"><img src="views/followup_03_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　150.03 m（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](followup/samples/0001_dior-spatial-C03/A_full/prepared.json) | 96 | 全图 | 8,546 | 150.03 meter（o003、o004） | [answered](followup/samples/0001_dior-spatial-C03/A_full/answer.json) | 命中 |
| [B_landmark](followup/samples/0001_dior-spatial-C03/B_landmark/prepared.json) | 96 | 6/6 | 8,546 | 150.03 meter（o003、o004） | [answered](followup/samples/0001_dior-spatial-C03/B_landmark/answer.json) | 命中 |
| [C_optimized](followup/samples/0001_dior-spatial-C03/C_optimized/prepared.json) | 6 | 6/6 | 6,148 | 150.03 meter（o003、o004） | [answered](followup/samples/0001_dior-spatial-C03/C_optimized/answer.json) | 命中 |

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 4 节点，96 边 | 8,546 / 351 | 150.03 meter（o003、o004） | [第 1 轮](followup/samples/0001_dior-spatial-C03/A_full/steps.json) |
| B / 1 | 回答原题 | — | 4 节点，96 边 | 8,546 / 351 | 150.03 meter（o003、o004） | [第 1 轮](followup/samples/0001_dior-spatial-C03/B_landmark/steps.json) |
| C / 1 | 回答原题 | — | 4 节点，6 边 | 6,148 / 364 | 150.03 meter（o003、o004） | [第 1 轮](followup/samples/0001_dior-spatial-C03/C_optimized/steps.json) |

**报告复核**　三组都按完整路径引用了四架飞机的红色标记属性，并选中 o003、o004。四架飞机共有 6 个无序对象对，C 组保留 6 条距离边。三组均使用 0.5 米/像素，将 300.050412 像素换算为 150.03 米。A、B 首轮的属性引用失败在本题复测中已解决。

<details><summary>复测逐组配置和模型解释</summary>

**A_full**　[生成配置](followup/samples/0001_dior-spatial-C03/A_full/config.json) · [原始响应](followup/samples/0001_dior-spatial-C03/A_full/steps.json)

Only o003 and o004 have red_wing_markings_visible=true. The pixel center-to-center distance between them is 300.050412 px. Multiplying by the given GSD of 0.5 m/px yields 150.025206 m, rounded to 150.03 m.

**B_landmark**　[生成配置](followup/samples/0001_dior-spatial-C03/B_landmark/config.json) · [原始响应](followup/samples/0001_dior-spatial-C03/B_landmark/steps.json)

Only o003 and o004 have red_wing_markings_visible=true. The pixel center-to-center distance between them is 300.050412 px. Multiplying by the given GSD of 0.5 m/px yields 150.025206 m, rounded to 150.03 m.

**C_optimized**　[生成配置](followup/samples/0001_dior-spatial-C03/C_optimized/config.json) · [原始响应](followup/samples/0001_dior-spatial-C03/C_optimized/steps.json)

Only o003 and o004 have red_wing_markings_visible=true. The center-to-center pixel distance between them is 300.050412 px. Multiplying by the given GSD of 0.5 m/px yields 150.025206 m, rounded to 150.03 m.

</details>

### dior-spatial-SR01 · [首轮结果](#item-4)

**原题**　By how many square pixels is the lower storage tank larger than the upper storage tank?

**中文译文**　下方储罐的面积比上方储罐大多少平方像素？

| 原图 | A | B | C |
|---|---|---|---|
| <a href="images/03308.jpg"><img src="images/03308.jpg" width="200" alt="原图"></a> | <a href="views/followup_04_A.svg"><img src="views/followup_04_A.svg" width="200" alt="A_full"></a> | <a href="views/followup_04_B.svg"><img src="views/followup_04_B.svg" width="200" alt="B_landmark"></a> | <a href="views/followup_04_C.svg"><img src="views/followup_04_C.svg" width="200" alt="C_optimized"></a> |

**参考答案**　11953 px²（题库标记为待人工复核）

| 策略与准备记录 | 答题边数 | 关系覆盖 | 总输入 token | 模型原始结果 | 校验记录 | 参考比对 |
|---|---:|---|---:|---|---|---|
| [A_full](followup/samples/0002_dior-spatial-SR01/A_full/prepared.json) | 16 | 全图 | 5,012 | 11953 pixel^2（o002、o001） | [answered](followup/samples/0002_dior-spatial-SR01/A_full/answer.json) | 命中 |
| [B_landmark](followup/samples/0002_dior-spatial-SR01/B_landmark/prepared.json) | 16 | 全图 | 5,012 | 11953 pixel^2（o002、o001） | [answered](followup/samples/0002_dior-spatial-SR01/B_landmark/answer.json) | 命中 |
| [C_optimized](followup/samples/0002_dior-spatial-SR01/C_optimized/prepared.json) | 16 | 全图 | 5,012 | 11953 pixel^2（o002、o001） | [answered](followup/samples/0002_dior-spatial-SR01/C_optimized/answer.json) | 命中 |

| 组别 / 轮次 | 动作 | requirements | 可见证据 | 输入 / 生成 token | 本轮输出 | 原始记录 |
|---|---|---|---|---:|---|---|
| A / 1 | 回答原题 | — | 2 节点，16 边 | 5,012 / 283 | 11953 pixel^2（o002、o001） | [第 1 轮](followup/samples/0002_dior-spatial-SR01/A_full/steps.json) |
| B / 1 | 回答原题 | — | 2 节点，16 边 | 5,012 / 283 | 11953 pixel^2（o002、o001） | [第 1 轮](followup/samples/0002_dior-spatial-SR01/B_landmark/steps.json) |
| C / 1 | 回答原题 | — | 2 节点，16 边 | 5,012 / 283 | 11953 pixel^2（o002、o001） | [第 1 轮](followup/samples/0002_dior-spatial-SR01/C_optimized/steps.json) |

**报告复核**　三组都由模型在一次全图请求中定位参照、引用掩码面积、按顺序做减法，结果均为 11,953 平方像素。C 组自动模式使用 5,012 个输入 token，较首轮强制分步的 6,888 个减少 1,876 个，约 27.2%。

<details><summary>复测逐组配置和模型解释</summary>

**A_full**　[生成配置](followup/samples/0002_dior-spatial-SR01/A_full/config.json) · [原始响应](followup/samples/0002_dior-spatial-SR01/A_full/steps.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 − 5074 = 11953 pixel².

**B_landmark**　[生成配置](followup/samples/0002_dior-spatial-SR01/B_landmark/config.json) · [原始响应](followup/samples/0002_dior-spatial-SR01/B_landmark/steps.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 − 5074 = 11953 pixel².

**C_optimized**　[生成配置](followup/samples/0002_dior-spatial-SR01/C_optimized/config.json) · [原始响应](followup/samples/0002_dior-spatial-SR01/C_optimized/steps.json)

L1 (lower storage tank) is o002 with center y=699.5 (max y), area 17027 px². L2 (upper storage tank) is o001 with center y=231.5 (min y), area 5074 px². The area difference is 17027 − 5074 = 11953 pixel².

</details>
