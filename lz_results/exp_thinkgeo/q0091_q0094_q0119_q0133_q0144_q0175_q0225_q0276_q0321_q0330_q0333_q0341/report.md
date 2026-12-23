# ThinkGeo 上游复盘｜剩余 12 题

**9/12 题成功构图。** 本轮只运行上游，未进入下游。以下计数、距离和方向均按本轮证据复核，不代表端到端答题准确率。

- **未构图（3）**　[q0133 输电塔空框](#q0133) · [q0144 未取得红尾与车辆证据](#q0144) · [q0225 红卡车识别两次被拒](#q0225)
- **不相符（2）**　[q0094 停车场多出一个候选](#q0094) · [q0276 网球场最远距离偏大](#q0276)
- **证据不足（3）**　[q0119 车轴无法区分南北行驶](#q0119) · [q0175 机头与机尾未区分](#q0175) · [q0341 框长轴与机身方向不同](#q0341)
- **判据矛盾（1）**　[q0330 船首方向与题库角度矛盾](#q0330)
- **条件相符（2）**　[q0321 主干道范围仅有桥面框](#q0321) · [q0333 跑道数字未绑定到框](#q0333)
- **相符（1）**　[q0091 网球场与斑马线](#q0091)

**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。加粗表示相较上一轮新增的属性。点击列名可查看该题的原始决策记录。

**看图说明**　每题依次展示原图与动作结果，点击可放大。框号 01 对应对象 `o001`。多轮题可点轮次查看单轮结果。HBB 是水平框，OBB 是旋转框。虚线标示长轴，角度从图像向右的水平轴顺时针量起，范围为 0° 至 180°（不含 180°），不能单独确定头尾。本轮未产生分割掩码。

前 6 题取自 run_001，后 6 题取自同配置的 run_003。q0225 前两次运行中断（首次退出码 143，原因未确认，第二次会话中断），只计完整重跑结果。两批均通过项目校验。

## q0133

**原题**　Is there any house around the 5m radius of the electrical transmission tower? GSD = 0.015 m/px

**中文**　以输电塔为中心，半径 5 米内是否有房屋？地面采样距离为 0.015 米/像素。

<a href="inputs/images/q0133.jpg"><img src="inputs/images/q0133.jpg" alt="q0133 原图" width="33%"></a> <a href="action_views/q0133.png"><img src="action_views/q0133.png" alt="q0133 输电塔附近房屋的动作结果" width="65%"></a>

- **参考答案**　5 米范围内没有房屋。
- **实际结果（未构图）**　仅保留 9 个车辆框。输电塔没有有效位置，无法检查周围 5 米内是否有房屋。未进入下游。

**错误原因概述**

**第 2 轮选用了缺少输入框的分割工具，第 3 轮补检又因输电塔坐标为空而整批被拒。** 模型写出了 12 个房屋候选框，但两个输电塔的 `bbox_1000` 都是空数组。第 3 轮图中用 H 标出的房屋仅展示被拒的原始输出，不计入有效证据。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0133/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0133_r1.png) | `hbb_detect` | `electrical_transmission_tower` → `bbox`<br>`house` → `bbox` | 只检出 9 辆车，没有房屋框。检测词表不含输电塔。 |
| [第 2 轮](action_views/q0133_r2.png) | `segment_objects` | `electrical_transmission_tower` → `bbox`<br>`house` → `bbox` | 没有可供分割的房屋框，工具未启动。此次尝试消耗了一次取证机会，没有掩码。 |
| [第 3 轮](action_views/q0133_r3.png) | `perceive`（定位） | `electrical_transmission_tower` → `bbox`<br>`house` → `bbox` | 同时补检输电塔和房屋，两个空框导致全部候选未通过坐标校验。 |
| 第 4 轮 | `finish` | `electrical_transmission_tower` → `bbox`<br>`house` → `bbox` | 3 次取证机会已用完，规划器声明证据不足并结束。 |

## q0144

**原题**　Is there any vehicle within 20 meter radius of red tail plane? (assuming GSD 0.8 m/px)

**中文**　假设地面采样距离为 0.8 米/像素，红色机尾的飞机周围半径 20 米内是否有车辆？

<a href="inputs/images/q0144.jpg"><img src="inputs/images/q0144.jpg" alt="q0144 原图" width="33%"></a> <a href="action_views/q0144.png"><img src="action_views/q0144.png" alt="q0144 红尾飞机附近车辆的动作结果" width="65%"></a>

- **参考答案**　没有。
- **实际结果（未构图）**　检出 5 架飞机，两次搜索都未检出车辆。模型没有形成可验证“20 米内无车”的空间图。未进入下游。

**错误原因概述**

**规划器检查了机身颜色，遗漏了机尾颜色。** 第 2 轮的 5 个“白”都指机身。第 3 轮规划器在理由中提到 04 号可能是红尾飞机，但没有把机尾颜色作为属性取证。两次车辆搜索均为空，按本轮要求缺少车辆框，模型以证据不足结束。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0144/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0144_r1.png) | `hbb_detect` | `airplane` → `bbox`, `fuselage_color`<br>`vehicle` → `bbox` | 检出 5 架飞机，未检出车辆。 |
| [第 2 轮](action_views/q0144_r2.png) | `perceive`（属性识别） | `airplane` → `bbox`, `fuselage_color`<br>`vehicle` → `bbox` | 逐架查询 `fuselage_color`，5 个结果均为白色。 |
| [第 3 轮](action_views/q0144_r3.png) | `perceive`（定位） | `airplane` → `bbox`, `fuselage_color`<br>`vehicle` → `bbox` | 模型补检车辆，返回 0 个目标，仍无法测距。 |
| 第 4 轮 | `finish` | `airplane` → `bbox`, `fuselage_color`<br>`vehicle` → `bbox` | 取证次数用完，规划器声明车辆证据不足。 |

## q0225

**原题**　Is there any other car moving in the same direction as the red truck?

**中文**　是否有其他汽车与红色卡车同向行驶？

<a href="inputs/images/q0225.png"><img src="inputs/images/q0225.png" alt="q0225 原图" width="78%"></a>

<a href="action_views/q0225.png"><img src="action_views/q0225.png" alt="q0225 红卡车与同向车辆的动作结果" width="100%"></a>

- **参考答案**　没有其他汽车与红色卡车同向行驶。
- **实际结果（未构图）**　旋转框检出 7 辆车，颜色属性全部缺失，无法确定哪一辆是红色卡车，也无法核实同向行驶。未进入下游。

**错误原因概述**

**第 2、3 轮都选了重新检测，未对已有车辆查询颜色。** 两次请求均在执行前被校验器拒绝，消耗了剩余的取证机会。原图中 03 号车可见红色，但这条信息没有进入上游结果。即使补齐颜色，无向车轴也不能区分同向和反向。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0225/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0225_r1.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg` | 获取 7 个车辆旋转框及长轴角，未获取颜色。 |
| [第 2 轮](action_views/q0225_r2.png) | `perceive`（定位） | `vehicle` → `axis_orientation_deg`, `bbox` | 已有车辆框，仍请求重新检测 `vehicle`。校验器提示应使用属性识别。 |
| [第 3 轮](action_views/q0225_r3.png) | `perceive`（定位） | `vehicle` → `axis_orientation_deg`, `bbox`, **`color`** | 在需求中增加颜色，却请求检测未声明的 `red truck` 类别，再次被拒。 |
| 第 4 轮 | `finish` | `vehicle` → `axis_orientation_deg`, `bbox`, `color` | 取证次数用尽，规划器报告无法识别红色卡车。 |

## q0094

**原题**　how many cars are parked in parking lot at top left

**中文**　左上角的停车场里停了多少辆汽车？

<a href="inputs/images/q0094.png"><img src="inputs/images/q0094.png" alt="q0094 原图" width="33%"></a> <a href="action_views/q0094.png"><img src="action_views/q0094.png" alt="q0094 左上角停车场的动作结果" width="65%"></a>

- **参考答案**　6 辆。
- **实际结果（不相符）**　已构图。左上角有 7 个车辆候选，比参考数多 1 个。未进入下游。

**错误原因概述**

**第 2 轮没有核实第 7 个候选是否属于停放汽车。** 09–14 号沿车位排成一列，15 号在右端，外形和朝向与前六个不同。它可能是多计的来源，现有证据不足以确认其类别。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0094/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `hbb_detect` | `vehicle` → `bbox` | 左上角得到 09–15 号共 7 个车辆框，未单独定位停车场边界。 |
| 第 2 轮 | `finish` | `vehicle` → `bbox` | 规划器将 7 个候选都视为停车场内车辆，未检查车型和停车状态就结束。 |

## q0276

**原题**　Utilizing the provided imagery (GSD: 0.1368 m), perform a spatial analysis to calculate the distance in meters between the two furthest tennis courts. Round the result to the nearest whole number.

**中文**　利用所给图像进行空间分析，计算相距最远的两个网球场之间的距离。地面采样距离为 0.1368 米/像素，结果四舍五入到整数米。

<a href="inputs/images/q0276.png"><img src="inputs/images/q0276.png" alt="q0276 原图" width="78%"></a>

<a href="action_views/q0276.png"><img src="action_views/q0276.png" alt="q0276 最远网球场间距的动作结果" width="100%"></a>

- **参考答案**　约 132 米，允许范围为 119–145 米。
- **实际结果（不相符）**　已构图。按 10 个候选计算 45 对中心距，最远为 01 与 10，距离 1155.16 像素，换算并取整为 **158 米**，超过参考上限 145 米。未进入下游。

**错误原因概述**

**最左侧两个窄框改变了最远点对。** 01、02 号宽约 51 像素，其他球场宽约 83 像素。原图显示左侧场地样式不同，可能被误归为网球场。若只看 03–10 号，最远约 132.14 米。该对照仅用于定位偏差，未从正式结果中剔除候选。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0276/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `hbb_detect` | `tenniscourt` → `bbox`, `center` | 水平框检测返回 10 个网球场候选，含左侧两块窄场地。 |
| 第 2 轮 | `finish` | `tenniscourt` → `bbox`, `center` | 规划器确认 10 个框都有中心坐标，未复核左侧场地的类别便结束。 |

## q0119

**原题**　Is there any car traveling southbound on the road?

**中文**　路上是否有向南行驶的汽车？

<a href="inputs/images/q0119.png"><img src="inputs/images/q0119.png" alt="q0119 原图" width="78%"></a>

<a href="action_views/q0119.png"><img src="action_views/q0119.png" alt="q0119 向南行驶的车的动作结果" width="100%"></a>

- **参考答案**　没有向南行驶的汽车。
- **实际结果（证据不足）**　已构图。3 辆车的长轴角为 17.1°、18.4°、18.2°，无法据此确认是否有车向南行驶。未进入下游。

**错误原因概述**

**规划器用车身长轴判断行驶方向，遗漏了车头朝向。** 同一条斜向道路上，朝左上和右下行驶的车辆可以有相同的长轴角。图中也没有车辆运动轨迹或道路行驶方向信息。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0119/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `obb_detect` | `vehicle` → `bbox` | 旋转框检测定位 3 辆车，返回车身的无向长轴。 |
| 第 2 轮 | `finish` | `vehicle` → `bbox` | 规划器认定角度和位置已足够，未核实车辆沿轴线向哪一端行驶。 |

## q0175

**原题**　Based on this aerial image, what is the nose orientation or heading of the largest aircraft present in degrees from north?

**中文**　根据这张航拍图，图中最大飞机的机头朝向（航向）相对正北是多少度？

<a href="inputs/images/q0175.png"><img src="inputs/images/q0175.png" alt="q0175 原图" width="33%"></a> <a href="action_views/q0175.png"><img src="action_views/q0175.png" alt="q0175 最大飞机航向的动作结果" width="65%"></a>

- **参考答案**　75°，允许范围为 67.5°–82.5°。
- **实际结果（证据不足）**　已构图。最大飞机为 07 号，长轴约 144.93 像素。按图上方为北换算，两个相反的可能航向为 78.9° 和 258.9°。未进入下游。

**错误原因概述**

**规划器找对了最大飞机，但没有确认哪端是机头。** 长轴与图像水平轴的夹角为 168.9°。从正北顺时针量得的两个候选方向相差 180°，只有 78.9° 落入参考范围。仅凭旋转框无法排除另一个方向。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0175/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg`, `axis_length_px`<br>`vehicle` → `bbox` | 旋转框检测得到 7 架飞机和 4 辆车，07 号飞机的长轴最长。 |
| 第 2 轮 | `finish` | `airplane` → `axis_length_px`, `axis_orientation_deg`, `bbox`<br>`vehicle` → `bbox` | 规划器认为轴长和轴角已足够，未补充机头指向。 |

## q0341

**原题**　Are all of the planes in same direction?

**中文**　所有飞机的朝向都相同吗？

<a href="inputs/images/q0341.png"><img src="inputs/images/q0341.png" alt="q0341 原图" width="78%"></a>

<a href="action_views/q0341.png"><img src="action_views/q0341.png" alt="q0341 飞机朝向是否一致的动作结果" width="100%"></a>

- **参考答案**　不同，两架飞机的朝向不一致。
- **实际结果（证据不足）**　已构图。01、02 号的旋转框长轴分别为 96.2° 和 95.9°，相差仅约 0.3°。原图中前者机头朝右，后者朝下，不能用这两个角度判断同向。未进入下游。

**错误原因概述**

**01 号框的长轴沿翼展方向，02 号框的长轴沿机身方向。** 两个框的长轴近乎平行，机头却明显不同向。工具还将 01 号标为轴向有歧义。规划器没有核实机头，转而补检了与问题无关的车辆。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0341/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0341_r1.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg`<br>`vehicle` → `bbox` | 检测出两架飞机。01 号框带有轴向歧义标记（图中星号）。 |
| [第 2 轮](action_views/q0341_r2.png) | `hbb_detect` | `airplane` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `bbox` | 为满足自行添加的车辆需求调用水平框检测。两架飞机与上轮合并，另有 5 个车辆框和 2 个田径场候选框。 |
| 第 3 轮 | `finish` | `airplane` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `bbox` | 规划器认为两个长轴角都有效，未查证机身方向就结束。 |

## q0330

**原题**　Estimate the orientation of ships with respect to the north side.

**中文**　估计图中船只相对于正北的朝向。

<a href="inputs/images/q0330.jpg"><img src="inputs/images/q0330.jpg" alt="q0330 原图" width="33%"></a> <a href="action_views/q0330.png"><img src="action_views/q0330.png" alt="q0330 船只朝向的动作结果" width="65%"></a>

- **参考答案**　题库同时写了“两艘船从正北顺时针约 45°”和“船首朝东南”。两者矛盾，前者指向东北，东南应约为 135°。
- **实际结果（判据矛盾）**　已构图。两艘船的长轴角分别为 141.2°、141.1°。若图上方为北，对应的无向轴线约为东北 51° 至西南 231°。未进入下游。

**错误原因概述**

**题库的方向与角度冲突，上游也没有识别船首。** 题库要求同时满足从正北顺时针 40°–50° 和船首朝东南，无法用同一航向满足两项。图中两条轴线换算后朝东北的一端约为 51°，略超角度上限。此题单列，不用相互矛盾的判据判定整题对错。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0330/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg` | 旋转框检出两艘船，并测得各自的轴角。 |
| 第 2 轮 | `finish` | `ship` → `axis_orientation_deg`, `bbox` | 规划器据此结束，未提取能区分船首与船尾的证据。 |

## q0321

**原题**　Are any vehicles travelling on the main highway?

**中文**　主干道上有车辆在行驶吗？

<a href="inputs/images/q0321.jpg"><img src="inputs/images/q0321.jpg" alt="q0321 原图" width="33%"></a> <a href="action_views/q0321.png"><img src="action_views/q0321.png" alt="q0321 主干道通行车辆的动作结果" width="65%"></a>

- **参考答案**　没有。题库说明检出的车与主干道区域不重叠。
- **实际结果（条件相符）**　已构图。03 号车位于两座立交桥下方的纵向道路，与 01、02 号桥面框均不相交。结合原图可判断该车不在横向主干道上，与参考结论相符。未进入下游。

**错误原因概述**

**规划器只要求定位车辆，图中没有完整主干道范围。** 两个桥面框只覆盖横向道路的中段。把桥面近似当作主干道区域能得到参考结论，但仅凭框外位置无法区分纵向支路和主干道两端。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0321/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| 第 1 轮 | `hbb_detect` | `vehicle` → `bbox` | 定位到 1 辆车和 2 座立交桥。 |
| 第 2 轮 | `finish` | `vehicle` → `bbox` | 规划器认为已有车辆与桥面的位置足够，未再提取完整的主干道区域。 |

## q0333

**原题**　Detect the runway marking and the main airplane, and calculate the distance (in meters, GSD=0.3 m/px) between their centers.

**中文**　检测跑道标记和主要飞机，按地面采样距离 0.3 米/像素计算两者中心之间的距离（米）。

<a href="inputs/images/q0333.jpg"><img src="inputs/images/q0333.jpg" alt="q0333 原图" width="33%"></a> <a href="action_views/q0333.png"><img src="action_views/q0333.png" alt="q0333 跑道标记与飞机的动作结果" width="65%"></a>

- **参考答案**　跑道标记“27”与飞机相距约 153 米，允许范围为 137.7–168.3 米。
- **实际结果（条件相符）**　已构图。对照原图可见 15 号框圈住数字“27”，到 01 号飞机的中心距为 **153.23 米**，符合参考范围。未进入下游。

**错误原因概述**

**第 2 轮识别到数字“27”，但没有把数字与具体框关联。** 13 个候选在图中都叫 `runway_marking`。14、15、16 号到飞机的距离分别为 141.77、153.23、165.43 米，均在允许范围内。需要对照原图才能确认应选 15 号。

| 轮次 | 执行动作 | [requirements](run_003/samples/thinkgeo_q0333/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0333_r1.png) | `hbb_detect` | `airplane` → `bbox`<br>`runway_marking` → `bbox` | 水平框检测得到 1 架飞机和 2 艘船。 |
| [第 2 轮](action_views/q0333_r2.png) | `perceive`（定位） | `airplane` → `bbox`<br>`runway_marking` → `bbox` | 模型补检到 13 处标记，文字描述提到了右侧的“27”，未指明编号。 |
| 第 3 轮 | `finish` | `airplane` → `bbox`<br>`runway_marking` → `bbox` | 规划器确认各候选都有中心坐标便结束，未区分数字和其他跑道标线。 |

## q0091

**原题**　Is tennis court closer to north side or south side zebra crossings, assuming GSD 0.8m/px.

**中文**　假设地面采样距离为 0.8 米/像素，网球场离北侧斑马线更近，还是离南侧斑马线更近？

<a href="inputs/images/q0091.png"><img src="inputs/images/q0091.png" alt="q0091 原图" width="33%"></a> <a href="action_views/q0091.png"><img src="action_views/q0091.png" alt="q0091 网球场与斑马线的动作结果" width="65%"></a>

- **参考答案**　北侧斑马线更近。
- **实际结果（相符）**　首轮检出网球场 05、06，第 2 轮补检出北侧斑马线 14 和南侧斑马线 15。两球场中心到北侧分别约 174.05、149.09 米，到南侧分别约 363.06、349.42 米，均为**北侧更近**。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0091/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0091_r1.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`zebra_crossing` → `bbox` | 检出网球场 05、06，检测词表不含斑马线。 |
| [第 2 轮](action_views/q0091_r2.png) | `perceive`（定位） | `tenniscourt` → `bbox`<br>`zebra_crossing` → `bbox` | 补检到北侧斑马线 14 和南侧斑马线 15。 |
| 第 3 轮 | `finish` | `tenniscourt` → `bbox`<br>`zebra_crossing` → `bbox` | 确认两类目标都有检测框，结束取证并构图。 |
