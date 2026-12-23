# ThinkGeo 上游复盘｜2 题外观属性复测

**1/2 题成功构图，两项局部修复均生效。** q0144 取得 5 架飞机的机尾颜色，识别出 04 号飞机为红尾。q0225 首轮漏报颜色需求，第 2 轮在同一条决策中追加 `color` 并查询全部 7 辆车的颜色。本轮只运行上游，未进入下游。以下分类按本轮证据复核，不代表端到端答题准确率。

- **未构图（1）**　[q0144 已识别红尾飞机，两次搜索均未检出车辆](#q0144)
- **证据不足（1）**　[q0225 已识别红色车辆，无向长轴无法区分同向和反向](#q0225)

**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。加粗表示相较上一轮新增的属性。点击列名可查看该题的原始决策记录。逐对象记录中的颜色为模型输出，取证成功数只统计通过校验的记录。

**看图说明**　每题依次展示原图与动作结果，点击可放大。框号 01 对应对象 `o001`。点击轮次可查看单轮图。q0144 的橙色水平框来自 HBB，框号后标注机尾颜色。q0225 的黄色旋转框来自 OBB，虚线表示无向长轴，框号后依次标注长轴角和车身颜色。

两题均取自 2026-12-17 的 Qwen4-35B-A3B [本轮复测](run_001/report.json)，共发起 7 次决策请求。两题均通过[项目校验](run_001/validation.json)，[下游文件检查](run_001/downstream_integrity.json)通过。

<details>
<summary>运行配置与原始记录</summary>

本轮沿用[原实验配置](../q0091_q0094_q0119_q0133_q0144_q0175_q0225_q0276_q0321_q0330_q0333_q0341/config.yaml)，使用原图和原题重新运行模型与工具，未向模型提供参考答案。决策预览长边 1,024 像素，上下文上限 16,384 个 token，单轮输出上限 1,024 个 token，最多三次取证和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 图协议和 `spatial_answers_v2` 答案协议。

[原题与图片路径](inputs/inputs.jsonl) · [q0144 原图哈希](run_001/samples/thinkgeo_q0144/upstream/request.json) · [q0225 原图哈希](run_001/samples/thinkgeo_q0225/upstream/request.json) · [运行配置](run_001/config.json) · [模型运行环境](run_001/runtime/runtime.json) · [源码哈希](run_001/source_sha256.json) · [上游状态](run_001/report.json) · [本轮空间图](run_001/graph.jsonl)

</details>

## q0144

**原题**　Is there any vehicle within 20 meter radius of red tail plane? (assuming GSD 0.8 m/px)

**中文**　假设地面采样距离为 0.8 米/像素，红色机尾的飞机周围半径 20 米内是否有车辆？

<a href="inputs/images/q0144.jpg"><img src="inputs/images/q0144.jpg" alt="q0144 原图" width="33%"></a> <a href="action_views/q0144.png"><img src="action_views/q0144.png" alt="q0144 的 5 个飞机框与机尾颜色，04 号为红尾" width="65%"></a>

- **参考答案**　没有。
- **实际结果（未构图）**　5 架飞机均取得机尾颜色，只有 [04 号飞机](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o004/crop.png)被识别为红尾。未取得车辆框，无法核实其周围 20 米内是否有车。未进入下游。

**错误原因概述**

**机尾颜色已确认，但两次车辆搜索都没有返回候选框。** 第 1 轮 HBB 未检出车辆，第 3 轮整图补检也返回空列表。空结果无法证明红尾飞机周围 20 米内无车。现有校验仍要求取得车辆框，取证机会用完后仅保存了[部分证据](run_001/samples/thinkgeo_q0144/upstream/extraction_results.partial.json)。本题尚未验证机尾颜色写入完整空间图的步骤。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0144/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0144_r1.png) | `hbb_detect` | `airplane` → `bbox`, `part_colors.tail`<br>`vehicle` → `bbox` | 声明机尾颜色和车辆位置需求。检出 5 架飞机，未检出车辆。 |
| [第 2 轮](action_views/q0144_r2.png) | `perceive`（属性识别） | `airplane` → `bbox`, `part_colors.tail`<br>`vehicle` → `bbox` | 逐架检查机尾。[04 号为红色](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o004/generation/response.json)，01 号为深色，02、03、05 号为白色。 |
| [第 3 轮](action_views/q0144_r3.png) | `perceive`（定位） | `airplane` → `bbox`, `part_colors.tail`<br>`vehicle` → `bbox` | [整图补检](run_001/samples/thinkgeo_q0144/upstream/round_03/perception/generation/response.json)返回 0 个车辆候选。 |
| 第 4 轮 | `finish` | `airplane` → `bbox`, `part_colors.tail`<br>`vehicle` → `bbox` | 3 次取证机会已用完，规划器确认仍缺车辆位置，以[证据不足](run_001/samples/thinkgeo_q0144/upstream/status.json)结束。 |

<details>
<summary>逐架查看裁剪图与颜色识别记录</summary>

| 飞机 | 机尾颜色 | 本轮证据 |
|---|---|---|
| 01 | 深色 | [裁剪图](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o001/crop.png) · [原始响应](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o001/generation/response.json) |
| 02 | 白色 | [裁剪图](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o002/crop.png) · [原始响应](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o002/generation/response.json) |
| 03 | 白色 | [裁剪图](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o003/crop.png) · [原始响应](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o003/generation/response.json) |
| 04 | **红色** | [裁剪图](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o004/crop.png) · [原始响应](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o004/generation/response.json) |
| 05 | 白色 | [裁剪图](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o005/crop.png) · [原始响应](run_001/samples/thinkgeo_q0144/upstream/round_02/perception/o005/generation/response.json) |

</details>

## q0225

**原题**　Is there any other car moving in the same direction as the red truck?

**中文**　是否有其他汽车与红色卡车同向行驶？

<a href="inputs/images/q0225.png"><img src="inputs/images/q0225.png" alt="q0225 原图" width="33%"></a> <a href="action_views/q0225.png"><img src="action_views/q0225.png" alt="q0225 的 7 个车辆旋转框、长轴角和车身颜色，03 号为红色" width="65%"></a>

- **参考答案**　没有其他汽车与红色卡车同向行驶。
- **实际结果（证据不足）**　已构图。7 辆车均取得颜色和长轴角，只有 [03 号车](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o003/crop.png)被识别为红色。现有证据无法核实是否有其他汽车与其同向行驶。未进入下游。

**错误原因概述**

**第 2 轮已补齐颜色，但第 3 轮结束时仍缺少车头朝向或运动方向证据。** 7 辆车的长轴角为 145.79° 至 149.85°。反向行驶的车辆也可能有相同的长轴角，因此不能据此判定同向。图中所有车辆均归为 `vehicle`，也未独立确认 03 号车的卡车身份。

| 轮次 | 执行动作 | [requirements](run_001/samples/thinkgeo_q0225/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/q0225_r1.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg` | 取得 7 个车辆旋转框和长轴角，首轮未声明颜色需求。 |
| [第 2 轮](action_views/q0225_r2.png) | `perceive`（属性识别） | `vehicle` → `axis_orientation_deg`, `bbox`, **`color`** | [同一轮追加颜色并查询已有车辆](run_001/samples/thinkgeo_q0225/upstream/round_02/audit.json)。7 条记录全部通过校验，没有重复检测。 |
| 第 3 轮 | `finish` | `vehicle` → `axis_orientation_deg`, `bbox`, `color` | 规划器确认已声明的属性齐全，正常结束并[构图](run_001/samples/thinkgeo_q0225/transition/graph.json)。图中保留车辆框、原始轴向、颜色和来源。 |

<details>
<summary>逐车查看裁剪图与颜色识别记录</summary>

| 车辆 | 长轴角 | 车身颜色 | 本轮证据 |
|---|---:|---|---|
| 01 | 147.53° | 白色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o001/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o001/generation/response.json) |
| 02 | 147.52° | 黑色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o002/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o002/generation/response.json) |
| 03 | 146.21° | **红色** | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o003/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o003/generation/response.json) |
| 04 | 147.54° | 白色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o004/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o004/generation/response.json) |
| 05 | 149.85° | 黑色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o005/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o005/generation/response.json) |
| 06 | 146.35° | 白色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o006/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o006/generation/response.json) |
| 07 | 145.79° | 白色 | [裁剪图](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o007/crop.png) · [原始响应](run_001/samples/thinkgeo_q0225/upstream/round_02/perception/o007/generation/response.json) |

</details>
