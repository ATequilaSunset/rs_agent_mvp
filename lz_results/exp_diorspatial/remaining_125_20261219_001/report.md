# DIOR Spatial77 上游复盘｜剩余 125 题

**已完成 · 已归档 125/125 题，已复核 125 题，其中 115 题成功构图。** 共记录 377 轮决策，其中 369 轮返回非空 `requirements`。本轮只运行上游，未进入下游。

**证据复核**　58 题相符，19 题不相符，38 题证据不足，10 题未构图。分类依据本轮最终候选及其可用属性，未将复核计算计作模型的端到端答案。更新于 2026-12-19 18:59 CST。

[抽题清单](selection.json) · [逐题汇总表](summary.csv) · [运行进度](progress.json) · [原始批次记录](#批次记录)

- **相符（58）**　[center-11896](#center-11896) · [center-12011](#center-12011) · [center-12091](#center-12091) · [center-19963](#center-19963) · [center-15624](#center-15624) · [center-12758](#center-12758) · [center-12938](#center-12938) · [center-12995](#center-12995) · [SR35](#sr35) · [center-12996](#center-12996) · [center-13775](#center-13775) · [center-14171](#center-14171) · [center-14431](#center-14431) · [center-14511](#center-14511) · [center-14515](#center-14515) · [center-14762](#center-14762) · [center-15347](#center-15347) · [center-15481](#center-15481) · [center-16236](#center-16236) · [center-16718](#center-16718) · [center-16842](#center-16842) · [center-17162](#center-17162) · [center-17390](#center-17390) · [center-12223](#center-12223) · [center-18351](#center-18351) · [center-18655](#center-18655) · [center-18673](#center-18673) · [center-19783](#center-19783) · [center-20223](#center-20223) · [center-20496](#center-20496) · [center-20899](#center-20899) · [center-21589](#center-21589) · [center-22570](#center-22570) · [center-22795](#center-22795) · [center-22841](#center-22841) · [center-22915](#center-22915) · [center-23259](#center-23259) · [SR02](#sr02) · [SR32](#sr32) · [SR12](#sr12) · [SR13](#sr13) · [SR14](#sr14) · [SR15](#sr15) · [SR16](#sr16) · [SR19](#sr19) · [SR21](#sr21) · [SR24](#sr24) · [SR25](#sr25) · [SR27](#sr27) · [SR28](#sr28) · [C06](#c06) · [C28](#c28) · [C30](#c30) · [C32](#c32) · [C37](#c37) · [C46](#c46) · [C47](#c47) · [C49](#c49)
- **不相符（19）**　[center-12129](#center-12129) · [center-12301](#center-12301) · [center-12169](#center-12169) · [center-17448](#center-17448) · [center-17617](#center-17617) · [SR42](#sr42) · [center-18715](#center-18715) · [center-19387](#center-19387) · [center-19748](#center-19748) · [center-15897](#center-15897) · [SR18](#sr18) · [SR20](#sr20) · [C07](#c07) · [C31](#c31) · [C34](#c34) · [C35](#c35) · [C38](#c38) · [C40](#c40) · [C45](#c45)
- **证据不足（38）**　[center-13930](#center-13930) · [SR36](#sr36) · [SR37](#sr37) · [center-14525](#center-14525) · [SR33](#sr33) · [SR40](#sr40) · [SR41](#sr41) · [center-23241](#center-23241) · [SR03](#sr03) · [SR17](#sr17) · [SR23](#sr23) · [SR30](#sr30) · [C01](#c01) · [C02](#c02) · [C05](#c05) · [C08](#c08) · [C09](#c09) · [C10](#c10) · [C11](#c11) · [C12](#c12) · [C13](#c13) · [C14](#c14) · [C15](#c15) · [C16](#c16) · [C17](#c17) · [C18](#c18) · [C19](#c19) · [C20](#c20) · [C21](#c21) · [C22](#c22) · [C23](#c23) · [C24](#c24) · [C29](#c29) · [C33](#c33) · [C42](#c42) · [C44](#c44) · [C48](#c48) · [C50](#c50)
- **未构图（10）**　[SR38](#sr38) · [center-22071](#center-22071) · [center-22225](#center-22225) · [SR43](#sr43) · [SR31](#sr31) · [SR09](#sr09) · [SR29](#sr29) · [C36](#c36) · [C41](#c41) · [C43](#c43)

**读表说明**　按题号点击查看原题、译文、参考答案和动作记录。各题的“实际结果”链接至未经改写的提取文件。点击 `requirements` 查看原始动作轨迹，表中声明按规划器输出顺序排列。未生成决策与空需求分别记录。取证失败的题保留部分结果和失败轮次。

**看图说明**　左侧为原图，右侧为最终动作图，点击可放大。图中 01 表示本轮对象 `o001`，编号与题库相互独立。实线表示检测框，圆点表示中心，旋转框内虚线表示无向长轴，半透明色块表示实测掩码。多轮取证可点击轮次查看当轮结果或原始记录。C36 和 C37 的分界线仅供复核。颜色与标签用于辨认候选，未删去误检对象。

<details>
<summary>运行配置、复核方法与原始记录</summary>

从 DIOR Spatial77 的 138 个公开输入中，按完整样本 ID 排除[第一轮 3 题](../report.md)与[第二轮 10 题](../batch_010_20261218_001/report.md)，包括前一轮未构图的 C04。其余 125 题来自 55 张图像，同图不同题各自重新推理。上游仅使用原题与原图，报告在逐题推理结束后读取题库参考答案及题意标注。各题参考文件保留原始审核状态。

沿用 Qwen4-35B-A3B 与 `react_extraction_zoom_thinking.yaml`，开启思考和局部放大，复用常驻模型。输入 800 × 800 像素，决策预览长边上限 1,024 像素，上下文上限 32,768 个 token，决策与视觉属性输出上限分别为 8,192 和 1,024 个 token。每题最多三次取证、两次放大和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 和 `spatial_answers_v2`。项目内置校验检查证据来源与构图一致性，不判断实际检测是否正确。

复核只使用本轮输出。位置与 `dist_center_px` 使用原图水平框中点，缺少原生水平框时使用旋转框外接框或已观测的定位框。长轴取旋转框。面积、覆盖、包含和重叠使用掩码，面积筛选后回到同一对象的定位框。停靠归属须有实际观测。定位框一一匹配，报告按 IoU ≥ 0.50 且数量一致判为相符，明确要求顺序时另核对顺序。0.50 是本报告的复核口径。数值按题目精度比较，未明确要求近似的整数按原值比较。缺少区分对象所需的属性时列为证据不足，未通过取证结束判断的题单列为未构图。

[常驻会话说明](../resident/README.md) · [模型加载记录](../resident/runtime/runtime.json) · [批次调度日志](monitor.log) · [逐题复核记录](summary.json)

</details>

## 批次记录

| 批次 | 归档题数 | 构图 | 运行记录 | 项目校验 |
|---|---:|---:|---|---|
| 01 | 10/10 | 10 | [输入](../batch_rem_20261219_001_01/selection.json) · [日志](../batch_rem_20261219_001_01/inference.log) · [配置](../batch_rem_20261219_001_01/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_01/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_01/run_001/report.json) · [运行时间](../batch_rem_20261219_001_01/execution.json) | [通过](../batch_rem_20261219_001_01/run_001/validation.json) |
| 02 | 10/10 | 9 | [输入](../batch_rem_20261219_001_02/selection.json) · [日志](../batch_rem_20261219_001_02/inference.log) · [配置](../batch_rem_20261219_001_02/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_02/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_02/run_001/report.json) · [运行时间](../batch_rem_20261219_001_02/execution.json) | [通过](../batch_rem_20261219_001_02/run_001/validation.json) |
| 03 | 10/10 | 10 | [输入](../batch_rem_20261219_001_03/selection.json) · [日志](../batch_rem_20261219_001_03/inference.log) · [配置](../batch_rem_20261219_001_03/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_03/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_03/run_001/report.json) · [运行时间](../batch_rem_20261219_001_03/execution.json) | [通过](../batch_rem_20261219_001_03/run_001/validation.json) |
| 04 | 10/10 | 10 | [输入](../batch_rem_20261219_001_04/selection.json) · [日志](../batch_rem_20261219_001_04/inference.log) · [配置](../batch_rem_20261219_001_04/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_04/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_04/run_001/report.json) · [运行时间](../batch_rem_20261219_001_04/execution.json) | [通过](../batch_rem_20261219_001_04/run_001/validation.json) |
| 05 | 10/10 | 10 | [输入](../batch_rem_20261219_001_05/selection.json) · [日志](../batch_rem_20261219_001_05/inference.log) · [配置](../batch_rem_20261219_001_05/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_05/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_05/run_001/report.json) · [运行时间](../batch_rem_20261219_001_05/execution.json) | [通过](../batch_rem_20261219_001_05/run_001/validation.json) |
| 06 | 10/10 | 7 | [输入](../batch_rem_20261219_001_06/selection.json) · [日志](../batch_rem_20261219_001_06/inference.log) · [配置](../batch_rem_20261219_001_06/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_06/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_06/run_001/report.json) · [运行时间](../batch_rem_20261219_001_06/execution.json) | [通过](../batch_rem_20261219_001_06/run_001/validation.json) |
| 07 | 10/10 | 8 | [输入](../batch_rem_20261219_001_07/selection.json) · [日志](../batch_rem_20261219_001_07/inference.log) · [配置](../batch_rem_20261219_001_07/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_07/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_07/run_001/report.json) · [运行时间](../batch_rem_20261219_001_07/execution.json) | [通过](../batch_rem_20261219_001_07/run_001/validation.json) |
| 08 | 10/10 | 9 | [输入](../batch_rem_20261219_001_08/selection.json) · [日志](../batch_rem_20261219_001_08/inference.log) · [配置](../batch_rem_20261219_001_08/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_08/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_08/run_001/report.json) · [运行时间](../batch_rem_20261219_001_08/execution.json) | [通过](../batch_rem_20261219_001_08/run_001/validation.json) |
| 09 | 10/10 | 10 | [输入](../batch_rem_20261219_001_09/selection.json) · [日志](../batch_rem_20261219_001_09/inference.log) · [配置](../batch_rem_20261219_001_09/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_09/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_09/run_001/report.json) · [运行时间](../batch_rem_20261219_001_09/execution.json) | [通过](../batch_rem_20261219_001_09/run_001/validation.json) |
| 10 | 10/10 | 10 | [输入](../batch_rem_20261219_001_10/selection.json) · [日志](../batch_rem_20261219_001_10/inference.log) · [配置](../batch_rem_20261219_001_10/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_10/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_10/run_001/report.json) · [运行时间](../batch_rem_20261219_001_10/execution.json) | [通过](../batch_rem_20261219_001_10/run_001/validation.json) |
| 11 | 10/10 | 10 | [输入](../batch_rem_20261219_001_11/selection.json) · [日志](../batch_rem_20261219_001_11/inference.log) · [配置](../batch_rem_20261219_001_11/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_11/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_11/run_001/report.json) · [运行时间](../batch_rem_20261219_001_11/execution.json) | [通过](../batch_rem_20261219_001_11/run_001/validation.json) |
| 12 | 10/10 | 7 | [输入](../batch_rem_20261219_001_12/selection.json) · [日志](../batch_rem_20261219_001_12/inference.log) · [配置](../batch_rem_20261219_001_12/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_12/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_12/run_001/report.json) · [运行时间](../batch_rem_20261219_001_12/execution.json) | [通过](../batch_rem_20261219_001_12/run_001/validation.json) |
| 13 | 5/5 | 5 | [输入](../batch_rem_20261219_001_13/selection.json) · [日志](../batch_rem_20261219_001_13/inference.log) · [配置](../batch_rem_20261219_001_13/run_001/config.json) · [源码哈希](../batch_rem_20261219_001_13/run_001/source_sha256.json) · [状态](../batch_rem_20261219_001_13/run_001/report.json) · [运行时间](../batch_rem_20261219_001_13/execution.json) | [通过](../batch_rem_20261219_001_13/run_001/validation.json) |

## center-11896

**原题**　Mark all tennis courts below and to the left of the topmost baseball field.

**中文**　标出最上方的棒球场左下方的所有网球场。

<a href="center-11896/11896.jpg"><img src="center-11896/11896.jpg" alt="center-11896 原图" width="33%"></a> <a href="action_views/center-11896.png"><img src="action_views/center-11896.png" alt="center-11896 动作结果" width="65%"></a>

- **[参考答案](center-11896/reference.json)**　`[244, 223, 295, 336]`、`[174, 223, 225, 336]`、`[95, 222, 146, 335]`、`[25, 223, 76, 336]`。
- **[实际结果（相符）](center-11896/extraction_results.json)**　已[构图](center-11896/graph.json)，保留 2 个棒球场、8 个网球场。参照为 02 号棒球场，左下方有 4 个网球场。复核选出 **03、05、07、09 号**。对应框 IoU 为 0.951、0.962、0.955、0.960。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-11896/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-11896.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`baseballfield` → `bbox` | 全图检测返回 2 个棒球场、8 个网球场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-11896/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-11896/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出 2 个 baseballfield 与 8 个 tenniscourt 候选框，覆盖画面左上灰色场地区的全部 8 片球场及两处棒球场，位置证据齐全，空间筛选交由下游 |

## center-12011

**原题**　Mark all baseball fields above the running track.

**中文**　标出田径场上方的所有棒球场。

<a href="center-12011/12011.jpg"><img src="center-12011/12011.jpg" alt="center-12011 原图" width="33%"></a> <a href="action_views/center-12011.png"><img src="action_views/center-12011.png" alt="center-12011 动作结果" width="65%"></a>

- **[参考答案](center-12011/reference.json)**　`[146, 99, 271, 221]`、`[331, 116, 452, 237]`、`[146, 261, 241, 360]`。
- **[实际结果（相符）](center-12011/extraction_results.json)**　已[构图](center-12011/graph.json)，保留 4 个棒球场、1 个田径场、8 个网球场。参照为 05 号田径场，上方有 3 个棒球场。复核选出 **02、03、04 号**。对应框 IoU 为 0.938、0.914、0.975。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12011/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12011.png) | `hbb_detect` | `baseballfield` → `bbox` | 全图检测返回 4 个棒球场、8 个网球场、1 个田径场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12011/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12011/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已给出 4 处 baseballfield 候选（o001 左下、o002 中左、o003 左上、o004 右上），与画面中四处沙土内场逐一对应，bbox 均已取得；跑道作为空间参照已由 groundtrackfield 候选覆盖，无需追加属性。 |

## center-12091

**原题**　Find the three tennis courts to the right of the basketball court that are farthest from it.

**中文**　在篮球场右侧，找出与它中心距离最远的 3 个网球场。

<a href="center-12091/12091.jpg"><img src="center-12091/12091.jpg" alt="center-12091 原图" width="33%"></a> <a href="action_views/center-12091.png"><img src="action_views/center-12091.png" alt="center-12091 动作结果" width="65%"></a>

- **[参考答案](center-12091/reference.json)**　`[413, 320, 486, 478]`、`[291, 321, 364, 479]`、`[420, 82, 493, 240]`。
- **[实际结果（相符）](center-12091/extraction_results.json)**　已[构图](center-12091/graph.json)，保留 1 个篮球场、6 个网球场、3 辆车辆。参照为 01 号篮球场，右侧有 5 个网球场。所选中心距依次为 423.78、344.42、324.92 像素。复核选出 **06、04、07 号**。对应框 IoU 为 0.970、0.976、0.982。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12091/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12091.png) | `hbb_detect` | `tenniscourt` → `bbox`, `center`<br>`basketballcourt` → `bbox`, `center` | 全图检测返回 1 个篮球场、3 辆车辆、6 个网球场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12091/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12091/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`, `center`<br>`tenniscourt` → `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已给出唯一篮球场候选 o001 与全部 6 个网球场候选（左侧两块 o002/o003，中块四块 o004–o007），bbox 与 center 均有来源明确的证据，与画面中球场布局一致，无明显漏检；距离与右侧筛选由下游完成。 |

## center-12129

**原题**　Find the ship to the left of the bottommost ship that is farthest from it.

**中文**　在最下方的船舶左侧，找出与它中心距离最远的 1 艘船舶。

<a href="center-12129/12129.jpg"><img src="center-12129/12129.jpg" alt="center-12129 原图" width="33%"></a> <a href="action_views/center-12129.png"><img src="action_views/center-12129.png" alt="center-12129 动作结果" width="65%"></a>

- **[参考答案](center-12129/reference.json)**　`[55, 189, 186, 462]`。
- **[实际结果（不相符）](center-12129/extraction_results.json)**　已[构图](center-12129/graph.json)，保留 5 艘船舶。参照为 04 号船舶，左侧有 3 个船舶。所选中心距为 518.98 像素。复核选出 **01 号**。对应框 IoU 为 0.000。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 1 轮把左缘窄条区域列为 01 号船，置信度约 0.204。第 2 轮放大后，规划器仍在第 3 轮保留该候选。它距 04 号参照船 518.98 像素，超过对应参考目标的 02 号（442.31 像素），改变了最远船的排序。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12129/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12129.png) | `hbb_detect` | `ship` → `bbox`, `center` | 全图检测返回 5 艘船舶。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12129/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12129/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox`, `center` | 放大原图区域 `[0, 224, 160, 528]`，得到 539 × 1024 像素视图。 |
| [第 3 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12129/upstream/round_03/audit.json) | `finish` | `ship` → `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 全部船舶候选（o001-o005）均已具备 bbox 与 center；zoom 切片核实左缘区域仅为码头边系泊的小艇/结构，o001 作为低置信候选保留，无其他明显漏检，空间关系所需位置证据齐全 |

## center-12301

**原题**　Mark all basketball courts below the leftmost basketball court.

**中文**　标出最左侧的篮球场下方的所有篮球场。

<a href="center-12301/12301.jpg"><img src="center-12301/12301.jpg" alt="center-12301 原图" width="33%"></a> <a href="action_views/center-12301.png"><img src="action_views/center-12301.png" alt="center-12301 动作结果" width="65%"></a>

- **[参考答案](center-12301/reference.json)**　`[287, 402, 535, 669]`、`[442, 288, 691, 557]`。
- **[实际结果（不相符）](center-12301/extraction_results.json)**　已[构图](center-12301/graph.json)，保留 11 个篮球场、3 辆车辆。参照为 08 号篮球场，下方有 7 个篮球场。复核选出 **01、02、04、09、11、13、14 号**。对应框 IoU 为 0.980、0.976。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 2 轮模型到达生成上限或提前结束，未形成可执行的决策。 第 1 轮返回 4 个篮球场。第 3 轮降低检测阈值后增加 7 个低置信度框，其中 08 号的中心比原参照 01 号向左约 32 像素、向上约 45 像素，成为新的最左参照。规划器在结束时提到了重复框，但全部保留。最终在参照下方选出 7 个框，02、04 号与参考匹配，另有 5 个多余候选。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12301/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12301_r1.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 3 辆车辆、4 个篮球场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12301/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12301/upstream/round_02/audit.json) | 未执行 | 未生成 | 模型到达生成上限或提前结束，未形成可执行的决策。 |
| [第 3 轮](action_views/center-12301.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 3 辆车辆、11 个篮球场。本次阈值为 0.12。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12301/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12301/upstream/round_04/audit.json) | `finish`（只读） | `basketballcourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且只读；全部篮球场候选均已取得来源明确的 bbox 与 center，声明的必要属性齐备，部分候选存在重叠重复，交由下游处理 |

## center-19963

**原题**　Find the three vehicles below the leftmost storage tank that are farthest from it.

**中文**　在最左侧的储罐下方，找出与它中心距离最远的 3 辆车辆。

<a href="center-19963/19963.jpg"><img src="center-19963/19963.jpg" alt="center-19963 原图" width="33%"></a> <a href="action_views/center-19963.png"><img src="action_views/center-19963.png" alt="center-19963 动作结果" width="65%"></a>

- **[参考答案](center-19963/reference.json)**　`[530, 674, 543, 707]`、`[504, 677, 520, 716]`、`[445, 677, 461, 713]`。
- **[实际结果（相符）](center-19963/extraction_results.json)**　已[构图](center-19963/graph.json)，保留 6 个储罐、5 辆车辆。参照为 01 号储罐，下方有 4 个车辆。所选中心距依次为 440.08、423.67、373.63 像素。复核选出 **10、09、08 号**。对应框 IoU 为 0.785、0.877、0.814。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-19963/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-19963_r1.png) | `hbb_detect` | `storagetank` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 6 个储罐、5 辆车辆。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-19963/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-19963/upstream/round_02/zoom.png) | `zoom_in` | `storagetank` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[0, 432, 800, 800]`，得到 1024 × 471 像素视图。 |
| [第 3 轮](action_views/center-19963.png) | `hbb_detect` | `storagetank` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 4 个储罐、4 辆车辆。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-19963/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-19963/upstream/round_04/audit.json) | `finish` | `storagetank` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 最左储料罐 o001 与全部车辆候选的 bbox/center 均有 HBB 来源；其下方车辆候选 o007-o010 位置完整，低置信度切片复查未再新增，距离排序与最远三辆选择由下游完成，无需追加外观或测量属性。 |

## center-15624

**原题**　Find the two basketball courts below and to the right of the leftmost basketball court that are closest to it.

**中文**　在最左侧的篮球场右下方，找出与它中心距离最近的 2 个篮球场。

<a href="center-15624/15624.jpg"><img src="center-15624/15624.jpg" alt="center-15624 原图" width="33%"></a> <a href="action_views/center-15624.png"><img src="action_views/center-15624.png" alt="center-15624 动作结果" width="65%"></a>

- **[参考答案](center-15624/reference.json)**　`[211, 78, 337, 240]`、`[309, 101, 435, 263]`。
- **[实际结果（相符）](center-15624/extraction_results.json)**　已[构图](center-15624/graph.json)，保留 8 个篮球场。参照为 01 号篮球场，右下方有 5 个篮球场。所选中心距依次为 98.91、198.90 像素。复核选出 **02、03 号**。对应框 IoU 为 0.960、0.973。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-15624/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-15624.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 8 个篮球场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-15624/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-15624/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出全部篮球场候选（主排 5 块与右侧区块），最左球场及其右下方邻近球场的 bbox/center 均有来源明确的证据，题目仅需位置关系，无需追加属性。 |

## center-12758

**原题**　Find the two wind turbines above the leftmost wind turbine that are farthest from it.

**中文**　在最左侧的风机上方，找出与它中心距离最远的 2 台风机。

<a href="center-12758/12758.jpg"><img src="center-12758/12758.jpg" alt="center-12758 原图" width="33%"></a> <a href="action_views/center-12758.png"><img src="action_views/center-12758.png" alt="center-12758 动作结果" width="65%"></a>

- **[参考答案](center-12758/reference.json)**　`[718, 135, 754, 187]`、`[481, 118, 531, 158]`。
- **[实际结果（相符）](center-12758/extraction_results.json)**　已[构图](center-12758/graph.json)，保留 5 台风机。参照为 01 号风机，上方有 3 个风机。所选中心距依次为 784.30、612.24 像素。复核选出 **05、04 号**。对应框 IoU 为 0.866、0.852。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12758/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12758.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 5 台风机。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12758/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12758/upstream/round_02/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 整图 HBB 已给出全部 5 个风力发电机候选及 bbox/center，与画面中可见的白色塔基与叶片阴影一一对应，题目所需的位置证据齐全，空间关系交由下游计算 |

## center-12938

**原题**　Mark all baseball fields below and to the right of the topmost storage tank.

**中文**　标出最上方的储罐右下方的所有棒球场。

<a href="center-12938/12938.jpg"><img src="center-12938/12938.jpg" alt="center-12938 原图" width="33%"></a> <a href="action_views/center-12938.png"><img src="action_views/center-12938.png" alt="center-12938 动作结果" width="65%"></a>

- **[参考答案](center-12938/reference.json)**　`[632, 359, 749, 483]`、`[415, 555, 531, 678]`。
- **[实际结果（相符）](center-12938/extraction_results.json)**　已[构图](center-12938/graph.json)，保留 3 个棒球场、13 个储罐。参照为 05 号储罐，右下方有 2 个棒球场。复核选出 **02、03 号**。对应框 IoU 为 0.943、0.974。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12938/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12938.png) | `hbb_detect` | `baseballfield` → `bbox`<br>`storagetank` → `bbox` | 全图检测返回 13 个储罐、3 个棒球场。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12938/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12938/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox`<br>`storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表检测已给出全部棒球场地候选（o001/o002/o003）及储罐候选 bbox，最上方储罐为 o005（y≈43-147），两类所需属性均有来源明确的证据，未见明显漏检。 |

