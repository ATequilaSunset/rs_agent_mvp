# q0033 · Gate 输出约束单题复测

**运行完成情况**　使用未改写的原题与固定图，完成 1 次独立复测，真实调用 3 轮。程序状态为 answered。

**证据复核结论**　保留了 10/10 对必要距离，完整通过 1/1。此项单独记录，不替换[首次运行](../report.md#q0033)的结果。

首次运行的定位结果没有报错，Gate 仍通过 needs_evidence 输出解释，未提交关闭规则。这轮仅调整 Gate 提示和输出约束。定位成功时必须提交 Gate，定位失败时才允许模型报告证据不足。关系缺测仍由投影程序检查。

## 分类索引

| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |
|---|---|---:|---:|---:|---:|
| 距离排除约束 | [q0033](#q0033) | 1/1 | 1/1 | 1/1（100.0%） | 131.969 |

逐题总耗时合计 131.969 秒，平均 131.969 秒。计时从下游接收单题至该题写盘，含模型调用、工具和校验。加载、释放、报告复核另计。各阶段耗时仅统计该轮模型调用。详见[逐题 CSV](timings.csv)和[分组 CSV](groups.csv)。

**读表说明**　以本轮正式 answer 中的对象 ID 及映射出的 HBB 计分。必要距离由独立的题库参考记录确定，逐个核对 HBB 中心距、实际矩阵行列和原始关系。完整通过要求命中目标、通过程序校验、参照顺序正确、矩阵和答题提示覆盖全部必要候选。横线表示该步没有记录。

**看图说明**　点击可放大。左图为原图，中图为本轮 Board，行是主体，列是参照。绿色为开启的关系格，灰蓝为自身，浅灰为关闭。格内距离显示一位小数，推理使用原始精度。右图为题库证据图，仅供复核。

<details>
<summary>运行配置与原始记录</summary>

使用基于 a1ed8902 修改选板和 Gate 的 D_graph_board 下游，模型 Qwen4-35B-A3B，六张 A100，seed 42，温度 0，关闭思考。上下文上限 40,960，规划和 Gate 各 1,024，答题上限 2,048。未调用上游或回放旧响应。题库指定的 graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl 抽取第 33 行，字节不变。模型只接收当前阶段的题干、知识库、节点、定位计划与按需投影或工具结果。

采用 spatial_v2 和 spatial_answers_v2。逐项核对输入 SHA-256、源码哈希、各轮用户输入和投影中完整的节点、原始关系字典及元数据。规划轮中 2/2 次使用 XGrammar。逐轮保留原始顺序及 requirements，缺省时标横线。

[题目与哈希](selection.json) · [固定图输入](inputs.jsonl) · [下游改动](downstream.patch) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核脚本](review_run.py) · [复核明细](review.json)

**run1**　后端加载 242.122 秒，完成 1 题。[时间记录](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [汇总](run1/sample/summary.json) · [正式答案](run1/sample/answers.jsonl)

</details>

## 逐题耗时与结果

| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |
|---|---:|---:|---:|---:|---:|---|---|---|
| [q0033 · SC-X05](#q0033) | 33.765 | 6.366 | 91.752 | 131.969 | 147 → 10 | answered | 命中 | 通过 |

<a id="q0033"></a>

## q0033 · SC-X05 · 距离排除约束

**原题**　Use the topmost tennis court and the leftmost tennis court as references. From the other tennis courts, keep those at most 325 pixels from the first reference. Exclude any that are 275 pixels or less from the second. Which tennis court remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的网球场为第一、第二参照。在其余网球场中，先选出到第一参照不超过 325 像素的目标，再排除到第二参照不超过 275 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/09655.jpg"><img src="images/09655.jpg" alt="原图" width="300"></a> | <a href="views/q0033_board.svg"><img src="views/q0033_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-X05.png"><img src="views/dior-difficult-SC-X05.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-X05.json)**　o001，HBB [460, 161, 551, 357]
- **[模型提交](run1/sample/steps.json)**　["o001"]
- **[实际结果](run1/sample/answer.json)**　answered。o001，HBB [[460.0, 161.0, 551.0, 357.0]]。完整通过。

**报告复核**　参照顺序为 o007、o002。目标 o001 到各参照的中心距为 256.63、413.40 px。排除了 o006。必要中心距 10/10 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 10 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-X05_source.json)

**答题解码**　xgrammar。原始字段顺序为 answer_type → reason → answer → reference_ids → evidence。

**实际参照绑定**　{"R1": "o007", "R2": "o002"}

**关闭记录**　[{"board": "metric", "roles": ["R1", "R2"], "closed_rows": ["o002", "o007"], "closed_columns": ["o001", "o003", "o004", "o005", "o006"]}]

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/sample/steps.json) | 选板与定位计划 | — | xgrammar | 2151 / 172 | 33.765 | selected |
| [第 2 轮](run1/sample/steps.json) | Gate 提案 | — | xgrammar | 3687 / 33 | 6.366 | planned |
| [第 3 轮](run1/sample/steps.json) | 提交答案 | — | xgrammar | 6103 / 670 | 91.752 | answered |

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

[请求与响应](run1/sample/steps.json) · [定位与投影](run1/sample/prepared.json) · [实际答案](run1/sample/answer.json) · [配置](run1/sample/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;the remaining tennis court after excluding those within 325 pixels of the topmost tennis court and those within 275 pixels of the leftmost tennis court&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;topmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;tennis_court&quot;,&quot;description&quot;:&quot;leftmost tennis court&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 325 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers more than 275 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;Reference R1 (topmost) is o007 and R2 (leftmost) is o002. Candidates are o001, o003, o004, o005, o006. Step 1: Keep those at most 325 px from o007. o001 (256.63) and o006 (268.27) pass; o003 (583.41), o004 (497.30), o005 (398.25) are excluded. Step 2: Exclude any that are 275 px or less from o002. o001 is 413.40 px from o002 (passes), o006 is 149.01 px from o002 (excluded). Only o001 remains.&quot;,&quot;answer&quot;:[&quot;o001&quot;],&quot;reference_ids&quot;:[&quot;o007&quot;,&quot;o002&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o007&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[267.5, 163.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o002&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[130.5, 433.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[505.5, 259.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[460.0, 161.0, 551.0, 357.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:256.632032,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o001&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o002&quot;,&quot;value&quot;:413.401742,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o006&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:268.268522,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o006&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o002&quot;,&quot;value&quot;:149.013422,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:583.412376,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o004&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:497.298703,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o005&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o007&quot;,&quot;value&quot;:398.252433,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>
