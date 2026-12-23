# DIOR Spatial77 上游复盘｜新增 10 题

**9/10 题成功构图，28 轮决策均返回非空 `requirements`。** 以最终提取结果复核，5 题与题库相符，4 题不相符，C04 因目标飞机漏检且补检未执行，未构图。C39 在局部补检后多出两个飞机候选，C27 的场地误检改变了朝向计数。SR01 和 C26 的数值偏差分别为 46 平方像素、1.89 像素。本轮仅运行上游，未进入下游。

- **相符（5）**　[SR11 04 号棒球场距田径场最近](#sr11) · [SR22 最近的飞机在右下方](#sr22) · [SR26 最左侧风机的右上方有 4 台风机](#sr26) · [SR39 03 号船的掩码面积最大](#sr39) · [SR10 三个候选的两两夹角均在平行容差内](#sr10)
- **不相符（4）**　[C39 放大补检使右侧飞机候选从 2 个增至 4 个](#c39) · [SR01 储罐面积差比参考值小 46 平方像素](#sr01) · [C26 飞机旋转框长轴最大值比参考值小 1.89 像素](#c26) · [C27 额外 4 个旋转框改变网球场朝向计数](#c27)
- **未构图（1）**　[C04 漏检深灰色飞机，同类补检未执行](#c04)

**读表说明**　`requirements` 列按每轮原始顺序列出「类别 → 所需属性」，点击列名可查看决策记录。点击“实际结果”可查看原始提取结果。计数、排名、方向、面积差及框交并比由报告根据本轮输出复核。定位题以是否指向同一目标为准，同时列出框交并比。数值题按题干要求的精度比较。未给出容差时，保留实际偏差，未将其换算为端到端正确率。

**看图说明**　左侧为原图，右侧为动作结果，点击可放大。框号 01 对应本轮对象 `o001`，与题库编号各自独立。HBB 为水平框，中心点用于位置和距离计算。OBB 为旋转框，框内虚线表示长轴。SR01 和 SR39 的色块为 SAM3 掩码，C39 的竖直虚线是复核时添加的图像中线。表中带链接的轮次可查看当轮图像或校验记录。

本轮于 2026-12-18 从 DIOR Spatial77 [按题型抽取 10 题](selection.json)，覆盖 10 张不同原图，排除[上轮三题](../report.md)及其原图。模型只接收公开题干和原图，复核时另查题库参考记录。十条参考答案的人工复核状态均为 `pending`。[上游内置校验](run_001/validation.json)检查取证记录、声明的属性和构图一致性，无法判定检测框是否对应真实物体。

<details>
<summary>运行配置与原始记录</summary>

Qwen4-35B-A3B 使用工作区的 `react_extraction_zoom_thinking.yaml`，开启思考和局部放大。输入图片均为 800 × 800 像素，规划预览长边上限 1,024 像素。上下文上限 32,768 个 token，单轮决策上限 8,192 个 token，单次视觉属性输出上限 1,024 个 token。每题最多三次取证、两次局部放大和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 图协议和 `spatial_answers_v2` 答案协议。

批次推理耗时 51 分 52 秒，未计入模型加载。C04 取证失败使批次返回码为 1，十题记录均通过项目校验。推理结束后，Qwen4 与三个感知工具继续常驻 GPU，共占用约 116.6 GiB 显存。

十题由同一常驻会话调用工作区 `upstream_cli.run_samples` 串行执行。LAE-DINO 提供水平框，SAM3 提供实例掩码，OpenRSD 提供旋转框，Qwen4 根据已定位对象的裁剪图提取外观属性。各题目录下的 `input.json`、原图、提取结果、状态和动作记录均可单独查看。完整过程保留在 [run_001](run_001/samples/)。

[抽样与图片哈希](selection.json) · [运行配置](run_001/config.json) · [源码哈希](run_001/source_sha256.json) · [模型加载记录](runtime.json) · [运行时间与进程](execution.json) · [上游状态](run_001/report.json) · [推理日志](inference.log) · [下游完整性检查](run_001/downstream_integrity.json) · [结束后显存记录](resident_after.csv) · [常驻会话使用说明](../resident/README.md)

</details>

## SR11

**原题**　Find the baseball field above and to the left of the running track that has the shortest center-to-center distance to it.

**中文**　在田径场左上方的棒球场中，找出中心离田径场中心最近的一个。

<a href="SR11/12011.jpg"><img src="SR11/12011.jpg" alt="SR11 原图" width="33%"></a> <a href="action_views/SR11.png"><img src="action_views/SR11.png" alt="SR11 04 号棒球场距田径场最近" width="65%"></a>

- **[参考答案](SR11/reference.json)**　上方偏右的棒球场，水平框为 `[331, 116, 452, 237]`。
- **[实际结果（相符）](SR11/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR11/transition/graph.json)。以 05 号田径场为参照，左上方的 04、02、03 号棒球场中心距依次为 361.85、428.24、493.90 像素。**04 号最近**，水平框与参考框的交并比为 0.975。未进入下游。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR11/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR11.png) | `hbb_detect` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 检出 4 个棒球场和 1 个田径场，另保留 8 个网球场候选。 |
| 第 2 轮 | `finish` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 规划器确认四个棒球场均已定位，保留全部候选后结束。 |

## SR22

**原题**　In which direction is the center of the airplane closest to the topmost airplane relative to that airplane?

**中文**　找出距离最上方飞机最近的另一架飞机。它的中心位于最上方飞机中心的哪个方向？

<a href="SR22/13775.jpg"><img src="SR22/13775.jpg" alt="SR22 原图" width="33%"></a> <a href="action_views/SR22.png"><img src="action_views/SR22.png" alt="SR22 最近的飞机在右下方" width="65%"></a>

- **[参考答案](SR22/reference.json)**　右下方。
- **[实际结果（相符）](SR22/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR22/transition/graph.json)。最上方 01 号的中心约为（207.88，182.87）。最近的 04 号中心约为（595.11，282.44），相距 399.82 像素，位于 01 号的**右下方**。未进入下游。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR22/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR22.png) | `hbb_detect` | `airplane` → `bbox` | 检出 4 架飞机，记录每架飞机的水平框和中心坐标。 |
| 第 2 轮 | `finish` | `airplane` → `bbox` | 规划器检查图中四架飞机的定位证据后结束。 |

## SR26

**原题**　How many wind turbines are above and to the right of the leftmost wind turbine?

**中文**　最左侧风机的右上方有多少台风机？

<a href="SR26/14762.jpg"><img src="SR26/14762.jpg" alt="SR26 原图" width="33%"></a> <a href="action_views/SR26.png"><img src="action_views/SR26.png" alt="SR26 最左侧风机的右上方有 4 台风机" width="65%"></a>

- **[参考答案](SR26/reference.json)**　4 台。
- **[实际结果（相符）](SR26/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR26/transition/graph.json)。最左侧 01 号的中心约为（76.18，437.56）。02、03、04、05 号均位于其右上方，共 **4 台**。06 号在右下方。未进入下游。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR26/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR26.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测得到 6 个风机候选及其中心。 |
| 第 2 轮 | `finish` | `windmill` → `bbox` | 规划器逐一核对画面中的风机位置，确认六个候选都已定位。 |

## SR39

**原题**　Find the ship with the largest area.

**中文**　找出面积最大的船。

<a href="SR39/15347.jpg"><img src="SR39/15347.jpg" alt="SR39 原图" width="33%"></a> <a href="action_views/SR39.png"><img src="action_views/SR39.png" alt="SR39 03 号船的掩码面积最大" width="65%"></a>

- **[参考答案](SR39/reference.json)**　左侧码头的船，水平框为 `[12, 261, 127, 302]`。
- **[实际结果（相符）](SR39/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR39/transition/graph.json)。15 个船舶候选中，**03 号掩码最大**，面积为 3,911 平方像素。第二大的是 13 号，面积为 2,073 平方像素。03 号的水平框与参考框交并比为 0.965。未进入下游。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR39/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR39_r1.png) | `hbb_detect` | `ship` → `bbox`, `mask`, `area_px2` | 检出 15 个船舶候选，编号为 03 至 17。另有 2 个港口和 2 个车辆候选。 |
| [第 2 轮](action_views/SR39.png) | `segment_objects` | `ship` → `area_px2`, `bbox`, `mask` | SAM3 对全部 15 个船舶框分割，均返回掩码和面积。 |
| 第 3 轮 | `finish` | `ship` → `area_px2`, `bbox`, `mask` | 规划器确认每个船舶候选都有实测面积，结束取证。 |