## center-12995

**原题**　Find the two airplanes below and to the left of the topmost airplane that are closest to it.

**中文**　在最上方的飞机左下方，找出与它中心距离最近的 2 架飞机。

<a href="center-12995/12995.jpg"><img src="center-12995/12995.jpg" alt="center-12995 原图" width="33%"></a> <a href="action_views/center-12995.png"><img src="action_views/center-12995.png" alt="center-12995 动作结果" width="65%"></a>

- **[参考答案](center-12995/reference.json)**　`[164, 83, 206, 119]`、`[111, 82, 148, 121]`。
- **[实际结果（相符）](center-12995/extraction_results.json)**　已[构图](center-12995/graph.json)，保留 11 架飞机、2 个trainstation、1 辆车辆。参照为 06 号飞机，左下方有 5 个飞机。所选中心距依次为 79.54、105.60 像素。复核选出 **05、02 号**。对应框 IoU 为 0.926、0.834。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_01/run_001/samples/dior-center-12995/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12995.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 11 架飞机、2 个trainstation、1 辆车辆。 [观测](../batch_rem_20261219_001_01/run_001/samples/dior-center-12995/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_01/run_001/samples/dior-center-12995/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已检出全部 11 个飞机候选（顶部 1 架、y≈100 一排 5 架、y≈157 一排 3 架、中部 1 架、南部大型 1 架），与原图可见目标一致，无明显漏检；题目仅需位置关系，bbox/center 证据已具备。 |

## SR35

**原题**　Find the largest airplane.

**中文**　找出面积最大的飞机。

<a href="SR35/12995.jpg"><img src="SR35/12995.jpg" alt="SR35 原图" width="33%"></a> <a href="action_views/SR35.png"><img src="action_views/SR35.png" alt="SR35 动作结果" width="65%"></a>

- **[参考答案](SR35/reference.json)**　`[329, 399, 403, 470]`。
- **[实际结果（相符）](SR35/extraction_results.json)**　已[构图](SR35/graph.json)，保留 11 架飞机、2 个trainstation、1 辆车辆。掩码面积从大到小为 11 号 2,055、09 号 919、06 号 903、08 号 754、03 号 631、05 号 628 等 平方像素。复核选出 **11 号**。对应框 IoU 为 0.900。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR35/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR35_r1.png) | `hbb_detect` | `airplane` → `bbox`, `mask`, `area_px2` | 全图检测返回 11 架飞机、2 个trainstation、1 辆车辆。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR35/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR35.png) | `segment_objects` | `airplane` → `bbox`, `mask`, `area_px2` | 按已检测的水平框分割，返回 11 份实例结果。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR35/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR35/upstream/round_03/audit.json) | `finish` | `airplane` → `area_px2`, `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 11 个飞机候选均已由 HBB 检出并由 SAM3 提供 mask 与实测 area_px2，覆盖图中全部可见飞机（含顶部小飞机与中部大飞机），面积证据来源明确，可供下游比较大小。 |

## center-12996

**原题**　Find the storage tank above and to the left of the rightmost storage tank that is farthest from it.

**中文**　在最右侧的储罐左上方，找出与它中心距离最远的 1 个储罐。

<a href="center-12996/12996.jpg"><img src="center-12996/12996.jpg" alt="center-12996 原图" width="33%"></a> <a href="action_views/center-12996.png"><img src="action_views/center-12996.png" alt="center-12996 动作结果" width="65%"></a>

- **[参考答案](center-12996/reference.json)**　`[4, 157, 195, 323]`。
- **[实际结果（相符）](center-12996/extraction_results.json)**　已[构图](center-12996/graph.json)，保留 5 个储罐。参照为 05 号储罐，左上方有 2 个储罐。所选中心距为 612.84 像素。复核选出 **01 号**。对应框 IoU 为 0.979。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-12996/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12996.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-12996/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-12996/upstream/round_02/audit.json) | `finish` | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中 5 个储油罐（左上两个白色、右上深色、左下、右下）均已被 HBB 检出并具备 bbox 与 center，题目仅需位置比较，无其他属性需求。 |

## center-13775

**原题**　Find the airplane above and to the right of the bottommost airplane that is closest to it.

**中文**　在最下方的飞机右上方，找出与它中心距离最近的 1 架飞机。

<a href="center-13775/13775.jpg"><img src="center-13775/13775.jpg" alt="center-13775 原图" width="33%"></a> <a href="action_views/center-13775.png"><img src="action_views/center-13775.png" alt="center-13775 动作结果" width="65%"></a>

- **[参考答案](center-13775/reference.json)**　`[472, 465, 587, 580]`。
- **[实际结果（相符）](center-13775/extraction_results.json)**　已[构图](center-13775/graph.json)，保留 4 架飞机。参照为 02 号飞机，右上方有 2 个飞机。所选中心距为 247.86 像素。复核选出 **03 号**。对应框 IoU 为 0.946。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-13775/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-13775.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-13775/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-13775/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中四架可见飞机（左上、右中、中右、下方）均已由 HBB 取得 bbox 与 center，其余为地面标线；题目仅需对象自身位置证据，无属性缺失或明显漏检。 |

## center-13930

**原题**　Find the two tennis courts below and to the left of the basketball court that are farthest from it.

**中文**　在篮球场左下方，找出与它中心距离最远的 2 个网球场。

<a href="center-13930/13930.jpg"><img src="center-13930/13930.jpg" alt="center-13930 原图" width="33%"></a> <a href="action_views/center-13930.png"><img src="action_views/center-13930.png" alt="center-13930 动作结果" width="65%"></a>

- **[参考答案](center-13930/reference.json)**　`[106, 429, 196, 616]`、`[220, 428, 310, 615]`。
- **[实际结果（证据不足）](center-13930/extraction_results.json)**　已[构图](center-13930/graph.json)，保留 3 个篮球场、6 个网球场、2 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。篮球场需要唯一参照，当前有 3 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-13930/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-13930.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`basketballcourt` → `bbox` | 全图检测返回 2 辆车辆、6 个网球场、3 个篮球场。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-13930/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-13930/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中 6 块网球场（上排 3、下排 3）与右侧篮球场均已被 HBB 全词表检出并带有 bbox/center，题目只需位置证据，无颜色、形状或实测属性需求，候选完整无明显漏检 |

## center-14171

**原题**　Find the storage tank above the leftmost storage tank that is farthest from it.

**中文**　在最左侧的储罐上方，找出与它中心距离最远的 1 个储罐。

<a href="center-14171/14171.jpg"><img src="center-14171/14171.jpg" alt="center-14171 原图" width="33%"></a> <a href="action_views/center-14171.png"><img src="action_views/center-14171.png" alt="center-14171 动作结果" width="65%"></a>

- **[参考答案](center-14171/reference.json)**　`[392, 282, 487, 381]`。
- **[实际结果（相符）](center-14171/extraction_results.json)**　已[构图](center-14171/graph.json)，保留 3 个港口、7 个储罐、3 辆车辆。参照为 04 号储罐，上方有 2 个储罐。所选中心距为 326.61 像素。复核选出 **08 号**。对应框 IoU 为 0.932。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-14171/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14171.png) | `hbb_detect` | `storagetank` → `bbox`, `center` | 全图检测返回 7 个储罐、3 辆车辆、3 个港口。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-14171/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-14171/upstream/round_02/audit.json) | `finish` | `storagetank` → `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 图中 7 个储油罐（左上、左下、码头旁一个、下方四个）均已由 HBB 取得 bbox 与 center，题目所需的位置证据齐全，空间关系由下游计算 |

## SR36

**原题**　Mark the most compact complete group of vehicles. Each continuous parking row is a group of at least two objects. Compactness is the union area of the members divided by the convex hull area of the complete group. Return every complete group within one percentage point of the highest compactness.

**中文**　标出排列最紧凑的完整车辆组。每一排连续停放的至少两辆车为一组，紧凑度为车辆掩码并集面积除以整组凸包面积。返回与最高紧凑度相差不超过 1 个百分点的所有完整组。

<a href="SR36/14171.jpg"><img src="SR36/14171.jpg" alt="SR36 原图" width="33%"></a> <a href="action_views/SR36.png"><img src="action_views/SR36.png" alt="SR36 动作结果" width="65%"></a>

- **[参考答案](SR36/reference.json)**　`[65, 532, 77, 564]`、`[57, 527, 65, 565]`、`[44, 529, 56, 564]`、`[38, 529, 46, 564]`、`[19, 527, 29, 548]`。
- **[实际结果（证据不足）](SR36/extraction_results.json)**　已[构图](SR36/graph.json)，保留 4 个港口、8 个储罐、10 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、mask。仅凭本轮对象字段无法确认连续停车排的完整成员及每个成员的实测掩码。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR36/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR36_r1.png) | `hbb_detect` | `vehicle` → `mask` | 全图检测返回 8 个储罐、7 辆车辆、4 个港口。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR36/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR36.png) | `segment_objects` | `vehicle` → `bbox`, `mask` | 按已检测的水平框分割，返回 10 份实例结果。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR36/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR36/upstream/round_03/audit.json) | `finish` | `vehicle` → `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 全部 vehicle 候选（o013–o022）均已具备 HBB bbox 与 SAM3 实测 mask/area_px2，满足紧凑度计算所需的并集面积与位置证据；剩余预算无法再为新增候选补取 mask，故结束取证。 |

## center-14431

**原题**　Find the three ships below and to the left of the topmost ship that are farthest from it.

**中文**　在最上方的船舶左下方，找出与它中心距离最远的 3 艘船舶。

<a href="center-14431/14431.jpg"><img src="center-14431/14431.jpg" alt="center-14431 原图" width="33%"></a> <a href="action_views/center-14431.png"><img src="action_views/center-14431.png" alt="center-14431 动作结果" width="65%"></a>

- **[参考答案](center-14431/reference.json)**　`[26, 707, 85, 728]`、`[30, 653, 82, 675]`、`[29, 502, 87, 524]`。
- **[实际结果（相符）](center-14431/extraction_results.json)**　已[构图](center-14431/graph.json)，保留 6 个港口、15 艘船舶。参照为 10 号船舶，左下方有 4 个船舶。所选中心距依次为 578.41、527.03、379.32 像素。复核选出 **06、07、08 号**。对应框 IoU 为 0.781、0.726、0.746。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-14431/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14431_r1.png) | `hbb_detect` | `ship` → `bbox` | 全图检测返回 5 个港口、15 艘船舶。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-14431/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-14431/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox` | 放大原图区域 `[0, 96, 208, 800]`，得到 303 × 1024 像素视图。 |
| [第 3 轮](action_views/center-14431.png) | `hbb_detect` | `ship` → `bbox` | 局部检测映射到原图后返回 5 艘船舶、1 个港口。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-14431/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-14431/upstream/round_04/audit.json) | `finish` | `ship` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 题目只需船舶位置用于距离比较，HBB 全词表已在原图与左侧码头放大切片上取得全部 ship 候选及 bbox/center，声明属性均已具备，无明显漏检 |

## SR37

**原题**　Which dock has the most berthed ships? Use actual berth assignments and count each ship at only one dock.

**中文**　哪个码头停靠的船最多？按实际停靠关系统计，每艘船只计入一个码头。

<a href="SR37/14431.jpg"><img src="SR37/14431.jpg" alt="SR37 原图" width="33%"></a> <a href="action_views/SR37.png"><img src="action_views/SR37.png" alt="SR37 动作结果" width="65%"></a>

- **[参考答案](SR37/reference.json)**　`[98, 632, 784, 763]`。
- **[实际结果（证据不足）](SR37/extraction_results.json)**　已[构图](SR37/graph.json)，保留 5 个港口、15 艘船舶。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。第 3 轮模型到达生成上限或提前结束，未形成可执行的决策。 仅凭本轮对象字段无法确认船与各码头之间唯一的实际停靠归属。相邻或靠近不能确定停靠归属。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR37/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR37.png) | `hbb_detect` | `ship` → `bbox`<br>`harbor` → `bbox` | 全图检测返回 5 个港口、15 艘船舶。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR37/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR37/upstream/round_02/zoom.png) | `zoom_in` | `harbor` → `bbox`<br>`ship` → `bbox` | 放大原图区域 `[0, 336, 160, 792]`，得到 359 × 1024 像素视图。 |
| [第 3 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR37/upstream/round_03/audit.json) | 未执行 | 未生成 | 模型到达生成上限或提前结束，未形成可执行的决策。 |
| [第 4 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR37/upstream/round_04/audit.json) | `finish` | `harbor` → `bbox`<br>`ship` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 码头候选 o001-o005 与船舶候选 o006-o020 的 bbox 均来自 hbb_detect；放大复核左侧竖直码头列，该列 4 艘船(o006-o009)均已检出，无漏检迹象，题目所需位置证据齐全，交由下游做泊位归属与计数 |

## center-14511

**原题**　Find the two vehicles below the topmost airplane that are closest to it.

**中文**　在最上方的飞机下方，找出与它中心距离最近的 2 辆车辆。

<a href="center-14511/14511.jpg"><img src="center-14511/14511.jpg" alt="center-14511 原图" width="33%"></a> <a href="action_views/center-14511.png"><img src="action_views/center-14511.png" alt="center-14511 动作结果" width="65%"></a>

- **[参考答案](center-14511/reference.json)**　`[607, 570, 640, 584]`、`[599, 598, 633, 612]`。
- **[实际结果（相符）](center-14511/extraction_results.json)**　已[构图](center-14511/graph.json)，保留 5 架飞机、12 辆车辆。参照为 05 号飞机，下方有 7 个车辆。所选中心距依次为 213.75、239.61 像素。复核选出 **13、12 号**。对应框 IoU 为 0.854、0.894。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-center-14511/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14511_r1.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 11 辆车辆、5 架飞机。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-14511/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-14511/upstream/round_02/zoom.png) | `zoom_in` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[500, 280, 740, 660]`，得到 647 × 1024 像素视图。 |
| [第 3 轮](action_views/center-14511.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 2 架飞机、3 辆车辆。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-center-14511/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_02/run_001/samples/dior-center-14511/upstream/round_04/audit.json) | `finish` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 最上方飞机 o005 及其余飞机、全部车辆候选的 bbox 与 center 均有 hbb_detect 明确来源，放大切片复查后 o005 下方小尺度车辆（o012、o013 等）已覆盖，missing_evidence 为空，位置关系所需证据齐全。 |

## SR38

**原题**　How many vehicles have a horizontal long axis?

**中文**　长轴水平的车辆有多少辆？

<a href="SR38/14511.jpg"><img src="SR38/14511.jpg" alt="SR38 原图" width="33%"></a> <a href="action_views/SR38.png"><img src="action_views/SR38.png" alt="SR38 动作结果" width="65%"></a>

- **[参考答案](SR38/reference.json)**　4。
- **[实际结果（未构图）](SR38/extraction_results.partial.json)**　未构图，部分结果中有 18 辆车辆。两轮工具观测已写入部分结果，模型未能完成最终确认。未进入下游。

**错误原因概述**

第 3 轮显存不足，本轮请求中断。 前两轮旋转框检测及补检留下 18 个车辆候选。第 3 轮在生成新决策时请求 270 MiB 显存，设备仅余 211.62 MiB，模型未返回决策，故没有结束确认和空间图。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR38/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR38_r1.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg` | 全图检测返回 12 辆车辆。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR38/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR38.png) | `obb_detect` | `vehicle` → `axis_orientation_deg`, `bbox` | 全图检测返回 18 辆车辆。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR38/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_02/run_001/samples/dior-spatial-SR38/upstream/round_03/audit.json) | 未执行 | 未生成 | 显存不足，本轮请求中断。 |

## center-14515

**原题**　Find the three tennis courts above and to the right of the basketball court that are closest to it.

**中文**　在篮球场右上方，找出与它中心距离最近的 3 个网球场。

<a href="center-14515/14515.jpg"><img src="center-14515/14515.jpg" alt="center-14515 原图" width="33%"></a> <a href="action_views/center-14515.png"><img src="action_views/center-14515.png" alt="center-14515 动作结果" width="65%"></a>

- **[参考答案](center-14515/reference.json)**　`[332, 59, 410, 208]`、`[441, 68, 519, 217]`、`[581, 65, 659, 214]`。
- **[实际结果（相符）](center-14515/extraction_results.json)**　已[构图](center-14515/graph.json)，保留 1 个篮球场、7 个网球场、3 辆车辆。参照为 01 号篮球场，右上方有 4 个网球场。所选中心距依次为 323.12、396.44、514.45 像素。复核选出 **02、04、06 号**。对应框 IoU 为 0.989、0.970、0.981。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-14515/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14515.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`basketballcourt` → `bbox` | 全图检测返回 3 辆车辆、7 个网球场、1 个篮球场。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-14515/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-14515/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出 1 个篮球场与 7 个网球场候选（上方 4 个、下方 3 个），与画面可见场地一致，所需 bbox 均有来源明确的证据，无遗漏区域 |

## center-14525

**原题**　Find the three tennis courts to the left of the basketball court that are farthest from it.

**中文**　在篮球场左侧，找出与它中心距离最远的 3 个网球场。

<a href="center-14525/14525.jpg"><img src="center-14525/14525.jpg" alt="center-14525 原图" width="33%"></a> <a href="action_views/center-14525.png"><img src="action_views/center-14525.png" alt="center-14525 动作结果" width="65%"></a>

- **[参考答案](center-14525/reference.json)**　`[92, 399, 165, 555]`、`[195, 400, 268, 556]`、`[92, 114, 165, 270]`。
- **[实际结果（证据不足）](center-14525/extraction_results.json)**　已[构图](center-14525/graph.json)，保留 2 个篮球场、8 个网球场。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。篮球场需要唯一参照，当前有 2 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-14525/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14525.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`basketballcourt` → `bbox` | 全图检测返回 8 个网球场、2 个篮球场。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-14525/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-14525/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全图已给出篮球场候选（o001/o002，位于中上部）与全部 8 个网球场候选，其中左侧 4 个（o003、o004、o005、o006）bbox/center 均有来源，覆盖画面左侧两个场地群，未见明显漏检；距离与最远筛选由下游完成 |

## center-14762

**原题**　Find the three wind turbines above and to the right of the leftmost wind turbine that are closest to it.

**中文**　在最左侧的风机右上方，找出与它中心距离最近的 3 台风机。

<a href="center-14762/14762.jpg"><img src="center-14762/14762.jpg" alt="center-14762 原图" width="33%"></a> <a href="action_views/center-14762.png"><img src="action_views/center-14762.png" alt="center-14762 动作结果" width="65%"></a>

- **[参考答案](center-14762/reference.json)**　`[268, 325, 302, 361]`、`[172, 110, 205, 143]`、`[411, 164, 446, 205]`。
- **[实际结果（相符）](center-14762/extraction_results.json)**　已[构图](center-14762/graph.json)，保留 6 台风机。参照为 01 号风机，右上方有 4 个风机。所选中心距依次为 228.95、332.41、433.97 像素。复核选出 **03、02、04 号**。对应框 IoU 为 0.805、0.829、0.668。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-14762/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-14762.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 6 台风机。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-14762/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-14762/upstream/round_02/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出 6 个 windmill 候选，均含 bbox 与 center，覆盖画面中可见的全部风机（左上、中上、右上、中部、最左、右下），无明显漏检；题目仅需位置与距离比较，所需属性已具备。 |

## center-15347

**原题**　Find the ship above and to the left of the rightmost vehicle that is closest to it.

**中文**　在最右侧的车辆左上方，找出与它中心距离最近的 1 艘船舶。

<a href="center-15347/15347.jpg"><img src="center-15347/15347.jpg" alt="center-15347 原图" width="33%"></a> <a href="action_views/center-15347.png"><img src="action_views/center-15347.png" alt="center-15347 动作结果" width="65%"></a>

- **[参考答案](center-15347/reference.json)**　`[170, 618, 227, 645]`。
- **[实际结果（相符）](center-15347/extraction_results.json)**　已[构图](center-15347/graph.json)，保留 2 个港口、15 艘船舶、2 辆车辆、2 个体育场。参照为 19 号车辆，左上方有 9 个船舶。所选中心距为 198.29 像素。复核选出 **08 号**。对应框 IoU 为 0.923。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-15347/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-15347_r1.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 2 个港口、2 辆车辆、15 艘船舶。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-15347/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-15347/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[200, 664, 560, 800]`，得到 1024 × 387 像素视图。 |
| [第 3 轮](action_views/center-15347.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 2 辆车辆、2 个体育场。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-15347/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-15347/upstream/round_04/audit.json) | `finish` | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 船舶与车辆候选及其 bbox 均已由 HBB 全词表检测取得，放大切片复核底部停车场区域后确认车辆候选覆盖完整，未见更靠右的遗漏车辆；位置证据齐全，空间关系交由下游推理。 |

## center-15481

**原题**　Find the two airplanes above and to the left of the rightmost airplane that are closest to it.

**中文**　在最右侧的飞机左上方，找出与它中心距离最近的 2 架飞机。

<a href="center-15481/15481.jpg"><img src="center-15481/15481.jpg" alt="center-15481 原图" width="33%"></a> <a href="action_views/center-15481.png"><img src="action_views/center-15481.png" alt="center-15481 动作结果" width="65%"></a>

- **[参考答案](center-15481/reference.json)**　`[422, 330, 504, 414]`、`[349, 265, 429, 360]`。
- **[实际结果（相符）](center-15481/extraction_results.json)**　已[构图](center-15481/graph.json)，保留 6 架飞机、5 辆车辆。参照为 06 号飞机，左上方有 3 个飞机。所选中心距依次为 271.04、365.46 像素。复核选出 **05、04 号**。对应框 IoU 为 0.876、0.929。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-15481/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-15481.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 6 架飞机、5 辆车辆。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-15481/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-15481/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全词表 HBB 已给出全部可见飞机候选（o001–o006）的 bbox 与 center，覆盖最右侧飞机及其左上方候选，题目所需位置证据齐全，无明显漏检 |

## center-16236

**原题**　Mark all basketball courts to the right of the rightmost tennis court.

**中文**　标出最右侧的网球场右侧的所有篮球场。

<a href="center-16236/16236.jpg"><img src="center-16236/16236.jpg" alt="center-16236 原图" width="33%"></a> <a href="action_views/center-16236.png"><img src="action_views/center-16236.png" alt="center-16236 动作结果" width="65%"></a>

- **[参考答案](center-16236/reference.json)**　`[503, 303, 638, 382]`、`[509, 389, 644, 468]`、`[515, 474, 650, 553]`。
- **[实际结果（相符）](center-16236/extraction_results.json)**　已[构图](center-16236/graph.json)，保留 2 个棒球场、13 个篮球场、4 个网球场。参照为 19 号网球场，右侧有 3 个篮球场。复核选出 **13、14、15 号**。对应框 IoU 为 0.958、0.924、0.942。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-16236/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-16236.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 全图检测返回 13 个篮球场、4 个网球场、2 个棒球场。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-16236/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-16236/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出全部网球场候选（o016-o019，最右为 o019）与篮球场候选（o003-o015）的 bbox；右侧列 o013/o014/o015 覆盖三排且置信度较高，答案相关区域无明显漏检，所需位置证据齐全 |

## center-16718

**原题**　Find the three wind turbines to the left of the bottommost wind turbine that are closest to it.

**中文**　在最下方的风机左侧，找出与它中心距离最近的 3 台风机。

<a href="center-16718/16718.jpg"><img src="center-16718/16718.jpg" alt="center-16718 原图" width="33%"></a> <a href="action_views/center-16718.png"><img src="action_views/center-16718.png" alt="center-16718 动作结果" width="65%"></a>

- **[参考答案](center-16718/reference.json)**　`[311, 544, 355, 603]`、`[379, 120, 421, 175]`、`[57, 277, 99, 326]`。
- **[实际结果（相符）](center-16718/extraction_results.json)**　已[构图](center-16718/graph.json)，保留 6 台风机。参照为 05 号风机，左侧有 4 个风机。所选中心距依次为 329.77、618.94、691.58 像素。复核选出 **03、04、02 号**。对应框 IoU 为 0.730、0.858、0.812。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-16718/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-16718.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 6 台风机。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-16718/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-16718/upstream/round_02/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出 6 个风力发电机候选，与画面可见目标一致，未见明显漏检；题目仅需位置关系，bbox 与 center 已具备来源明确的证据 |

## center-16842

**原题**　Find the three wind turbines below and to the right of the topmost wind turbine that are farthest from it.

**中文**　在最上方的风机右下方，找出与它中心距离最远的 3 台风机。

<a href="center-16842/16842.jpg"><img src="center-16842/16842.jpg" alt="center-16842 原图" width="33%"></a> <a href="action_views/center-16842.png"><img src="action_views/center-16842.png" alt="center-16842 动作结果" width="65%"></a>

- **[参考答案](center-16842/reference.json)**　`[749, 550, 786, 599]`、`[696, 435, 733, 489]`、`[285, 721, 322, 769]`。
- **[实际结果（相符）](center-16842/extraction_results.json)**　已[构图](center-16842/graph.json)，保留 6 台风机。参照为 02 号风机，右下方有 4 个风机。所选中心距依次为 766.37、661.07、636.34 像素。复核选出 **06、05、04 号**。对应框 IoU 为 0.809、0.798、0.816。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-16842/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-16842.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 6 台风机。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-16842/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-16842/upstream/round_02/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出 6 个风机候选，均含 bbox 与 center，覆盖画面中可见的全部风机（左上两处、左中、中下两处、右侧两处），无遗漏迹象；题目所需位置证据已齐备，空间筛选交由下游。 |

## center-12169

**原题**　Mark all ships above and to the right of the leftmost vehicle.

**中文**　标出最左侧的车辆右上方的所有船舶。

<a href="center-12169/12169.jpg"><img src="center-12169/12169.jpg" alt="center-12169 原图" width="33%"></a> <a href="action_views/center-12169.png"><img src="action_views/center-12169.png" alt="center-12169 动作结果" width="65%"></a>

- **[参考答案](center-12169/reference.json)**　`[298, 153, 517, 236]`、`[550, 126, 766, 208]`、`[314, 303, 527, 378]`。
- **[实际结果（不相符）](center-12169/extraction_results.json)**　已[构图](center-12169/graph.json)，保留 2 个港口、5 艘船舶、2 辆车辆。参照为 08 号车辆，右上方有 4 个船舶。复核选出 **04、05、06、07 号**。对应框 IoU 为 0.934、0.955、0.958。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 3 轮规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 第 1 轮检出的 07 号船舶候选位于（658，594）附近，置信度约 0.21，也落在 08 号车的右上方。第 2 轮放大的是停车场，第 3 轮在该视图没有先调用水平框检测就请求车辆补检，未通过校验。最终保留了 04、05、06 号对应的三艘船以及额外的 07 号框。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-center-12169/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12169.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 2 辆车辆、5 艘船舶、2 个港口。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-center-12169/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-12169/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[160, 640, 480, 800]`，得到 1024 × 512 像素视图。 |
| [第 3 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-12169/upstream/round_03/audit.json) | `perceive`（补检）（未通过） | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 |
| [第 4 轮](../batch_rem_20261219_001_03/run_001/samples/dior-center-12169/upstream/round_04/audit.json) | `finish` | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已取得全部 ship 与 vehicle 候选及 bbox；放大切片覆盖停车场区域，可见最左车辆为 o008，其左侧车位为空，无更靠左车辆遗漏，所需属性均已具备 |

