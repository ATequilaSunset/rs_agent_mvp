# DIOR Spatial Difficult 1220 · q0022 下游复测

**运行完成情况**　当前下游对 q0022 原题执行一次 Qwen4 真实推理，程序状态为 answered。单题用时 131.757 秒，含调用、工具、校验和写盘，模型加载与释放另计。

**证据复核结论**　完整通过。本轮下游将模型提出的 `wind turbine` 匹配到图中的 `windmill`，按最左、最上、最下依次绑定 o004、o001、o008。度量 Board 保留 5 个候选与 3 个参照之间的全部 15 对距离。只有 o003 同时满足三个上限，提交框与参考框一致。模型在文字解释中先误判 o003，随后自行纠正，最终提交正确。 参考标注待人工审核。

## 分类索引

| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 |
|---|---|---:|---:|---:|
| 三参照距离约束 | [q0022 · SC-M04](#q0022) | 1/1 | 1/1 | 1/1 |

**读表说明**　将模型提交的对象 ID 映射到原图 HBB，与参考框精确比对。完整通过还要求程序接受、三个参照绑定顺序正确、所有候选进入答题提示且必要的中心距齐全。各阶段耗时只计模型调用。横线表示没有相关记录。

**看图说明**　点击可查看原图、实际 Board 和题库证据图。绿色格表示启用的候选行和参照列，浅灰为关闭，灰蓝为自身。图中距离保留一位小数，复核按原始精度计算。

<details>
<summary>运行配置与原始记录</summary>

本轮使用 Qwen4-35B-A3B 和 D_graph_board，关闭思考，seed 42，温度 0，上下文长度 40960。基于 a1ed8902 和工作区改动。仅输入原题与 spatial_v2 标注图，模型提交沿用 spatial_answers_v2。复核时检查源码、输入哈希、保留的原始边及 HBB 中心距。

[选题](selection.json) · [固定图](inputs.jsonl) · [工作区差异](downstream.patch) · [运行配置](profile.yaml) · [计时脚本](timed_downstream.py) · [计时表](timings.csv) · [复核脚本](review_run.py) · [复核明细](review.json)

**run1**　后端加载 293.505 秒，完成 1 题。[时间记录](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [汇总](run1/sample/summary.json) · [提交记录](run1/sample/answers.jsonl)

</details>

## 逐题耗时与结果

| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |
|---|---:|---:|---:|---:|---:|---|---|---|
| [q0022 · SC-M04](#q0022) | 37.694 | 7.112 | 86.868 | 131.757 | 196 → 15 | answered | 命中 | 通过 |

<a id="q0022"></a>

## q0022 · SC-M04 · 三参照距离约束

**原题**　Use the leftmost, topmost and bottommost wind turbines as references. Which other wind turbine is at most 650 pixels from the first, 550 pixels from the second and 650 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最上方和最下方的风机为参照。其余风机中，哪个到三个参照的距离分别不超过 650、550、650 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 题库证据图 |
|---|---|---|
| <a href="images/05177.jpg"><img src="images/05177.jpg" alt="原图" width="300"></a> | <a href="views/q0022_board.svg"><img src="views/q0022_board.svg" alt="Board" width="300"></a> | <a href="views/dior-difficult-SC-M04.png"><img src="views/dior-difficult-SC-M04.png" alt="题库证据图" width="300"></a> |

- **[参考答案](references/dior-difficult-SC-M04.json)**　o003，HBB [134, 444, 162, 469]
- **[模型提交](run1/sample/steps.json)**　["o003"]
- **[实际结果](run1/sample/answer.json)**　answered。o003，HBB [[134.0, 444.0, 162.0, 469.0]]。完整通过。

**报告复核**　参照顺序为 o004、o001、o008。目标 o003 到各参照的中心距为 186.98、378.15、601.44 px。必要中心距 15/15 对。答题提示覆盖 5/5 个必要候选。除自身外，矩阵有 15 个距离格，其中 0 个不在解题必需范围内。 [参考计算记录](references/dior-difficult-SC-M04_source.json)

**实际参照绑定**　{"R1": "o004", "R2": "o001", "R3": "o008"}

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/sample/steps.json) | 选板与定位计划 | — | xgrammar | 2138 / 207 | 37.694 | selected |
| [第 2 轮](run1/sample/steps.json) | Gate 提案 | — | xgrammar | 3901 / 33 | 7.112 | planned |
| [第 3 轮](run1/sample/steps.json) | 提交答案 | — | xgrammar | 6224 / 640 | 86.868 | answered |

<details><summary>投影矩阵与工具结果</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o004 | o001 | o008 |
|---|---|---|---|
| o002 | 374.937661 | 189.648359 | 707.256849 |
| o003 | 186.98262 | 378.145805 | 601.44368 |
| o005 | 716.966701 | 522.655718 | 559.557191 |
| o006 | 623.417196 | 594.895999 | 376.005319 |
| o007 | 549.339831 | 694.794934 | 185.954968 |

</details>


<details><summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/sample/steps.json) · [定位与投影](run1/sample/prepared.json) · [实际答案](run1/sample/answer.json) · [配置](run1/sample/config.json)

**选板与定位计划**

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;wind turbine that is not the leftmost, topmost, or bottommost one&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;leftmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;topmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;bottommost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 650 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 550 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 650 pixels&quot;}]}</pre>

**Gate 提案**

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

**提交答案**

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;References are o004 (leftmost, center x=124.5), o001 (topmost, center y=78.5), and o008 (bottommost, center y=738.0). Checking each candidate against the three distance thresholds (≤650 from o004, ≤550 from o001, ≤650 from o008): o002 fails (707.26 &gt; 650 from o008); o003 fails (378.15 ≤ 550 ok, but 601.44 ≤ 650 ok, 186.98 ≤ 650 ok — wait, 378.15 ≤ 550 yes, 601.44 ≤ 650 yes, 186.98 ≤ 650 yes — actually o003 passes all three); o005 fails (716.97 &gt; 650 from o004); o006 fails (623.42 ≤ 650 ok, 594.90 &gt; 550 from o001); o007 fails (694.79 &gt; 550 from o001). Only o003 satisfies all constraints.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;reference_ids&quot;:[&quot;o004&quot;,&quot;o001&quot;,&quot;o008&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[124.5, 642.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[158.5, 78.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[679.5, 738.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[148.0, 456.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[134.0, 444.0, 162.0, 469.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:186.98262,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:378.145805,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:601.44368,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>
