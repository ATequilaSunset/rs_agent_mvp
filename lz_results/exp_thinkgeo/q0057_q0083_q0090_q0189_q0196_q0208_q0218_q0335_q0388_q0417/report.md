# ThinkGeo 上游复盘｜10 题

10 题中 9 题构图成功，全部未进入下游。计数和距离由本轮上游输出复核得出。

**看图说明**　每题依次展示原图和动作结果，点击可放大。框号对应上游对象编号（如 05 对应 `o005`）。多轮题可点击轮次单独查看。HBB 为水平框，OBB 为旋转框。本轮未调用分割工具，无掩码输出。

- **未构图**　[q0208 舰载机漏检](#q0208)
- **证据不足**　[q0057 机头方向不明](#q0057) · [q0218 未确定目标车辆](#q0218)
- **条件相符**　[q0335 停机位空闲状态不明](#q0335) · [q0388 未确认飞机停靠归属](#q0388)
- **与题库判据相符**　[q0083](#q0083) · [q0090](#q0090) · [q0189](#q0189) · [q0196](#q0196) · [q0417](#q0417)

## q0208

**原题**　How many airplanes are present on the large aircraft carrier visible in the harbor?

**中文**　港口里可见的那艘大型航空母舰上有多少架飞机？

<a href="inputs/images/q0208.png"><img src="inputs/images/q0208.png" alt="q0208 原图" width="33%"></a> <a href="action_views/q0208.png"><img src="action_views/q0208.png" alt="q0208 11 个船只水平框和 2 个疑似误检的飞机旋转框" width="65%"></a>

- **参考答案**　5 架。
- **实际结果（未构图）**　三次取证后仍没有可靠的舰载机检测结果，未能计数，未进入下游。

**错误原因概述**

**感知识别失败。** 前两轮都漏掉了甲板上的飞机。图中 05 号船的甲板上可见飞机，但第 3 轮的粉色旋转框 12、13 都横跨大片区域，没有框住单架飞机。模型怀疑误检了船体结构。

| 轮次 | 执行动作 | 本轮结果 |
|---|---|---|
| [第 1 轮](action_views/q0208_r1.png) | `hbb_detect` | 检出 11 艘船，未检出飞机。 |
| [第 2 轮](action_views/q0208_r2.png) | `perceive`（定位） | 模型直接查看原图补检，仍未找到飞机。 |
| [第 3 轮](action_views/q0208_r3.png) | `obb_detect` | 把旋转框检测阈值降至 0.1，得到 2 个飞机候选。置信度分别为 0.107 和 0.115。 |
| 第 4 轮 | `finish` | 取证次数用尽，模型明确报告证据不足，保留候选框并结束。 |

## q0057

**原题**　Within this aerial image, describe the directional orientation (yaw/heading) of all plane instances?

**中文**　请描述这张航拍图中每一架飞机的朝向（偏航角或航向）。

<a href="inputs/images/q0057.png"><img src="inputs/images/q0057.png" alt="q0057 原图" width="32%"></a> <a href="action_views/q0057.png"><img src="action_views/q0057.png" alt="q0057 5 个飞机旋转框与无向长轴" width="46%"></a>

- **参考答案**　3 架朝西，2 架朝北。
- **实际结果（证据不足）**　检出 5 架飞机并成功构图，但无法从空间图中确定各架飞机的机头朝向。未进入下游。

**错误原因概述**

**规划器把长轴角当成了航向。** 第 1 轮选用的旋转框只能给出轴线，朝东和朝西的飞机可以得到相同的角度。第 2 轮检查了角度字段是否齐全，却没有检查能否区分机头和机尾。

| 轮次 | 执行动作 | 本轮结果 |
|---|---|---|
| 第 1 轮 | `obb_detect` | 提取 5 个飞机旋转框和长轴角，其中 02、05 号框被标记为轴向有歧义。 |
| 第 2 轮 | `finish` | 规划器确认每架飞机都有长轴角，未再识别机头就结束了取证。 |

## q0218

**原题**　Detect the swimming pool in the image, and estimate the distance from parked car assuming GSD 0.7 m/px.

**中文**　找出图中的游泳池。假设地面采样距离为 0.7 米/像素，估算泳池与停放汽车之间的距离。

<a href="inputs/images/q0218.png"><img src="inputs/images/q0218.png" alt="q0218 原图" width="33%"></a> <a href="action_views/q0218.png"><img src="action_views/q0218.png" alt="q0218 3 辆车与泳池的定位结果" width="65%"></a>

- **参考答案**　约 118.66 米，允许范围为 106.79–130.53 米。
- **实际结果（证据不足）**　已构图。泳池 04 到车辆候选 01、02、03 的中心距分别为 91.08、117.29 和 102.81 米。只有 02 号车的距离落在允许范围内。未进入下游。

**错误原因概述**

**补检找到了泳池，规划器却遗漏了车辆筛选。** 第 3 轮结束时，3 个候选仍没有可区分的车型或停车状态。选最近的车辆会得到 91.08 米。若根据参考范围反选 117.29 米，就用到了答案信息。

| 轮次 | 执行动作 | 本轮结果 |
|---|---|---|
| [第 1 轮](action_views/q0218_r1.png) | `hbb_detect` | 检出 3 个车辆候选，均标为 `vehicle`。 |
| [第 2 轮](action_views/q0218_r2.png) | `perceive`（定位） | 成功补检泳池，得到泳池位置。 |
| 第 3 轮 | `finish` | 规划器确认泳池和车辆都有位置后结束，未核实哪辆是题中的停放汽车。 |

## q0335

**原题**　How many empty airplane parking spots are there in the image?

**中文**　图中有多少个空闲的飞机停机位？

<a href="inputs/images/q0335.jpg"><img src="inputs/images/q0335.jpg" alt="q0335 原图" width="33%"></a> <a href="action_views/q0335.png"><img src="action_views/q0335.png" alt="q0335 4 架飞机和 17 个停机位的定位及状态" width="65%"></a>

- **参考答案**　19 个，允许范围为 17–21 个。
- **实际结果（条件相符）**　已构图。若把与飞机框不相交的停机位都视为空闲，可数出 17 个，刚好达到允许范围下限。未进入下游。

**错误原因概述**

**属性识别回答了“是否完好”，题目问的是“是否空闲”。** 第 3 轮没有提供占用状态，第 4 轮也没有发现这个差别。图像左上方还有两处未框出的 T 形标线，可能漏检了停机位。

| 轮次 | 执行动作 | 本轮结果 |
|---|---|---|
| [第 1 轮](action_views/q0335_r1.png) | `hbb_detect` | 检出 4 架飞机。 |
| [第 2 轮](action_views/q0335_r2.png) | `perceive`（定位） | 定位到 17 个停机位，均未与飞机框重叠。 |
| [第 3 轮](action_views/q0335_r3.png) | `perceive`（属性识别） | 逐个识别停机位的可见状态，17 个结果全部为 `intact`（完好）。 |
| 第 4 轮 | `finish` | 规划器看到状态字段已填写，接受结果并结束。 |

## q0388

**原题**　How many commercial aircraft are currently parked at the main passenger terminal located at the bottom-center of the image?

**中文**　图像底部中央的主要客运航站楼目前停靠着多少架商用飞机？

<a href="inputs/images/q0388.png"><img src="inputs/images/q0388.png" alt="q0388 原图" width="33%"></a> <a href="action_views/q0388.png"><img src="action_views/q0388.png" alt="q0388 全图 14 个飞机框" width="65%"></a>

- **参考答案**　3 架。
- **实际结果（条件相符）**　已构图。复核时把原图划成九宫格，底部中央格内有 3 架飞机（04、06、07），与参考数量一致。未进入下游。

**错误原因概述**

**规划器只找了飞机，遗漏了题目的筛选条件。** 第 2 轮结束时，空间图只能说明飞机在哪里。用底部中央格代替航站楼范围可以得到 3 架，但无法据此确认它们都是停靠在该航站楼的商用飞机。

| 轮次 | 执行动作 | 本轮结果 |
|---|---|---|
| 第 1 轮 | `hbb_detect` | 检出全图 14 架飞机，只提取了飞机框。 |
| 第 2 轮 | `finish` | 规划器认为飞机位置已足够，未定位航站楼，也未核实飞机用途或停靠关系。 |

## q0083

**原题**　Count red vehicle within a 50 m radius of the basketball courts using GSD 0.9

**中文**　按地面采样距离 0.9 米/像素计算，各篮球场半径 50 米范围内共有多少辆红色车辆？

<a href="inputs/images/q0083.jpg"><img src="inputs/images/q0083.jpg" alt="q0083 原图" width="33%"></a> <a href="action_views/q0083.png"><img src="action_views/q0083.png" alt="q0083 篮球场与车辆水平框及逐车颜色" width="65%"></a>

[第 1 轮 · 水平框检测](action_views/q0083_r1.png)　[第 2 轮 · 车辆颜色](action_views/q0083_r2.png)

- **参考答案**　0 辆。
- **实际结果（相符）**　检出 2 个篮球场和 13 辆车。唯一标为红色的 08 号车距最近球场中心约 187.40 米，50 米内有 0 辆。

## q0090

**原题**　Count the total distance between two zebra crossing using GSD 0.55 m/px.

**中文**　按地面采样距离 0.55 米/像素计算，两处斑马线之间的距离是多少？

<a href="inputs/images/q0090.png"><img src="inputs/images/q0090.png" alt="q0090 原图" width="33%"></a> <a href="action_views/q0090.png"><img src="action_views/q0090.png" alt="q0090 模型定位的两处斑马线" width="65%"></a>

- **参考答案**　约 121.47 米，允许范围为 109.32–133.62 米。
- **实际结果（相符）**　模型直接定位到两处斑马线，中心相距 220.11 像素，折合 **121.06 米**。

## q0189

**原题**　Detect all small-vehicles. Compute the centroid distance for every pair in pixels, convert those distances to metres (GSD = 0.125083119972 m/px), and state the minimum gap between any two vehicles.

**中文**　检测所有小型车辆，计算每一对车辆的质心距离（像素），按地面采样距离 0.125083119972 米/像素换算为米，并给出任意两车之间的最小间距。

<a href="inputs/images/q0189.png"><img src="inputs/images/q0189.png" alt="q0189 原图" width="86%"></a>

<a href="action_views/q0189.png"><img src="action_views/q0189.png" alt="q0189 4 个车辆框与 17 个港口框" width="100%"></a>

- **参考答案**　最小质心距离约 60.13 像素，即 7.52 米。
- **实际结果（相符）**　检出 4 个车辆候选，6 对中最近的是 19 和 21 号车，间距为 **60.11 像素，即 7.52 米**。题库只考查最小值，未核实小型车辆是否全部检出。

## q0196

**原题**　How many cars are parked within a 50-meter perimeter around the house using gsd 1.29325097?

**中文**　按地面采样距离 1.29325097 米/像素计算，房屋周围 50 米范围内停了多少辆汽车？

<a href="inputs/images/q0196.png"><img src="inputs/images/q0196.png" alt="q0196 原图" width="33%"></a> <a href="action_views/q0196.png"><img src="action_views/q0196.png" alt="q0196 车辆检测与房屋补检结果" width="65%"></a>

[第 1 轮 · 水平框检测](action_views/q0196_r1.png)　[第 2 轮 · 房屋补检](action_views/q0196_r2.png)

- **参考答案**　2 辆。
- **实际结果（相符）**　首轮漏检房屋，第 2 轮补检成功。按车中心到房屋框 20 的最短距离计算，13、14 号车分别距房屋 16.66 米和 12.29 米，共 **2 辆**。若从房屋中心起算，结果为 0 辆。

## q0417

**原题**　Compute distance between detected ships (using 0.3 GSD).

**中文**　按地面采样距离 0.3 米/像素计算，检测到的船只之间相距多远？

<a href="inputs/images/q0417.jpg"><img src="inputs/images/q0417.jpg" alt="q0417 原图" width="33%"></a> <a href="action_views/q0417.png"><img src="action_views/q0417.png" alt="q0417 两艘船和一架飞机的水平框" width="65%"></a>

- **参考答案**　约 92.37 米，允许范围为 83.13–101.61 米。
- **实际结果（相符）**　检出 2 艘船（02、03），中心相距 307.37 像素，折合 **92.21 米**。