## SR33

**原题**　How many ships are berthed at the dock? Count actual berth assignments visible in the original image.

**中文**　图中有多少艘船停靠在码头？按原图可见的实际停靠关系统计。

<a href="SR33/12169.jpg"><img src="SR33/12169.jpg" alt="SR33 原图" width="33%"></a> <a href="action_views/SR33.png"><img src="action_views/SR33.png" alt="SR33 动作结果" width="65%"></a>

- **[参考答案](SR33/reference.json)**　4。
- **[实际结果（证据不足）](SR33/extraction_results.json)**　已[构图](SR33/graph.json)，保留 2 个港口、5 艘船舶、2 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。仅凭本轮对象字段无法确认每艘船是否真实停靠在指定码头。相邻或靠近不能确定停靠归属。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_03/run_001/samples/dior-spatial-SR33/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR33_r1.png) | `hbb_detect` | `ship` → `bbox` | 全图检测返回 2 辆车辆、5 艘船舶、2 个港口。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-spatial-SR33/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_03/run_001/samples/dior-spatial-SR33/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox` | 放大原图区域 `[0, 80, 800, 448]`，得到 1024 × 471 像素视图。 |
| [第 3 轮](action_views/SR33.png) | `hbb_detect` | `ship` → `bbox` | 局部检测映射到原图后返回 4 艘船舶、1 个港口。 [观测](../batch_rem_20261219_001_03/run_001/samples/dior-spatial-SR33/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_03/run_001/samples/dior-spatial-SR33/upstream/round_04/audit.json) | `finish` | `ship` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图与码头区域放大切片各完成一次全词表 HBB，ship 候选（o003、o004、o005、o006、o007）均有来源明确的 bbox，码头与栈桥结构已在切片中覆盖，声明属性已满足，无其他明显漏检区域，交由下游判定泊位归属与计数。 |

## center-17162

**原题**　Find the two vehicles above the topmost ship that are closest to it.

**中文**　在最上方的船舶上方，找出与它中心距离最近的 2 辆车辆。

<a href="center-17162/17162.jpg"><img src="center-17162/17162.jpg" alt="center-17162 原图" width="33%"></a> <a href="action_views/center-17162.png"><img src="action_views/center-17162.png" alt="center-17162 动作结果" width="65%"></a>

- **[参考答案](center-17162/reference.json)**　`[232, 265, 291, 324]`、`[211, 223, 266, 285]`。
- **[实际结果（相符）](center-17162/extraction_results.json)**　已[构图](center-17162/graph.json)，保留 4 个港口、2 艘船舶、6 辆车辆。参照为 06 号船舶，上方有 4 个车辆。所选中心距依次为 337.79、377.78 像素。复核选出 **12、11 号**。对应框 IoU 为 0.888、0.939。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-17162/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-17162.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 2 艘船舶、6 辆车辆、4 个港口。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17162/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17162/upstream/round_02/audit.json) | `finish` | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全词表 HBB 已给出两艘 ship 候选（o005、o006）与六个 vehicle 候选（o007-o012），题目所需的最上方船舶与上方车辆位置证据均有来源明确的 bbox，上方/最近关系由下游计算 |

## center-17390

**原题**　Find the two vehicles to the right of the bottommost airplane that are closest to it.

**中文**　在最下方的飞机右侧，找出与它中心距离最近的 2 辆车辆。

<a href="center-17390/17390.jpg"><img src="center-17390/17390.jpg" alt="center-17390 原图" width="33%"></a> <a href="action_views/center-17390.png"><img src="action_views/center-17390.png" alt="center-17390 动作结果" width="65%"></a>

- **[参考答案](center-17390/reference.json)**　`[536, 244, 592, 294]`、`[600, 208, 644, 249]`。
- **[实际结果（相符）](center-17390/extraction_results.json)**　已[构图](center-17390/graph.json)，保留 4 架飞机、5 辆车辆。参照为 02 号飞机，右侧有 4 个车辆。所选中心距依次为 369.16、424.06 像素。复核选出 **06、08 号**。对应框 IoU 为 0.794、0.897。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-17390/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-17390.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17390/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17390/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 四架飞机与五辆车辆候选均已由 HBB 全词表检出并具备 bbox/center；目视复核最下方飞机右侧的混凝土停机坪为空，车辆集中于右上区域且无其他明显漏检，所需位置证据齐全。 |

## center-17448

**原题**　Mark all basketball courts to the right of the topmost basketball court.

**中文**　标出最上方的篮球场右侧的所有篮球场。

<a href="center-17448/17448.jpg"><img src="center-17448/17448.jpg" alt="center-17448 原图" width="33%"></a> <a href="action_views/center-17448.png"><img src="action_views/center-17448.png" alt="center-17448 动作结果" width="65%"></a>

- **[参考答案](center-17448/reference.json)**　`[481, 291, 616, 458]`、`[564, 330, 699, 497]`、`[646, 370, 781, 537]`。
- **[实际结果（不相符）](center-17448/extraction_results.json)**　已[构图](center-17448/graph.json)，保留 9 个篮球场。参照为 05 号篮球场，右侧有 4 个篮球场。复核选出 **06、07、08、09 号**。对应框 IoU 为 0.980、0.963、0.936。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，按 05 号的中心（464.8，335.2）筛选后，候选集合与参考不一致。本轮选出 4 个框，参考为 3 个，其中 3 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-17448/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-17448_r1.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 8 个篮球场。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17448/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17448/upstream/round_02/zoom.png) | `zoom_in` | `basketballcourt` → `bbox` | 放大原图区域 `[376, 224, 800, 560]`，得到 1024 × 811 像素视图。 |
| [第 3 轮](action_views/center-17448.png) | `hbb_detect` | `basketballcourt` → `bbox` | 局部检测映射到原图后返回 5 个篮球场。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17448/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17448/upstream/round_04/audit.json) | `finish` | `basketballcourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 右侧球场群已在放大切片上以低阈值复查，o005-o009 共 5 个候选完整覆盖至图像右缘；左侧群 o001-o004 候选保留。全部候选 bbox 来源明确（hbb_detect），missing_evidence 为空，且无影响右侧判定的明显漏检，证据齐全。 |

## center-17617

**原题**　Find the three wind turbines above and to the right of the leftmost wind turbine that are farthest from it.

**中文**　在最左侧的风机右上方，找出与它中心距离最远的 3 台风机。

<a href="center-17617/17617.jpg"><img src="center-17617/17617.jpg" alt="center-17617 原图" width="33%"></a> <a href="action_views/center-17617.png"><img src="action_views/center-17617.png" alt="center-17617 动作结果" width="65%"></a>

- **[参考答案](center-17617/reference.json)**　`[650, 62, 701, 94]`、`[695, 262, 749, 294]`、`[656, 458, 714, 493]`。
- **[实际结果（不相符）](center-17617/extraction_results.json)**　已[构图](center-17617/graph.json)，保留 9 台风机、2 个机场。参照为 01 号风机，右上方有 6 个风机。所选中心距依次为 769.70、704.03、696.33 像素。复核选出 **04、07、06 号**。对应框 IoU 为 0.873、0.000、0.794。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 3 轮规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 本轮用 01 号作为方位参照，其框与题库参照位置重合度不足，导致后续筛选范围改变。本轮选出 3 个框，参考为 3 个，其中 2 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-17617_r1.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 7 台风机。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/round_02/zoom.png) | `zoom_in` | `windmill` → `bbox` | 放大原图区域 `[0, 400, 240, 680]`，得到 878 × 1024 像素视图。 |
| [第 3 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/round_03/audit.json) | `perceive`（补检）（未通过） | `windmill` → `bbox` | 规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 |
| [第 4 轮](action_views/center-17617.png) | `hbb_detect` | `windmill` → `bbox` | 局部检测映射到原图后返回 3 台风机、2 个机场。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/round_04/observation.json) |
| [第 5 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-17617/upstream/round_05/audit.json) | `finish`（只读） | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽（read_only），声明的 windmill+bbox 需求在全部候选 o001-o007、o010、o011 上均有来源明确的 HBB 框与中心；左缘低阈值复检未新增候选，仅保留 o001 为最左参照的可见依据，交由下游做筛选与排序。 |

## center-12223

**原题**　Find the two basketball courts above the bottommost tennis court that are closest to it.

**中文**　在最下方的网球场上方，找出与它中心距离最近的 2 个篮球场。

<a href="center-12223/12223.jpg"><img src="center-12223/12223.jpg" alt="center-12223 原图" width="33%"></a> <a href="action_views/center-12223.png"><img src="action_views/center-12223.png" alt="center-12223 动作结果" width="65%"></a>

- **[参考答案](center-12223/reference.json)**　`[198, 172, 324, 384]`、`[343, 170, 469, 382]`。
- **[实际结果（相符）](center-12223/extraction_results.json)**　已[构图](center-12223/graph.json)，保留 5 个篮球场、2 个网球场。参照为 06 号网球场，上方有 3 个篮球场。所选中心距依次为 268.37、374.32 像素。复核选出 **02、03 号**。对应框 IoU 为 0.967、0.965。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-12223/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-12223.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 全图检测返回 5 个篮球场、2 个网球场。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-12223/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-12223/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出全部 5 个篮球场与 2 个网球场的 bbox，与图中可见场地标线（左侧两块蓝底网球场、中部铺装球场群）一致，无明显漏检；题目仅需位置关系，bbox 证据已齐全 |

## center-18351

**原题**　Find the two vehicles below and to the right of the topmost ship that are farthest from it.

**中文**　在最上方的船舶右下方，找出与它中心距离最远的 2 辆车辆。

<a href="center-18351/18351.jpg"><img src="center-18351/18351.jpg" alt="center-18351 原图" width="33%"></a> <a href="action_views/center-18351.png"><img src="action_views/center-18351.png" alt="center-18351 动作结果" width="65%"></a>

- **[参考答案](center-18351/reference.json)**　`[687, 607, 731, 642]`、`[596, 731, 630, 785]`。
- **[实际结果（相符）](center-18351/extraction_results.json)**　已[构图](center-18351/graph.json)，保留 2 座桥梁、1 个港口、4 艘船舶、7 辆车辆。参照为 05 号船舶，右下方有 3 个车辆。所选中心距依次为 335.39、324.10 像素。复核选出 **11、10 号**。对应框 IoU 为 0.884、0.843。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-18351_r1.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 3 艘船舶、7 辆车辆、1 座桥梁、1 个港口。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[344, 448, 800, 800]`，得到 1024 × 790 像素视图。 |
| [第 3 轮](action_views/center-18351_r3.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 1 艘船舶、3 辆车辆。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_04/zoom.png) | `zoom_in` | `ship` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[620, 580, 800, 800]`，得到 720 × 880 像素视图。 |
| [第 5 轮](action_views/center-18351.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 1 辆车辆、1 座桥梁、1 艘船舶。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_05/observation.json) |
| [第 6 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-18351/upstream/round_06/audit.json) | `finish`（只读） | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only；题目仅需船舶与车辆的位置，全部 ship 与 vehicle 候选的 bbox/center 均有 hbb_detect 来源，missing_evidence 为空，交由下游做空间筛选与最远排序。 |

## SR40

**原题**　How many vehicles are on the bridge?

**中文**　桥上有多少辆车？

<a href="SR40/18351.jpg"><img src="SR40/18351.jpg" alt="SR40 原图" width="33%"></a> <a href="action_views/SR40.png"><img src="action_views/SR40.png" alt="SR40 动作结果" width="65%"></a>

- **[参考答案](SR40/reference.json)**　3。
- **[实际结果（证据不足）](SR40/extraction_results.json)**　已[构图](SR40/graph.json)，保留 3 座桥梁、1 个港口、3 艘船舶、7 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。桥梁需要唯一参照，当前有 3 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR40/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR40_r1.png) | `hbb_detect` | `vehicle` → `bbox`<br>`bridge` → `bbox` | 全图检测返回 3 艘船舶、7 辆车辆、1 座桥梁、1 个港口。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR40/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR40/upstream/round_02/zoom.png) | `zoom_in` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[120, 80, 680, 576]`，得到 1024 × 907 像素视图。 |
| [第 3 轮](action_views/SR40.png) | `hbb_detect` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 1 艘船舶、3 辆车辆、3 座桥梁。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR40/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR40/upstream/round_04/audit.json) | `finish` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图与桥面放大视图的检测均已提供 bridge 与 vehicle 候选及 bbox，桥面上可见车辆与检出框一致，所需属性齐全，无明显漏检 |

## center-18655

**原题**　Find the vehicle below and to the right of the overpass that is farthest from it.

**中文**　在立交桥右下方，找出与它中心距离最远的 1 辆车辆。

<a href="center-18655/18655.jpg"><img src="center-18655/18655.jpg" alt="center-18655 原图" width="33%"></a> <a href="action_views/center-18655.png"><img src="action_views/center-18655.png" alt="center-18655 动作结果" width="65%"></a>

- **[参考答案](center-18655/reference.json)**　`[640, 645, 746, 774]`。
- **[实际结果（相符）](center-18655/extraction_results.json)**　已[构图](center-18655/graph.json)，保留 1 个立交桥、4 辆车辆。参照为 01 号立交桥，右下方有 2 个车辆。所选中心距为 462.66 像素。复核选出 **05 号**。对应框 IoU 为 0.953。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-18655/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-18655.png) | `hbb_detect` | `vehicle` → `bbox`<br>`overpass` → `bbox` | 全图检测返回 1 个立交桥、4 辆车辆。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-18655/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-18655/upstream/round_02/audit.json) | `finish` | `overpass` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 高架桥 o001 与全部车辆候选 o002-o005 的 bbox 与 center 均已由 HBB 取得，题目只需位置与距离比较，所需属性齐备且无明显漏检 |

## SR41

**原题**　How many vehicles are on the road?

**中文**　道路上有多少辆车？

<a href="SR41/18655.jpg"><img src="SR41/18655.jpg" alt="SR41 原图" width="33%"></a> <a href="action_views/SR41.png"><img src="action_views/SR41.png" alt="SR41 动作结果" width="65%"></a>

- **[参考答案](SR41/reference.json)**　3。
- **[实际结果（证据不足）](SR41/extraction_results.json)**　已[构图](SR41/graph.json)，保留 1 个立交桥、4 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。最终候选中没有道路区域，缺少题目所需的位置或测量依据。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR41/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR41.png) | `hbb_detect` | `vehicle` → `bbox` | 全图检测返回 1 个立交桥、4 辆车辆。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR41/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-spatial-SR41/upstream/round_02/audit.json) | `finish` | `vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表调用已给出全部 vehicle 候选及 bbox（o002–o005），题目仅需车辆数量/位置，无需颜色或轴向；missing_evidence 为空，复查左上、右下两条道路其余路面未见明显遗漏车辆，候选均保留原始框与置信度供下游处理。 |

## center-18673

**原题**　Mark all baseball fields below the running track.

**中文**　标出田径场下方的所有棒球场。

<a href="center-18673/18673.jpg"><img src="center-18673/18673.jpg" alt="center-18673 原图" width="33%"></a> <a href="action_views/center-18673.png"><img src="action_views/center-18673.png" alt="center-18673 动作结果" width="65%"></a>

- **[参考答案](center-18673/reference.json)**　`[470, 580, 583, 683]`、`[205, 677, 305, 784]`。
- **[实际结果（相符）](center-18673/extraction_results.json)**　已[构图](center-18673/graph.json)，保留 3 个棒球场、3 个篮球场、1 个田径场、6 个网球场、1 辆车辆。参照为 07 号田径场，下方有 2 个棒球场。复核选出 **01、02 号**。对应框 IoU 为 0.915、0.940。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_04/run_001/samples/dior-center-18673/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-18673.png) | `hbb_detect` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 全图检测返回 6 个网球场、1 个田径场、3 个棒球场、3 个篮球场、1 辆车辆。 [观测](../batch_rem_20261219_001_04/run_001/samples/dior-center-18673/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_04/run_001/samples/dior-center-18673/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出 3 个 baseballfield 候选（o001/o002/o003）与 groundtrackfield 候选 o007 的 bbox，画面中三处浅色内场均已覆盖，题目所需位置证据齐全，上下关系交由下游判定 |

## SR42

**原题**　Find the largest and smallest baseball fields by area. What is the distance between their centers in pixels?

**中文**　找出面积最大和最小的棒球场。两者的中心距离是多少像素？

<a href="SR42/18673.jpg"><img src="SR42/18673.jpg" alt="SR42 原图" width="33%"></a> <a href="action_views/SR42.png"><img src="action_views/SR42.png" alt="SR42 动作结果" width="65%"></a>

- **[参考答案](SR42/reference.json)**　423.14 像素。
- **[实际结果（不相符）](SR42/extraction_results.json)**　已[构图](SR42/graph.json)，保留 3 个棒球场、3 个篮球场、1 个田径场、6 个网球场、1 辆车辆。掩码面积从大到小为 03 号 17,610、01 号 8,813、02 号 8,119 平方像素。取 03、02 号 的框中心，像素距离为 420.693。复核结果为 **420.69 像素**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，掩码选出的对象及其定位框决定了测距端点。本轮两个中心的实测距离与参考不同。与参考值相比，结果少 2.45。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-spatial-SR42/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR42_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `center`, `area_px2` | 全图检测返回 6 个网球场、1 个田径场、3 个棒球场、3 个篮球场、1 辆车辆。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-spatial-SR42/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR42.png) | `segment_objects` | `baseballfield` → `area_px2`, `bbox`, `center` | 按已检测的水平框分割，返回 3 份实例结果。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-spatial-SR42/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_05/run_001/samples/dior-spatial-SR42/upstream/round_03/audit.json) | `finish` | `baseballfield` → `area_px2`, `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 图中三处可见棒球场（右上、中右、左下）均已由 HBB 检出并经 SAM3 取得 mask 与实测 area_px2，center 与 bbox 来源明确，无遗漏候选。 |

## center-18715

**原题**　Find the three wind turbines to the right of the overpass that are closest to it.

**中文**　在立交桥右侧，找出与它中心距离最近的 3 台风机。

<a href="center-18715/18715.jpg"><img src="center-18715/18715.jpg" alt="center-18715 原图" width="33%"></a> <a href="action_views/center-18715.png"><img src="action_views/center-18715.png" alt="center-18715 动作结果" width="65%"></a>

- **[参考答案](center-18715/reference.json)**　`[599, 519, 637, 551]`、`[578, 358, 608, 378]`、`[672, 207, 691, 235]`。
- **[实际结果（不相符）](center-18715/extraction_results.json)**　已[构图](center-18715/graph.json)，保留 4 台风机、1 个立交桥。参照为 05 号立交桥，右侧有 4 个风机。所选中心距依次为 142.23、219.00、391.35 像素。复核选出 **02、01、03 号**。对应框 IoU 为 0.645、0.694、0.383。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，定位取证未覆盖参考框 `[672, 207, 691, 235]`（同类候选与该框的 IoU 均低于 0.50，可能为漏检、错类或框偏移）。本轮选出 3 个框，参考为 3 个，其中 2 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-18715/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-18715_r1.png) | `hbb_detect` | `windmill` → `bbox`<br>`overpass` → `bbox` | 全图检测返回 4 台风机。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-18715/upstream/round_01/observation.json) |
| [第 2 轮](action_views/center-18715.png) | `perceive`（补检） | `overpass` → `bbox`<br>`windmill` → `bbox` | 视觉补检 立交桥。 [视觉记录](../batch_rem_20261219_001_05/run_001/samples/dior-center-18715/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-18715/upstream/round_03/audit.json) | `finish` | `overpass` → `bbox`<br>`windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 高架桥参考物已有自身检测得到的 bbox，风力机已有 4 个带来源的候选框及中心，missing_evidence 为空，位置类需求证据齐备，交由下游做右侧与最近筛选。 |

## center-19387

**原题**　Find the two airplanes below and to the right of the leftmost airplane that are closest to it.

**中文**　在最左侧的飞机右下方，找出与它中心距离最近的 2 架飞机。

<a href="center-19387/19387.jpg"><img src="center-19387/19387.jpg" alt="center-19387 原图" width="33%"></a> <a href="action_views/center-19387.png"><img src="action_views/center-19387.png" alt="center-19387 动作结果" width="65%"></a>

- **[参考答案](center-19387/reference.json)**　`[203, 404, 348, 564]`、`[352, 534, 478, 659]`。
- **[实际结果（不相符）](center-19387/extraction_results.json)**　已[构图](center-19387/graph.json)，保留 8 架飞机、1 辆车辆。参照为 01 号飞机，右下方有 5 个飞机。所选中心距依次为 285.82、288.42 像素。复核选出 **08、07 号**。对应框 IoU 为 0.222、0.027。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 2 轮全图已有同类候选，补检模式未通过校验，没有增加对象。 定位取证未覆盖参考框 `[203, 404, 348, 564]`（同类候选与该框的 IoU 均低于 0.50，可能为漏检、错类或框偏移）。本轮选出 2 个框，参考为 2 个，其中 0 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-19387_r1.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 5 架飞机、1 辆车辆。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/round_02/audit.json) | `perceive`（补检）（未通过） | `airplane` → `bbox` | 全图已有同类候选，补检模式未通过校验，没有增加对象。 |
| [第 3 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/round_03/zoom.png) | `zoom_in` | `airplane` → `bbox` | 放大原图区域 `[80, 280, 400, 624]`，得到 953 × 1024 像素视图。 |
| [第 4 轮](action_views/center-19387.png) | `hbb_detect` | `airplane` → `bbox` | 局部检测映射到原图后返回 4 架飞机。本次阈值为 0.1。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/round_04/observation.json) |
| [第 5 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19387/upstream/round_05/audit.json) | `finish`（只读） | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且只读；题目仅需飞机自身位置，全部飞机候选（含放大切片补检到的深色机 o007/o008/o009）均有来源明确的 bbox 与 center，无缺失属性 |

