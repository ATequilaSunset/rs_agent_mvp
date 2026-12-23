# DIOR 上游复盘｜SR10 桥梁平行关系复测

**1/1 题成功构图，但只定位到一座参考桥的部分桥面。** 两个候选的长轴夹角为 2.43°，落在 10° 的平行容差内。02 号框与两座参考桥均无重叠，无法用这对候选验证原题。本轮只运行上游，未进入下游。以下分类按本轮证据复核，不代表端到端答题准确率。

- **定位错误（1）**　[SR10 降低检测阈值后新增了一个候选，仍漏检另一座桥](#sr10)

**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。点击列名可查看原始决策记录。本题各轮所需属性相同，仅排列顺序有变化。第 2 轮的 `overpass` 只出现在工具参数中，未写入取证需求。

**看图说明**　左侧为原图，右侧为动作结果，点击可放大。黄色旋转框来自 OBB，虚线表示无向长轴，框号后标注长轴角。01 号对应对象 `o001`。点击轮次可查看单轮图。文末[对照图](action_views/SR10_review.png)中的青色框为题库参考旋转框，仅用于事后复核。

本题取自 2026-12-18 的 Qwen4-35B-A3B [本轮复测](run_002/report.json)，共发起 4 次决策请求，实际执行 2 次检测。[项目校验](run_002/validation.json)与[下游文件检查](run_002/downstream_integrity.json)均通过。

<details>
<summary>运行配置与原始记录</summary>

从[指定实验的公开题单](../../../qwen4_experiments/exp9_spatial_roles/phase1_step3_planner_002/public_inputs.json)仅选 SR10，使用 800 × 800 原图和原题，未向模型提供参考框或答案。本轮使用 [ZoomIn + Thinking 配置](../../../configs/react_extraction_zoom_thinking.yaml)，规划器未调用 ZoomIn。决策预览长边上限 1,024 像素，上下文上限 32,768 个 token，单轮决策上限 8,192 个 token，自主感知上限 1,024 个 token。最多 3 次取证、2 次放大和 1 次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 图协议和 `spatial_answers_v2` 答案协议，本轮空间图修订为 `multi_measurement_hbb_obb_center_v4`。

整组任务在加载权重时停止，未运行其他题。[首次单题启动](inference_001.log)在加载时收到终止信号，原因未确认，未产生推理结果。下文仅统计相同配置重新启动后的 [run_002](inference_002.log)，单题耗时约 486 秒，不含模型加载。

[原题与图片路径](inputs/inputs.jsonl) · [SR10 原图哈希](run_002/samples/dior-spatial-SR10/upstream/request.json) · [运行配置](run_002/config.json) · [模型运行环境](run_002/runtime/runtime.json) · [源码哈希](run_002/source_sha256.json) · [上游状态](run_002/samples/dior-spatial-SR10/upstream/status.json) · [本轮空间图](run_002/graph.jsonl)

</details>

## SR10

**原题**　图中的两座桥梁是平行关系么？

<a href="inputs/images/dior-spatial-SR10.jpg"><img src="inputs/images/dior-spatial-SR10.jpg" alt="SR10 原图" width="33%"></a> <a href="action_views/SR10.png"><img src="action_views/SR10.png" alt="SR10 两个桥梁候选的旋转框和长轴，01 号为 140.25°，02 号为 142.68°" width="65%"></a>

- **参考答案**　是，两座桥平行。[题库草稿](../../../dataset/DIOR_spatial_reasoning_pilot/ground_truth_draft.jsonl)记录的长轴夹角约为 1.47°，待人工复核。
- **实际结果（定位错误）**　已构图。01 号框覆盖参考桥 1 的一部分，02 号框落在参考桥 3 上方的另一条斜向结构上。两个候选的长轴角分别为 140.25° 和 142.68°。未进入下游。

**错误原因概述**

**第 3 轮纠正了工具参数，但新增的 02 号框没有覆盖漏检的桥。** 第 1 轮只检出一个候选。第 2 轮规划器请求检测未声明的 `overpass`，程序拒绝了该请求，消耗一次取证机会。第 3 轮改回只检测 `bridge`，阈值从 0.30 降至 0.15，新增候选的置信度为 0.158。第 4 轮规划器看到两个候选均有有效长轴，便确认取证完成。[旋转框复核](obb_review.json)显示，02 号框与两座参考桥的交并比均为 0。虽然测得的夹角符合平行条件，参考桥 3 的长轴仍然缺失。

| 轮次 | 执行动作 | [requirements](run_002/samples/dior-spatial-SR10/upstream/trace.json) | 本轮结果 |
|---|---|---|---|
| [第 1 轮](action_views/SR10_r1.png) | `obb_detect` | `bridge` → `bbox`, `axis_orientation_deg` | 阈值 0.30。[检出 1 个候选](run_002/samples/dior-spatial-SR10/upstream/round_01/observation.json)，01 号长轴角为 140.25°。 |
| [第 2 轮](action_views/SR10_r2.png) | `obb_detect`（请求被拒） | `bridge` → `axis_orientation_deg`, `bbox` | 请求以 0.20 的阈值检测 `bridge` 和 `overpass`。[类别校验未通过](run_002/samples/dior-spatial-SR10/upstream/round_02/audit.json)，未执行检测，图中沿用 01 号框。 |
| [第 3 轮](action_views/SR10_r3.png) | `obb_detect` | `bridge` → `axis_orientation_deg`, `bbox` | 仅检测 `bridge`，阈值 0.15。[检出 2 个候选](run_002/samples/dior-spatial-SR10/upstream/round_03/observation.json)，保留 01 号，新增 02 号，长轴角为 142.68°。 |
| 第 4 轮 | `finish` | `bridge` → `axis_orientation_deg`, `bbox` | 规划器[确认已声明的属性齐全](run_002/samples/dior-spatial-SR10/upstream/round_04/audit.json)，正常结束并[构图](run_002/samples/dior-spatial-SR10/transition/graph.json)。图中有 2 个节点、7 条边，长轴夹角为 2.43°。 |

<details>
<summary>逐桥查看旋转框、长轴角与参考框重叠情况</summary>

<a href="action_views/SR10_review.png"><img src="action_views/SR10_review.png" alt="黄色为本轮检测框，青色为两座桥的参考框。01 号与参考桥 1 部分重叠，02 号与两座桥均无重叠" width="80%"></a>

| 候选 | 长轴角 | 置信度 | 与参考桥 1 的 IoU | 与参考桥 3 的 IoU | 本轮证据 |
|---|---:|---:|---:|---:|---|
| 01 | 140.25° | 0.4745 | 0.380 | 0 | [首轮检出](run_002/samples/dior-spatial-SR10/upstream/round_01/observation.json) · [第 3 轮保留](run_002/samples/dior-spatial-SR10/upstream/round_03/observation.json) |
| 02 | 142.68° | 0.1580 | 0 | 0 | [第 3 轮新增](run_002/samples/dior-spatial-SR10/upstream/round_03/observation.json) · [入库记录](run_002/samples/dior-spatial-SR10/upstream/extraction_results.json) |

参考桥 1 和 3 沿用 [DIOR 07674 原生旋转框](../../../dataset/DIOR_spatial_reasoning_pilot/samples/07674/objects.json)的索引。01 号框覆盖参考框 1 面积的 51.2%。表中 IoU 以两个旋转框的并集面积为分母。

[交互式叠图](sr10.html) · [逐对重叠明细](obb_review.json) · [完整空间图](run_002/samples/dior-spatial-SR10/transition/graph.json)

</details>
