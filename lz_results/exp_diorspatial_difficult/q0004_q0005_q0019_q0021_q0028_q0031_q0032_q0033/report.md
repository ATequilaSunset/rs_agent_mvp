# DIOR Spatial Difficult 1220 · 八道候选筛选题复测

**运行完成情况**　8 道原题各运行一次，共 24 次真实模型调用，8 题进入答题阶段。8/8 通过程序校验。

**证据复核结论**　正式答案命中 8/8（100.0%），完整通过 **8/8（100.0%）**。矩阵覆盖 79/79 对必要距离，答题提示覆盖 35/35 个必要候选。参考答案均待人工复核。本次为定向复测，统计仅涵盖这 8 题。

本轮固定原题、图和生成预算，使用当前工作区代码。普通关系题先保留主体类别的全部对象，再由 Gate 声明需要关闭的行列。对照[首轮基线](../report_before_answer_xgrammar.md)与[本次更新前的总报告](../report_before_gate8.md)时，需区分不同版本的实测记录。

## 分类索引

| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |
|---|---|---:|---:|---:|---:|
| 双参照距离约束 | [q0004](#q0004) [q0005](#q0005) | 2/2 | 2/2 | 2/2（100.0%） | 86.607 |
| 三参照距离约束 | [q0019](#q0019) [q0021](#q0021) | 2/2 | 2/2 | 2/2（100.0%） | 112.252 |
| 近似等距约束 | [q0028](#q0028) | 1/1 | 1/1 | 1/1（100.0%） | 86.562 |
| 距离排除约束 | [q0031](#q0031) [q0032](#q0032) [q0033](#q0033) | 3/3 | 3/3 | 3/3（100.0%） | 112.508 |

逐题总耗时合计 821.803 秒，平均 102.725 秒。计时从下游接收单题至该题写盘，含模型调用、工具和校验。加载、释放、报告复核另计。各阶段耗时仅统计该轮模型调用。详见[逐题 CSV](timings.csv)和[分组 CSV](groups.csv)。

**读表说明**　以本轮正式 answer 中的对象 ID 及映射出的 HBB 计分。必要距离由独立的题库参考记录确定，逐个核对 HBB 中心距、实际矩阵行列和原始关系。完整通过要求命中目标、通过程序校验、参照顺序正确、矩阵和答题提示覆盖全部必要候选。横线表示该步没有记录。

**看图说明**　点击可放大。左图为原图，中图为本轮 Board，行是主体，列是参照。绿色为开启的关系格，灰蓝为自身，浅灰为关闭。格内距离显示一位小数，复核使用原始精度。右图为题库证据图，仅供复核。

<details>
<summary>运行配置与原始记录</summary>

使用基于 a1ed8902 修改选板和 Gate 的 D_graph_board 下游，模型 Qwen4-35B-A3B，六张 A100，seed 42，温度 0，关闭思考。上下文上限 40,960，规划和 Gate 各 1,024，答题上限 2,048。未调用上游或回放旧响应。题库指定的 graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl 按题号抽取 8 行，字节不变。模型只接收当前阶段的题干、知识库、节点、定位计划与按需投影或工具结果。

采用 spatial_v2 和 spatial_answers_v2。逐项核对输入 SHA-256、源码哈希、各轮用户输入和投影中完整的节点、原始关系字典及元数据。规划轮中 16/16 次使用 XGrammar。逐轮保留原始顺序及 requirements，缺省时标横线。

[题目与哈希](selection.json) · [固定图输入](inputs.jsonl) · [下游改动](downstream.patch) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核脚本](review_run.py) · [复核明细](review.json)

**run1**　后端加载 268.019 秒，完成 8 题。[时间记录](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [汇总](run1/summary.json) · [正式答案](run1/answers.jsonl)

</details>

## 逐题耗时与结果

| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |
|---|---:|---:|---:|---:|---:|---|---|---|
| [q0004 · A2-03](#q0004) | 23.807 | 6.747 | 62.155 | 92.769 | 147 → 10 | answered | 命中 | 通过 |
| [q0005 · A2-04](#q0005) | 18.277 | 5.272 | 56.860 | 80.446 | 70 → 6 | answered | 命中 | 通过 |
| [q0019 · SC-M01](#q0019) | 27.553 | 6.005 | 78.276 | 111.879 | 196 → 15 | answered | 命中 | 通过 |
| [q0021 · SC-M03](#q0021) | 29.839 | 5.457 | 77.302 | 112.625 | 147 → 12 | answered | 命中 | 通过 |
| [q0028 · SC-E05](#q0028) | 25.838 | 5.426 | 55.273 | 86.562 | 105 → 8 | answered | 命中 | 通过 |
| [q0031 · SC-X03](#q0031) | 23.884 | 5.203 | 67.575 | 96.686 | 70 → 6 | answered | 命中 | 通过 |
| [q0032 · SC-X04](#q0032) | 26.554 | 5.931 | 90.057 | 122.569 | 196 → 12 | answered | 命中 | 通过 |
| [q0033 · SC-X05](#q0033) | 22.682 | 5.589 | 89.971 | 118.268 | 147 → 10 | answered | 命中 | 通过 |

<a id="q0004"></a>

## q0004 · A2-03 · 双参照距离约束

**原题**　Use the topmost boat and the bottommost boat as references. Which other boat is within 325 pixels of both references (inclusive)? Determine positions and Euclidean distances using horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最下方的两艘船为参照。哪艘其他船到两个参照的距离均不超过 325 像素？按水平框中心判断位置并计算欧氏距离，返回水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/20809.jpg"><img src="images/20809.jpg" alt="原图" width="300"></a> | <a href="views/q0004_board.svg"><img src="views/q0004_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-A2-03.png"><img src="views/dior-difficult-A2-03.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-A2-03.json)**　o005，HBB [280, 476, 381, 503]
- **[模型提交](run1/samples/0001_dior-difficult-A2-03/steps.json)**　["o005"]
- **[实际结果](run1/samples/0001_dior-difficult-A2-03/answer.json)**　answered。o005，HBB [[280.0, 476.0, 381.0, 503.0]]。完整通过。

**报告复核**　参照顺序为 o001、o007。目标 o005 到各参照的中心距为 292.65、261.55 px。必要中心距 10/10 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 10 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-A2-03_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o007"}

**矩阵范围**　5 行 × 2 列。行对象为 o002、o003、o004、o005、o006，列对象为 o001、o007。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o001", "o007"], "closed_columns": ["o002", "o003", "o004", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0001_dior-difficult-A2-03/steps.json) | 选板与定位计划 | — | xgrammar | 2122 / 137 | 23.807 | selected |
| [第 2 轮](run1/samples/0001_dior-difficult-A2-03/steps.json) | Gate 提案 | — | xgrammar | 3598 / 33 | 6.747 | planned |
| [第 3 轮](run1/samples/0001_dior-difficult-A2-03/steps.json) | 提交答案 | — | xgrammar | 6044 / 430 | 62.155 | answered |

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

[请求与响应](run1/samples/0001_dior-difficult-A2-03/steps.json) · [定位与投影](run1/samples/0001_dior-difficult-A2-03/prepared.json) · [实际答案](run1/samples/0001_dior-difficult-A2-03/answer.json) · [配置](run1/samples/0001_dior-difficult-A2-03/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;other boat, excluding the topmost and bottommost boats&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;topmost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;bottommost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 325 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 325 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Topmost boat is o001 (center y=197), bottommost boat is o007 (center y=750.5). Checking each candidate: o002 (65.5, 488.6) fails o007; o003 (106.5, 447.7) fails o007; o004 (157.4, 396.8) fails o007; o005 (292.7, 261.6) both ≤325; o006 (375.7, 178.6) fails o001. Only o005 is within 325 pixels of both references.&quot;,&quot;answer&quot;:[&quot;o005&quot;],&quot;reference_ids&quot;:[&quot;o001&quot;,&quot;o007&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[321.0, 197.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[347.5, 750.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[330.5, 489.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[280.0, 476.0, 381.0, 503.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:292.654233,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:261.553054,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0005"></a>

## q0005 · A2-04 · 双参照距离约束

**原题**　Use the leftmost boat and the rightmost boat as references. Which other boat is within 350 pixels of both references (inclusive)? Determine positions and Euclidean distances using horizontal bounding box centers. Return its horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最左侧和最右侧的两艘船为参照。哪艘其他船到两个参照的距离均不超过 350 像素？按水平框中心判断位置并计算欧氏距离，返回水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/17895.jpg"><img src="images/17895.jpg" alt="原图" width="300"></a> | <a href="views/q0005_board.svg"><img src="views/q0005_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-A2-04.png"><img src="views/dior-difficult-A2-04.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-A2-04.json)**　o001，HBB [440, 195, 497, 549]
- **[模型提交](run1/samples/0002_dior-difficult-A2-04/steps.json)**　["o001"]
- **[实际结果](run1/samples/0002_dior-difficult-A2-04/answer.json)**　answered。o001，HBB [[440.0, 195.0, 497.0, 549.0]]。完整通过。

**报告复核**　参照顺序为 o004、o003。目标 o001 到各参照的中心距为 312.56、255.73 px。必要中心距 6/6 对。答题提示覆盖 3/3 个必要候选。除自身外，矩阵有 6 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-A2-04_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o004", "R2": "o003"}

**矩阵范围**　3 行 × 2 列。行对象为 o001、o002、o005，列对象为 o004、o003。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o003", "o004"], "closed_columns": ["o001", "o002", "o005"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0002_dior-difficult-A2-04/steps.json) | 选板与定位计划 | — | xgrammar | 2122 / 137 | 18.277 | selected |
| [第 2 轮](run1/samples/0002_dior-difficult-A2-04/steps.json) | Gate 提案 | — | xgrammar | 2920 / 33 | 5.272 | planned |
| [第 3 轮](run1/samples/0002_dior-difficult-A2-04/steps.json) | 提交答案 | — | xgrammar | 5351 / 405 | 56.860 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o004 | o003 |
|---|---|---|
| o001 | 312.557595 | 255.726905 |
| o002 | 407.599374 | 176.901809 |
| o005 | 155.500804 | 416.192263 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0002_dior-difficult-A2-04/steps.json) · [定位与投影](run1/samples/0002_dior-difficult-A2-04/prepared.json) · [实际答案](run1/samples/0002_dior-difficult-A2-04/answer.json) · [配置](run1/samples/0002_dior-difficult-A2-04/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;other boat, excluding the leftmost and rightmost boats&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;leftmost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;boat&quot;,&quot;description&quot;:&quot;rightmost boat&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;rightmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 350 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers ≤ 350 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Leftmost boat is o004 (center x=161.0), rightmost boat is o003 (center x=720.5). Among target candidates: o001 has dist 312.56 to o004 (≤350) and 255.73 to o003 (≤350) — both within threshold. o002 has dist 407.60 to o004 (&gt;350) — fails. o005 has dist 416.19 to o003 (&gt;350) — fails. Only o001 satisfies both conditions.&quot;,&quot;answer&quot;:[&quot;o001&quot;],&quot;reference_ids&quot;:[&quot;o004&quot;,&quot;o003&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[161.0, 316.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[720.5, 415.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[468.5, 372.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:312.557595,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o003&quot;,&quot;value&quot;:255.726905,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[440.0, 195.0, 497.0, 549.0]}]}</pre>

</details>


<a id="q0019"></a>

## q0019 · SC-M01 · 三参照距离约束

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" alt="原图" width="300"></a> | <a href="views/q0019_board.svg"><img src="views/q0019_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-M01.png"><img src="views/dior-difficult-SC-M01.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　o003，HBB [363, 288, 519, 429]
- **[模型提交](run1/samples/0003_dior-difficult-SC-M01/steps.json)**　["o003"]
- **[实际结果](run1/samples/0003_dior-difficult-SC-M01/answer.json)**　answered。o003，HBB [[363.0, 288.0, 519.0, 429.0]]。完整通过。

**报告复核**　参照顺序为 o001、o008、o005。目标 o003 到各参照的中心距为 312.01、335.23、262.02 px。必要中心距 15/15 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 15 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-M01_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o008", "R3": "o005"}

**矩阵范围**　5 行 × 3 列。行对象为 o002、o003、o004、o006、o007，列对象为 o001、o008、o005。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2", "R3"], "closed_rows": ["o001", "o005", "o008"], "closed_columns": ["o002", "o003", "o004", "o006", "o007"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0003_dior-difficult-SC-M01/steps.json) | 选板与定位计划 | — | xgrammar | 2143 / 201 | 27.553 | selected |
| [第 2 轮](run1/samples/0003_dior-difficult-SC-M01/steps.json) | Gate 提案 | — | xgrammar | 4218 / 33 | 6.005 | planned |
| [第 3 轮](run1/samples/0003_dior-difficult-SC-M01/steps.json) | 提交答案 | — | xgrammar | 6535 / 565 | 78.276 | answered |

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

[请求与响应](run1/samples/0003_dior-difficult-SC-M01/steps.json) · [定位与投影](run1/samples/0003_dior-difficult-SC-M01/prepared.json) · [实际答案](run1/samples/0003_dior-difficult-SC-M01/answer.json) · [配置](run1/samples/0003_dior-difficult-SC-M01/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;other airplane (excluding the leftmost, rightmost, and topmost ones)&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;leftmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;rightmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;rightmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;airplane&quot;,&quot;description&quot;:&quot;topmost airplane&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 425 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 400 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;horizontal bounding box center Euclidean distance at most 425 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;References: leftmost=o001 (center 129,360.5), rightmost=o008 (center 649.5,621), topmost=o005 (center 571,131). Checking each candidate against all three thresholds (≤425 from o001, ≤400 from o008, ≤425 from o005): o002 fails (459.5&gt;400 from o008), o003 passes all (312.0, 335.2, 262.0), o004 fails (475.2&gt;425 from o001), o006 fails (455.1&gt;400 from o008 and 599.6&gt;425 from o005), o007 fails (502.4&gt;425 from o005). Only o003 satisfies all conditions.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;reference_ids&quot;:[&quot;o001&quot;,&quot;o008&quot;,&quot;o005&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[129.0, 360.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[649.5, 621.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[571.0, 131.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[441.0, 358.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[363.0, 288.0, 519.0, 429.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:312.00641,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:335.229026,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:262.023377,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0021"></a>

## q0021 · SC-M03 · 三参照距离约束

**原题**　Use the leftmost, rightmost and topmost tennis courts as references. Which other tennis court is at most 375 pixels from the first, 375 pixels from the second and 375 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的网球场为参照。其余网球场中，哪个到三个参照的距离分别不超过 375、375、375 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/03361.jpg"><img src="images/03361.jpg" alt="原图" width="300"></a> | <a href="views/q0021_board.svg"><img src="views/q0021_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-M03.png"><img src="views/dior-difficult-SC-M03.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-M03.json)**　o007，HBB [296, 141, 430, 353]
- **[模型提交](run1/samples/0004_dior-difficult-SC-M03/steps.json)**　["o007"]
- **[实际结果](run1/samples/0004_dior-difficult-SC-M03/answer.json)**　answered。o007，HBB [[296.0, 141.0, 430.0, 353.0]]。完整通过。

**报告复核**　参照顺序为 o004、o005、o001。目标 o007 到各参照的中心距为 332.56、300.51、151.58 px。必要中心距 12/12 对。答题提示覆盖 4/4 个必要候选。除自身外，矩阵有 12 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-M03_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → evidence。

**实际参照绑定**　{"R1": "o004", "R2": "o005", "R3": "o001"}

**矩阵范围**　4 行 × 3 列。行对象为 o002、o003、o006、o007，列对象为 o004、o005、o001。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2", "R3"], "closed_rows": ["o001", "o004", "o005"], "closed_columns": ["o002", "o003", "o006", "o007"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0004_dior-difficult-SC-M03/steps.json) | 选板与定位计划 | — | xgrammar | 2145 / 216 | 29.839 | selected |
| [第 2 轮](run1/samples/0004_dior-difficult-SC-M03/steps.json) | Gate 提案 | — | xgrammar | 3895 / 33 | 5.457 | planned |
| [第 3 轮](run1/samples/0004_dior-difficult-SC-M03/steps.json) | 提交答案 | — | xgrammar | 6217 / 563 | 77.302 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o004 | o005 | o001 |
|---|---|---|---|
| o002 | 300.986711 | 334.073345 | 424.650444 |
| o003 | 150.37287 | 422.916067 | 333.767883 |
| o006 | 421.544778 | 151.109232 | 300.986711 |
| o007 | 332.555259 | 300.507903 | 151.58496 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0004_dior-difficult-SC-M03/steps.json) · [定位与投影](run1/samples/0004_dior-difficult-SC-M03/prepared.json) · [实际答案](run1/samples/0004_dior-difficult-SC-M03/answer.json) · [配置](run1/samples/0004_dior-difficult-SC-M03/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;tennis court that is not the leftmost, rightmost, or topmost one&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;leftmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;rightmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;rightmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;topmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 375 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 375 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 375 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;The leftmost court is o004 (center x=146), the rightmost is o005 (center x=655), and the topmost is o001 (center y=104). We check the target candidates (o002, o003, o006, o007) to see which one is at most 375 pixels from all three references. For o002: dist to o004 is 300.99 &lt;= 375, dist to o005 is 334.07 &lt;= 375, but dist to o001 is 424.65 &gt; 375. For o003: dist to o005 is 422.92 &gt; 375. For o006: dist to o004 is 421.54 &gt; 375. For o007: dist to o004 is 332.56 &lt;= 375, dist to o005 is 300.51 &lt;= 375, and dist to o001 is 151.58 &lt;= 375. Thus, o007 is the only target satisfying all conditions.&quot;,&quot;answer&quot;:[&quot;o007&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[146.0, 499.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[655.0, 318.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[216.0, 210.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[363.0, 247.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o007&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:332.555259,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o007&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:300.507903,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o007&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:151.58496,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0028"></a>

## q0028 · SC-E05 · 近似等距约束

**原题**　Which other wind turbine is approximately equidistant from the topmost wind turbine and the leftmost wind turbine? The absolute difference between the two distances must be at most 25 pixels. Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的风机为参照。其余风机中，哪个到两者的距离近似相等，即两段距离之差的绝对值不超过 25 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/08959.jpg"><img src="images/08959.jpg" alt="原图" width="300"></a> | <a href="views/q0028_board.svg"><img src="views/q0028_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-E05.png"><img src="views/dior-difficult-SC-E05.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-E05.json)**　o003，HBB [371, 327, 399, 360]
- **[模型提交](run1/samples/0005_dior-difficult-SC-E05/steps.json)**　["o003"]
- **[实际结果](run1/samples/0005_dior-difficult-SC-E05/answer.json)**　answered。o003，HBB [[371.0, 327.0, 399.0, 360.0]]。完整通过。

**报告复核**　参照顺序为 o001、o004。目标 o003 到各参照的中心距为 276.97、276.86 px。两距离相差 0.11 px。必要中心距 8/8 对。答题提示覆盖 4/4 个必要候选。除自身外，矩阵有 8 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-E05_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → evidence。

**实际参照绑定**　{"R1": "o001", "R2": "o004"}

**矩阵范围**　4 行 × 2 列。行对象为 o002、o003、o005、o006，列对象为 o001、o004。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o001", "o004"], "closed_columns": ["o002", "o003", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0005_dior-difficult-SC-E05/steps.json) | 选板与定位计划 | — | xgrammar | 2134 / 180 | 25.838 | selected |
| [第 2 轮](run1/samples/0005_dior-difficult-SC-E05/steps.json) | Gate 提案 | — | xgrammar | 3093 / 33 | 5.426 | planned |
| [第 3 轮](run1/samples/0005_dior-difficult-SC-E05/steps.json) | 提交答案 | — | xgrammar | 5504 / 374 | 55.273 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o004 |
|---|---|---|
| o002 | 297.399143 | 560.451827 |
| o003 | 276.966153 | 276.859621 |
| o005 | 537.330904 | 336.431271 |
| o006 | 674.686779 | 230.046191 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0005_dior-difficult-SC-E05/steps.json) · [定位与投影](run1/samples/0005_dior-difficult-SC-E05/prepared.json) · [实际答案](run1/samples/0005_dior-difficult-SC-E05/answer.json) · [配置](run1/samples/0005_dior-difficult-SC-E05/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;other wind turbine (excluding the topmost and leftmost ones)&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;topmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;wind_turbine&quot;,&quot;description&quot;:&quot;leftmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers, threshold 25 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers, threshold 25 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;absolute difference between the two distances must be at most 25 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;The topmost wind turbine is o001 (center y=86.0) and the leftmost is o004 (center x=186.5). We calculate the distance from each candidate to o001 and o004. For o003: dist(o003, o001) = 276.97 px, dist(o003, o004) = 276.86 px. The absolute difference is |276.97 - 276.86| = 0.11 px, which is well within the 25 px threshold. For other candidates, the differences are much larger (e.g., o002 diff ~263 px). Thus, o003 is the target.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[283.0, 86.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[186.5, 536.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[385.0, 343.5]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:276.966153,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:276.859621,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0031"></a>

## q0031 · SC-X03 · 距离排除约束

**原题**　Use the bottommost storage tank and the leftmost storage tank as references. From the other storage tanks, keep those at most 425 pixels from the first reference. Exclude any that are 375 pixels or less from the second. Which storage tank remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最下方和最左侧的储罐为第一、第二参照。在其余储罐中，先选出到第一参照不超过 425 像素的目标，再排除到第二参照不超过 375 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/07174.jpg"><img src="images/07174.jpg" alt="原图" width="300"></a> | <a href="views/q0031_board.svg"><img src="views/q0031_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-X03.png"><img src="views/dior-difficult-SC-X03.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-X03.json)**　o003，HBB [591, 405, 733, 540]
- **[模型提交](run1/samples/0006_dior-difficult-SC-X03/steps.json)**　["o003"]
- **[实际结果](run1/samples/0006_dior-difficult-SC-X03/answer.json)**　answered。o003，HBB [[591.0, 405.0, 733.0, 540.0]]。完整通过。

**报告复核**　参照顺序为 o005、o001。目标 o003 到各参照的中心距为 203.09、489.12 px。排除了 o002。必要中心距 6/6 对。答题提示覆盖 3/3 个必要候选。除自身外，矩阵有 6 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-X03_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → evidence。

**实际参照绑定**　{"R1": "o005", "R2": "o001"}

**矩阵范围**　3 行 × 2 列。行对象为 o002、o003、o004，列对象为 o005、o001。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o001", "o005"], "closed_columns": ["o002", "o003", "o004"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0006_dior-difficult-SC-X03/steps.json) | 选板与定位计划 | — | xgrammar | 2151 / 171 | 23.884 | selected |
| [第 2 轮](run1/samples/0006_dior-difficult-SC-X03/steps.json) | Gate 提案 | — | xgrammar | 2800 / 33 | 5.203 | planned |
| [第 3 轮](run1/samples/0006_dior-difficult-SC-X03/steps.json) | 提交答案 | — | xgrammar | 5206 / 500 | 67.575 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o005 | o001 |
|---|---|---|
| o002 | 314.085975 | 252.097203 |
| o003 | 203.088651 | 489.123706 |
| o004 | 528.685398 | 587.020656 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0006_dior-difficult-SC-X03/steps.json) · [定位与投影](run1/samples/0006_dior-difficult-SC-X03/prepared.json) · [实际答案](run1/samples/0006_dior-difficult-SC-X03/answer.json) · [配置](run1/samples/0006_dior-difficult-SC-X03/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;storage_tank&quot;,&quot;description&quot;:&quot;storage tank that is not the bottommost and not the leftmost, at most 425 pixels from R1 and more than 375 pixels from R2&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;storage_tank&quot;,&quot;description&quot;:&quot;bottommost storage tank&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;storage_tank&quot;,&quot;description&quot;:&quot;leftmost storage tank&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 425 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers more than 375 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Reference 1 (bottommost) is o005, Reference 2 (leftmost) is o001. Candidates are o002, o003, o004. Step 1: Keep those at most 425 px from o005. o002 (314.09 px) passes, o003 (203.09 px) passes, o004 (528.69 px) fails. Step 2: Exclude those 375 px or less from o001. o002 (252.10 px) is excluded. o003 (489.12 px) is kept. Only o003 remains.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[668.0, 675.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[173.0, 483.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[591.0, 405.0, 733.0, 540.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:203.088651,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:489.123706,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o002&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:314.085975,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o002&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:252.097203,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o004&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o005&quot;,&quot;value&quot;:528.685398,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0032"></a>

## q0032 · SC-X04 · 距离排除约束

**原题**　Use the leftmost basketball court and the bottommost basketball court as references. From the other basketball courts, keep those at most 250 pixels from the first reference. Exclude any that are 175 pixels or less from the second. Which basketball court remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最左侧和最下方的篮球场为第一、第二参照。在其余篮球场中，先选出到第一参照不超过 250 像素的目标，再排除到第二参照不超过 175 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/12487.jpg"><img src="images/12487.jpg" alt="原图" width="300"></a> | <a href="views/q0032_board.svg"><img src="views/q0032_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-X04.png"><img src="views/dior-difficult-SC-X04.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-X04.json)**　o005，HBB [301, 260, 457, 380]
- **[模型提交](run1/samples/0007_dior-difficult-SC-X04/steps.json)**　["o005"]
- **[实际结果](run1/samples/0007_dior-difficult-SC-X04/answer.json)**　answered。o005，HBB [[301.0, 260.0, 457.0, 380.0]]。完整通过。

**报告复核**　参照顺序为 o007、o008。目标 o005 到各参照的中心距为 215.35、220.30 px。排除了 o003、o004。必要中心距 12/12 对。答题提示覆盖 6/6 个必要候选。除自身外，矩阵有 12 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-X04_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o007", "R2": "o008"}

**矩阵范围**　6 行 × 2 列。行对象为 o001、o002、o003、o004、o005、o006，列对象为 o007、o008。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o007", "o008"], "closed_columns": ["o001", "o002", "o003", "o004", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0007_dior-difficult-SC-X04/steps.json) | 选板与定位计划 | — | xgrammar | 2151 / 177 | 26.554 | selected |
| [第 2 轮](run1/samples/0007_dior-difficult-SC-X04/steps.json) | Gate 提案 | — | xgrammar | 4106 / 33 | 5.931 | planned |
| [第 3 轮](run1/samples/0007_dior-difficult-SC-X04/steps.json) | 提交答案 | — | xgrammar | 6537 / 643 | 90.057 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o007 | o008 |
|---|---|---|
| o001 | 394.327592 | 360.142333 |
| o002 | 313.826783 | 270.748038 |
| o003 | 208.583916 | 135.69451 |
| o004 | 125.787519 | 135.271024 |
| o005 | 215.347394 | 220.300363 |
| o006 | 307.705216 | 311.514446 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0007_dior-difficult-SC-X04/steps.json) · [定位与投影](run1/samples/0007_dior-difficult-SC-X04/prepared.json) · [实际答案](run1/samples/0007_dior-difficult-SC-X04/answer.json) · [配置](run1/samples/0007_dior-difficult-SC-X04/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;basketballcourt&quot;,&quot;description&quot;:&quot;basketball court that is not the leftmost and not the bottommost, at most 250 pixels from the leftmost court, and more than 175 pixels from the bottommost court&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;basketballcourt&quot;,&quot;description&quot;:&quot;leftmost basketball court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;basketballcourt&quot;,&quot;description&quot;:&quot;bottommost basketball court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 250 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers more than 175 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Reference R1 (leftmost) is o007 and R2 (bottommost) is o008. Candidates are o001-o006. Step 1: Keep those at most 250 px from o007. Distances: o001=394.3, o002=313.8, o003=208.6, o004=125.8, o005=215.3, o006=307.7. Only o003, o004, o005 pass. Step 2: Exclude those 175 px or less from o008. Distances: o003=135.7 (&lt;=175, excluded), o004=135.3 (&lt;=175, excluded), o005=220.3 (&gt;175, kept). Only o005 remains.&quot;,&quot;answer&quot;:[&quot;o005&quot;],&quot;reference_ids&quot;:[&quot;o007&quot;,&quot;o008&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[280.5, 511.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[367.5, 540.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[379.0, 320.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o005&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[301.0, 260.0, 457.0, 380.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:215.347394,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:220.300363,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:208.583916,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:135.69451,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o004&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:125.787519,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o004&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:135.271024,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>


<a id="q0033"></a>

## q0033 · SC-X05 · 距离排除约束

**原题**　Use the topmost tennis court and the leftmost tennis court as references. From the other tennis courts, keep those at most 325 pixels from the first reference. Exclude any that are 275 pixels or less from the second. Which tennis court remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的网球场为第一、第二参照。在其余网球场中，先选出到第一参照不超过 325 像素的目标，再排除到第二参照不超过 275 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/09655.jpg"><img src="images/09655.jpg" alt="原图" width="300"></a> | <a href="views/q0033_board.svg"><img src="views/q0033_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-X05.png"><img src="views/dior-difficult-SC-X05.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-X05.json)**　o001，HBB [460, 161, 551, 357]
- **[模型提交](run1/samples/0008_dior-difficult-SC-X05/steps.json)**　["o001"]
- **[实际结果](run1/samples/0008_dior-difficult-SC-X05/answer.json)**　answered。o001，HBB [[460.0, 161.0, 551.0, 357.0]]。完整通过。

**报告复核**　参照顺序为 o007、o002。目标 o001 到各参照的中心距为 256.63、413.40 px。排除了 o006。必要中心距 10/10 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 10 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-X05_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o007", "R2": "o002"}

**矩阵范围**　5 行 × 2 列。行对象为 o001、o003、o004、o005、o006，列对象为 o007、o002。

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o002", "o007"], "closed_columns": ["o001", "o003", "o004", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0008_dior-difficult-SC-X05/steps.json) | 选板与定位计划 | — | xgrammar | 2151 / 172 | 22.682 | selected |
| [第 2 轮](run1/samples/0008_dior-difficult-SC-X05/steps.json) | Gate 提案 | — | xgrammar | 3687 / 33 | 5.589 | planned |
| [第 3 轮](run1/samples/0008_dior-difficult-SC-X05/steps.json) | 提交答案 | — | xgrammar | 6103 / 670 | 89.971 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o007 | o002 |
|---|---|---|
| o001 | 256.632032 | 413.401742 |
| o003 | 583.412376 | 552.58755 |
| o004 | 497.298703 | 412.442723 |
| o005 | 398.252433 | 552.767582 |
| o006 | 268.268522 | 149.013422 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0008_dior-difficult-SC-X05/steps.json) · [定位与投影](run1/samples/0008_dior-difficult-SC-X05/prepared.json) · [实际答案](run1/samples/0008_dior-difficult-SC-X05/answer.json) · [配置](run1/samples/0008_dior-difficult-SC-X05/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;the remaining tennis court after excluding those within 325 pixels of the topmost tennis court and those within 275 pixels of the leftmost tennis court&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;topmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;leftmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 325 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers more than 275 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Reference R1 (topmost) is o007 and R2 (leftmost) is o002. Candidates are o001, o003, o004, o005, o006. Step 1: Keep those at most 325 px from o007. o001 (256.63) and o006 (268.27) pass; o003 (583.41), o004 (497.30), o005 (398.25) are excluded. Step 2: Exclude any that are 275 px or less from o002. o001 is 413.40 px from o002 (passes), o006 is 149.01 px from o002 (excluded). Only o001 remains.&quot;,&quot;answer&quot;:[&quot;o001&quot;],&quot;reference_ids&quot;:[&quot;o007&quot;,&quot;o002&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[267.5, 163.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o002&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[130.5, 433.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[505.5, 259.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[460.0, 161.0, 551.0, 357.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:256.632032,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o002&quot;,&quot;value&quot;:413.401742,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o006&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:268.268522,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o006&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o002&quot;,&quot;value&quot;:149.013422,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:583.412376,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o004&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:497.298703,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:398.252433,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>