## center-19783

**原题**　Find the storage tank above and to the left of the rightmost storage tank that is farthest from it.

**中文**　在最右侧的储罐左上方，找出与它中心距离最远的 1 个储罐。

<a href="center-19783/19783.jpg"><img src="center-19783/19783.jpg" alt="center-19783 原图" width="33%"></a> <a href="action_views/center-19783.png"><img src="action_views/center-19783.png" alt="center-19783 动作结果" width="65%"></a>

- **[参考答案](center-19783/reference.json)**　`[70, 51, 224, 207]`。
- **[实际结果（相符）](center-19783/extraction_results.json)**　已[构图](center-19783/graph.json)，保留 6 个储罐、3 辆车辆。参照为 06 号储罐，左上方有 3 个储罐。所选中心距为 533.03 像素。复核选出 **01 号**。对应框 IoU 为 0.965。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-19783/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-19783.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 6 个储罐、3 辆车辆。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-19783/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19783/upstream/round_02/audit.json) | `finish` | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中可见的五个储油罐（左上、上中、中左、中右、左下）均已有 HBB 检出的 bbox 与 center，题目仅需位置与距离关系，无需颜色或形状等额外属性，候选完整。 |

## center-23241

**原题**　Find the three bridges to the left of the stadium that are closest to it.

**中文**　在体育场左侧，找出与它中心距离最近的 3 座桥梁。

<a href="center-23241/23241.jpg"><img src="center-23241/23241.jpg" alt="center-23241 原图" width="33%"></a> <a href="action_views/center-23241.png"><img src="action_views/center-23241.png" alt="center-23241 动作结果" width="65%"></a>

- **[参考答案](center-23241/reference.json)**　`[220, 694, 250, 713]`、`[200, 385, 253, 412]`、`[147, 196, 172, 219]`。
- **[实际结果（证据不足）](center-23241/extraction_results.json)**　已[构图](center-23241/graph.json)，保留 6 座桥梁、4 个田径场、3 个体育场。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。体育场需要唯一参照，当前有 3 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-23241/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-23241_r1.png) | `hbb_detect` | `stadium` → `bbox`<br>`bridge` → `bbox` | 全图检测返回 3 个田径场、2 个体育场、6 座桥梁。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-23241/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-23241/upstream/round_02/zoom.png) | `zoom_in` | `bridge` → `bbox`<br>`stadium` → `bbox` | 放大原图区域 `[0, 160, 320, 800]`，得到 512 × 1024 像素视图。 |
| [第 3 轮](action_views/center-23241.png) | `hbb_detect` | `bridge` → `bbox`<br>`stadium` → `bbox` | 局部检测映射到原图后返回 1 个体育场、2 个田径场、2 座桥梁。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-23241/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-23241/upstream/round_04/audit.json) | `finish` | `bridge` → `bbox`<br>`stadium` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 桥梁与体育场候选均已取得 bbox，左侧区域经切片复查后桥梁候选覆盖充分，missing_evidence 为空，位置证据足以供下游进行空间筛选 |

## center-20223

**原题**　Find the storage tank below and to the left of the rightmost storage tank that is farthest from it.

**中文**　在最右侧的储罐左下方，找出与它中心距离最远的 1 个储罐。

<a href="center-20223/20223.jpg"><img src="center-20223/20223.jpg" alt="center-20223 原图" width="33%"></a> <a href="action_views/center-20223.png"><img src="action_views/center-20223.png" alt="center-20223 动作结果" width="65%"></a>

- **[参考答案](center-20223/reference.json)**　`[56, 506, 269, 710]`。
- **[实际结果（相符）](center-20223/extraction_results.json)**　已[构图](center-20223/graph.json)，保留 4 个储罐。参照为 04 号储罐，左下方有 2 个储罐。所选中心距为 628.09 像素。复核选出 **01 号**。对应框 IoU 为 0.992。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-20223/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-20223.png) | `hbb_detect` | `storagetank` → `bbox`, `center` | 全图检测返回 4 个储罐。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-20223/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-20223/upstream/round_02/audit.json) | `finish` | `storagetank` → `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 图中四个可见圆形储油罐均已被 HBB 检出并具备 bbox 与 center，无遗漏候选，位置证据齐全 |

## center-19748

**原题**　Find the two storage tanks above and to the left of the bottommost storage tank that are closest to it.

**中文**　在最下方的储罐左上方，找出与它中心距离最近的 2 个储罐。

<a href="center-19748/19748.jpg"><img src="center-19748/19748.jpg" alt="center-19748 原图" width="33%"></a> <a href="action_views/center-19748.png"><img src="action_views/center-19748.png" alt="center-19748 动作结果" width="65%"></a>

- **[参考答案](center-19748/reference.json)**　`[263, 491, 404, 608]`、`[384, 304, 525, 421]`。
- **[实际结果（不相符）](center-19748/extraction_results.json)**　已[构图](center-19748/graph.json)，保留 17 个储罐。参照为 14 号储罐，左上方有 15 个储罐。所选中心距依次为 226.77、239.62 像素。复核选出 **17、16 号**。对应框 IoU 为 0.060、0.000。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 4 轮规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 本轮在左上方按中心距离选出最近的 2 个候选。参考目标虽有对应框，但部分未通过本轮方位或距离筛选。本轮选出 2 个框，参考为 2 个，其中 0 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-19748_r1.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 15 个储罐。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/round_02/zoom.png) | `zoom_in` | `storagetank` → `bbox` | 放大原图区域 `[160, 600, 640, 800]`，得到 1024 × 427 像素视图。 |
| [第 3 轮](action_views/center-19748.png) | `hbb_detect` | `storagetank` → `bbox` | 局部检测映射到原图后返回 3 个储罐。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/round_04/audit.json) | `perceive`（补检）（未通过） | `storagetank` → `bbox` | 规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 |
| [第 5 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-19748/upstream/round_05/audit.json) | `finish`（只读） | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 取证预算已用尽且 read_only；全图与底部切片两次 HBB 已给出全部储油罐候选的 bbox 与 center，题目所需属性（位置）均有来源明确的证据，底部截断罐体也已保留为候选，交由下游做空间关系判定。 |

## center-20496

**原题**　Find the two baseball fields to the left of the running track that are closest to it.

**中文**　在田径场左侧，找出与它中心距离最近的 2 个棒球场。

<a href="center-20496/20496.jpg"><img src="center-20496/20496.jpg" alt="center-20496 原图" width="33%"></a> <a href="action_views/center-20496.png"><img src="action_views/center-20496.png" alt="center-20496 动作结果" width="65%"></a>

- **[参考答案](center-20496/reference.json)**　`[79, 252, 186, 360]`、`[68, 116, 151, 198]`。
- **[实际结果（相符）](center-20496/extraction_results.json)**　已[构图](center-20496/graph.json)，保留 4 个棒球场、1 个田径场、10 个网球场、1 辆车辆。参照为 05 号田径场，左侧有 3 个棒球场。所选中心距依次为 395.30、434.75 像素。复核选出 **03、02 号**。对应框 IoU 为 0.962、0.950。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-20496/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-20496.png) | `hbb_detect` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 全图检测返回 1 个田径场、10 个网球场、4 个棒球场、1 辆车辆。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-20496/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-20496/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox`<br>`groundtrackfield` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已给出全部棒球场地候选（左上、中左、左下、右下各一处）及跑道框，题目仅需位置比较，bbox 证据来源明确，无明显漏检。 |

## center-15897

**原题**　Find the two bridges to the left of the bottommost vehicle that are farthest from it.

**中文**　在最下方的车辆左侧，找出与它中心距离最远的 2 座桥梁。

<a href="center-15897/15897.jpg"><img src="center-15897/15897.jpg" alt="center-15897 原图" width="33%"></a> <a href="action_views/center-15897.png"><img src="action_views/center-15897.png" alt="center-15897 动作结果" width="65%"></a>

- **[参考答案](center-15897/reference.json)**　`[106, 628, 129, 710]`、`[191, 559, 224, 637]`。
- **[实际结果（不相符）](center-15897/extraction_results.json)**　已[构图](center-15897/graph.json)，保留 5 座桥梁、7 辆车辆。参照为 09 号车辆，左侧有 4 个桥梁。所选中心距依次为 540.85、459.61 像素。复核选出 **01、11 号**。对应框 IoU 为 0.659、0.426。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，本轮在左侧按中心距离选出最远的 2 个候选。参考目标虽有对应框，但部分未通过本轮方位或距离筛选。本轮选出 2 个框，参考为 2 个，其中 1 个匹配。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-15897/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-15897_r1.png) | `hbb_detect` | `vehicle` → `bbox`<br>`bridge` → `bbox` | 全图检测返回 7 辆车辆、3 座桥梁。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-15897/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-15897/upstream/round_02/zoom.png) | `zoom_in` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[0, 360, 800, 800]`，得到 1024 × 563 像素视图。 |
| [第 3 轮](action_views/center-15897.png) | `hbb_detect` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 2 辆车辆、5 座桥梁。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-15897/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-15897/upstream/round_04/audit.json) | `finish` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图与下半部放大切片两次 HBB 已覆盖 bridge 与 vehicle 的全部候选 bbox（桥 o001/o002/o003/o011/o012，车辆 o004-o010），missing_evidence 为空，题目仅需位置证据，无明显漏检，证据齐全 |

## center-20899

**原题**　Find the airplane below the leftmost airplane that is farthest from it.

**中文**　在最左侧的飞机下方，找出与它中心距离最远的 1 架飞机。

<a href="center-20899/20899.jpg"><img src="center-20899/20899.jpg" alt="center-20899 原图" width="33%"></a> <a href="action_views/center-20899.png"><img src="action_views/center-20899.png" alt="center-20899 动作结果" width="65%"></a>

- **[参考答案](center-20899/reference.json)**　`[531, 582, 673, 684]`。
- **[实际结果（相符）](center-20899/extraction_results.json)**　已[构图](center-20899/graph.json)，保留 4 架飞机。参照为 01 号飞机，下方有 2 个飞机。所选中心距为 613.15 像素。复核选出 **04 号**。对应框 IoU 为 0.946。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_05/run_001/samples/dior-center-20899/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-20899.png) | `hbb_detect` | `airplane` → `bbox`, `center` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_05/run_001/samples/dior-center-20899/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_05/run_001/samples/dior-center-20899/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 图中可见四架飞机（左中、右上、左下、右下）均已由 HBB 检出并具备 bbox 与 center，题目仅涉及位置关系，无需其他属性 |

## center-21589

**原题**　Find the airplane below and to the right of the topmost airplane that is closest to it.

**中文**　在最上方的飞机右下方，找出与它中心距离最近的 1 架飞机。

<a href="center-21589/21589.jpg"><img src="center-21589/21589.jpg" alt="center-21589 原图" width="33%"></a> <a href="action_views/center-21589.png"><img src="action_views/center-21589.png" alt="center-21589 动作结果" width="65%"></a>

- **[参考答案](center-21589/reference.json)**　`[306, 337, 491, 491]`。
- **[实际结果（相符）](center-21589/extraction_results.json)**　已[构图](center-21589/graph.json)，保留 4 架飞机。参照为 02 号飞机，右下方有 2 个飞机。所选中心距为 325.25 像素。复核选出 **03 号**。对应框 IoU 为 0.960。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-21589/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-21589.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-21589/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-21589/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中可见四架飞机（左上一架、下方一排三架）均已由 HBB 检出并带有 bbox 与 center，题目仅需位置关系，所需属性齐备，无明显漏检 |

## center-22071

**原题**　Mark all basketball courts below and to the left of the rightmost basketball court.

**中文**　标出最右侧的篮球场左下方的所有篮球场。

<a href="center-22071/22071.jpg"><img src="center-22071/22071.jpg" alt="center-22071 原图" width="33%"></a> <a href="action_views/center-22071.png"><img src="action_views/center-22071.png" alt="center-22071 动作结果" width="65%"></a>

- **[参考答案](center-22071/reference.json)**　`[148, 352, 418, 684]`、`[326, 437, 606, 768]`。
- **[实际结果（未构图）](center-22071/extraction_results.partial.json)**　未构图，部分结果中有 4 个篮球场。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 3 轮全图已有同类候选，补检模式未通过校验，没有增加对象。 取证机会用完后，规划器在只读结束判断中明确指出，预算已用尽（used=3, read_only=true），无法再取证。现有 4 个 basketballcourt 候选均有 bbox/center，但每个框约 275×330 像素，目视该区域球场为两列多块并排布置，框内可见多组罚球区与中圈标线，疑似相邻场地被合并或漏检，候选完整性存疑；空间关系判断所需的完整候选集不足，故按预算耗尽的合法失败结束，保留部分证据。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22071/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22071_r1.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 4 个篮球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22071/upstream/round_01/observation.json) |
| [第 2 轮](action_views/center-22071.png) | `hbb_detect` | `basketballcourt` → `bbox` | 全图检测返回 4 个篮球场。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22071/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22071/upstream/round_03/audit.json) | `perceive`（补检）（未通过） | `basketballcourt` → `bbox` | 全图已有同类候选，补检模式未通过校验，没有增加对象。 |
| [第 4 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22071/upstream/round_04/audit.json) | `finish`（只读） | `basketballcourt` → `bbox` | 规划器报告证据仍不足，保留部分结果。 预算已用尽（used=3, read_only=true），无法再取证。现有 4 个 basketballcourt 候选均有 bbox/center，但每个框约 275×330 像素，目视该区域球场为两列多块并排布置，框内可见多组罚球区与中圈标线，疑似相邻场地被合并或漏检，候选完整性存疑；空间关系判断所需的完整候选集不足，故按预算耗尽的合法失败结束，保留部分证据。 |

## center-22225

**原题**　Find the three ships to the right of the basketball court that are farthest from it.

**中文**　在篮球场右侧，找出与它中心距离最远的 3 艘船舶。

<a href="center-22225/22225.jpg"><img src="center-22225/22225.jpg" alt="center-22225 原图" width="33%"></a> <a href="action_views/center-22225.png"><img src="action_views/center-22225.png" alt="center-22225 动作结果" width="65%"></a>

- **[参考答案](center-22225/reference.json)**　`[675, 493, 723, 646]`、`[612, 500, 659, 661]`、`[543, 463, 582, 592]`。
- **[实际结果（未构图）](center-22225/extraction_results.partial.json)**　未构图，部分结果中有 15 个港口、8 艘船舶、22 辆车辆、2 个篮球场。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 4 轮显存不足，本轮请求中断。 最终没有通过结束校验，程序只保存了部分提取结果。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22225/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22225_r1.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`ship` → `bbox` | 全图检测返回 5 艘船舶、1 个港口、2 辆车辆。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22225/upstream/round_01/observation.json) |
| [第 2 轮](action_views/center-22225_r2.png) | `perceive`（补检） | `basketballcourt` → `bbox`<br>`ship` → `bbox` | 视觉补检 篮球场。 [视觉记录](../batch_rem_20261219_001_06/run_001/samples/dior-center-22225/upstream/round_02/perception/) |
| [第 3 轮](action_views/center-22225.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`ship` → `bbox` | 全图检测返回 8 艘船舶、15 个港口、22 辆车辆、2 个篮球场。本次阈值为 0.05。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22225/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22225/upstream/round_04/audit.json) | 未执行（只读） | 未生成 | 显存不足，本轮请求中断。 |

## center-22570

**原题**　Find the baseball field above and to the left of the rightmost baseball field that is closest to it.

**中文**　在最右侧的棒球场左上方，找出与它中心距离最近的 1 个棒球场。

<a href="center-22570/22570.jpg"><img src="center-22570/22570.jpg" alt="center-22570 原图" width="33%"></a> <a href="action_views/center-22570.png"><img src="action_views/center-22570.png" alt="center-22570 动作结果" width="65%"></a>

- **[参考答案](center-22570/reference.json)**　`[540, 383, 667, 502]`。
- **[实际结果（相符）](center-22570/extraction_results.json)**　已[构图](center-22570/graph.json)，保留 5 个棒球场、13 辆车辆。参照为 04 号棒球场，左上方有 2 个棒球场。所选中心距为 171.05 像素。复核选出 **03 号**。对应框 IoU 为 0.931。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22570/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22570_r1.png) | `hbb_detect` | `baseballfield` → `bbox` | 全图检测返回 13 辆车辆、4 个棒球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22570/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22570/upstream/round_02/zoom.png) | `zoom_in` | `baseballfield` → `bbox` | 放大原图区域 `[280, 640, 600, 800]`，得到 1024 × 512 像素视图。 |
| [第 3 轮](action_views/center-22570.png) | `hbb_detect` | `baseballfield` → `bbox` | 局部检测映射到原图后返回 1 个棒球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22570/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22570/upstream/round_04/audit.json) | `finish` | `baseballfield` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图与底部放大补检共取得 5 个棒球场候选（含底边截断实例 o018），均具备 bbox 与 center；题目仅需对象间位置关系，无需颜色/形状/长度等附加属性，复查后无明显漏检，证据齐全。 |

## center-22795

**原题**　Find the baseball field above and to the right of the leftmost baseball field that is farthest from it.

**中文**　在最左侧的棒球场右上方，找出与它中心距离最远的 1 个棒球场。

<a href="center-22795/22795.jpg"><img src="center-22795/22795.jpg" alt="center-22795 原图" width="33%"></a> <a href="action_views/center-22795.png"><img src="action_views/center-22795.png" alt="center-22795 动作结果" width="65%"></a>

- **[参考答案](center-22795/reference.json)**　`[567, 27, 727, 188]`。
- **[实际结果（相符）](center-22795/extraction_results.json)**　已[构图](center-22795/graph.json)，保留 4 个棒球场、6 个网球场。参照为 01 号棒球场，右上方有 2 个棒球场。所选中心距为 495.03 像素。复核选出 **03 号**。对应框 IoU 为 0.980。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22795/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22795.png) | `hbb_detect` | `baseballfield` → `bbox` | 全图检测返回 6 个网球场、4 个棒球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22795/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22795/upstream/round_02/audit.json) | `finish` | `baseballfield` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出四处棒球场候选（o001 中左、o002 上左、o003 上右、o004 下右），与原图可见的四块内场土坡一一对应，未见明显遗漏；题目所需的位置证据（bbox/center）均有来源明确的观测，空间关系与最远筛选交由下游完成。 |

## center-22841

**原题**　Find the ship above the basketball court that is closest to it.

**中文**　在篮球场上方，找出与它中心距离最近的 1 艘船舶。

<a href="center-22841/22841.jpg"><img src="center-22841/22841.jpg" alt="center-22841 原图" width="33%"></a> <a href="action_views/center-22841.png"><img src="action_views/center-22841.png" alt="center-22841 动作结果" width="65%"></a>

- **[参考答案](center-22841/reference.json)**　`[312, 370, 371, 529]`。
- **[实际结果（相符）](center-22841/extraction_results.json)**　已[构图](center-22841/graph.json)，保留 1 个篮球场、12 艘船舶。参照为 01 号篮球场，上方有 11 个船舶。所选中心距为 234.62 像素。复核选出 **09 号**。对应框 IoU 为 0.845。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22841/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22841.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`ship` → `bbox` | 全图检测返回 12 艘船舶、1 个篮球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22841/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22841/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`ship` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已给出唯一篮球场候选 o001 及全部可见船舶候选（顶部两簇小船、左侧两艘、中部大船 o009、底部 o013），目视核对水面区域无明显漏检，两类所需 bbox 均有来源明确的证据；空间关系由下游计算 |

## SR43

**原题**　Mark the most compact complete group of ships. Each continuous berthing row is a group of at least two objects. Compactness is the union area of the members divided by the convex hull area of the complete group. Return every complete group within one percentage point of the highest compactness.

**中文**　标出排列最紧凑的完整船组。每一排连续停靠的至少两艘船为一组，紧凑度为船舶掩码并集面积除以整组凸包面积。返回与最高紧凑度相差不超过 1 个百分点的所有完整组。

<a href="SR43/22841.jpg"><img src="SR43/22841.jpg" alt="SR43 原图" width="33%"></a> <a href="action_views/SR43.png"><img src="action_views/SR43.png" alt="SR43 动作结果" width="65%"></a>

- **[参考答案](SR43/reference.json)**　`[257, 157, 294, 268]`、`[283, 155, 319, 273]`、`[282, 40, 353, 63]`、`[281, 59, 354, 80]`、`[281, 75, 350, 94]`、`[285, 90, 355, 110]`、`[284, 105, 353, 129]`。
- **[实际结果（未构图）](SR43/extraction_results.partial.json)**　未构图，部分结果中有 1 个篮球场、15 艘船舶、1 个港口。上游未能确认取证完成。未进入下游。

**错误原因概述**

取证机会用完后，规划器在只读结束判断中明确指出，预算已耗尽且 read_only，无法再对 o015、o016、o017 补取 mask 与 area_px2；这三个候选的实测面积仍为 unknown，成员并集面积与凸包紧凑度证据不完整，保留部分证据后按失败结束。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR43_r1.png) | `hbb_detect` | `ship` → `bbox`, `mask`, `area_px2` | 全图检测返回 12 艘船舶、1 个篮球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR43_r2.png) | `segment_objects` | `ship` → `bbox`, `mask`, `area_px2` | 按已检测的水平框分割，返回 12 份实例结果。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/round_03/zoom.png) | `zoom_in` | `ship` → `bbox`, `mask`, `area_px2` | 放大原图区域 `[240, 0, 448, 200]`，得到 832 × 800 像素视图。 |
| [第 4 轮](action_views/SR43.png) | `hbb_detect` | `ship` → `bbox`, `mask`, `area_px2` | 局部检测映射到原图后返回 11 艘船舶、1 个港口。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/round_04/observation.json) |
| [第 5 轮](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR43/upstream/round_05/audit.json) | `finish`（只读） | `ship` → `area_px2`, `bbox`, `mask` | 规划器报告证据仍不足，保留部分结果。 预算已耗尽且 read_only，无法再对 o015、o016、o017 补取 mask 与 area_px2；这三个候选的实测面积仍为 unknown，成员并集面积与凸包紧凑度证据不完整，保留部分证据后按失败结束。 |

## center-22915

**原题**　Find the storage tank below and to the right of the topmost storage tank that is farthest from it.

**中文**　在最上方的储罐右下方，找出与它中心距离最远的 1 个储罐。

<a href="center-22915/22915.jpg"><img src="center-22915/22915.jpg" alt="center-22915 原图" width="33%"></a> <a href="action_views/center-22915.png"><img src="action_views/center-22915.png" alt="center-22915 动作结果" width="65%"></a>

- **[参考答案](center-22915/reference.json)**　`[538, 540, 751, 720]`。
- **[实际结果（相符）](center-22915/extraction_results.json)**　已[构图](center-22915/graph.json)，保留 4 个储罐。参照为 02 号储罐，右下方有 2 个储罐。所选中心距为 481.35 像素。复核选出 **04 号**。对应框 IoU 为 0.969。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-22915/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-22915.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 4 个储罐。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-22915/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22915/upstream/round_02/zoom.png) | `zoom_in` | `storagetank` → `bbox` | 放大原图区域 `[0, 600, 200, 800]`，得到 800 × 800 像素视图。 |
| [第 3 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-22915/upstream/round_03/audit.json) | `finish` | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全图已给出 4 个储油罐候选的 bbox 与 center，覆盖画面中全部完整罐体；题目仅需位置与距离比较，bbox 已满足声明属性，左下角边缘残影不在最上罐的下方偏右区域内，不影响候选完整性。 |

## center-23259

**原题**　Mark all tennis courts below and to the left of the baseball field.

**中文**　标出棒球场左下方的所有网球场。

<a href="center-23259/23259.jpg"><img src="center-23259/23259.jpg" alt="center-23259 原图" width="33%"></a> <a href="action_views/center-23259.png"><img src="action_views/center-23259.png" alt="center-23259 动作结果" width="65%"></a>

- **[参考答案](center-23259/reference.json)**　`[17, 427, 78, 549]`、`[200, 436, 261, 558]`、`[109, 432, 170, 554]`。
- **[实际结果（相符）](center-23259/extraction_results.json)**　已[构图](center-23259/graph.json)，保留 1 个棒球场、9 个网球场。参照为 01 号棒球场，左下方有 3 个网球场。复核选出 **02、05、08 号**。对应框 IoU 为 0.974、0.977、0.976。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-center-23259/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/center-23259.png) | `hbb_detect` | `tenniscourt` → `bbox` | 全图检测返回 9 个网球场、1 个棒球场。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-center-23259/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_06/run_001/samples/dior-center-23259/upstream/round_02/audit.json) | `finish` | `tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 HBB 全词表已覆盖左侧球场区，检出 9 个 tenniscourt 候选（3 行 3 列，与原图可见一致）及 baseballfield 参考框，bbox 均有明确来源，空间筛选交由下游 |