## SR10

**原题**　Are the two bridges parallel?

**中文**　两座桥是否平行？

<a href="SR10/07674.jpg"><img src="SR10/07674.jpg" alt="SR10 原图" width="33%"></a> <a href="action_views/SR10.png"><img src="action_views/SR10.png" alt="SR10 三个候选的两两夹角均在平行容差内" width="65%"></a>

- **[参考答案](SR10/reference.json)**　平行。题库两座桥的无向夹角约为 1.47°。
- **[实际结果（相符）](SR10/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR10/transition/graph.json)。本轮检测到三个桥梁候选，01、02、03 号的无向长轴角度分别为 140.25°、142.68°、141.49°。任意两条长轴夹角均不超过 2.43°，在项目的 10° 容差内，**平行判断相符**。具体哪两个框对应题库的两座桥仍未确认。未进入下游。

**错误原因概述**

**第 2 轮补检请求被拒绝，第 3 轮取得额外轴向证据。** 规划器声明的类别只有 `bridge`，补检时却额外查询了 `overpass`，未通过类别校验。改为只查询桥梁并降低阈值后，候选数从 1 增至 3。这个局部问题没有改变平行判断，但不能据此确认桥梁数量。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR10/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR10_r1.png) | `obb_detect` | `bridge` → `bbox`, `axis_orientation_deg` | 置信度阈值为 0.3，只检测到图下方的 01 号桥。 |
| [第 2 轮](run_001/samples/dior-spatial-SR10/upstream/round_02/audit.json) | `obb_detect`（未通过） | `bridge` → `axis_orientation_deg`, `bbox` | 同时请求 `bridge` 与未声明的 `overpass`，被类别校验拒绝，消耗一次机会。 |
| [第 3 轮](action_views/SR10.png) | `obb_detect` | `bridge` → `axis_orientation_deg`, `bbox` | 改为仅请求 `bridge`，阈值降至 0.1，新增 02、03 号。 |
| 第 4 轮 | `finish`（只读） | `bridge` → `axis_orientation_deg`, `bbox` | 取证机会用尽，规划器保留三个具有有效轴向的候选。 |

