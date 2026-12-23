# DIOR Spatial Difficult · Graph-Board 默认入口验证

**运行完成情况**　独立下游命令未传策略参数。仅运行 q0022，实际策略为 D_graph_board，路径为 graph_board，状态为 answered。模型调用合计 116.520 秒，不含权重加载、程序投影及写盘。

**证据复核结论**　完整通过 1/1。实际保留必要距离 15/15 对。使用题库标注图，参考答案待人工审核。本次未运行上游或全量评测。

## 分类索引

三参照距离约束 · [q0022 / SC-M04](#q0022)

**读表和看图说明**　动作表按实际调用顺序记录，耗时为单次调用秒数。点击图片可放大。Board 的行表示候选，列表示参照，绿色表示已打开，灰蓝表示自身，浅灰表示关闭。图中距离保留一位小数，报告按原始精度复核。

<details><summary>运行配置与原始记录</summary>

Qwen4-35B-A3B，温度 0，关闭思考，规划 1024 token，答题 2048 token。基于 5e084279 与本地改动。

[实际命令](command.txt) · [下游改动](downstream.patch) · [部署配置](profile.yaml) · [启动日志](run.log) · [设备](run/runtime/runtime.json) · [推理配置](run/config.json) · [汇总](run/summary.json) · [图](graph.json) · [复核代码](review.py)

</details>

<a id="q0022"></a>

## q0022 · SC-M04 · 三参照距离约束

**原题**　Use the leftmost, topmost and bottommost wind turbines as references. Which other wind turbine is at most 650 pixels from the first, 550 pixels from the second and 650 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最上方和最下方的风机为参照。其余风机中，哪个到三个参照的距离分别不超过 650、550、650 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 标注证据图 |
|---|---|---|
| <a href="original.jpg"><img src="original.jpg" width="300" alt="原图"></a> | <a href="views/q0022_board.svg"><img src="views/q0022_board.svg" width="300" alt="Board"></a> | <a href="evidence.png"><img src="evidence.png" width="300" alt="标注证据图"></a> |

- [参考答案](reference.json)　[[134.0, 444.0, 162.0, 469.0]]
- [实际结果](run/answer.json)　answered，模型提交 ["o003"]，对应 HBB [[134.0, 444.0, 162.0, 469.0]]

**报告复核**　[实际绑定及投影](run/prepared.json)为 {"R1": "o004", "R2": "o001", "R3": "o008"}。复核按 HBB 中心确定最左、最上、最下参照为 o004、o001、o008。原图 196 条关系，投影保留 15 条。唯一满足 650、550、650 像素三个上限的目标为 o003，对应中心距离分别为 186.98、378.15、601.44 像素。

| 轮次 | 动作 | requirements | 输入 token | 输出 token | 秒 | 状态 |
|---|---|---|---:|---:|---:|---|
| [第 1 轮](run/steps.json) | board_selection | — | 2138 | 207 | 33.549 | selected |
| [第 2 轮](run/steps.json) | board_gating | — | 3901 | 33 | 6.655 | planned |
| [第 3 轮](run/steps.json) | answer | — | 6224 | 640 | 76.316 | answered |

<details><summary>实际矩阵与模型原文</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o004 | o001 | o008 |
|---|---|---|---|
| o002 | 374.937661 | 189.648359 | 707.256849 |
| o003 | 186.98262 | 378.145805 | 601.44368 |
| o005 | 716.966701 | 522.655718 | 559.557191 |
| o006 | 623.417196 | 594.895999 | 376.005319 |
| o007 | 549.339831 | 694.794934 | 185.954968 |

<pre>{&quot;target&quot;:{&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;wind turbine that is not the leftmost, topmost, or bottommost one&quot;},&quot;references&quot;:[{&quot;role_id&quot;:&quot;R1&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;leftmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;leftmost&quot;}]},{&quot;role_id&quot;:&quot;R2&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;topmost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;topmost&quot;}]},{&quot;role_id&quot;:&quot;R3&quot;,&quot;category&quot;:&quot;wind turbine&quot;,&quot;description&quot;:&quot;bottommost wind turbine&quot;,&quot;operators&quot;:[{&quot;op&quot;:&quot;bottommost&quot;}]}],&quot;relations&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R1&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 650 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R2&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 550 pixels&quot;},{&quot;board&quot;:&quot;metric&quot;,&quot;subject&quot;:&quot;target&quot;,&quot;reference&quot;:&quot;R3&quot;,&quot;description&quot;:&quot;Euclidean distance between horizontal bounding box centers at most 650 pixels&quot;}]}</pre>

<pre>{&quot;revision&quot;:null,&quot;gates&quot;:[{&quot;board&quot;:&quot;metric&quot;,&quot;layers&quot;:[&quot;dist_center_px&quot;],&quot;close_rows&quot;:&quot;explicit_other_references&quot;,&quot;close_columns&quot;:&quot;non_references&quot;}]}</pre>

<pre>{&quot;answer_type&quot;:&quot;objects&quot;,&quot;reason&quot;:&quot;References are o004 (leftmost, center x=124.5), o001 (topmost, center y=78.5), and o008 (bottommost, center y=738.0). Checking each candidate against the three distance thresholds (≤650 from o004, ≤550 from o001, ≤650 from o008): o002 fails (707.26 &gt; 650 from o008); o003 fails (378.15 ≤ 550 ok, but 601.44 ≤ 650 ok, 186.98 ≤ 650 ok — wait, 378.15 ≤ 550 yes, 601.44 ≤ 650 yes, 186.98 ≤ 650 yes — actually o003 passes all three); o005 fails (716.97 &gt; 650 from o004); o006 fails (623.42 ≤ 650 ok, 594.90 &gt; 550 from o001); o007 fails (694.79 &gt; 550 from o001). Only o003 satisfies all constraints.&quot;,&quot;answer&quot;:[&quot;o003&quot;],&quot;reference_ids&quot;:[&quot;o004&quot;,&quot;o001&quot;,&quot;o008&quot;],&quot;evidence&quot;:[{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o004&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[124.5, 642.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o001&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[158.5, 78.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o008&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[679.5, 738.0]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;center&quot;,&quot;value&quot;:[148.0, 456.5]},{&quot;kind&quot;:&quot;node&quot;,&quot;object_id&quot;:&quot;o003&quot;,&quot;attribute&quot;:&quot;bbox&quot;,&quot;value&quot;:[134.0, 444.0, 162.0, 469.0]},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o004&quot;,&quot;value&quot;:186.98262,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o001&quot;,&quot;value&quot;:378.145805,&quot;unit&quot;:&quot;pixel&quot;},{&quot;kind&quot;:&quot;edge&quot;,&quot;source&quot;:&quot;o003&quot;,&quot;relation&quot;:&quot;dist_center_px&quot;,&quot;target&quot;:&quot;o008&quot;,&quot;value&quot;:601.44368,&quot;unit&quot;:&quot;pixel&quot;}]}</pre>

</details>