## SR02

**原题**　In which direction is the center of the larger storage tank relative to the other tank?

**中文**　较大储罐的中心位于另一个储罐中心的哪个方向？

<a href="SR02/03308.jpg"><img src="SR02/03308.jpg" alt="SR02 原图" width="33%"></a> <a href="action_views/SR02.png"><img src="action_views/SR02.png" alt="SR02 动作结果" width="65%"></a>

- **[参考答案](SR02/reference.json)**　右下方。
- **[实际结果（相符）](SR02/extraction_results.json)**　已[构图](SR02/graph.json)，保留 2 个储罐。掩码面积从大到小为 02 号 16,946、01 号 5,039 平方像素。复核结果为 **右下方**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR02/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR02_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `center`, `mask`, `area_px2` | 全图检测返回 2 个储罐。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR02/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR02.png) | `segment_objects` | `storagetank` → `area_px2`, `bbox`, `center`, `mask` | 按已检测的水平框分割，返回 2 份实例结果。 [观测](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR02/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_06/run_001/samples/dior-spatial-SR02/upstream/round_03/audit.json) | `finish` | `storagetank` → `area_px2`, `bbox`, `center`, `mask` | 规划器确认已声明的需求齐全，结束取证。 图中两个圆形储罐候选均已取得 bbox、center、mask 与实测 area_px2，missing_evidence 为空，大小比较与中心位置所需证据齐备。 |

## SR03

**原题**　Which service area is above and to the right of the overpass?

**中文**　哪个服务区位于立交桥的右上方？

<a href="SR03/06113.jpg"><img src="SR03/06113.jpg" alt="SR03 原图" width="33%"></a> <a href="action_views/SR03.png"><img src="action_views/SR03.png" alt="SR03 动作结果" width="65%"></a>

- **[参考答案](SR03/reference.json)**　`[182, 208, 574, 510]`。
- **[实际结果（证据不足）](SR03/extraction_results.json)**　已[构图](SR03/graph.json)，保留 2 个高速公路服务区、2 个立交桥、6 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。立交桥需要唯一参照，当前有 2 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR03/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR03.png) | `hbb_detect` | `expressway-service-area` → `bbox`<br>`overpass` → `bbox` | 全图检测返回 2 个高速公路服务区、6 辆车辆、2 个立交桥。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR03/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR03/upstream/round_02/audit.json) | `finish` | `expressway-service-area` → `bbox`<br>`overpass` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 两类候选均已由 HBB 全词表检出并带有 bbox：两个服务区（o001、o002）与高架桥（o003、o004，位置一致），题目仅需位置关系，所需属性已齐备，无明显漏检。 |

## SR31

**原题**　How many vehicles are in the service area at the lower left?

**中文**　左下方服务区内有多少辆车？

<a href="SR31/06113.jpg"><img src="SR31/06113.jpg" alt="SR31 原图" width="33%"></a> <a href="action_views/SR31.png"><img src="action_views/SR31.png" alt="SR31 动作结果" width="65%"></a>

- **[参考答案](SR31/reference.json)**　3。
- **[实际结果（未构图）](SR31/extraction_results.partial.json)**　未构图，部分结果中有 2 个高速公路服务区、2 个立交桥、9 辆车辆、2 个chimney。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 4 轮规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 取证机会用完后，规划器在只读结束判断中明确指出，预算已用尽且 read_only，无法再取证。左下服务区(o001)仅取得 o006/o007/o008 三个 vehicle 候选，放大切片中红顶建筑旁白色货车等目标未被任何有效检测覆盖，车辆候选可能不完整，证据不足。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR31_r1.png) | `hbb_detect` | `vehicle` → `bbox` | 全图检测返回 2 个高速公路服务区、7 辆车辆、2 个立交桥。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/round_02/zoom.png) | `zoom_in` | `vehicle` → `bbox` | 放大原图区域 `[128, 360, 560, 680]`，得到 1024 × 759 像素视图。 |
| [第 3 轮](action_views/SR31.png) | `hbb_detect` | `vehicle` → `bbox` | 局部检测映射到原图后返回 1 个高速公路服务区、5 辆车辆、2 个立交桥、2 个chimney。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/round_04/audit.json) | `perceive`（补检）（未通过） | `vehicle` → `bbox` | 规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 |
| [第 5 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR31/upstream/round_05/audit.json) | `finish`（只读） | `vehicle` → `bbox` | 规划器报告证据仍不足，保留部分结果。 预算已用尽且 read_only，无法再取证。左下服务区(o001)仅取得 o006/o007/o008 三个 vehicle 候选，放大切片中红顶建筑旁白色货车等目标未被任何有效检测覆盖，车辆候选可能不完整，证据不足。 |

## SR32

**原题**　Is the upper object a bridge or a dam?

**中文**　上方的物体是桥梁还是大坝？

<a href="SR32/06967.jpg"><img src="SR32/06967.jpg" alt="SR32 原图" width="33%"></a> <a href="action_views/SR32.png"><img src="action_views/SR32.png" alt="SR32 动作结果" width="65%"></a>

- **[参考答案](SR32/reference.json)**　桥梁。
- **[实际结果（相符）](SR32/extraction_results.json)**　已[构图](SR32/graph.json)，保留 3 个大坝、1 座桥梁。04 号的中心纵坐标最小。复核结果为 **桥梁**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR32/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR32_r1.png) | `hbb_detect` | `bridge` → `bbox`<br>`dam` → `bbox` | 全图检测返回 3 个大坝。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR32/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR32.png) | `perceive`（补检） | `bridge` → `bbox`<br>`dam` → `bbox` | 视觉补检 桥梁。 [视觉记录](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR32/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR32/upstream/round_03/audit.json) | `finish` | `bridge` → `bbox`<br>`dam` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 bridge 与 dam 两类候选均已取得来源明确的 bbox（dam 来自 HBB，bridge 来自自身 detect），missing_evidence 为空，题目所需属性已齐备，剩余预算不足以再做有效补检。 |

## SR09

**原题**　Does the bridge below and to the right of the dam partially overlap the river region below and to the right of the dam?

**中文**　大坝右下方的桥梁与同方向的河流区域是否部分重叠？

<a href="SR09/07674.jpg"><img src="SR09/07674.jpg" alt="SR09 原图" width="33%"></a> <a href="action_views/SR09.png"><img src="action_views/SR09.png" alt="SR09 动作结果" width="65%"></a>

- **[参考答案](SR09/reference.json)**　是。
- **[实际结果（未构图）](SR09/extraction_results.partial.json)**　未构图，部分结果中有 4 座桥梁、5 个大坝、2 艘船舶、19 辆车辆、4 个港口。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 3 轮显存不足，本轮请求中断。 最终没有通过结束校验，程序只保存了部分提取结果。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR09/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR09_r1.png) | `hbb_detect` | `bridge` → `bbox`, `mask`<br>`river_corridor` → `bbox`, `mask` | 全图检测返回 2 座桥梁、7 辆车辆、1 艘船舶、3 个大坝。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR09/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR09.png) | `hbb_detect` | `bridge` → `bbox`, `mask`<br>`river_corridor` → `bbox`, `mask` | 全图检测返回 4 座桥梁、19 辆车辆、2 艘船舶、5 个大坝、4 个港口。本次阈值为 0.1。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR09/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR09/upstream/round_03/audit.json) | 未执行 | 未生成 | 显存不足，本轮请求中断。 |

## SR12

**原题**　Find the largest baseball field by area above and to the left of the running track.

**中文**　找出田径场左上方面积最大的棒球场。

<a href="SR12/12011.jpg"><img src="SR12/12011.jpg" alt="SR12 原图" width="33%"></a> <a href="action_views/SR12.png"><img src="action_views/SR12.png" alt="SR12 动作结果" width="65%"></a>

- **[参考答案](SR12/reference.json)**　`[146, 99, 271, 221]`。
- **[实际结果（相符）](SR12/extraction_results.json)**　已[构图](SR12/graph.json)，保留 4 个棒球场、1 个田径场、8 个网球场。以 05 号为参照，方位筛选后剩 3 个候选。掩码面积从大到小为 03 号 13,136、04 号 8,911、02 号 7,647 平方像素。复核选出 **03 号**。对应框 IoU 为 0.914。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR12/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR12_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `area_px2` | 全图检测返回 4 个棒球场、8 个网球场、1 个田径场。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR12/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR12.png) | `segment_objects` | `baseballfield` → `area_px2`, `bbox` | 按已检测的水平框分割，返回 4 份实例结果。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR12/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR12/upstream/round_03/audit.json) | `finish` | `baseballfield` → `area_px2`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中4个棒球场候选均已取得 bbox 与 SAM3 实测 mask 面积，来源明确，无遗漏的可见棒球场，面积比较所需证据齐备 |

## SR13

**原题**　Find the vehicle closest to the basketball court.

**中文**　找出距离篮球场最近的车辆。

<a href="SR13/12091.jpg"><img src="SR13/12091.jpg" alt="SR13 原图" width="33%"></a> <a href="action_views/SR13.png"><img src="action_views/SR13.png" alt="SR13 动作结果" width="65%"></a>

- **[参考答案](SR13/reference.json)**　`[96, 421, 112, 461]`。
- **[实际结果（相符）](SR13/extraction_results.json)**　已[构图](SR13/graph.json)，保留 1 个篮球场、6 个网球场、3 辆车辆。参照为 01 号篮球场，其余候选中有 3 个车辆。所选中心距为 328.32 像素。复核选出 **09 号**。对应框 IoU 为 0.885。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR13/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR13.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 1 个篮球场、3 辆车辆、6 个网球场。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR13/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR13/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 篮球场候选 o001 与全部车辆候选 o008/o009/o010 的 bbox 与 center 均已由 HBB 全词表检出并保留，题目仅需位置证据，未见明显漏检，可交由下游计算距离 |

## SR14

**原题**　Find the vehicles whose long-axis orientation matches that of the rightmost tennis court.

**中文**　找出长轴与最右侧网球场长轴方向一致的车辆。

<a href="SR14/12091.jpg"><img src="SR14/12091.jpg" alt="SR14 原图" width="33%"></a> <a href="action_views/SR14.png"><img src="action_views/SR14.png" alt="SR14 动作结果" width="65%"></a>

- **[参考答案](SR14/reference.json)**　`[96, 421, 112, 461]`、`[405, 662, 418, 692]`。
- **[实际结果（相符）](SR14/extraction_results.json)**　已[构图](SR14/graph.json)，保留 7 个网球场、3 辆车辆。参照 07 号的长轴为 90.30°，符合方位与角度要求的候选为 09、10 号。复核选出 **09、10 号**。对应框 IoU 为 0.915、0.796。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR14/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR14_r1.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg`<br>`tenniscourt` → `bbox`, `axis_orientation_deg` | 全图检测返回 7 个网球场、3 辆车辆。本次阈值为 0.2。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR14/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR14/upstream/round_02/zoom.png) | `zoom_in` | `tenniscourt` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 放大原图区域 `[0, 480, 280, 800]`，得到 896 × 1024 像素视图。 |
| [第 3 轮](action_views/SR14.png) | `obb_detect` | `tenniscourt` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 局部检测映射到原图后返回 1 辆车辆。本次阈值为 0.2。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR14/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR14/upstream/round_04/audit.json) | `finish` | `tenniscourt` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 7 个网球场与 3 个车辆候选均已由 obb_detect 取得 bbox 与有效 axis_orientation_deg，最右侧球场与车辆轴向比较所需证据齐备；切片补检未再发现带轴向的车辆候选，剩余预算无法为新增候选取得 OBB 轴向，故结束。 |

## SR15

**原题**　Find the largest ship.

**中文**　找出面积最大的船。

<a href="SR15/12129.jpg"><img src="SR15/12129.jpg" alt="SR15 原图" width="33%"></a> <a href="action_views/SR15.png"><img src="action_views/SR15.png" alt="SR15 动作结果" width="65%"></a>

- **[参考答案](SR15/reference.json)**　`[188, 258, 348, 620]`。
- **[实际结果（相符）](SR15/extraction_results.json)**　已[构图](SR15/graph.json)，保留 6 艘船舶。掩码面积从大到小为 03 号 26,068、05 号 17,815、02 号 17,652、04 号 14,352、01 号 1,556、06 号 487 平方像素。复核选出 **03 号**。对应框 IoU 为 0.898。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR15/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR15_r1.png) | `hbb_detect` | `ship` → `bbox`, `mask`, `area_px2` | 全图检测返回 5 艘船舶。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR15/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR15.png) | `segment_objects` | `ship` → `area_px2`, `bbox`, `mask` | 按已检测的水平框分割，返回 6 份实例结果。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR15/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR15/upstream/round_03/audit.json) | `finish` | `ship` → `area_px2`, `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 图中四艘主要船舶（左侧码头两艘、右侧水域两艘）及边缘小候选均已由 HBB 检出并经 SAM3 取得 mask 与实测 area_px2，声明属性全部有来源明确的证据，无明显漏检。 |

## SR16

**原题**　Find the ship with the same orientation as the rightmost ship.

**中文**　找出与最右侧船舶朝向相同的另一艘船。

<a href="SR16/12129.jpg"><img src="SR16/12129.jpg" alt="SR16 原图" width="33%"></a> <a href="action_views/SR16.png"><img src="action_views/SR16.png" alt="SR16 动作结果" width="65%"></a>

- **[参考答案](SR16/reference.json)**　`[385, 469, 653, 556]`。
- **[实际结果（相符）](SR16/extraction_results.json)**　已[构图](SR16/graph.json)，保留 5 艘船舶。参照 05 号的长轴为 10.65°，符合方位与角度要求的候选为 04 号。复核选出 **04 号**。对应框 IoU 为 0.804。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR16/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR16.png) | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg` | 全图检测返回 5 艘船舶。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR16/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR16/upstream/round_02/audit.json) | `finish` | `ship` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中四艘大型船及左侧小目标均已由 OBB 检出，全部候选的 bbox 与长轴角度来源明确，无缺失属性 |

## SR17

**原题**　Find the vehicles whose long-axis orientation matches that of the basketball court.

**中文**　找出长轴与篮球场长轴方向一致的车辆。

<a href="SR17/12301.jpg"><img src="SR17/12301.jpg" alt="SR17 原图" width="33%"></a> <a href="action_views/SR17.png"><img src="action_views/SR17.png" alt="SR17 动作结果" width="65%"></a>

- **[参考答案](SR17/reference.json)**　`[130, 350, 182, 411]`。
- **[实际结果（证据不足）](SR17/extraction_results.json)**　已[构图](SR17/graph.json)，保留 4 个篮球场、3 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。篮球场需要唯一参照，当前有 4 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR17/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR17.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg`<br>`basketballcourt` → `bbox`, `axis_orientation_deg` | 全图检测返回 4 个篮球场、3 辆车辆。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR17/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_07/run_001/samples/dior-spatial-SR17/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 OBB 已给出 4 个球场与左侧停车场 3 辆车的 bbox 与有效长轴朝向，missing_evidence 为空，图中其余区域（右下道路、右侧草地）未见其他车辆候选，所需属性均有来源明确的证据。 |

## SR18

**原题**　How many basketball courts are above and to the right of the bottommost vehicle?

**中文**　最下方车辆的右上方有多少个篮球场？

<a href="SR18/12301.jpg"><img src="SR18/12301.jpg" alt="SR18 原图" width="33%"></a> <a href="action_views/SR18.png"><img src="action_views/SR18.png" alt="SR18 动作结果" width="65%"></a>

- **[参考答案](SR18/reference.json)**　4。
- **[实际结果（不相符）](SR18/extraction_results.json)**　已[构图](SR18/graph.json)，保留 12 个篮球场、4 辆车辆。以 05 号车辆为参照，右上方篮球场为 01、02、03、04、08、09、10、11、12、13、14、15 号。复核结果为 **12**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，本轮最下方车辆和篮球场的相对位置给出的候选数不同。与参考值相比，结果多 8.00。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR18_r1.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 3 辆车辆、4 个篮球场。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/round_02/zoom.png) | `zoom_in` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[120, 68, 720, 700]`，得到 972 × 1024 像素视图。 |
| [第 3 轮](action_views/SR18_r3.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 2 辆车辆、4 个篮球场。本次阈值为 0.25。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/round_03/observation.json) |
| [第 4 轮](action_views/SR18.png) | `hbb_detect` | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 3 辆车辆、12 个篮球场。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/round_04/observation.json) |
| [第 5 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR18/upstream/round_05/audit.json) | `finish`（只读） | `basketballcourt` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only；两类候选的 bbox 与 center 均有 hbb_detect 来源，球场候选含高低置信度重复框，全部保留供下游筛选 |

## SR19

**原题**　Which storage tank above and to the left of the rightmost storage tank has the greatest center-to-center distance from it?

**中文**　最右侧储罐的左上方，哪个储罐与它的中心距离最远？

<a href="SR19/12996.jpg"><img src="SR19/12996.jpg" alt="SR19 原图" width="33%"></a> <a href="action_views/SR19.png"><img src="action_views/SR19.png" alt="SR19 动作结果" width="65%"></a>

- **[参考答案](SR19/reference.json)**　`[4, 157, 195, 323]`。
- **[实际结果（相符）](SR19/extraction_results.json)**　已[构图](SR19/graph.json)，保留 5 个储罐。参照为 05 号储罐，左上方有 2 个储罐。所选中心距为 612.84 像素。复核选出 **01 号**。对应框 IoU 为 0.979。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR19/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR19.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR19/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR19/upstream/round_02/audit.json) | `finish` | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图共 5 个储油罐候选（左上两个白色罐、左下、右下、右侧中部各一），均已由 HBB 取得 bbox 与 center，无遗漏罐体，中心位置证据齐全，可交由下游计算中心距。 |

## SR20

**原题**　Among the storage tanks below and to the left of the rightmost tank, what is the center distance from the larger tank to the rightmost tank, in pixels?

**中文**　在最右侧储罐左下方的储罐中，较大的那个与最右侧储罐的中心相距多少像素？

<a href="SR20/12996.jpg"><img src="SR20/12996.jpg" alt="SR20 原图" width="33%"></a> <a href="action_views/SR20.png"><img src="action_views/SR20.png" alt="SR20 动作结果" width="65%"></a>

- **[参考答案](SR20/reference.json)**　598.38 像素。
- **[实际结果（不相符）](SR20/extraction_results.json)**　已[构图](SR20/graph.json)，保留 5 个储罐。以 05 号为参照，方位筛选后剩 2 个候选。掩码面积从大到小为 02 号 38,564、04 号 29,340 平方像素。取 05、02 号 的框中心，像素距离为 593.310。复核结果为 **593.31 像素**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，掩码选出的对象及其定位框决定了测距端点。本轮两个中心的实测距离与参考不同。与参考值相比，结果少 5.07。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR20/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR20_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `center`, `area_px2` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR20/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR20.png) | `segment_objects` | `storagetank` → `area_px2`, `bbox`, `center` | 按已检测的水平框分割，返回 5 份实例结果。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR20/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR20/upstream/round_03/audit.json) | `finish` | `storagetank` → `area_px2`, `bbox`, `center` | 规划器确认已声明的需求齐全，结束取证。 图中五个储油罐候选均已由 HBB 检出并经 SAM3 取得 mask 与实测 area_px2，bbox 与 center 来源明确，与画面可见的五个罐体一致，无明显漏检，所需属性齐全 |

## SR21

**原题**　Find the other airplane above and to the right of the bottommost airplane that has the shortest center-to-center distance to it.

**中文**　在最下方飞机的右上方，找出与它中心距离最近的另一架飞机。

<a href="SR21/13775.jpg"><img src="SR21/13775.jpg" alt="SR21 原图" width="33%"></a> <a href="action_views/SR21.png"><img src="action_views/SR21.png" alt="SR21 动作结果" width="65%"></a>

- **[参考答案](SR21/reference.json)**　`[472, 465, 587, 580]`。
- **[实际结果（相符）](SR21/extraction_results.json)**　已[构图](SR21/graph.json)，保留 4 架飞机。参照为 02 号飞机，右上方有 2 个飞机。所选中心距为 247.86 像素。复核选出 **03 号**。对应框 IoU 为 0.946。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR21/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR21.png) | `hbb_detect` | `airplane` → `bbox` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR21/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR21/upstream/round_02/audit.json) | `finish` | `airplane` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出全部 4 架飞机候选（左上、右中、中右、下方），各自 bbox 与 center 来源明确；题目仅需位置关系，无颜色/长度等额外属性需求，图中未见明显漏检 |

## SR23

**原题**　Find the two tennis courts below and to the left of the basketball court that have the greatest center distances from it. Return their bounding boxes in farthest-to-nearest order.

**中文**　在篮球场左下方，找出与其中心距离最远的两个网球场，按由远到近的顺序返回水平框。

<a href="SR23/13930.jpg"><img src="SR23/13930.jpg" alt="SR23 原图" width="33%"></a> <a href="action_views/SR23.png"><img src="action_views/SR23.png" alt="SR23 动作结果" width="65%"></a>

- **[参考答案](SR23/reference.json)**　`[106, 429, 196, 616]`、`[220, 428, 310, 615]`。
- **[实际结果（证据不足）](SR23/extraction_results.json)**　已[构图](SR23/graph.json)，保留 3 个篮球场、6 个网球场、2 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。篮球场需要唯一参照，当前有 3 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR23/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR23.png) | `hbb_detect` | `tenniscourt` → `bbox`<br>`basketballcourt` → `bbox` | 全图检测返回 2 辆车辆、6 个网球场、3 个篮球场。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR23/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR23/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 已检出全部6个网球场候选(o004-o009)及篮球场候选(o001-o003)的bbox与center，中心距离比较所需位置证据齐全，无漏检 |

## SR24

**原题**　Among the tennis courts above the basketball court, how many have a long axis parallel to that of the closest tennis court below and to the left of the basketball court?

**中文**　在篮球场左下方最近的网球场作为参照，篮球场上方有多少个网球场的长轴与它平行？

<a href="SR24/13930.jpg"><img src="SR24/13930.jpg" alt="SR24 原图" width="33%"></a> <a href="action_views/SR24.png"><img src="action_views/SR24.png" alt="SR24 动作结果" width="65%"></a>

- **[参考答案](SR24/reference.json)**　3。
- **[实际结果（相符）](SR24/extraction_results.json)**　已[构图](SR24/graph.json)，保留 1 个篮球场、6 个网球场。参照 07 号的长轴为 89.12°，符合方位与角度要求的候选为 02、04、06 号。复核结果为 **3**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR24/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR24.png) | `obb_detect` | `tenniscourt` → `bbox`, `axis_orientation_deg`<br>`basketballcourt` → `bbox` | 全图检测返回 6 个网球场、1 个篮球场。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR24/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR24/upstream/round_02/audit.json) | `finish` | `basketballcourt` → `bbox`<br>`tenniscourt` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 OBB 已给出 1 个篮球场与 6 个网球场候选（上排 3、下排 3），全部具备 bbox 与有效无向长轴角度，missing_evidence 为空，未见明显漏检 |

## SR25

**原题**　Find the two wind turbines above and to the right of the leftmost wind turbine that have the shortest center distances to it. Return their bounding boxes in nearest-to-farthest order.

**中文**　在最左侧风机的右上方，找出与其中心距离最近的两台风机，按由近到远的顺序返回水平框。

<a href="SR25/14762.jpg"><img src="SR25/14762.jpg" alt="SR25 原图" width="33%"></a> <a href="action_views/SR25.png"><img src="action_views/SR25.png" alt="SR25 动作结果" width="65%"></a>

- **[参考答案](SR25/reference.json)**　`[268, 325, 302, 361]`、`[172, 110, 205, 143]`。
- **[实际结果（相符）](SR25/extraction_results.json)**　已[构图](SR25/graph.json)，保留 6 台风机。参照为 01 号风机，右上方有 4 个风机。所选中心距依次为 228.95、332.41 像素。复核选出 **03、02 号**。对应框 IoU 为 0.805、0.829。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR25/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR25.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 6 台风机。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR25/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR25/upstream/round_02/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已检出 6 个风力发电机候选，与原图可见的六座风机（左上、中上、中右、中部、最左、右下）一一对应，未见明显漏检；题目仅需中心距离比较，bbox 与 center 均已具备来源明确的证据。 |

## SR27

**原题**　Find the two vehicles above the rightmost ship that have the shortest center distances to it. Return their bounding boxes in nearest-to-farthest order.

**中文**　在最右侧船舶上方，找出与其中心距离最近的两辆车，按由近到远的顺序返回水平框。

<a href="SR27/17162.jpg"><img src="SR27/17162.jpg" alt="SR27 原图" width="33%"></a> <a href="action_views/SR27.png"><img src="action_views/SR27.png" alt="SR27 动作结果" width="65%"></a>

- **[参考答案](SR27/reference.json)**　`[232, 265, 291, 324]`、`[211, 223, 266, 285]`。
- **[实际结果（相符）](SR27/extraction_results.json)**　已[构图](SR27/graph.json)，保留 4 个港口、2 艘船舶、6 辆车辆。参照为 06 号船舶，上方有 4 个车辆。所选中心距依次为 337.79、377.78 像素。复核选出 **12、11 号**。对应框 IoU 为 0.888、0.939。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR27/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR27.png) | `hbb_detect` | `ship` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 2 艘船舶、6 辆车辆、4 个港口。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR27/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR27/upstream/round_02/audit.json) | `finish` | `ship` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 已检出两艘 ship（o005、o006，o006 为最右侧）与六辆 vehicle 候选，均含 bbox 与 center，可支持下游计算中心距离；图中船舶上方区域未见明显漏检车辆 |

## SR28

**原题**　How many vehicles have a long axis parallel to the rightmost ship and a center below it?

**中文**　有多少辆车的长轴与最右侧船舶平行，且车的中心位于这艘船的下方？

<a href="SR28/17162.jpg"><img src="SR28/17162.jpg" alt="SR28 原图" width="33%"></a> <a href="action_views/SR28.png"><img src="action_views/SR28.png" alt="SR28 动作结果" width="65%"></a>

- **[参考答案](SR28/reference.json)**　1。
- **[实际结果（相符）](SR28/extraction_results.json)**　已[构图](SR28/graph.json)，保留 2 艘船舶、5 辆车辆。参照 02 号的长轴为 32.06°，符合方位与角度要求的候选为 05 号。复核结果为 **1**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR28/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR28_r1.png) | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg`<br>`vehicle` → `bbox`, `axis_orientation_deg` | 全图检测返回 5 辆车辆、2 艘船舶。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR28/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR28/upstream/round_02/zoom.png) | `zoom_in` | `ship` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 放大原图区域 `[0, 360, 400, 800]`，得到 931 × 1024 像素视图。 |
| [第 3 轮](action_views/SR28.png) | `obb_detect` | `ship` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 局部检测映射到原图后返回 1 辆车辆。本次阈值为 0.25。 [观测](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR28/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR28/upstream/round_04/audit.json) | `finish` | `ship` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 OBB 已给出两艘 ship 与四辆 vehicle 的轴向和中心，左下岸线切片补检又取得该区域车辆候选；所需类别与属性均有来源明确的证据，missing_evidence 为空，未见明显漏检区域。 |