## C39

**原题**　Using the vertical image midline, how many airplane centers lie in the left half and how many in the right half?

**中文**　以图像竖直中线为界，左右两半各有多少个飞机中心？

<a href="C39/15481.jpg"><img src="C39/15481.jpg" alt="C39 原图" width="33%"></a> <a href="action_views/C39.png"><img src="action_views/C39.png" alt="C39 放大补检使右侧飞机候选从 2 个增至 4 个" width="65%"></a>

- **[参考答案](C39/reference.json)**　左半 4 架，右半 2 架。
- **[实际结果（不相符）](C39/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-C39/transition/graph.json)。按最终的 8 个飞机框中心复核，**左半 4 架、右半 4 架**。04 号框跨过中线，但中心横坐标为 389.33，小于 400，归入左半。未进入下游。

**错误原因概述**

**首轮的左右计数与参考一致，第 3 轮局部补检在右侧新增了两个不应单独计数的飞机框。** 对照原图和[放大视图](run_001/samples/dior-spatial-C39/upstream/round_02/zoom.png)，12 号框覆盖航站楼屋顶和廊桥，13 号框落在已有 06 号飞机框内，只覆盖机头附近。上游保留了这两个候选，结束时只确认框和中心齐全，未排除误检和重复计数。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-C39/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C39_r1.png) | `hbb_detect` | `airplane` → `bbox`, `center` | 检出 6 个飞机候选，按中心复核为左 4、右 2。另有 5 个车辆候选。 |
| [第 2 轮](run_001/samples/dior-spatial-C39/upstream/round_02/zoom.png) | `zoom_in` | `airplane` → `bbox`, `center` | 规划器怀疑右侧廊桥附近漏检，放大原图区域 `[496, 184, 800, 432]`。 |
| [第 3 轮](action_views/C39.png) | `hbb_detect` | `airplane` → `bbox`, `center` | 在局部视图重新检测，映射回原图后新增 12、13 号飞机和 14、15 号车辆。 |
| 第 4 轮 | `finish` | `airplane` → `bbox`, `center` | 规划器接受 8 个飞机候选并结束。该轮生成 7,404 个 token，用时约 891 秒。 |

