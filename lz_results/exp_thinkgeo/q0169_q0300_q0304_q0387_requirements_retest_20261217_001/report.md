# ThinkGeo 上游复盘｜4 题 `requirements` 复测

**主测 2/4 题成功构图，4/4 题首轮需求均非空。** 次轮有 3 题返回非空需求，q0304 因上下文超限未生成响应，单题补测后次轮也正常返回。主测共发起 13 次决策请求，实际返回的 10 份响应均未出现空 `requirements`，也未做生成后修补。本轮只运行上游，未进入下游。以下分类按主测证据复核，不代表端到端答题准确率。

- **未构图（2）**　[q0169 两次补检均未定位环岛](#q0169) · [q0304 车辆检测后上下文超限](#q0304)
- **不相符（1）**　[q0387 左下象限的车辆候选最多](#q0387)
- **证据不足（1）**　[q0300 缺少泥土和草地的分区面积](#q0300)

**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。点击列名可查看该题的原始决策记录。“未生成”表示模型未返回决策，不计为空列表。非空只说明规划器声明了需求，是否覆盖题目所需证据另行复核。

**看图说明**　每题依次展示原图与动作结果，点击可放大。框号 01 对应对象 `o001`。有多轮取证结果的题目可点击轮次查看单轮图。HBB 表示水平框检测。q0300 的色块表示 SAM3 返回的棒球场掩码，q0387 的黄色虚线和计数为复核时添加的标注。

四题均取自 2026-12-17 的 Qwen4-35B-A3B [主测](summary.json)。q0304 使用同一原图[单独补测](q0304_context_24576/summary.json)，只将上下文上限从 16,384 调至 24,576 个 token，结果不计入主测完成率。[主测](run_001/validation.json)和[补测](q0304_context_24576/run_001/validation.json)均通过项目校验。

<details>
<summary>运行配置与原始记录</summary>

两次运行使用相同的源码和原图，独立执行模型与工具，未向模型提供参考答案。决策预览长边 1,024 像素，单轮输出上限 1,024 个 token，最多三次取证和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 图协议和 `spatial_answers_v2` 答案协议。

[原题与图片路径](inputs/inputs.jsonl) · [图片哈希](selection.json) · [主测配置](config.yaml) · [源码哈希](run_001/source_sha256.json) · [上游状态](run_001/report.json) · [主测日志](inference.log) · [补测配置](q0304_context_24576/config.yaml) · [补测日志](q0304_context_24576/inference.log)

</details>

## q0169

**原题**　How many small-vehicles are within 20m radius of roundabout? (GSD=0.12756)

**中文**　以环岛为中心，半径 20 米内有多少辆小型车辆？地面采样距离为 0.12756 米/像素。

<a href="inputs/images/q0169.png"><img src="inputs/images/q0169.png" alt="q0169 原图" width="33%"></a> <a href="action_views/q0169.png"><img src="action_views/q0169.png" alt="q0169 环岛周围车辆的动作结果" width="65%"></a>

- **参考答案**　2 辆。
- **实际结果（未构图）**　检出 5 个车辆候选，未取得环岛中心，无法判断哪些车辆在 20 米范围内。未进入下游。

**错误原因概述**

**规划器首轮就声明了环岛和车辆的位置需求，但视觉模型两次都没有给出环岛框。** HBB 词表不含环岛。两次补检时，模型都描述了中央圆形岛和周围的弯曲道路，却因未见明确的交通标志或标线而没有确认环岛。取证机会用完时仍缺少测距起点。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0169/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0169_r1.png) | `hbb_detect` | `vehicle` → `bbox`, `center`<br>`roundabout` → `bbox`, `center` | 检出 5 个车辆框及中心坐标。规划器指出环岛在检测词表之外，需另行补检。 |
| [第 2 轮](action_views/q0169_r2.png) | `perceive`（定位） | `roundabout` → `bbox`, `center`<br>`vehicle` → `bbox`, `center` | [首次补检](run_001/samples/thinkgeo_q0169/upstream/round_02/perception/generation/response.json)描述了中央圆形岛，返回 0 个环岛候选。 |
| [第 3 轮](action_views/q0169_r3.png) | `perceive`（定位） | `roundabout` → `bbox`, `center`<br>`vehicle` → `bbox`, `center` | [再次补检](run_001/samples/thinkgeo_q0169/upstream/round_03/perception/generation/response.json)仍返回 0 个环岛候选。 |
| 第 4 轮 | `finish` | `roundabout` → `bbox`, `center`<br>`vehicle` → `bbox`, `center` | 3 次取证机会已用完，规划器声明缺少环岛中心，以证据不足结束。 |

## q0304

**原题**　How many small vehicles are present within the circulatory roadway of the roundabout?

**中文**　环岛的环形车道内有多少辆小型车辆？

<a href="inputs/images/q0304.png"><img src="inputs/images/q0304.png" alt="q0304 原图" width="33%"></a> <a href="action_views/q0304.png"><img src="action_views/q0304.png" alt="q0304 全图 43 个车辆候选与环形车道" width="65%"></a>

- **参考答案**　4 辆。
- **实际结果（未构图）**　主测首轮检出 43 个车辆候选，第 2 至 4 轮均未生成决策。43 是全图候选数，无法直接据此回答车道内有多少辆小型车辆。未进入下游。

**错误原因概述**

**第 2 轮起，包含全部候选的输入超过 16,384 个 token，后端在生成前拦截了请求。** 首轮已声明车辆框需求。后续三轮均没有模型输出，规划器无法继续取证或确认结束。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0304/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `hbb_detect` | `vehicle` → `bbox` | 检出 43 个车辆候选，全部保留。未声明环形车道边界。 |
| [第 2 轮](run_001/samples/thinkgeo_q0304/upstream/round_02/audit.json) | 未执行 | 未生成 | 输入 19,250 个 token，超过上限，未能生成下一步决策。 |
| [第 3 轮](run_001/samples/thinkgeo_q0304/upstream/round_03/audit.json) | 未执行 | 未生成 | 输入 19,532 个 token，再次超限，取证机会用完。 |
| [第 4 轮](run_001/samples/thinkgeo_q0304/upstream/round_04/audit.json) | 未执行（只读） | 未生成 | 输入 19,673 个 token，结束判断也未能执行。 |

**单题补测（证据不足）**　上限调至 24,576 个 token 后，首轮和次轮均返回非空需求，上游成功构图。两次运行的 43 个车辆框及编号完全一致，沿用上图。未进入下游。

**错误原因概述**

**规划器取得车辆位置后就结束了取证，未定位环形车道。** 它把车道内外的判断留给下游，但图中没有车道边界，也没有区分车辆大小，仍无法仅凭这些框核实参考数量。

| 轮次 | 执行动作 | [requirements](q0304_context_24576/run_001/samples/thinkgeo_q0304/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](q0304_context_24576/run_001/samples/thinkgeo_q0304/upstream/round_01/decision/response.json) | `hbb_detect` | `vehicle` → `bbox` | 从原图重新检测，得到 43 个车辆框。 |
| [第 2 轮](q0304_context_24576/run_001/samples/thinkgeo_q0304/upstream/round_02/decision/response.json) | `finish` | `vehicle` → `bbox` | 输入 19,274 个 token。规划器保留车辆框需求，确认位置齐全后结束并构图。 |

## q0387

**原题**　Considering the dimension of the image as 1372x941, which quadrant of the image contains the most cars if we divide it into four equal rectangles?

**中文**　将这张 1372 × 941 像素的图像等分为四个矩形，哪个象限的汽车最多？

<a href="inputs/images/q0387.png"><img src="inputs/images/q0387.png" alt="q0387 原图" width="33%"></a> <a href="action_views/q0387.png"><img src="action_views/q0387.png" alt="q0387 车辆水平框、中心点及四个象限的候选数" width="65%"></a>

- **参考答案**　左上象限最多，共 5 辆。题库允许左上数量为 4 至 6 辆，同时要求左上最多。
- **实际结果（不相符）**　已构图。按车辆框中心复核，左上 4、右上 4、左下 5、右下 1。**左下象限最多**。左上数量在允许范围内，但最多的象限与参考答案不同。未进入下游。

**错误原因概述**

**左上只有 02、03、04、07 四个候选，跨过竖直分界线的 10 号车按中心归入左下。** 图像中心为（686，470.5），10 号框中心约为（678.9，630.0）。左上桥缘还可见一处被遮挡的黄色物体，可能有车辆漏检，但缺少证据确认。复核保留全部车辆候选，未增删检测框。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0387/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `hbb_detect` | `vehicle` → `bbox` | 检出 14 个车辆候选和 1 个立交桥候选。01 号为立交桥，不计入车辆数。 |
| 第 2 轮 | `finish` | `vehicle` → `bbox` | 规划器确认 14 个车辆候选都有框和中心坐标，正常结束并[构图](run_001/samples/thinkgeo_q0387/transition/graph.json)。象限计数来自报告复核。 |

## q0300

**原题**　Identify the baseball diamond in the image and analyze the region to determine if the proportion of dirt exceeds that of grass.

**中文**　识别图中的棒球场内场，判断其中泥土的面积占比是否高于草地。

<a href="inputs/images/q0300.jpg"><img src="inputs/images/q0300.jpg" alt="q0300 原图" width="33%"></a> <a href="action_views/q0300.png"><img src="action_views/q0300.png" alt="q0300 两个棒球场候选的分割掩码及面积" width="65%"></a>

- **参考答案**　否，泥土的面积占比低于草地。
- **实际结果（证据不足）**　已构图。01、04 号棒球场候选的掩码面积分别为 8,365 和 36,582 平方像素，缺少场内泥土和草地各自的面积。未进入下游。

**错误原因概述**

**规划器只声明了棒球场的轮廓和面积，取得两块掩码后便确认取证完成。** [分割结果](run_001/samples/thinkgeo_q0300/upstream/extraction_results.json)将两块区域都标为 `baseballfield`。图中黄色和紫色区分两个候选，两者重叠 577 平方像素，不能分别当作泥土和草地来计算占比。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0300/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0300_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `mask`, `area_px2` | 检出 01 号棒球场框，另有 02 号立交桥和 03 号体育场候选。 |
| [第 2 轮](action_views/q0300_r2.png) | `segment_objects` | `baseballfield` → `area_px2`, `bbox`, `mask` | SAM3 返回 01、04 号棒球场候选的掩码和面积，未区分泥土和草地。 |
| 第 3 轮 | `finish` | `baseballfield` → `area_px2`, `bbox`, `mask` | 规划器认为下游可依据球场掩码比较占比，结束取证并构图。 |
