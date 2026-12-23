# DIOR Spatial77 上游复盘｜3 题图像与问题取证

**3/3 题成功构图，9 轮决策均返回非空 `requirements`。** 按题干和参考答案复核，1 题定位到同一目标，1 题测量值不相符，1 题缺少筛选目标所需的属性。本轮只运行上游，未进入下游。目标选择、框重合度和长度差均由报告复核得出，不计为端到端答题准确率。

- **相符（1）**　[SR34 掩码面积最大的棒球场与参考目标一致](#sr34)
- **不相符（1）**　[C25 两艘船的长轴差比参考值小 23.77 像素](#c25)
- **证据不足（1）**　[C03 四架飞机均取得主体颜色，缺少机翼红色标记](#c03)

**读表说明**　`requirements` 列按规划器每轮输出的原始顺序列出「类别 → 所需属性」。点击列名可查看完整决策记录。需求非空只说明规划器声明了要取的属性。C03 的需求全部满足，仍缺少题干指定的机翼标记。

**看图说明**　每题左侧为原图，右侧为动作结果，点击可放大。框号 01 对应本轮对象 `o001`，与题库编号各自独立。HBB 表示水平框，OBB 表示旋转框。SR34 的色块来自 SAM3 掩码，C03 的圆点表示水平框中心，C25 的虚线表示旋转框长轴。点击表格中的轮次可查看单轮图或校验记录。

三题取自 DIOR Spatial77 的[公开输入](selection.json)，分别覆盖掩码面积、机翼标记与中心距离、旋转框长轴长度。2026-12-18 使用 Qwen4-35B-A3B 完成[本轮推理](run_002/report.json)，三题均通过[项目校验](run_002/validation.json)。报告整理时才读取题库参考答案，三条记录的人工复核状态均为 `pending`。

<details>
<summary>运行配置与原始记录</summary>

使用工作区的 `react_extraction_zoom_thinking.yaml`。规划器接收原题与 800 × 800 像素原图，开启思考和局部放大，三题均未调用放大。上下文上限 32,768 个 token，单轮决策输出上限 8,192 个 token，视觉属性输出上限 1,024 个 token。每题最多三次取证、两次放大和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 图协议和 `spatial_answers_v2` 答案协议。

首次启动在权重加载阶段中断，退出码 143，原因未确定，尚未处理题目。相同配置重新启动后，三题在同一进程内完成，退出码 0。以下只统计 `run_002`。参考记录来自数据集的 `labels/answers_and_task_labels.jsonl`，C25 另附题库原始参考图，均未用于推理。

[抽样清单](selection.json) · [启动命令](process_002.json) · [运行配置](run_002/config.json) · [源码哈希](run_002/source_sha256.json) · [模型加载记录](run_002/runtime/runtime.json) · [上游状态](run_002/report.json) · [推理日志](inference_002.log) · [下游完整性检查](run_002/downstream_integrity.json)

</details>

## SR34

**原题**　Find the baseball field with the largest area.

**中文**　找出面积最大的棒球场。

<a href="SR34/12938.jpg"><img src="SR34/12938.jpg" alt="SR34 原图" width="33%"></a> <a href="action_views/SR34.png"><img src="action_views/SR34.png" alt="SR34 三个棒球场的水平框、分割掩码和面积，以及储罐候选" width="65%"></a>

- **[参考答案](SR34/reference.json)**　左下方的棒球场，水平框为 `[33, 624, 187, 780]`。
- **实际结果（相符）**　已构图。按[提取结果](SR34/extraction_results.json)中的掩码面积复核，**左下方 01 号棒球场最大**，面积为 18,226 平方像素。该目标的水平框约为 `[38.48, 624.80, 188.84, 777.21]`，与参考框的交并比为 0.931。未进入下游。

| 轮次 | 执行动作 | [requirements](run_002/samples/dior-spatial-SR34/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR34_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `mask`, `area_px2` | LAE-DINO 检出 01 至 03 号棒球场和 13 个储罐候选。全部保留，面积比较仅涉及棒球场。 |
| [第 2 轮](action_views/SR34.png) | `segment_objects` | `baseballfield` → `area_px2`, `bbox`, `mask` | SAM3 根据三个水平框分割，01、02、03 号掩码面积依次为 18,226、10,618、10,710 平方像素。 |
| 第 3 轮 | `finish` | `baseballfield` → `area_px2`, `bbox`, `mask` | 规划器确认三个候选均有框、掩码和面积，结束取证并[构图](run_002/samples/dior-spatial-SR34/transition/graph.json)。 |

## C25

**原题**　What is the difference between the OBB long-axis lengths of the two ships, in pixels? Round to two decimal places.

**中文**　两艘船的旋转框长轴长度相差多少像素？结果保留两位小数。

<a href="C25/17162.jpg"><img src="C25/17162.jpg" alt="C25 原图" width="33%"></a> <a href="action_views/C25.png"><img src="action_views/C25.png" alt="C25 两艘船的旋转框、长轴及像素长度" width="65%"></a>

- **[参考答案](C25/reference.json)**　207.02 像素。
- **实际结果（不相符）**　已构图。按[提取结果](C25/extraction_results.json)的完整精度复核，02 号大船与 01 号小船的长轴相差 **183.25 像素**，比参考值小 23.77 像素。未进入下游。

**错误原因概述**

**两艘船均已检出，偏差出在第 1 轮的旋转框测量。** 按船只位置与[参考图](C25/reference_graph.json)逐一对照，大船长轴为 380.75 像素，参考值为 400.68，短了 19.93 像素。小船长轴为 197.50 像素，参考值为 193.66，长了 3.84 像素。两处偏差都缩小了长度差。程序确认两个旋转框均可计算长轴，因此接受结束。

| 轮次 | 执行动作 | [requirements](run_002/samples/dior-spatial-C25/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C25.png) | `obb_detect` | `ship` → `bbox`, `axis_length_px` | OpenRSD 返回[两个船舶旋转框](run_002/samples/dior-spatial-C25/upstream/round_01/tool/raw_predictions.json)。由四角计算的长轴长度分别为 197.50、380.75 像素。 |
| 第 2 轮 | `finish` | `ship` → `axis_length_px`, `bbox` | 规划器确认两个候选的长轴均有效，结束取证并[构图](run_002/samples/dior-spatial-C25/transition/graph.json)。 |

## C03

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance between the two airplanes with clearly visible red wing markings, in meters? Round to two decimal places.

**中文**　假设地面采样距离为 0.5 米/像素，两架机翼上有明显红色标记的飞机中心相距多少米？结果保留两位小数。

<a href="C03/20899.jpg"><img src="C03/20899.jpg" alt="C03 原图" width="33%"></a> <a href="action_views/C03.png"><img src="action_views/C03.png" alt="C03 四架飞机的水平框、中心和主体颜色" width="65%"></a>

- **[参考答案](C03/reference.json)**　150.03 米。
- **实际结果（证据不足）**　已构图。4 架飞机均取得水平框和中心坐标，[提取结果](C03/extraction_results.json)中的主体颜色均为 `white`。原图中可见下方 02、04 号飞机的机翼带红色标记，但上游没有记录这项区别，无法仅凭提取结果选出测距对象。未进入下游。

**错误原因概述**

**第 1 轮把机翼红色标记归入主体颜色，第 2 轮只取得了四个相同的颜色值。** [视觉属性请求](run_002/samples/dior-spatial-C03/upstream/round_02/perception/o002/generation/request.json)明确限定 `color` 描述主体。第 3 轮规划器尝试补查机尾颜色 `part_colors.tail`，部位与题意不符，且该字段未在需求中声明，校验器拒绝了请求。最后一轮只检查已声明的框、中心和颜色，程序接受结束，机翼标记仍然缺失。

| 轮次 | 执行动作 | [requirements](run_002/samples/dior-spatial-C03/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C03_r1.png) | `hbb_detect` | `airplane` → `bbox`, `center`, `color` | 检出 4 架飞机，取得水平框及中心坐标。 |
| [第 2 轮](action_views/C03.png) | `perceive`（属性） | `airplane` → `bbox`, `center`, `color` | 逐架查询主体颜色，[01](run_002/samples/dior-spatial-C03/upstream/round_02/perception/o001/generation/response.json)、[02](run_002/samples/dior-spatial-C03/upstream/round_02/perception/o002/generation/response.json)、[03](run_002/samples/dior-spatial-C03/upstream/round_02/perception/o003/generation/response.json)、[04](run_002/samples/dior-spatial-C03/upstream/round_02/perception/o004/generation/response.json) 号均返回 `white`。 |
| [第 3 轮](run_002/samples/dior-spatial-C03/upstream/round_03/audit.json) | `perceive`（校验拒绝） | `airplane` → `bbox`, `center`, `color` | 补查机尾颜色的请求未执行，消耗最后一次取证机会。 |
| 第 4 轮 | `finish`（只读） | `airplane` → `bbox`, `center`, `color` | 已声明的字段均有值，规划器确认结束并[构图](run_002/samples/dior-spatial-C03/transition/graph.json)。没有新增机翼证据。 |