## SR01

**原题**　By how many square pixels is the lower storage tank larger than the upper storage tank?

**中文**　下方储罐的面积比上方储罐大多少平方像素？

<a href="SR01/03308.jpg"><img src="SR01/03308.jpg" alt="SR01 原图" width="33%"></a> <a href="action_views/SR01.png"><img src="action_views/SR01.png" alt="SR01 储罐面积差比参考值小 46 平方像素" width="65%"></a>

- **[参考答案](SR01/reference.json)**　11,953 平方像素。
- **[实际结果（不相符）](SR01/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-SR01/transition/graph.json)。按水平框中心区分上下，02 号在下，01 号在上。两者的掩码面积之差为 16,946 − 5,039 = **11,907 平方像素**，比参考值小 46 平方像素（约 0.38%）。未进入下游。

**错误原因概述**

**上下关系正确，差异来自第 2 轮的掩码面积。** 对照[题库逐罐面积](SR01/derived_answer_record.json)，上罐少 35 平方像素（参考 5,074），下罐少 81 平方像素（参考 17,027）。下罐少计更多，导致两罐面积差偏小。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-SR01/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR01_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `mask`, `area_px2` | 检出上方 01 号和下方 02 号储罐，中心纵坐标分别为 232.21、699.85。 |
| [第 2 轮](action_views/SR01.png) | `segment_objects` | `storagetank` → `bbox`, `mask`, `area_px2` | SAM3 根据两个框分别分割，面积为 5,039 和 16,946 平方像素。 |
| 第 3 轮 | `finish` | `storagetank` → `area_px2`, `bbox`, `mask` | 两个储罐都有掩码与面积，规划器接受结束。 |

## C26

**原题**　What is the length of the longest airplane OBB long axis, in pixels? Round to two decimal places.

**中文**　图中所有飞机的旋转框长轴长度最大值是多少像素？结果保留两位小数。

<a href="C26/14511.jpg"><img src="C26/14511.jpg" alt="C26 原图" width="33%"></a> <a href="action_views/C26.png"><img src="action_views/C26.png" alt="C26 飞机旋转框长轴最大值比参考值小 1.89 像素" width="65%"></a>

- **[参考答案](C26/reference.json)**　114.18 像素。
- **[实际结果（不相符）](C26/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-C26/transition/graph.json)。按长轴长度排序，最长的为画面下部的 03 号飞机，长轴为 **112.29 像素**，比参考值短 1.89 像素（约 1.66%）。未进入下游。

**错误原因概述**

**最长长轴对应的飞机与参考一致，但第 1 轮 OpenRSD 返回的旋转框比参考框短。** 题库中最长飞机的中心为（370，606），与图中 03 号对应。五个候选均有有效长轴，完整精度下 03 号仍只有 112.289 像素，差异在取整前就已存在。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-C26/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C26.png) | `obb_detect` | `airplane` → `bbox`, `axis_length_px` | OpenRSD 检出 5 架飞机，按旋转框四角取得 5 条长轴，长度范围为 83.93 至 112.29 像素。 |
| 第 2 轮 | `finish` | `airplane` → `axis_length_px`, `bbox` | 规划器确认候选长轴有效，未再调用检测工具。 |

## C27

**原题**　How many tennis courts have approximately horizontal OBB long axes and how many have approximately vertical ones? Count an axis if its angle to the corresponding image axis is at most 10 degrees.