## SR29

**原题**　Among the vehicles completely inside the upper service area, which has the shortest center distance to the lower service area?

**中文**　在完全位于上方服务区内的车辆中，哪辆车的中心离下方服务区中心最近？

<a href="SR29/18404.jpg"><img src="SR29/18404.jpg" alt="SR29 原图" width="33%"></a> <a href="action_views/SR29.png"><img src="action_views/SR29.png" alt="SR29 动作结果" width="65%"></a>

- **[参考答案](SR29/reference.json)**　`[522, 278, 536, 290]`。
- **[实际结果（未构图）](SR29/extraction_results.partial.json)**　未构图。没有形成可用的对象记录。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 1 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence第 2 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence第 3 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence 取证机会用完后，规划器在只读结束判断中明确指出，预算已用尽（used=3, remaining=0, read_only=true），三次机会均因决策校验失败未产生任何检测结果；当前无 expressway-service-area 与 vehicle 候选及其 bbox/center 证据，无法判断上方服务区内车辆与下方服务区的中心距离，证据不足。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR29/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR29/upstream/round_01/audit.json) | `hbb_detect`（未通过） | `vehicle` → `bbox`<br>`expressway-service-area` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 2 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR29/upstream/round_02/audit.json) | `hbb_detect`（未通过） | `expressway-service-area` → `bbox`<br>`vehicle` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 3 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR29/upstream/round_03/audit.json) | `hbb_detect`（未通过） | `expressway-service-area` → `bbox`<br>`vehicle` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 4 轮](../batch_rem_20261219_001_08/run_001/samples/dior-spatial-SR29/upstream/round_04/audit.json) | `finish`（只读） | 空列表 | 规划器报告证据仍不足，保留部分结果。 预算已用尽（used=3, remaining=0, read_only=true），三次机会均因决策校验失败未产生任何检测结果；当前无 expressway-service-area 与 vehicle 候选及其 bbox/center 证据，无法判断上方服务区内车辆与下方服务区的中心距离，证据不足。 |

## SR30

**原题**　Among the vehicles outside the lower service area, which has the larger area? Return its bounding box.

**中文**　在下方服务区外，哪辆车的面积更大？返回它的水平框。

<a href="SR30/18404.jpg"><img src="SR30/18404.jpg" alt="SR30 原图" width="33%"></a> <a href="action_views/SR30.png"><img src="action_views/SR30.png" alt="SR30 动作结果" width="65%"></a>

- **[参考答案](SR30/reference.json)**　`[536, 260, 558, 284]`。
- **[实际结果（证据不足）](SR30/extraction_results.json)**　已[构图](SR30/graph.json)，保留 2 个高速公路服务区、5 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、area_px2。02 号高速公路服务区缺少 `mask_path`，无法完成该项比较。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-SR30/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR30_r1.png) | `hbb_detect` | `vehicle` → `bbox`, `area_px2`<br>`expressway-service-area` → `bbox` | 全图检测返回 2 个高速公路服务区、4 辆车辆。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-SR30/upstream/round_01/observation.json) |
| [第 2 轮](action_views/SR30.png) | `segment_objects` | `expressway-service-area` → `bbox`<br>`vehicle` → `area_px2`, `bbox` | 按已检测的水平框分割，返回 5 份实例结果。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-SR30/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-SR30/upstream/round_03/audit.json) | `finish` | `expressway-service-area` → `bbox`<br>`vehicle` → `area_px2`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 上下两处服务区框已具备；全图 HBB+SAM3 已给出全部 vehicle 候选（o003、o004、o005、o006、o007）的 bbox 与实测 area_px2，其中位于下方服务区之外的候选面积均有来源明确的证据，剩余预算不足以再放大并补测，故结束。 |

## C01

**原题**　Mark the airplane with clearly visible red components on the wings near the fuselage.

**中文**　标出机翼靠近机身处有明显红色部件的飞机。

<a href="C01/13775.jpg"><img src="C01/13775.jpg" alt="C01 原图" width="33%"></a> <a href="action_views/C01.png"><img src="action_views/C01.png" alt="C01 动作结果" width="65%"></a>

- **[参考答案](C01/reference.json)**　`[472, 465, 587, 580]`。
- **[实际结果（证据不足）](C01/extraction_results.json)**　已[构图](C01/graph.json)，保留 4 架飞机。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=white。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认近机身的翼根部件是否为红色。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C01/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C01_r1.png) | `hbb_detect` | `airplane` → `bbox`, `color` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C01/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C01.png) | `perceive`（属性） | `airplane` → `bbox`, `color` | 对 4 个对象查询 color。成功 4 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C01/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C01/upstream/round_03/audit.json) | `finish` | `airplane` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 四架飞机候选均已取得 bbox 与 color 属性，来源明确（hbb_detect + vlm_perception），missing_evidence 为空，对象及自身属性证据齐全，可交由下游按红色部件限定筛选。 |

## C02

**原题**　How many airplanes have clearly visible red wing markings?

**中文**　有多少架飞机的机翼有明显的红色标记？

<a href="C02/20899.jpg"><img src="C02/20899.jpg" alt="C02 原图" width="33%"></a> <a href="action_views/C02.png"><img src="action_views/C02.png" alt="C02 动作结果" width="65%"></a>

- **[参考答案](C02/reference.json)**　2。
- **[实际结果（证据不足）](C02/extraction_results.json)**　已[构图](C02/graph.json)，保留 4 架飞机。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=white。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认机翼有无红色标记。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C02/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C02_r1.png) | `hbb_detect` | `airplane` → `bbox`, `color` | 全图检测返回 4 架飞机。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C02/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C02.png) | `perceive`（属性） | `airplane` → `bbox`, `color` | 对 4 个对象查询 color。成功 4 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C02/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C02/upstream/round_03/audit.json) | `finish` | `airplane` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 四架飞机候选均已具备 HBB 框与 VLM 颜色取证，missing_evidence 为空，全图未见其他明显飞机候选，所需属性证据齐全。 |

## C05

**原题**　Find the white airplane whose nose points in approximately the same direction as the dark gray airplane and whose center is farthest from it.

**中文**　找出机头朝向与深灰色飞机大致一致、且中心离它最远的白色飞机。

<a href="C05/19387.jpg"><img src="C05/19387.jpg" alt="C05 原图" width="33%"></a> <a href="action_views/C05.png"><img src="action_views/C05.png" alt="C05 动作结果" width="65%"></a>

- **[参考答案](C05/reference.json)**　`[473, 652, 587, 764]`。
- **[实际结果（证据不足）](C05/extraction_results.json)**　已[构图](C05/graph.json)，保留 6 架飞机。外观记录为 01 号 fuselage_color=white，02 号 fuselage_color=dark grey，03 号 fuselage_color=white，04 号 fuselage_color=white，05 号 fuselage_color=white，06 号 fuselage_color=white。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox、center、fuselage_color。仅凭本轮对象字段无法确认机头的有向朝向及深灰色参照机。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C05/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C05_r1.png) | `obb_detect` | `airplane` → `bbox`, `center`, `axis_orientation_deg`, `fuselage_color` | 全图检测返回 6 架飞机。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C05/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C05.png) | `perceive`（属性） | `airplane` → `axis_orientation_deg`, `bbox`, `center`, `fuselage_color` | 对 6 个对象查询 fuselage_color。成功 6 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C05/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C05/upstream/round_03/audit.json) | `finish` | `airplane` → `axis_orientation_deg`, `bbox`, `center`, `fuselage_color` | 规划器确认已声明的需求齐全，结束取证。 图中六架飞机候选均已取得 bbox、center、OBB 长轴方向与机身颜色，声明属性全部有来源明确的证据，无明显漏检 |

## C06

**原题**　Find the airplane whose center is closest to the red vehicle.

**中文**　找出中心离红色车辆最近的飞机。

<a href="C06/17390.jpg"><img src="C06/17390.jpg" alt="C06 原图" width="33%"></a> <a href="action_views/C06.png"><img src="action_views/C06.png" alt="C06 动作结果" width="65%"></a>

- **[参考答案](C06/reference.json)**　`[595, 311, 671, 395]`。
- **[实际结果（相符）](C06/extraction_results.json)**　已[构图](C06/graph.json)，保留 4 架飞机、5 辆车辆。外观记录为 05 号 color=white，06 号 color=red，07 号 color=black，08 号 color=dark，09 号 color=black。以 06 号车为参照，选出 03 号，中心距 107.04 像素。复核选出 **03 号**。对应框 IoU 为 0.950。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C06/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C06_r1.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C06/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C06.png) | `perceive`（属性） | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C06/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C06/upstream/round_03/audit.json) | `finish` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 四架飞机与五辆车辆的 bbox/center 均来自 HBB，全部车辆候选已批量取得 color，红色车辆已定位，题目所需自身属性齐全，未见明显漏检 |

## C07

**原题**　What is the main body color of the vehicle with the largest instance-mask area?

**中文**　实例掩码面积最大的车辆，其主体是什么颜色？

<a href="C07/17390.jpg"><img src="C07/17390.jpg" alt="C07 原图" width="33%"></a> <a href="action_views/C07.png"><img src="action_views/C07.png" alt="C07 动作结果" width="65%"></a>

- **[参考答案](C07/reference.json)**　红色。
- **[实际结果（不相符）](C07/extraction_results.json)**　已[构图](C07/graph.json)，保留 4 架飞机、9 辆车辆。外观记录为 05 号 color=white，06 号 color=red，07 号 color=black，08 号 color=dark，09 号 color=black，10 号 color=white，11 号 color=white，12 号 color=white，13 号 color=white and dark blue。掩码面积从大到小为 11 号 3,339、13 号 3,162、10 号 3,061、12 号 2,947、06 号 1,172、05 号 1,116 等 平方像素。复核结果为 **white**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，最大掩码绑定的车辆颜色与题库不一致。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C07/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C07_r1.png) | `hbb_detect` | `vehicle` → `bbox`, `mask`, `area_px2`, `color` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C07/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C07_r2.png) | `segment_objects` | `vehicle` → `area_px2`, `bbox`, `color`, `mask` | 按已检测的水平框分割，返回 9 份实例结果。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C07/upstream/round_02/observation.json) |
| [第 3 轮](action_views/C07.png) | `perceive`（属性） | `vehicle` → `area_px2`, `bbox`, `color`, `mask` | 对 9 个对象查询 color。成功 9 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C07/upstream/round_03/perception/) |
| [第 4 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C07/upstream/round_04/audit.json) | `finish`（只读） | `vehicle` → `area_px2`, `bbox`, `color`, `mask` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only；全部 vehicle 候选（o005-o013）均已具备 bbox、mask、area_px2 与 color 的来源明确证据，无缺失属性，交由下游比较与选择。 |

## C08

**原题**　Mark the white pickup truck with a clearly visible open cargo bed.

**中文**　标出有明显敞开式货斗的白色皮卡。

<a href="C08/17390.jpg"><img src="C08/17390.jpg" alt="C08 原图" width="33%"></a> <a href="action_views/C08.png"><img src="action_views/C08.png" alt="C08 动作结果" width="65%"></a>

- **[参考答案](C08/reference.json)**　`[40, 163, 90, 209]`。
- **[实际结果（证据不足）](C08/extraction_results.json)**　已[构图](C08/graph.json)，保留 4 架飞机、5 辆车辆。外观记录为 05 号 color=white，06 号 color=red，07 号 color=black，08 号 color=dark，09 号 color=black。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。第 2 轮请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 仅凭本轮对象字段无法确认皮卡车型和敞开货斗。当前车辆类别合并为 vehicle，不能单凭车辆框确认车型。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C08/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C08_r1.png) | `hbb_detect` | `vehicle` → `bbox`, `color` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C08/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C08/upstream/round_02/audit.json) | `perceive`（属性）（未通过） | `vehicle` → `bbox`, `color` | 请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 |
| [第 3 轮](action_views/C08.png) | `perceive`（属性） | `vehicle` → `bbox`, `color` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C08/upstream/round_03/perception/) |
| [第 4 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C08/upstream/round_04/audit.json) | `finish`（只读） | `vehicle` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only；全部 5 个 vehicle 候选均已有来源明确的 bbox 与 color（o005 white、o006 red、o007 black、o008 dark、o009 black），声明需求已满足。皮卡货斗是否开放属车型细粒度信息，当前粗粒度策略与工具均不提供，无法补证。 |

## C09

**原题**　Which white vehicle has its center closest to the dark-colored vehicle?

**中文**　哪辆白色车辆的中心离深色车辆中心最近？

<a href="C09/12091.jpg"><img src="C09/12091.jpg" alt="C09 原图" width="33%"></a> <a href="action_views/C09.png"><img src="action_views/C09.png" alt="C09 动作结果" width="65%"></a>

- **[参考答案](C09/reference.json)**　`[49, 743, 77, 774]`。
- **[实际结果（证据不足）](C09/extraction_results.json)**　已[构图](C09/graph.json)，保留 1 个篮球场、6 个网球场、3 辆车辆。外观记录为 08 号 color=white，09 号 color=white，10 号 color=black。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。深灰色车辆需要唯一参照，当前有 0 个候选，无法唯一确定。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C09/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C09_r1.png) | `hbb_detect` | `vehicle` → `color` | 全图检测返回 1 个篮球场、3 辆车辆、6 个网球场。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C09/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C09.png) | `perceive`（属性） | `vehicle` → `bbox`, `color` | 对 3 个对象查询 color。成功 3 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C09/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C09/upstream/round_03/audit.json) | `finish` | `vehicle` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 三辆车辆候选均已取得 bbox、center 与 color（两白一深），题目所需的自身属性证据齐全，无缺失项。 |

## C10

**原题**　How many storage tanks have predominantly white tops?

**中文**　顶部以白色为主的储罐有多少个？

<a href="C10/12996.jpg"><img src="C10/12996.jpg" alt="C10 原图" width="33%"></a> <a href="action_views/C10.png"><img src="action_views/C10.png" alt="C10 动作结果" width="65%"></a>

- **[参考答案](C10/reference.json)**　2。
- **[实际结果（证据不足）](C10/extraction_results.json)**　已[构图](C10/graph.json)，保留 5 个储罐。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=reddish-brown，05 号 color=dark。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认罐顶是否以白色为主。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C10/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C10_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `color` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C10/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C10.png) | `perceive`（属性） | `storagetank` → `bbox`, `color` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C10/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C10/upstream/round_03/audit.json) | `finish` | `storagetank` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 已检出全部 5 个储罐候选，且每个候选的顶部颜色均有 vlm_perception 来源的明确证据，missing_evidence 为空，所需属性齐全。 |

## C11

**原题**　What percentage of the sum of all storage tank instance-mask areas is contributed by the tanks with white tops? Round to two decimal places.

**中文**　白色顶部储罐的实例掩码面积总和占全部储罐实例掩码面积之和的百分之几？保留两位小数。

<a href="C11/12996.jpg"><img src="C11/12996.jpg" alt="C11 原图" width="33%"></a> <a href="action_views/C11.png"><img src="action_views/C11.png" alt="C11 动作结果" width="65%"></a>

- **[参考答案](C11/reference.json)**　36.85%。
- **[实际结果（证据不足）](C11/extraction_results.json)**　已[构图](C11/graph.json)，保留 5 个储罐。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=reddish-brown，05 号 color=dark。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 area_px2、bbox、color、mask。仅凭本轮对象字段无法确认各储罐顶部的颜色与对应的实例掩码。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C11/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C11_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `mask`, `area_px2`, `color` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C11/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C11_r2.png) | `segment_objects` | `storagetank` → `area_px2`, `bbox`, `color`, `mask` | 按已检测的水平框分割，返回 5 份实例结果。 [观测](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C11/upstream/round_02/observation.json) |
| [第 3 轮](action_views/C11.png) | `perceive`（属性） | `storagetank` → `area_px2`, `bbox`, `color`, `mask` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C11/upstream/round_03/perception/) |
| [第 4 轮](../batch_rem_20261219_001_09/run_001/samples/dior-spatial-C11/upstream/round_04/audit.json) | `finish`（只读） | `storagetank` → `area_px2`, `bbox`, `color`, `mask` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且只读；5个储罐候选均具备bbox、mask、area_px2与顶盖颜色，覆盖画面中全部可见储罐，无明显漏检，证据齐全 |

## C12

**原题**　What is the center-to-center distance between the storage tank with a blue-gray top and the topmost tank with a white top, in pixels? Round to two decimal places.

**中文**　蓝灰色顶部储罐与最上方的白色顶部储罐中心相距多少像素？保留两位小数。

<a href="C12/20223.jpg"><img src="C12/20223.jpg" alt="C12 原图" width="33%"></a> <a href="action_views/C12.png"><img src="action_views/C12.png" alt="C12 动作结果" width="65%"></a>

- **[参考答案](C12/reference.json)**　512.98 像素。
- **[实际结果（证据不足）](C12/extraction_results.json)**　已[构图](C12/graph.json)，保留 4 个储罐。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=white。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。第 4 轮请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 仅凭本轮对象字段无法确认蓝灰色和白色罐顶的部位颜色。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C12_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `color` | 全图检测返回 4 个储罐。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C12.png) | `perceive`（属性） | `storagetank` → `bbox`, `color` | 对 4 个对象查询 color。成功 4 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/round_03/zoom.png) | `zoom_in` | `storagetank` → `bbox`, `color` | 放大原图区域 `[405, 497, 662, 742]`，得到 1024 × 976 像素视图。 |
| [第 4 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/round_04/audit.json) | `perceive`（属性）（未通过） | `storagetank` → `bbox`, `color` | 请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 |
| [第 5 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C12/upstream/round_05/audit.json) | `finish`（只读） | `storagetank` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only。四个储油罐候选均有来源明确的 bbox/center 与 color 记录（o001-o004，color 记为 white）；放大视图显示 o003 顶盖为蓝灰/银灰金属色，与其余白顶罐不同，该颜色差异已作为观测保留供下游解释，上游不再补证或输出配对距离。 |

## C13

**原题**　How many tennis courts have blue-purple playing surfaces, and how many basketball courts have orange-red playing surfaces?

**中文**　蓝紫色场地的网球场和橙红色场地的篮球场各有多少个？

<a href="C13/14515.jpg"><img src="C13/14515.jpg" alt="C13 原图" width="33%"></a> <a href="action_views/C13.png"><img src="action_views/C13.png" alt="C13 动作结果" width="65%"></a>

- **[参考答案](C13/reference.json)**　蓝紫色网球场 7，橙红色篮球场 1。
- **[实际结果（证据不足）](C13/extraction_results.json)**　已[构图](C13/graph.json)，保留 1 个篮球场、7 个网球场、3 辆车辆。外观记录为 01 号 color=red，02 号 color=blue，03 号 color=blue，04 号 color=blue，05 号 color=blue，06 号 color=blue，07 号 color=dark blue，08 号 color=blue。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认网球场与篮球场各自的场地配色。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C13/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C13_r1.png) | `hbb_detect` | `tenniscourt` → `bbox`, `color`<br>`basketballcourt` → `bbox`, `color` | 全图检测返回 3 辆车辆、7 个网球场、1 个篮球场。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C13/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C13.png) | `perceive`（属性） | `basketballcourt` → `bbox`, `color`<br>`tenniscourt` → `bbox`, `color` | 对 8 个对象查询 color。成功 8 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C13/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C13/upstream/round_03/audit.json) | `finish` | `basketballcourt` → `bbox`, `color`<br>`tenniscourt` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已覆盖上排 4 片与下排 3 片网球场及 1 片篮球场，与画面可见场地一致，无明显漏检；每个候选的 bbox 与 color 均有来源明确的证据，可交由下游按颜色筛选计数 |

## C14

**原题**　What is the full instance-mask area of the baseball field with a clearly visible green infield, in square pixels?

**中文**　内场明显呈绿色的棒球场，其完整实例掩码面积为多少平方像素？

<a href="C14/12011.jpg"><img src="C14/12011.jpg" alt="C14 原图" width="33%"></a> <a href="action_views/C14.png"><img src="action_views/C14.png" alt="C14 动作结果" width="65%"></a>

