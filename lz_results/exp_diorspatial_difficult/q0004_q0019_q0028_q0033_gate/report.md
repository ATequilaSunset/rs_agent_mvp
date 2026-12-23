# DIOR Spatial Difficult · 默认保留候选的 Gate 复测

**运行完成情况**　4 道原题与 1 道改写题分开运行，共 14 次真实模型调用。4 题进入答题轮，4 题通过程序校验。

**证据复核结论**　原题必要距离覆盖 **33/43**，完整通过 **3/4（75.0%）**。改写题必要距离覆盖 **15/15**，完整通过 **1/1**。改写题与原题共用样本 ID，单独统计。

**后续单题复测**　[调整 Gate 约束后单独复测 q0033](q0033_gate_constraint/report.md)，5 × 2 矩阵覆盖 10/10 对必要距离，模型提交 o001，通过复核。其余题未在这次补充修改后重跑。

四道原题都曾因提前对主体取极值而漏掉必要候选。此处按新输出计分，只检验所选度量题。未对其他板、其他问法或全题库作准确率推断。

## 候选与关系覆盖

| 题号 | 同类对象数 | 关闭的参照行 ID | 实际矩阵 | 必要距离 | 额外距离格 | 答题提示中的必要候选 | 模型提交 | 完整通过 |
|---|---:|---|---|---:|---:|---:|---|---|
| [q0004](#q0004) | 7 | o001、o007 | 5 × 2 | 10/10 | 0 | 5/5 | ["o005"] | 是 |
| [q0019](#q0019) | 8 | o001、o005、o008 | 5 × 3 | 15/15 | 0 | 5/5 | ["o003"] | 是 |
| [q0028](#q0028) | 6 | 无 | 6 × 6 | 8/8 | 22 | 4/4 | ["o003"] | 是 |
| [q0033](#q0033) | 7 | — | — | 0/10 | 0 | 0/5 | 未进入答题 | 否 |
| [q0019_reworded](#q0019_reworded) | 8 | o001、o005、o008 | 5 × 3 | 15/15 | 0 | 5/5 | ["o003"] | 是 |

**筛选开销**　4 道原题共展示 55 个非自身距离格，其中 22 个在必要范围之外。按行列方向统计可见单元格，同一对对象反向展示另计。保留边数按原图关系下标去重。

**q0028**　Gate 原始输出的 close_rows 和 close_columns 都是 none，未要求精简任何一轴。6 架风机形成 6 × 6 矩阵，除自身外有 30 格。实际只需 4 架候选分别对两个参照测距，多显示 22 格。原始选板描述还把 25 像素写进了两条距离描述。Gate 未执行阈值过滤，答题阶段依据原题正确比较了两列之差。

**q0019 对照**　固定图与样本 ID 相同，仅改写英文 query。原题和改写版分别来自独立调用。两次运行的参照顺序与实际矩阵一致。每个版本各测一次，不能单独估计措辞的稳定影响。

## 分类索引

| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |
|---|---|---:|---:|---:|---:|
| 双参照距离约束 | [q0004](#q0004) | 1/1 | 1/1 | 1/1（100.0%） | 101.276 |
| 三参照距离约束 | [q0019](#q0019) | 1/1 | 1/1 | 1/1（100.0%） | 120.153 |
| 近似等距约束 | [q0028](#q0028) | 1/1 | 1/1 | 1/1（100.0%） | 85.311 |
| 距离排除约束 | [q0033](#q0033) | 0/1 | 0/1 | 0/1（0.0%） | 73.004 |
| 改写对照 | [q0019_reworded](#q0019_reworded) | 1/1 | 1/1 | 1/1（100.0%） | 115.457 |

逐题总耗时合计 495.202 秒，平均 99.040 秒。计时从下游接收单题至该题写盘，含模型调用、工具和校验。加载、释放、报告复核另计。各阶段耗时仅统计该轮模型调用。详见[逐题 CSV](timings.csv)和[分组 CSV](groups.csv)。

### 未通过题目

- **Gate 误报证据不足 · 1 题**　[SC-X05](#q0033)

**读表说明**　以本轮正式 answer 中的对象 ID 及映射出的 HBB 计分。必要距离由独立的题库参考记录确定，逐个核对 HBB 中心距、实际矩阵行列和原始关系。完整通过要求命中目标、通过程序校验、参照顺序正确、矩阵和答题提示覆盖全部必要候选。横线表示该步没有记录。

**看图说明**　点击可放大。左图为原图，中图为本轮 Board，行是主体，列是参照。绿色为开启的关系格，灰蓝为自身，浅灰为关闭。格内距离显示一位小数，推理使用原始精度。右图为题库证据图，仅供复核。

<details>
<summary>运行配置与原始记录</summary>

使用基于 a1ed8902 修改选板和 Gate 的 D_graph_board 下游，模型 Qwen4-35B-A3B，六张 A100，seed 42，温度 0，关闭思考。上下文上限 40,960，规划和 Gate 各 1,024，答题上限 2,048。未调用上游或回放旧响应。题库指定的 graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl 按原顺序抽取 4 行，字节不变。改写题仅更改 query，模型只接收当前阶段的题干、知识库、节点、定位计划与按需投影或工具结果。

采用 spatial_v2 和 spatial_answers_v2。逐项核对输入 SHA-256、源码哈希、各轮用户输入和投影中完整的节点、原始关系字典及元数据。规划轮中 10/10 次使用 XGrammar。逐轮保留原始顺序及 requirements，缺省时标横线。

[题目与哈希](selection.json) · [固定图输入](inputs.jsonl) · [改写题](variant.jsonl) · [下游改动](downstream.patch) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核脚本](review_run.py) · [复核明细](review.json)

**run1**　后端加载 269.720 秒，完成 5 题。[时间记录](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [原题汇总](run1/originals/summary.json) · [原题提交](run1/originals/answers.jsonl) · [改写题汇总](run1/variant/summary.json) · [改写题提交](run1/variant/answers.jsonl)

</details>

## 逐题耗时与结果

| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |
|---|---:|---:|---:|---:|---:|---|---|---|
| [q0004 · A2-03](#q0004) | 32.286 | 8.200 | 60.723 | 101.276 | 147 → 10 | answered | 命中 | 通过 |
| [q0019 · SC-M01](#q0019) | 29.882 | 8.044 | 82.176 | 120.153 | 196 → 15 | answered | 命中 | 通过 |
| [q0028 · SC-E05](#q0028) | 26.177 | 5.326 | 53.778 | 85.311 | 105 → 30 | answered | 命中 | 通过 |
| [q0033 · SC-X05](#q0033) | 23.807 | 49.177 | — | 73.004 | 147 → — | needs_evidence | 未命中 | Gate 误报证据不足 |
| [q0019_reworded · SC-M01](#q0019_reworded) | 29.945 | 6.072 | 79.407 | 115.457 | 196 → 15 | answered | 命中 | 通过 |

<a id="q0004"></a>

## q0004 · A2-03 · 双参照距离约束

**原题**　Use the topmost boat and the bottommost boat as references. Which other boat is within 325 pixels of both references (inclusive)? Determine positions and Euclidean distances using horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最下方的两艘船为参照。哪艘其他船到两个参照的距离均不超过 325 像素？按水平框中心判断位置并计算欧氏距离，返回水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/20809.jpg"><img src="images/20809.jpg" alt="原图" width="300"></a> | <a href="views/q0004_board.svg"><img src="views/q0004_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-A2-03.png"><img src="views/dior-difficult-A2-03.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-A2-03.json)**　o005，HBB [280, 476, 381, 503]
- **[模型提交](run1/originals/samples/0001_dior-difficult-A2-03/steps.json)**　["o005"]
- **[实际结果](run1/originals/samples/0001_dior-difficult-A2-03/answer.json)**　answered。o005，HBB [[280.0, 476.0, 381.0, 503.0]]。完整通过。

**报告复核**　参照顺序为 o001、o007。目标 o005 到各参照的中心距为 292.65、261.55 px。必要中心距 10/10 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 10 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-A2-03_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o007"}

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o001", "o007"], "closed_columns": ["o002", "o003", "o004", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/originals/samples/0001_dior-difficult-A2-03/steps.json) | 选板与定位计划 | — | xgrammar | 2122 / 137 | 32.286 | selected |
| [第 2 轮](run1/originals/samples/0001_dior-difficult-A2-03/steps.json) | Gate 提案 | — | xgrammar | 3589 / 33 | 8.200 | planned |
| [第 3 轮](run1/originals/samples/0001_dior-difficult-A2-03/steps.json) | 提交答案 | — | xgrammar | 6044 / 430 | 60.723 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o007 |
|---|---|---|
| o002 | 65.547693 | 488.589808 |
| o003 | 106.518778 | 447.670917 |
| o004 | 157.384879 | 396.802848 |
| o005 | 292.654233 | 261.553054 |
| o006 | 375.691695 | 178.589613 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/originals/samples/0001_dior-difficult-A2-03/steps.json) · [定位与投影](run1/originals/samples/0001_dior-difficult-A2-03/prepared.json) · [实际答案](run1/originals/samples/0001_dior-difficult-A2-03/answer.json) · [配置](run1/originals/samples/0001_dior-difficult-A2-03/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;other boat, excluding the topmost and bottommost boats&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;topmost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;bottommost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 325 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 325 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Topmost boat is o001 (center y=197), bottommost boat is o007 (center y=750.5). Checking each candidate: o002 (65.5, 488.6) fails o007; o003 (106.5, 447.7) fails o007; o004 (157.4, 396.8) fails o007; o005 (292.7, 261.6) both ≤325; o006 (375.7, 178.6) fails o001. Only o005 is within 325 pixels of both references.&quot;,&quot;answer&quot;:[&quot;o005&quot;],&quot;reference_ids&quot;:[&quot;o001&quot;,&quot;o007&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[321.0, 197.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[347.5, 750.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[330.5, 489.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[280.0, 476.0, 381.0, 503.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:292.654233,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:261.553054,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0019"></a>

## q0019 · SC-M01 · 三参照距离约束

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" alt="原图" width="300"></a> | <a href="views/q0019_board.svg"><img src="views/q0019_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-M01.png"><img src="views/dior-difficult-SC-M01.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　o003，HBB [363, 288, 519, 429]
- **[模型提交](run1/originals/samples/0002_dior-difficult-SC-M01/steps.json)**　["o003"]
- **[实际结果](run1/originals/samples/0002_dior-difficult-SC-M01/answer.json)**　answered。o003，HBB [[363.0, 288.0, 519.0, 429.0]]。完整通过。

**报告复核**　参照顺序为 o001、o008、o005。目标 o003 到各参照的中心距为 312.01、335.23、262.02 px。必要中心距 15/15 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 15 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-M01_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o008", "R3": "o005"}

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2", "R3"], "closed_rows": ["o001", "o005", "o008"], "closed_columns": ["o002", "o003", "o004", "o006", "o007"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/originals/samples/0002_dior-difficult-SC-M01/steps.json) | 选板与定位计划 | — | xgrammar | 2143 / 201 | 29.882 | selected |
| [第 2 轮](run1/originals/samples/0002_dior-difficult-SC-M01/steps.json) | Gate 提案 | — | xgrammar | 4209 / 33 | 8.044 | planned |
| [第 3 轮](run1/originals/samples/0002_dior-difficult-SC-M01/steps.json) | 提交答案 | — | xgrammar | 6535 / 565 | 82.176 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o008 | o005 |
|---|---|---|---|
| o002 | 157.77278 | 459.539171 | 354.11933 |
| o003 | 312.00641 | 335.229026 | 262.023377 |
| o004 | 475.151555 | 276.27251 | 219.989204 |
| o006 | 246.5 | 455.081586 | 599.554001 |
| o007 | 382.936679 | 230.262893 | 502.38755 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/originals/samples/0002_dior-difficult-SC-M01/steps.json) · [定位与投影](run1/originals/samples/0002_dior-difficult-SC-M01/prepared.json) · [实际答案](run1/originals/samples/0002_dior-difficult-SC-M01/answer.json) · [配置](run1/originals/samples/0002_dior-difficult-SC-M01/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;other airplane (excluding the leftmost, rightmost, and topmost ones)&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;leftmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;rightmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;rightmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;topmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 425 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 400 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 425 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;References: leftmost=o001 (center 129,360.5), rightmost=o008 (center 649.5,621), topmost=o005 (center 571,131). Checking each candidate against all three thresholds (≤425 from o001, ≤400 from o008, ≤425 from o005): o002 fails (459.5&gt;400 from o008), o003 passes all (312.0, 335.2, 262.0), o004 fails (475.2&gt;425 from o001), o006 fails (455.1&gt;400 from o008 and 599.6&gt;425 from o005), o007 fails (502.4&gt;425 from o005). Only o003 satisfies all conditions.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;reference_ids&quot;:[&quot;o001&quot;,&quot;o008&quot;,&quot;o005&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[129.0, 360.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[649.5, 621.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[571.0, 131.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[441.0, 358.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[363.0, 288.0, 519.0, 429.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:312.00641,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:335.229026,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:262.023377,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0028"></a>

## q0028 · SC-E05 · 近似等距约束

**原题**　Which other wind turbine is approximately equidistant from the topmost wind turbine and the leftmost wind turbine? The absolute difference between the two distances must be at most 25 pixels. Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的风机为参照。其余风机中，哪个到两者的距离近似相等，即两段距离之差的绝对值不超过 25 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/08959.jpg"><img src="images/08959.jpg" alt="原图" width="300"></a> | <a href="views/q0028_board.svg"><img src="views/q0028_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-E05.png"><img src="views/dior-difficult-SC-E05.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-E05.json)**　o003，HBB [371, 327, 399, 360]
- **[模型提交](run1/originals/samples/0003_dior-difficult-SC-E05/steps.json)**　["o003"]
- **[实际结果](run1/originals/samples/0003_dior-difficult-SC-E05/answer.json)**　answered。o003，HBB [[371.0, 327.0, 399.0, 360.0]]。完整通过。

**报告复核**　参照顺序为 o001、o004。目标 o003 到各参照的中心距为 276.97、276.86 px。两距离相差 0.11 px。必要中心距 8/8 对。答题提示覆盖 4/4 个必要候选。除自身外，矩阵有 30 个距离格，其中 22 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-E05_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o004"}

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": [], "closed_columns": []}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/originals/samples/0003_dior-difficult-SC-E05/steps.json) | 选板与定位计划 | — | xgrammar | 2134 / 180 | 26.177 | selected |
| [第 2 轮](run1/originals/samples/0003_dior-difficult-SC-E05/steps.json) | Gate 提案 | — | xgrammar | 3084 / 30 | 5.326 | planned |
| [第 3 轮](run1/originals/samples/0003_dior-difficult-SC-E05/steps.json) | 提交答案 | — | xgrammar | 5834 / 342 | 53.778 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o002 | o003 | o004 | o005 | o006 |
|---|---|---|---|---|---|---|
| o001 | 自身 | 297.399143 | 276.966153 | 460.719546 | 537.330904 | 674.686779 |
| o002 | 297.399143 | 自身 | 283.83534 | 560.451827 | 436.975114 | 708.852947 |
| o003 | 276.966153 | 283.83534 | 自身 | 276.859621 | 262.313267 | 439.56797 |
| o004 | 460.719546 | 560.451827 | 276.859621 | 自身 | 336.431271 | 230.046191 |
| o005 | 537.330904 | 436.975114 | 262.313267 | 336.431271 | 自身 | 338.269493 |
| o006 | 674.686779 | 708.852947 | 439.56797 | 230.046191 | 338.269493 | 自身 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/originals/samples/0003_dior-difficult-SC-E05/steps.json) · [定位与投影](run1/originals/samples/0003_dior-difficult-SC-E05/prepared.json) · [实际答案](run1/originals/samples/0003_dior-difficult-SC-E05/answer.json) · [配置](run1/originals/samples/0003_dior-difficult-SC-E05/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;other wind turbine (excluding the topmost and leftmost ones)&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;topmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;leftmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers, threshold 25 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers, threshold 25 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;absolute difference between the two distances must be at most 25 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;none&quot;,&quot;close_columns&quot;:&quot;none&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;The topmost wind turbine is o001 (center y=86.0) and the leftmost wind turbine is o004 (center x=186.5). We evaluate the absolute difference of distances from each other wind turbine to these two references. For o003: |dist(o003, o001) - dist(o003, o004)| = |276.97 - 276.86| = 0.11 pixels, which is well within the 25-pixel threshold. No other candidate satisfies the condition.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[283.0, 86.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[186.5, 536.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[371.0, 327.0, 399.0, 360.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:276.966153,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:276.859621,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0033"></a>

## q0033 · SC-X05 · 距离排除约束

**原题**　Use the topmost tennis court and the leftmost tennis court as references. From the other tennis courts, keep those at most 325 pixels from the first reference. Exclude any that are 275 pixels or less from the second. Which tennis court remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的网球场为第一、第二参照。在其余网球场中，先选出到第一参照不超过 325 像素的目标，再排除到第二参照不超过 275 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/09655.jpg"><img src="images/09655.jpg" alt="原图" width="300"></a> | <a href="views/q0033_board.svg"><img src="views/q0033_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-X05.png"><img src="views/dior-difficult-SC-X05.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-X05.json)**　o001，HBB [460, 161, 551, 357]
- **[模型提交](run1/originals/samples/0004_dior-difficult-SC-X05/steps.json)**　未提交可解析的答案字段
- **[实际结果](run1/originals/samples/0004_dior-difficult-SC-X05/answer.json)**　needs_evidence。未得到可比较的答案。未通过。

**错误原因概述**　选板正确声明两条比较，主体描述却把第一个半径内的保留条件写成排除条件。程序已唯一定位最上方 o007 和最左侧 o002，定位无报错。Gate 在 needs_evidence 的说明里指出应关闭两条参照行，却没有提交 gates。流程在投影前停止，未进入答题轮。此次失败发生在下游规划，原图的必要距离并未缺失。

[后续单题复测](q0033_gate_constraint/report.md)已通过。这里保留首次失败记录。

**报告复核**　参照顺序为 o007、o002。目标 o001 到各参照的中心距为 256.63、413.40 px。排除了 o006。未生成投影矩阵，没有可供答题阶段读取的必要距离。 [参考计算记录](references/dior-difficult-SC-X05_source.json)

**答题解码**　None。原始字段顺序为 needs_evidence。

**Gate 前参照定位**　{"R1": "o007", "R2": "o002"}

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/originals/samples/0004_dior-difficult-SC-X05/steps.json) | 选板与定位计划 | — | xgrammar | 2151 / 172 | 23.807 | selected |
| [第 2 轮](run1/originals/samples/0004_dior-difficult-SC-X05/steps.json) | Gate 提案 | — | xgrammar | 3678 / 350 | 49.177 | needs_evidence |

<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/originals/samples/0004_dior-difficult-SC-X05/steps.json) · [定位与投影](run1/originals/samples/0004_dior-difficult-SC-X05/prepared.json) · [实际答案](run1/originals/samples/0004_dior-difficult-SC-X05/answer.json) · [配置](run1/originals/samples/0004_dior-difficult-SC-X05/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;the remaining tennis court after excluding those within 325 pixels of the topmost tennis court and those within 275 pixels of the leftmost tennis court&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;topmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;leftmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 325 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers more than 275 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;needs_evidence&quot;:&quot;The query says &#x27;From the other tennis courts&#x27; which implies excluding the two references (R1=topmost, R2=leftmost) from the candidate pool. However, the semantic plan&#x27;s target description does not explicitly exclude the references, and the resolution shows all 7 courts as target candidates. I need to verify whether the plan should use close_rows=&#x27;explicit_other_references&#x27; to close R1 and R2 rows, or whether the distance thresholds naturally exclude them. Let me check: R1=o007 center=(267.5,163.0), R2=o002 center=(130.5,433.0). If R1 is tested against itself, distance=0 ≤325 (kept), then against R2 distance=sqrt((267.5-130.5)²+(163-433)²)=sqrt(137²+270²)=sqrt(18769+72900)=sqrt(91669)≈302.8 ≤275? No, 302.8&gt;275, so R1 would NOT be excluded by the second filter. Similarly R2 against R1: dist≈302.8 ≤325 (kept), against R2: dist=0 ≤275 (excluded). So R2 is excluded but R1 is not. The query says &#x27;From the other tennis courts&#x27; meaning both references should be excluded from candidates. The plan needs close_rows=&#x27;explicit_other_references&#x27; to close R1 and R2 rows.&quot;}</pre>


```json
[
  {
    "stage": "downstream",
    "code": "needs_evidence",
    "message": "The query says 'From the other tennis courts' which implies excluding the two references (R1=topmost, R2=leftmost) from the candidate pool. However, the semantic plan's target description does not explicitly exclude the references, and the resolution shows all 7 courts as target candidates. I need to verify whether the plan should use close_rows='explicit_other_references' to close R1 and R2 rows, or whether the distance thresholds naturally exclude them. Let me check: R1=o007 center=(267.5,163.0), R2=o002 center=(130.5,433.0). If R1 is tested against itself, distance=0 ≤325 (kept), then against R2 distance=sqrt((267.5-130.5)²+(163-433)²)=sqrt(137²+270²)=sqrt(18769+72900)=sqrt(91669)≈302.8 ≤275? No, 302.8>275, so R1 would NOT be excluded by the second filter. Similarly R2 against R1: dist≈302.8 ≤325 (kept), against R2: dist=0 ≤275 (excluded). So R2 is excluded but R1 is not. The query says 'From the other tennis courts' meaning both references should be excluded from candidates. The plan needs close_rows='explicit_other_references' to close R1 and R2 rows.",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>


<a id="q0019_reworded"></a>

## q0019_reworded · SC-M01 · 改写对照

**改写题**　Use the center of each airplane&#x27;s horizontal bounding box (HBB) for all positions and distances. From the full set of airplanes in the image, independently identify three references: R1 is the leftmost airplane, R2 is the rightmost airplane, and R3 is the topmost airplane. These position descriptions apply only to the references. Exclude the three reference airplanes and consider every remaining airplane. Which airplane satisfies all three conditions simultaneously: its Euclidean center-to-center distance is at most 425 pixels from R1, at most 400 pixels from R2, and at most 425 pixels from R3? Return the matching airplane&#x27;s HBB as [xmin, ymin, xmax, ymax].

**中文译文**　所有位置和距离均以飞机的水平包围框（HBB）中心为准。从全图所有飞机中分别确定三个参照物。R1 是最左侧的飞机，R2 是最右侧的飞机，R3 是最上方的飞机。这三个方位条件仅用于确定参照物。排除这三架参照飞机后，逐一考察其余每一架飞机。哪架飞机的中心到 R1、R2、R3 中心的欧氏距离同时满足以下条件？到 R1 不超过 425 像素，到 R2 不超过 400 像素，到 R3 不超过 425 像素。请以 [xmin, ymin, xmax, ymax] 返回该飞机的水平包围框。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" alt="原图" width="300"></a> | <a href="views/q0019_reworded_board.svg"><img src="views/q0019_reworded_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-M01.png"><img src="views/dior-difficult-SC-M01.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　o003，HBB [363, 288, 519, 429]
- **[模型提交](run1/variant/steps.json)**　["o003"]
- **[实际结果](run1/variant/answer.json)**　answered。o003，HBB [[363.0, 288.0, 519.0, 429.0]]。完整通过。

**报告复核**　参照顺序为 o001、o008、o005。目标 o003 到各参照的中心距为 312.01、335.23、262.02 px。必要中心距 15/15 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 15 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-M01_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o008", "R3": "o005"}

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2", "R3"], "closed_rows": ["o001", "o005", "o008"], "closed_columns": ["o002", "o003", "o004", "o006", "o007"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/variant/steps.json) | 选板与定位计划 | — | xgrammar | 2213 / 210 | 29.945 | selected |
| [第 2 轮](run1/variant/steps.json) | Gate 提案 | — | xgrammar | 4288 / 33 | 6.072 | planned |
| [第 3 轮](run1/variant/steps.json) | 提交答案 | — | xgrammar | 6605 / 571 | 79.407 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o008 | o005 |
|---|---|---|---|
| o002 | 157.77278 | 459.539171 | 354.11933 |
| o003 | 312.00641 | 335.229026 | 262.023377 |
| o004 | 475.151555 | 276.27251 | 219.989204 |
| o006 | 246.5 | 455.081586 | 599.554001 |
| o007 | 382.936679 | 230.262893 | 502.38755 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/variant/steps.json) · [定位与投影](run1/variant/prepared.json) · [实际答案](run1/variant/answer.json) · [配置](run1/variant/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;airplane that is not R1, R2, or R3 (excluding the leftmost, rightmost, and topmost airplanes)&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;leftmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;rightmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;rightmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;topmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean center-to-center distance at most 425 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean center-to-center distance at most 400 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;Euclidean center-to-center distance at most 425 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;R1 is o001 (leftmost, center x=129), R2 is o008 (rightmost, center x=649.5), R3 is o005 (topmost, center y=131). Excluding these three, candidates are o002, o003, o004, o006, o007. Checking each against all three conditions: o002 fails dist to R2 (459.5&gt;400); o003 passes all (312.0≤425, 335.2≤400, 262.0≤425); o004 fails dist to R1 (475.2&gt;425); o006 fails dist to R2 (455.1&gt;400) and R3 (599.6&gt;425); o007 fails dist to R3 (502.4&gt;425). Only o003 satisfies all three simultaneously.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;reference_ids&quot;:[&quot;o001&quot;,&quot;o008&quot;,&quot;o005&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[129.0, 360.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[649.5, 621.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[571.0, 131.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[441.0, 358.5]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:312.00641,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:335.229026,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:262.023377,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[363.0, 288.0, 519.0, 429.0]}]}</pre>

</details>