**中文**　网球场旋转框的长轴中，近似水平和近似竖直的各有多少条？长轴与对应图像坐标轴的夹角不超过 10° 时计入。

<a href="C27/20496.jpg"><img src="C27/20496.jpg" alt="C27 原图" width="33%"></a> <a href="action_views/C27.png"><img src="action_views/C27.png" alt="C27 额外 4 个旋转框改变网球场朝向计数" width="65%"></a>

- **[参考答案](C27/reference.json)**　近水平 2 个，近竖直 8 个。
- **[实际结果（不相符）](C27/extraction_results.json)**　已[构图](run_001/samples/dior-spatial-C27/transition/graph.json)。按题设 10° 容差统计全部 14 个候选，**近水平 3 个、近竖直 11 个**。其中 04、09、13 号与水平轴夹角均不超过 10°。未进入下游。

**错误原因概述**

**第 1 轮旋转框检测把网球场区域外的四处目标也标成了网球场。** 01、14 号分别落在两侧棒球场，12 号覆盖田径场，三者都计入近竖直。13 号覆盖白色圆形设施，计入近水平。规划器在第 2 轮指出有误检，但仍保留全部候选。仅复核红色场地内的 02 至 11 号可得到 2 个近水平、8 个近竖直，原始输出未作删改。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-C27/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C27.png) | `obb_detect` | `tenniscourt` → `bbox`, `axis_orientation_deg` | OpenRSD 返回 14 个网球场旋转框，12 号长轴达 395.69 像素，覆盖画面上方的整片跑道。 |
| 第 2 轮 | `finish` | `tenniscourt` → `axis_orientation_deg`, `bbox` | 规划器指出红色场地内有 10 个候选，仍将 14 个有轴向测量的对象全部交给构图环节。 |

## C04

**原题**　Mark the airplane whose fuselage is predominantly dark gray.

**中文**　标出机身以深灰色为主的飞机。

<a href="C04/19387.jpg"><img src="C04/19387.jpg" alt="C04 原图" width="33%"></a> <a href="action_views/C04.png"><img src="action_views/C04.png" alt="C04 漏检深灰色飞机，同类补检未执行" width="65%"></a>

- **[参考答案](C04/reference.json)**　中部偏左的深灰色飞机，水平框为 `[203, 404, 348, 564]`。
- **[实际结果（未构图）](C04/extraction_results.partial.json)**　部分结果保留了 5 架飞机和 1 辆车。已有飞机的机身颜色都为 `white`，**目标飞机没有框和颜色记录**。未进入下游。

**错误原因概述**

**第 1 轮漏掉深灰色飞机，第 3 轮补检又被拒绝。** 第 2 轮机身颜色取证只覆盖已有的五架白色飞机。规划器随后指出原图中部偏左有一架未定位的深灰色飞机，却尝试在已有同类候选的全图上用 `detect` 补检，触发动作校验。最后一次机会耗尽。已有候选均有颜色，因而程序的 `missing_evidence` 为空，但规划器明确报告目标缺失并以失败结束。

| 轮次 | 执行动作 | [requirements](run_001/samples/dior-spatial-C04/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C04_r1.png) | `hbb_detect` | `airplane` → `bbox`, `fuselage_color` | 水平框检测得到 5 架飞机和 1 辆车，漏掉机身深灰色的飞机。 |
| [第 2 轮](action_views/C04.png) | `perceive`（属性） | `airplane` → `bbox`, `fuselage_color` | 逐架裁剪后查询机身颜色，5 次[属性取证](run_001/samples/dior-spatial-C04/upstream/round_02/perception/)均返回 `white`。 |
| [第 3 轮](run_001/samples/dior-spatial-C04/upstream/round_03/audit.json) | `perceive`（补检未通过） | `airplane` → `bbox`, `fuselage_color` | 规划器发现漏检，尝试在全图上再次定位飞机。同类候选已存在，请求未通过校验。 |
| 第 4 轮 | `finish`（只读） | `airplane` → `bbox`, `fuselage_color` | 规划器声明证据不足，输出部分结果，未生成空间图。 |