- **[参考答案](C14/reference.json)**　11444 平方像素。
- **[实际结果（证据不足）](C14/extraction_results.json)**　已[构图](C14/graph.json)，保留 4 个棒球场、1 个田径场、8 个网球场。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 area_px2、bbox、mask。仅凭本轮对象字段无法确认内场是否为绿色与对应的整场掩码。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C14/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C14_r1.png) | `hbb_detect` | `baseballfield` → `mask`, `area_px2` | 全图检测返回 4 个棒球场、8 个网球场、1 个田径场。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C14/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C14.png) | `segment_objects` | `baseballfield` → `bbox`, `mask`, `area_px2` | 按已检测的水平框分割，返回 4 份实例结果。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C14/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C14/upstream/round_03/audit.json) | `finish` | `baseballfield` → `area_px2`, `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 四个棒球场地候选 o001-o004 均已取得 bbox、mask 与 area_px2，来源明确（hbb_detect + segment_objects）；绿色内场的判定条件由下游依据掩膜与候选属性完成，上游不再追加选择 |

## C15

**原题**　Find the other ship whose center is closest to the ship with a clearly visible red canopy.

**中文**　找出中心离带明显红色顶棚的船最近的另一艘船。

<a href="C15/14431.jpg"><img src="C15/14431.jpg" alt="C15 原图" width="33%"></a> <a href="action_views/C15.png"><img src="action_views/C15.png" alt="C15 动作结果" width="65%"></a>

- **[参考答案](C15/reference.json)**　`[30, 653, 82, 675]`。
- **[实际结果（证据不足）](C15/extraction_results.json)**　已[构图](C15/graph.json)，保留 5 个港口、15 艘船舶。外观记录为 06 号 color=white，07 号 color=white，08 号 color=white，09 号 color=white，10 号 color=white，11 号 color=white，12 号 color=white，13 号 color=white，14 号 color=white，15 号 color=white 等。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。第 3 轮请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 仅凭本轮对象字段无法确认船只的红色顶棚。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C15/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C15_r1.png) | `hbb_detect` | `ship` → `bbox`, `color` | 全图检测返回 5 个港口、15 艘船舶。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C15/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C15.png) | `perceive`（属性） | `ship` → `bbox`, `color` | 对 15 个对象查询 color。成功 15 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C15/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C15/upstream/round_03/audit.json) | `perceive`（属性）（未通过） | `ship` → `bbox`, `color` | 请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。 |
| [第 4 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C15/upstream/round_04/audit.json) | `finish`（只读） | `ship` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only。已声明的 ship 类别 bbox 与 color 需求对全部 15 个候选（o006–o020）均有来源明确的证据，missing_evidence 为空；第三轮对 o006 复核 visible_condition/shape 因超出声明需求未执行，但不影响已声明属性的完整性，交由下游做中心距离与选择。 |

## C16

**原题**　Mark the ship with an approximately rectangular hull and relatively flat front and rear ends.

**中文**　标出船身近似矩形、前后两端较平直的船。

<a href="C16/15347.jpg"><img src="C16/15347.jpg" alt="C16 原图" width="33%"></a> <a href="action_views/C16.png"><img src="action_views/C16.png" alt="C16 动作结果" width="65%"></a>

- **[参考答案](C16/reference.json)**　`[391, 258, 462, 285]`。
- **[实际结果（证据不足）](C16/extraction_results.json)**　已[构图](C16/graph.json)，保留 2 个港口、15 艘船舶、2 辆车辆。外观记录为 03 号 shape=oval，04 号 shape=irregular，05 号 shape=irregular，06 号 shape=oval，07 号 shape=irregular，08 号 shape=oval，09 号 shape=irregular，10 号 shape=irregular，11 号 shape=irregular，12 号 shape=rectangular 等。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、shape。仅凭本轮对象字段无法确认近矩形船身及首尾是否平直。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C16/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C16_r1.png) | `hbb_detect` | `ship` → `bbox`, `shape` | 全图检测返回 2 个港口、2 辆车辆、15 艘船舶。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C16/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C16.png) | `perceive`（属性） | `ship` → `bbox`, `shape` | 对 15 个对象查询 shape。成功 15 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C16/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C16/upstream/round_03/audit.json) | `finish` | `ship` → `bbox`, `shape` | 规划器确认已声明的需求齐全，结束取证。 HBB 已给出全部 15 个船舶候选框，且每个候选均已由自身视觉取证取得可见形状（含 rectangular/oval/irregular），题目所需的 bbox 与 shape 属性均有来源明确的证据，无明显漏检。 |

## C17

**原题**　Mark the trucks in the upper-right image quadrant with a clearly separate cab and a long white rectangular cargo compartment.

**中文**　标出图像右上象限内驾驶室明显独立且带有白色长方形货厢的卡车。

<a href="C17/14511.jpg"><img src="C17/14511.jpg" alt="C17 原图" width="33%"></a> <a href="action_views/C17.png"><img src="action_views/C17.png" alt="C17 动作结果" width="65%"></a>

- **[参考答案](C17/reference.json)**　`[638, 132, 706, 149]`、`[639, 165, 694, 182]`。
- **[实际结果（证据不足）](C17/extraction_results.json)**　已[构图](C17/graph.json)，保留 1 架飞机、1 艘船舶、3 辆车辆。外观记录为 03 号 color=white, shape=rectangular，04 号 color=white, shape=rectangular，05 号 color=black and white, shape=rectangular。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color、shape。仅凭本轮对象字段无法确认卡车独立驾驶室和白色长方形货厢。当前车辆类别合并为 vehicle，不能单凭车辆框确认车型。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C17/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C17/upstream/round_01/zoom.png) | `zoom_in` | `vehicle` → `bbox`, `color`, `shape` | 放大原图区域 `[400, 0, 800, 400]`，得到 1024 × 1024 像素视图。 |
| [第 2 轮](action_views/C17_r2.png) | `hbb_detect` | `vehicle` → `bbox`, `color`, `shape` | 局部检测映射到原图后返回 1 架飞机、3 辆车辆、1 艘船舶。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C17/upstream/round_02/observation.json) |
| [第 3 轮](action_views/C17.png) | `perceive`（属性） | `vehicle` → `bbox`, `color`, `shape` | 对 3 个对象查询 color、shape。成功 3 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C17/upstream/round_03/perception/) |
| [第 4 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C17/upstream/round_04/audit.json) | `finish` | `vehicle` → `bbox`, `color`, `shape` | 规划器确认已声明的需求齐全，结束取证。 右上象限切片内全部 vehicle 候选 o003、o004、o005 均已具备 bbox、color、shape 证据，可支持下游按白色长方形货厢与分离驾驶室结构筛选；该象限未见明显漏检车辆，证据齐全。 |

## C18

**原题**　How many storage tanks have predominantly dark gray tops without a large light-colored area?

**中文**　有多少个储罐的顶部以深灰色为主，且没有大块浅色区域？

<a href="C18/19783.jpg"><img src="C18/19783.jpg" alt="C18 原图" width="33%"></a> <a href="action_views/C18.png"><img src="action_views/C18.png" alt="C18 动作结果" width="65%"></a>

- **[参考答案](C18/reference.json)**　3。
- **[实际结果（证据不足）](C18/extraction_results.json)**　已[构图](C18/graph.json)，保留 6 个储罐、3 辆车辆。外观记录为 01 号 color=dark gray，02 号 color=white，03 号 color=white，04 号 color=dark grey，05 号 color=dark grey，06 号 color=dark grey。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认深灰色罐顶及大块浅色区域是否存在。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C18/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C18_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `color` | 全图检测返回 6 个储罐、3 辆车辆。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C18/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C18.png) | `perceive`（属性） | `storagetank` → `bbox`, `color` | 对 6 个对象查询 color。成功 6 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C18/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C18/upstream/round_03/audit.json) | `finish` | `storagetank` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 全图 5 处储罐位置均已有候选覆盖（o004/o005 为同一罐的重复框，保留原样），每个候选的顶面 color 均已由 VLM 取证，无缺失属性 |

## C19

**原题**　How many airplanes have their noses pointing approximately toward the top of the image?

**中文**　有多少架飞机的机头大致朝向图像上方？

<a href="C19/21589.jpg"><img src="C19/21589.jpg" alt="C19 原图" width="33%"></a> <a href="action_views/C19.png"><img src="action_views/C19.png" alt="C19 动作结果" width="65%"></a>

- **[参考答案](C19/reference.json)**　3。
- **[实际结果（证据不足）](C19/extraction_results.json)**　已[构图](C19/graph.json)，保留 4 架飞机。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认飞机机头是否朝上。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C19/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C19.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg` | 全图检测返回 4 架飞机。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C19/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C19/upstream/round_02/audit.json) | `finish` | `airplane` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中四架大型飞机均已被 OBB 覆盖，bbox 与 axis_orientation_deg 全部 available 且 axis_status=valid；画面下部为草地与跑道，无其他明显飞机候选。注意 OBB 长轴为无向，机头朝向需由下游结合原图判读。 |

## C20

**原题**　Mark the airplanes whose noses point approximately toward the left of the image.

**中文**　标出机头大致朝向图像左侧的飞机。

<a href="C20/14511.jpg"><img src="C20/14511.jpg" alt="C20 原图" width="33%"></a> <a href="action_views/C20.png"><img src="action_views/C20.png" alt="C20 动作结果" width="65%"></a>

- **[参考答案](C20/reference.json)**　`[555, 318, 641, 413]`、`[551, 437, 644, 539]`。
- **[实际结果（证据不足）](C20/extraction_results.json)**　已[构图](C20/graph.json)，保留 5 架飞机。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认飞机机头是否朝左。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C20/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C20.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg` | 全图检测返回 5 架飞机。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C20/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C20/upstream/round_02/audit.json) | `finish` | `airplane` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 五架飞机候选均已由 OBB 取得 bbox 与有效长轴方向（axis_status=valid），覆盖图中全部可见飞机；题目所需的方向证据已具备，无向轴向的语义解释交由下游处理。 |

## C21

**原题**　Which ship has its bow pointing approximately toward the right of the image?

**中文**　哪艘船的船头大致朝向图像右侧？

<a href="C21/12169.jpg"><img src="C21/12169.jpg" alt="C21 原图" width="33%"></a> <a href="action_views/C21.png"><img src="action_views/C21.png" alt="C21 动作结果" width="65%"></a>

- **[参考答案](C21/reference.json)**　`[314, 303, 527, 378]`。
- **[实际结果（证据不足）](C21/extraction_results.json)**　已[构图](C21/graph.json)，保留 4 艘船舶。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认船头是否朝右。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C21/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C21.png) | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg` | 全图检测返回 4 艘船舶。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C21/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_10/run_001/samples/dior-spatial-C21/upstream/round_02/audit.json) | `finish` | `ship` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 已检出全部 4 艘船舶候选，均具备 bbox 与有效 OBB 长轴方向；现有工具与自身属性模式均不提供有向船头/船尾，声明需求的几何证据已完整采集 |

## C22

**原题**　How many ships have bows pointing predominantly horizontally toward the right of the image?

**中文**　有多少艘船的船头大致水平朝右？

<a href="C22/12129.jpg"><img src="C22/12129.jpg" alt="C22 原图" width="33%"></a> <a href="action_views/C22.png"><img src="action_views/C22.png" alt="C22 动作结果" width="65%"></a>

- **[参考答案](C22/reference.json)**　2。
- **[实际结果（证据不足）](C22/extraction_results.json)**　已[构图](C22/graph.json)，保留 5 艘船舶。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认船头是否水平朝右。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C22/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C22.png) | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg` | 全图检测返回 5 艘船舶。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C22/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C22/upstream/round_02/audit.json) | `finish` | `ship` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 全部 5 个 ship 候选均已取得 bbox 与有效 OBB 长轴方向（axis_status=valid），声明的必要属性齐全；OBB 为无向长轴，船艏指向需由下游结合原图判读，上游不再追加无法由工具交付的方向证据。 |

## C23

**原题**　How many trucks have their cabs pointing toward the lower right of the image?

**中文**　有多少辆卡车的驾驶室朝向右下方？

<a href="C23/18655.jpg"><img src="C23/18655.jpg" alt="C23 原图" width="33%"></a> <a href="action_views/C23.png"><img src="action_views/C23.png" alt="C23 动作结果" width="65%"></a>

- **[参考答案](C23/reference.json)**　2。
- **[实际结果（证据不足）](C23/extraction_results.json)**　已[构图](C23/graph.json)，保留 4 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认卡车类别及驾驶室的有向朝向。无向长轴无法区分首尾。当前车辆类别合并为 vehicle，不能单凭车辆框确认车型。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C23/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C23.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg` | 全图检测返回 4 辆车辆。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C23/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C23/upstream/round_02/audit.json) | `finish` | `vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 OBB 已给出全部 vehicle 候选（o001/o003/o004 为三辆高置信卡车，o002 为低置信大框）及其 bbox 与无向长轴角，声明属性均有来源明确的证据；可用工具不提供车头/车尾有向信息，交由下游按轴向解释。 |

## C24

**原题**　Which ship has a bow pointing in the opposite direction to the other two ships?

**中文**　哪艘船的船头朝向与另外两艘船相反？

<a href="C24/18351.jpg"><img src="C24/18351.jpg" alt="C24 原图" width="33%"></a> <a href="action_views/C24.png"><img src="action_views/C24.png" alt="C24 动作结果" width="65%"></a>

- **[参考答案](C24/reference.json)**　`[344, 490, 432, 565]`。
- **[实际结果（证据不足）](C24/extraction_results.json)**　已[构图](C24/graph.json)，保留 3 艘船舶。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认船头方向能否区分正反。无向长轴无法区分首尾。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C24/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C24.png) | `obb_detect` | `ship` → `bbox`, `axis_orientation_deg` | 全图检测返回 3 艘船舶。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C24/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C24/upstream/round_02/audit.json) | `finish` | `ship` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 三艘船候选均已由 OBB 取得有效长轴方向与 bbox，声明的必要属性齐全；船头朝向为有向量，OBB 仅提供无向长轴，已按工具能力交付全部候选的轴向事实供下游解释。 |

## C28

**原题**　Mark the vehicles whose OBB long axes form an angle of at least 80 degrees with the bridge long axis.

**中文**　标出旋转框长轴与桥梁长轴夹角至少为 80° 的车辆。

<a href="C28/18351.jpg"><img src="C28/18351.jpg" alt="C28 原图" width="33%"></a> <a href="action_views/C28.png"><img src="action_views/C28.png" alt="C28 动作结果" width="65%"></a>

- **[参考答案](C28/reference.json)**　`[596, 731, 630, 785]`。
- **[实际结果（相符）](C28/extraction_results.json)**　已[构图](C28/graph.json)，保留 1 座桥梁、10 辆车辆。参照 01 号的长轴为 33.32°，符合方位与角度要求的候选为 09 号。复核选出 **09 号**。对应框 IoU 为 0.799。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C28/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C28_r1.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg`<br>`bridge` → `bbox`, `axis_orientation_deg` | 全图检测返回 1 座桥梁、10 辆车辆。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C28/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C28/upstream/round_02/zoom.png) | `zoom_in` | `bridge` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 放大原图区域 `[400, 432, 800, 800]`，得到 1024 × 942 像素视图。 |
| [第 3 轮](action_views/C28.png) | `obb_detect` | `bridge` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 局部检测映射到原图后返回 3 辆车辆。本次阈值为 0.25。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C28/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C28/upstream/round_04/audit.json) | `finish` | `bridge` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 桥梁与全部车辆候选均已取得有效OBB轴向（axis_status=valid），所需属性齐全，无未满足的证据需求 |

## C29

**原题**　What is the undirected angle between the OBB long axes of the topmost truck and the overpass? Use the 0–90 degree angle and round to two decimal places.

**中文**　最上方卡车与立交桥的旋转框长轴无向夹角是多少？取 0° 至 90° 的夹角，保留两位小数。

<a href="C29/18655.jpg"><img src="C29/18655.jpg" alt="C29 原图" width="33%"></a> <a href="action_views/C29.png"><img src="action_views/C29.png" alt="C29 动作结果" width="65%"></a>

- **[参考答案](C29/reference.json)**　85.99°。
- **[实际结果（证据不足）](C29/extraction_results.json)**　已[构图](C29/graph.json)，保留 1 个立交桥、3 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 axis_orientation_deg、bbox。仅凭本轮对象字段无法确认卡车子类及其与立交桥的旋转框长轴。当前车辆类别合并为 vehicle，不能单凭车辆框确认车型。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C29/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C29.png) | `obb_detect` | `vehicle` → `bbox`, `axis_orientation_deg`<br>`overpass` → `bbox`, `axis_orientation_deg` | 全图检测返回 3 辆车辆、1 个立交桥。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C29/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C29/upstream/round_02/audit.json) | `finish` | `overpass` → `axis_orientation_deg`, `bbox`<br>`vehicle` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 OBB 已给出 overpass 与全部三个车辆候选的无向长轴角度与有效轴向，画面中可见的三辆卡车均已覆盖，无明显漏检，所需属性来源明确 |

## C30

**原题**　How many airplanes have OBB long axes within 10 degrees of horizontal?

**中文**　有多少架飞机的旋转框长轴与水平方向的夹角不超过 10°？

<a href="C30/21589.jpg"><img src="C30/21589.jpg" alt="C30 原图" width="33%"></a> <a href="action_views/C30.png"><img src="action_views/C30.png" alt="C30 动作结果" width="65%"></a>

- **[参考答案](C30/reference.json)**　3。
- **[实际结果（相符）](C30/extraction_results.json)**　已[构图](C30/graph.json)，保留 4 架飞机。按偏离水平不超过 10° 筛选，符合条件的候选为 01、03、04 号。复核结果为 **3**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C30/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C30.png) | `obb_detect` | `airplane` → `bbox`, `axis_orientation_deg` | 全图检测返回 4 架飞机。本次阈值为 0.3。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C30/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C30/upstream/round_02/audit.json) | `finish` | `airplane` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 图中四架飞机均已由 obb_detect 取得有效 OBB 与 axis_orientation_deg（axis_status=valid，来源 obs_01），画面无其他飞机候选，所需属性齐全 |

## C31

**原题**　What is the greatest center-to-center distance between any two wind turbines in the image, in pixels? Round to two decimal places.

**中文**　图中任意两台风机的最大中心距离是多少像素？保留两位小数。

<a href="C31/12758.jpg"><img src="C31/12758.jpg" alt="C31 原图" width="33%"></a> <a href="action_views/C31.png"><img src="action_views/C31.png" alt="C31 动作结果" width="65%"></a>

- **[参考答案](C31/reference.json)**　786.55 像素。
- **[实际结果（不相符）](C31/extraction_results.json)**　已[构图](C31/graph.json)，保留 6 台风机。共比较 15 对中心，01、05 号 相距 784.30 像素。复核结果为 **784.30 像素**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，最远端点的定位框中点给出的实测距离偏离参考值。与参考值相比，结果少 2.25。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C31/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C31_r1.png) | `hbb_detect` | `windmill` → `bbox` | 全图检测返回 5 台风机。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C31/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C31/upstream/round_02/zoom.png) | `zoom_in` | `windmill` → `bbox` | 放大原图区域 `[400, 300, 800, 800]`，得到 819 × 1024 像素视图。 |
| [第 3 轮](action_views/C31.png) | `hbb_detect` | `windmill` → `bbox` | 局部检测映射到原图后返回 1 台风机。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C31/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C31/upstream/round_04/audit.json) | `finish` | `windmill` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 与右下切片低置信 HBB 已覆盖全部可见风力发电机候选（o001–o006，含同一机组的重复检出），均具备 bbox 与 center；复查原图四角与其余区域无明显漏检，中心距可由下游计算 |

## C32

**原题**　Mark the two vehicles with the shortest center-to-center distance in the image.

**中文**　标出图中中心距离最短的两辆车。

<a href="C32/12091.jpg"><img src="C32/12091.jpg" alt="C32 原图" width="33%"></a> <a href="action_views/C32.png"><img src="action_views/C32.png" alt="C32 动作结果" width="65%"></a>

- **[参考答案](C32/reference.json)**　`[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[实际结果（相符）](C32/extraction_results.json)**　已[构图](C32/graph.json)，保留 1 个篮球场、6 个网球场、3 辆车辆。共比较 3 对中心，08、09 号 相距 319.69 像素。复核选出 **08、09 号**。对应框 IoU 为 0.923、0.885。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C32_r1.png) | `hbb_detect` | `vehicle` → `bbox` | 全图检测返回 1 个篮球场、3 辆车辆、6 个网球场。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/round_02/zoom.png) | `zoom_in` | `vehicle` → `bbox` | 放大原图区域 `[0, 552, 800, 800]`，得到 1024 × 317 像素视图。 |
| [第 3 轮](action_views/C32.png) | `hbb_detect` | `vehicle` → `bbox` | 局部检测映射到原图后返回 2 辆车辆。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/round_04/zoom.png) | `zoom_in` | `vehicle` → `bbox` | 放大原图区域 `[360, 560, 660, 700]`，得到 1024 × 478 像素视图。 |
| [第 5 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C32/upstream/round_05/audit.json) | `finish` | `vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 题目仅需车辆中心间距，已声明的 vehicle+bbox 需求对全部候选 o008/o009/o010 均有 hbb_detect 来源的 bbox 与 center，missing_evidence 为空；剩余预算下无合法的补检动作（vehicle 类别已有候选，不可借 detect 重选），故结束取证。 |

## C33

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, how many tennis court centers are within 210 meters (inclusive) of the orange-red basketball court center?

**中文**　假设地面采样距离为 0.5 米/像素，有多少个网球场的中心距橙红色篮球场中心不超过 210 米？

<a href="C33/14515.jpg"><img src="C33/14515.jpg" alt="C33 原图" width="33%"></a> <a href="action_views/C33.png"><img src="action_views/C33.png" alt="C33 动作结果" width="65%"></a>

- **[参考答案](C33/reference.json)**　3。
- **[实际结果（证据不足）](C33/extraction_results.json)**　已[构图](C33/graph.json)，保留 1 个篮球场、7 个网球场、3 辆车辆。外观记录为 01 号 color=red。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color。仅凭本轮对象字段无法确认橙红色篮球场的场地配色。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C33/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C33_r1.png) | `hbb_detect` | `basketballcourt` → `bbox`, `color`<br>`tenniscourt` → `bbox` | 全图检测返回 3 辆车辆、7 个网球场、1 个篮球场。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C33/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C33.png) | `perceive`（属性） | `basketballcourt` → `bbox`, `color`<br>`tenniscourt` → `bbox` | 对 1 个对象查询 color。成功 1 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C33/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C33/upstream/round_03/audit.json) | `finish` | `basketballcourt` → `bbox`, `color`<br>`tenniscourt` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 橙红色篮球场(o001)已具备bbox与color=red，7个网球场候选(o002-o008)与画面上下两组场地数量一致且均有bbox/center，所需位置与颜色证据齐全，可交由下游计算距离。 |

## C34

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, what is the center-to-center distance in meters between the smallest storage tank by area and its nearest vehicle? Round to two decimal places.

**中文**　假设地面采样距离为 0.5 米/像素，面积最小的储罐与离它最近的车辆中心相距多少米？保留两位小数。

<a href="C34/19963.jpg"><img src="C34/19963.jpg" alt="C34 原图" width="33%"></a> <a href="action_views/C34.png"><img src="action_views/C34.png" alt="C34 动作结果" width="65%"></a>

- **[参考答案](C34/reference.json)**　88.23 米。
- **[实际结果（不相符）](C34/extraction_results.json)**　已[构图](C34/graph.json)，保留 6 个储罐、5 辆车辆。掩码面积从大到小为 06 号 41,874、05 号 8,904、02 号 8,857、01 号 2,998、03 号 379、04 号 359 平方像素。取 04、11 号 的框中心，像素距离为 127.846。复核结果为 **63.92 米**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，掩码选出的对象及其定位框决定了测距端点。本轮两个中心的实测距离与参考不同。与参考值相比，结果少 24.31。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C34/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C34_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `area_px2`<br>`vehicle` → `bbox` | 全图检测返回 6 个储罐、5 辆车辆。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C34/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C34.png) | `segment_objects` | `storagetank` → `area_px2`, `bbox`<br>`vehicle` → `bbox` | 按已检测的水平框分割，返回 6 份实例结果。 [观测](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C34/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_11/run_001/samples/dior-spatial-C34/upstream/round_03/audit.json) | `finish` | `storagetank` → `area_px2`, `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 6 个储油罐候选均有 SAM3 实测 mask 与 area_px2，5 个车辆候选均有 HBB bbox 与 center，题目所需的面积比较与中心距离证据齐备，无明显缺失 |

## C35

**原题**　How many more storage tanks than baseball fields are there in the image?

**中文**　图中的储罐比棒球场多多少个？

<a href="C35/12938.jpg"><img src="C35/12938.jpg" alt="C35 原图" width="33%"></a> <a href="action_views/C35.png"><img src="action_views/C35.png" alt="C35 动作结果" width="65%"></a>

- **[参考答案](C35/reference.json)**　10。
- **[实际结果（不相符）](C35/extraction_results.json)**　已[构图](C35/graph.json)，保留 3 个棒球场、14 个储罐。保留 14 个储罐候选和 3 个棒球场候选。复核结果为 **11**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，检测得到的类别数量与题库不一致，原始候选均计入。与参考值相比，结果多 1.00。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C35/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C35_r1.png) | `hbb_detect` | `storagetank` → `bbox`<br>`baseballfield` → `bbox` | 全图检测返回 13 个储罐、3 个棒球场。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C35/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C35/upstream/round_02/zoom.png) | `zoom_in` | `baseballfield` → `bbox`<br>`storagetank` → `bbox` | 放大原图区域 `[192, 16, 560, 488]`，得到 798 × 1024 像素视图。 |
| [第 3 轮](action_views/C35.png) | `hbb_detect` | `baseballfield` → `bbox`<br>`storagetank` → `bbox` | 局部检测映射到原图后返回 13 个储罐。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C35/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C35/upstream/round_04/audit.json) | `finish` | `baseballfield` → `bbox`<br>`storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 两类候选均已取得 bbox：storagetank 14 个（含放大切片复查）、baseballfield 3 个，覆盖全图与放大区域，无其他明显漏检，预算已用尽 |

## C36

**原题**　Divide the image into four quadrants at (400, 400). Which quadrant contains the most vehicle HBB centers?

**中文**　以（400，400）为分界点把图像分成四个象限。哪个象限内的车辆水平框中心最多？

<a href="C36/14511.jpg"><img src="C36/14511.jpg" alt="C36 原图" width="33%"></a> <a href="action_views/C36.png"><img src="action_views/C36.png" alt="C36 动作结果" width="65%"></a>

- **[参考答案](C36/reference.json)**　左下。
- **[实际结果（未构图）](C36/extraction_results.partial.json)**　未构图。没有形成可用的对象记录。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 1 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence第 2 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence第 3 轮决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence 取证机会用完后，规划器在只读结束判断中明确指出，预算已耗尽（used=3, remaining=0, read_only=true），不能发起第四次取证。三轮 HBB 全词表调用均因程序校验要求实际 mask 证据而被拒绝，extraction_results.objects 为空，未取得任何 vehicle 候选的 bbox/center，无法支撑以 (400,400) 划分象限后的车辆中心计数；证据不足，按合法失败终止并保留部分证据。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C36/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C36/upstream/round_01/audit.json) | `hbb_detect`（未通过） | `vehicle` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C36/upstream/round_02/audit.json) | `hbb_detect`（未通过） | `vehicle` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 3 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C36/upstream/round_03/audit.json) | `hbb_detect`（未通过） | `vehicle` → `bbox` | 决策校验未通过，未能按请求取得新证据。ValueError: An explicitly requested mask/area calculation requires actual mask evidence |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C36/upstream/round_04/audit.json) | `finish`（只读） | 空列表 | 规划器报告证据仍不足，保留部分结果。 预算已耗尽（used=3, remaining=0, read_only=true），不能发起第四次取证。三轮 HBB 全词表调用均因程序校验要求实际 mask 证据而被拒绝，extraction_results.objects 为空，未取得任何 vehicle 候选的 bbox/center，无法支撑以 (400,400) 划分象限后的车辆中心计数；证据不足，按合法失败终止并保留部分证据。 |

## C37

**原题**　Using the vertical image midline, what percentage of all vehicle centers lie in the right half?

**中文**　以图像竖直中线为界，右半部分的车辆中心占全部车辆中心的百分之几？

<a href="C37/19963.jpg"><img src="C37/19963.jpg" alt="C37 原图" width="33%"></a> <a href="action_views/C37.png"><img src="action_views/C37.png" alt="C37 动作结果" width="65%"></a>

- **[参考答案](C37/reference.json)**　80.00%。
- **[实际结果（相符）](C37/extraction_results.json)**　已[构图](C37/graph.json)，保留 6 个储罐、5 辆车辆。右半区有 4 个车辆中心，全部车辆候选共 5 个。复核结果为 **80.00%**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C37/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C37_r1.png) | `hbb_detect` | `vehicle` → `bbox` | 全图检测返回 6 个储罐、5 辆车辆。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C37/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C37/upstream/round_02/zoom.png) | `zoom_in` | `vehicle` → `bbox` | 放大原图区域 `[112, 400, 560, 752]`，得到 1024 × 805 像素视图。 |
| [第 3 轮](action_views/C37.png) | `hbb_detect` | `vehicle` → `bbox` | 局部检测映射到原图后返回 3 个储罐、4 辆车辆。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C37/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C37/upstream/round_04/audit.json) | `finish` | `vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 全图 HBB 已取得全部 vehicle 候选及 bbox/center，切片复查覆盖左下停车场与储罐周边未见新增漏检；题目只需中心相对竖直中线的分布，所需属性均有来源明确的证据。 |

## C38

**原题**　What percentage of all vehicles are on the bridge? Count a vehicle if its HBB center lies inside the bridge mask and at least 50% of its mask lies inside the bridge mask. Round to two decimal places.

**中文**　桥上车辆占全部车辆的百分之几？车辆水平框中心须位于桥梁掩码内，且至少 50% 的车辆掩码落在桥梁掩码内。保留两位小数。

<a href="C38/18351.jpg"><img src="C38/18351.jpg" alt="C38 原图" width="33%"></a> <a href="action_views/C38.png"><img src="action_views/C38.png" alt="C38 动作结果" width="65%"></a>

- **[参考答案](C38/reference.json)**　42.86%。
- **[实际结果（不相符）](C38/extraction_results.json)**　已[构图](C38/graph.json)，保留 1 座桥梁、2 个港口、3 艘船舶、11 辆车辆。以 01 号的真实掩码核对 11 个车辆候选，符合条件的有 0 个（无）。复核结果为 **0.00%**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，按定位框与区域掩码核算的车辆归属和参考不同。与参考值相比，结果少 42.86。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C38/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C38_r1.png) | `hbb_detect` | `vehicle` → `bbox`, `center`, `mask`<br>`bridge` → `bbox`, `mask` | 全图检测返回 3 艘船舶、7 辆车辆、1 座桥梁、2 个港口。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C38/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C38.png) | `segment_objects` | `bridge` → `bbox`, `mask`<br>`vehicle` → `bbox`, `center`, `mask` | 按已检测的水平框分割，返回 12 份实例结果。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C38/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C38/upstream/round_03/audit.json) | `finish` | `bridge` → `bbox`, `mask`<br>`vehicle` → `bbox`, `center`, `mask` | 规划器确认已声明的需求齐全，结束取证。 桥面 o001 已有 SAM3 掩膜，全部 vehicle 候选（o007–o017）均已取得 bbox、center 与掩膜，HBB 以低置信度 0.15 全词表扫描，未见明显漏检车辆，所需证据齐备。 |

## C40

**原题**　By how many square pixels is the instance-mask area of the lower-left baseball field larger than that of the rightmost baseball field?

**中文**　左下方棒球场的实例掩码面积比最右侧棒球场大多少平方像素？

<a href="C40/12938.jpg"><img src="C40/12938.jpg" alt="C40 原图" width="33%"></a> <a href="action_views/C40.png"><img src="action_views/C40.png" alt="C40 动作结果" width="65%"></a>

- **[参考答案](C40/reference.json)**　8309 平方像素。
- **[实际结果（不相符）](C40/extraction_results.json)**　已[构图](C40/graph.json)，保留 3 个棒球场、13 个储罐。掩码面积从大到小为 01 号 18,226、03 号 10,710、02 号 10,618 平方像素。复核结果为 **7516 平方像素**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，两处球场的分割面积差与参考掩码不一致。与参考值相比，结果少 793.00。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C40/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C40_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `mask`, `area_px2` | 全图检测返回 13 个储罐、3 个棒球场。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C40/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C40.png) | `segment_objects` | `baseballfield` → `area_px2`, `bbox`, `mask` | 按已检测的水平框分割，返回 3 份实例结果。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C40/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C40/upstream/round_03/audit.json) | `finish` | `baseballfield` → `area_px2`, `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 全图可见三块棒球场，HBB 已检出 o001(左下)、o002(中下)、o003(最右) 三个候选，SAM3 已为全部候选绑定真实框并给出 mask 与 area_px2，missing_evidence 为空，所需属性均有来源明确的证据；剩余预算不足以在放大视图上再完成检测与分割，故结束取证。 |

## C41

**原题**　What is the intersection area of the overpass instance mask and the road-region mask in the image plane, in square pixels?

**中文**　在图像平面上，立交桥实例掩码与道路区域掩码相交的面积为多少平方像素？

<a href="C41/18655.jpg"><img src="C41/18655.jpg" alt="C41 原图" width="33%"></a> <a href="action_views/C41.png"><img src="action_views/C41.png" alt="C41 动作结果" width="65%"></a>

- **[参考答案](C41/reference.json)**　61647 平方像素。
- **[实际结果（未构图）](C41/extraction_results.partial.json)**　未构图，部分结果中有 1 个立交桥、4 辆车辆。上游未能确认取证完成。未进入下游。

**错误原因概述**

取证机会用完后，规划器在只读结束判断中明确指出，预算已用尽且只读。overpass 已有 o001 的实测 mask 与 area_px2，但 road 不在 HBB 固定词表、自身 detect 未返回任何候选框，无法绑定 SAM3 取得道路区域掩膜与面积，缺少 road 的 mask/area_px2 证据，无法支撑两掩膜交叠面积的实测计算。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C41/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C41_r1.png) | `hbb_detect` | `overpass` → `bbox`, `mask`, `area_px2`<br>`road` → `bbox`, `mask`, `area_px2` | 全图检测返回 1 个立交桥、4 辆车辆。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C41/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C41_r2.png) | `perceive`（补检） | `overpass` → `bbox`, `mask`, `area_px2`<br>`road` → `bbox`, `mask`, `area_px2` | 视觉补检 道路。 [视觉记录](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C41/upstream/round_02/perception/) |
| [第 3 轮](action_views/C41.png) | `segment_objects` | `overpass` → `bbox`, `mask`, `area_px2`<br>`road` → `bbox`, `mask`, `area_px2` | 按已检测的水平框分割，返回 1 份实例结果。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C41/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C41/upstream/round_04/audit.json) | `finish`（只读） | `overpass` → `area_px2`, `bbox`, `mask`<br>`road` → `area_px2`, `bbox`, `mask` | 规划器报告证据仍不足，保留部分结果。 预算已用尽且只读。overpass 已有 o001 的实测 mask 与 area_px2，但 road 不在 HBB 固定词表、自身 detect 未返回任何候选框，无法绑定 SAM3 取得道路区域掩膜与面积，缺少 road 的 mask/area_px2 证据，无法支撑两掩膜交叠面积的实测计算。 |

## C42

**原题**　What percentage of the baseball field instance mask is covered by brown bare soil?

**中文**　棕色裸土覆盖了棒球场实例掩码面积的百分之几？

<a href="C42/23259.jpg"><img src="C42/23259.jpg" alt="C42 原图" width="33%"></a> <a href="action_views/C42.png"><img src="action_views/C42.png" alt="C42 动作结果" width="65%"></a>

- **[参考答案](C42/reference.json)**　66.84%。
- **[实际结果（证据不足）](C42/extraction_results.json)**　已[构图](C42/graph.json)，保留 1 个棒球场、9 个网球场。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、mask。仅凭本轮对象字段无法确认球场内棕色裸土子区域的独立掩码。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C42/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C42_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `mask` | 全图检测返回 9 个网球场、1 个棒球场。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C42/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C42.png) | `segment_objects` | `baseballfield` → `bbox`, `mask` | 按已检测的水平框分割，返回 1 份实例结果。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C42/upstream/round_02/observation.json) |
| [第 3 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C42/upstream/round_03/audit.json) | `finish` | `baseballfield` → `bbox`, `mask` | 规划器确认已声明的需求齐全，结束取证。 图中仅一处棒球场实例 o001，已由 HBB 检出并经 SAM3 绑定真实框取得实例 mask 与实测面积，题目所需的 mask 证据来源明确，比例计算交由下游。 |

## C43

**原题**　In the horizontal row of ordinary white-lined parking spaces immediately below the upper-left courts, how many spaces are occupied and how many are vacant? Exclude open areas at either end that are not bounded by a complete pair of separator lines.

**中文**　左上方球场正下方的横排普通白线车位中，已占用和空闲的车位各有多少个？不计两端缺少成对分隔线的空地。

<a href="C43/12091.jpg"><img src="C43/12091.jpg" alt="C43 原图" width="33%"></a> <a href="action_views/C43.png"><img src="action_views/C43.png" alt="C43 动作结果" width="65%"></a>

- **[参考答案](C43/reference.json)**　已占用 1，空闲 10。
- **[实际结果（未构图）](C43/extraction_results.partial.json)**　未构图。没有形成可用的对象记录。上游未能确认取证完成。未进入下游。

**错误原因概述**

第 1 轮决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category第 2 轮决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category第 3 轮决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category 取证机会用完后，规划器在只读结束判断中明确指出，预算已用尽（used=3, remaining=0, read_only=true），无法再取证。当前 extraction_results 无任何对象：既没有左上球场下方那一排划线车位的候选（parking space 不在 HBB 词表，前两次自身 detect 调用均因 host 占用校验失败未产出有效观测），也没有任何车位或车辆的 bbox 与 visible_condition，因此无法逐位判定占用/空置，证据不足，按失败终止并原样保留 requirements。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C43/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C43/upstream/round_01/audit.json) | `zoom_in`（未通过） | `parking_space` → `bbox`, `visible_condition` | 决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C43/upstream/round_02/audit.json) | `perceive`（补检）（未通过） | `parking_space` → `bbox`, `visible_condition` | 决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category |
| [第 3 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C43/upstream/round_03/audit.json) | `perceive`（补检）（未通过） | `parking space` → `bbox`, `visible_condition` | 决策校验未通过，未能按请求取得新证据。ValueError: Host occupancy requires bbox and visible_condition for every requested court/pool host category |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C43/upstream/round_04/audit.json) | `finish`（只读） | 空列表 | 规划器报告证据仍不足，保留部分结果。 预算已用尽（used=3, remaining=0, read_only=true），无法再取证。当前 extraction_results 无任何对象：既没有左上球场下方那一排划线车位的候选（parking space 不在 HBB 词表，前两次自身 detect 调用均因 host 占用校验失败未产出有效观测），也没有任何车位或车辆的 bbox 与 visible_condition，因此无法逐位判定占用/空置，证据不足，按失败终止并原样保留 requirements。 |

## C44

**原题**　How many motor-vehicle lanes are there on each side of the bridge, and how many in total?

**中文**　桥梁两侧各有几条机动车道？合计几条？

<a href="C44/18351.jpg"><img src="C44/18351.jpg" alt="C44 原图" width="33%"></a> <a href="action_views/C44.png"><img src="action_views/C44.png" alt="C44 动作结果" width="65%"></a>

- **[参考答案](C44/reference.json)**　东北侧 2，西南侧 2，合计 4。
- **[实际结果（证据不足）](C44/extraction_results.json)**　已[构图](C44/graph.json)，保留 1 座桥梁、1 个港口、3 艘船舶、7 辆车辆。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox。仅凭本轮对象字段无法确认两侧机动车道的逐条定位和归属。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C44/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C44_r1.png) | `hbb_detect` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 全图检测返回 3 艘船舶、7 辆车辆、1 座桥梁、1 个港口。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C44/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C44/upstream/round_02/zoom.png) | `zoom_in` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 放大原图区域 `[74, 46, 716, 615]`，得到 1024 × 908 像素视图。 |
| [第 3 轮](action_views/C44.png) | `hbb_detect` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 局部检测映射到原图后返回 1 艘船舶、3 辆车辆、1 座桥梁。本次阈值为 0.2。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C44/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C44/upstream/round_04/audit.json) | `finish` | `bridge` → `bbox`<br>`vehicle` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 桥体 o001 与桥上车辆候选 o006/o007/o008 的 bbox 均有明确来源，放大切片已提供桥面标线与车辆分布证据；工具不提供车道属性，所需对象事实已齐备 |

## C45

**原题**　How many storage tanks are there in the image, including recognizable tanks at the image edges?

**中文**　图中共有多少个储罐？包括图像边缘可辨认的储罐。

<a href="C45/19748.jpg"><img src="C45/19748.jpg" alt="C45 原图" width="33%"></a> <a href="action_views/C45.png"><img src="action_views/C45.png" alt="C45 动作结果" width="65%"></a>

- **[参考答案](C45/reference.json)**　14。
- **[实际结果（不相符）](C45/extraction_results.json)**　已[构图](C45/graph.json)，保留 16 个储罐。保留 16 个储罐候选。复核结果为 **16**。未进入下游。

**错误原因概述**

根据本轮定位和属性记录复核，第 4 轮规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 检测得到的类别数量与题库不一致，原始候选均计入。与参考值相比，结果多 2.00。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C45_r1.png) | `hbb_detect` | `storagetank` → `bbox` | 全图检测返回 15 个储罐。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/round_02/zoom.png) | `zoom_in` | `storagetank` → `bbox` | 放大原图区域 `[0, 624, 560, 800]`，得到 1024 × 322 像素视图。 |
| [第 3 轮](action_views/C45.png) | `hbb_detect` | `storagetank` → `bbox` | 局部检测映射到原图后返回 1 个储罐。本次阈值为 0.15。 [观测](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/round_03/observation.json) |
| [第 4 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/round_04/audit.json) | `perceive`（补检）（未通过） | `storagetank` → `bbox` | 规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。 |
| [第 5 轮](../batch_rem_20261219_001_12/run_001/samples/dior-spatial-C45/upstream/round_05/audit.json) | `finish`（只读） | `storagetank` → `bbox` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only，无法再取证；storagetank 的 bbox 需求已由全图与底部切片两次 HBB 提供 16 个带来源候选（含边缘被截断罐体），声明属性均有明确来源，故按现有证据结束，检测完整性由下游判断 |

## C46

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, is there an airplane center within 60 meters of the red vehicle center?

**中文**　假设地面采样距离为 0.5 米/像素，有没有飞机中心距红色车辆中心不超过 60 米？

<a href="C46/17390.jpg"><img src="C46/17390.jpg" alt="C46 原图" width="33%"></a> <a href="action_views/C46.png"><img src="action_views/C46.png" alt="C46 动作结果" width="65%"></a>

- **[参考答案](C46/reference.json)**　是。
- **[实际结果（相符）](C46/extraction_results.json)**　已[构图](C46/graph.json)，保留 4 架飞机、5 辆车辆。外观记录为 05 号 color=white，06 号 color=red，07 号 color=black，08 号 color=dark，09 号 color=black。以 06 号车为参照，选出 03 号，中心距 107.04 像素。复核结果为 **是**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C46/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C46_r1.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C46/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C46.png) | `perceive`（属性） | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C46/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C46/upstream/round_03/audit.json) | `finish` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 四架飞机候选均有 bbox/center，五个车辆候选均有 bbox/center 且颜色已取证（含红色车辆 o006），missing_evidence 为空，未见明显漏检 |

## C47

**原题**　In which direction is the center of the rightmost airplane relative to the red vehicle center?

**中文**　最右侧飞机的中心位于红色车辆中心的哪个方向？

<a href="C47/17390.jpg"><img src="C47/17390.jpg" alt="C47 原图" width="33%"></a> <a href="action_views/C47.png"><img src="action_views/C47.png" alt="C47 动作结果" width="65%"></a>

- **[参考答案](C47/reference.json)**　右下方。
- **[实际结果（相符）](C47/extraction_results.json)**　已[构图](C47/graph.json)，保留 4 架飞机、5 辆车辆。外观记录为 05 号 color=white，06 号 color=red，07 号 color=black，08 号 color=dark，09 号 color=black。以 06 号车为参照，选出 04 号，中心距 256.13 像素。复核结果为 **右下方**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C47/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C47_r1.png) | `hbb_detect` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 全图检测返回 5 辆车辆、4 架飞机。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C47/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C47.png) | `perceive`（属性） | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C47/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C47/upstream/round_03/audit.json) | `finish` | `airplane` → `bbox`<br>`vehicle` → `bbox`, `color` | 规划器确认已声明的需求齐全，结束取证。 4 个飞机候选均有 bbox/center，5 个车辆候选均有 bbox 与 color，红色车辆候选已明确，所需自身属性证据齐全 |

## C48

**原题**　In which direction is the center of the storage tank with the smallest instance-mask area relative to the center of the leftmost white-topped storage tank?

**中文**　实例掩码面积最小的储罐中心位于最左侧白色顶部储罐中心的哪个方向？

<a href="C48/12996.jpg"><img src="C48/12996.jpg" alt="C48 原图" width="33%"></a> <a href="action_views/C48.png"><img src="action_views/C48.png" alt="C48 动作结果" width="65%"></a>

- **[参考答案](C48/reference.json)**　右下方。
- **[实际结果（证据不足）](C48/extraction_results.json)**　已[构图](C48/graph.json)，保留 5 个储罐。外观记录为 01 号 color=white，02 号 color=white，03 号 color=white，04 号 color=reddish-brown，05 号 color=dark。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、color、mask。仅凭本轮对象字段无法确认白色罐顶与各实例的实测面积。物体主体颜色不能替代指定部位的标记。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C48/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C48_r1.png) | `hbb_detect` | `storagetank` → `bbox`, `mask`, `color` | 全图检测返回 5 个储罐。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C48/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C48_r2.png) | `segment_objects` | `storagetank` → `bbox`, `color`, `mask` | 按已检测的水平框分割，返回 5 份实例结果。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C48/upstream/round_02/observation.json) |
| [第 3 轮](action_views/C48.png) | `perceive`（属性） | `storagetank` → `bbox`, `color`, `mask` | 对 5 个对象查询 color。成功 5 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C48/upstream/round_03/perception/) |
| [第 4 轮](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C48/upstream/round_04/audit.json) | `finish`（只读） | `storagetank` → `bbox`, `color`, `mask` | 规划器确认已声明的需求齐全，结束取证。 预算已用尽且 read_only；五个储油罐候选均具备来源明确的 bbox、center、mask 与 area_px2，题目所需的顶面颜色也已批量取证，未见明显漏检，可交由下游做面积最小与最左白色顶参照的比较。 |

## C49

**原题**　Are the OBB long axes of the left horizontal tennis court in the upper row and the rightmost tennis court in the bottom row approximately perpendicular? Use a tolerance of 10 degrees from 90 degrees.

**中文**　上排靠左的水平网球场与最下排最右侧网球场的旋转框长轴是否近似垂直？与 90° 相差不超过 10° 即可。

<a href="C49/20496.jpg"><img src="C49/20496.jpg" alt="C49 原图" width="33%"></a> <a href="action_views/C49.png"><img src="action_views/C49.png" alt="C49 动作结果" width="65%"></a>

- **[参考答案](C49/reference.json)**　是。
- **[实际结果（相符）](C49/extraction_results.json)**　已[构图](C49/graph.json)，保留 18 个网球场。03、14 号 的无向夹角为 89.61°。复核结果为 **是**。未进入下游。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C49/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C49.png) | `obb_detect` | `tenniscourt` → `bbox`, `axis_orientation_deg` | 全图检测返回 18 个网球场。本次阈值为 0.2。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C49/upstream/round_01/observation.json) |
| [第 2 轮](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C49/upstream/round_02/audit.json) | `finish` | `tenniscourt` → `axis_orientation_deg`, `bbox` | 规划器确认已声明的需求齐全，结束取证。 OBB 已给出全部网球场候选的 bbox 与长轴方向：上排左侧横向球场 o006（axis 0.36°）与下排最右球场 o014（axis 89.87°）均有来源明确的轴向证据，高置信度检出，无缺失属性。 |

## C50

**原题**　Is the green infield of the baseball field closer to a square or a circle in shape?

**中文**　棒球场的绿色内场形状更接近正方形还是圆形？

<a href="C50/12011.jpg"><img src="C50/12011.jpg" alt="C50 原图" width="33%"></a> <a href="action_views/C50.png"><img src="action_views/C50.png" alt="C50 动作结果" width="65%"></a>

- **[参考答案](C50/reference.json)**　正方形。
- **[实际结果（证据不足）](C50/extraction_results.json)**　已[构图](C50/graph.json)，保留 4 个棒球场、1 个田径场、8 个网球场。外观记录为 01 号 shape=irregular，02 号 shape=irregular，03 号 shape=circular，04 号 shape=circular。未能据此唯一复核题目所需结果。未进入下游。

**错误原因概述**

规划器最终声明的属性为 bbox、shape。仅凭本轮对象字段无法确认绿色内场自身的形状。因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。

| 轮次 | 执行动作 | [requirements](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C50/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/C50_r1.png) | `hbb_detect` | `baseballfield` → `bbox`, `shape` | 全图检测返回 4 个棒球场、8 个网球场、1 个田径场。 [观测](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C50/upstream/round_01/observation.json) |
| [第 2 轮](action_views/C50.png) | `perceive`（属性） | `baseballfield` → `bbox`, `shape` | 对 4 个对象查询 shape。成功 4 个，失败 0 个。 [视觉记录](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C50/upstream/round_02/perception/) |
| [第 3 轮](../batch_rem_20261219_001_13/run_001/samples/dior-spatial-C50/upstream/round_03/audit.json) | `finish` | `baseballfield` → `bbox`, `shape` | 规划器确认已声明的需求齐全，结束取证。 四个 baseballfield 候选均已取得 bbox 与自身可见 shape 证据，missing_evidence 为空，无其他明显漏检，所需形状类别证据齐全 |
