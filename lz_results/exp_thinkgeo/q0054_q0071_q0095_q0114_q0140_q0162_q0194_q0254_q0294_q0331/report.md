# q0054：house 加入全词表后的正常上游复测

本次单题真实复测日期：2026-12-17。上游状态：**failed**；原生审计校验：**True**。审计通过表示执行预算与原始证据等记录合规，不代表上游完成或整题 QA 正确。

本轮 invalid_output 次数：0；预算耗尽后的正常失败出口接受：True。

原题：Is there a house located within 50 meters of the red car using GSD 0.3?

中文：使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？

![原图](q0054_rerun_house22_20261217_105116/inputs/images/q0054.png)

参考答案（仅报告阶段读取，未输入模型）：["No, there is no house located within 50 meters of the red car."]

本轮使用正常 react_extraction 流程，由 Qwen4-35B-A3B 自行声明需求、选择工具/Observe、检查证据并结束。使用原图，无 GT 裁剪，无历史响应回放，无预设动作轨迹。

HBB 词表为当前22类（含 house）；默认 conf=0.2，实际每次调用参数见下表。未强制采用之前诊断用的0.02阈值。car/truck/bus 仍归并为 vehicle，颜色只按题意取证。

最多3次取证机会、最后只读检查；decision/perception_tokens 均为1024，决策预览长边1024。GPU 3/6/2/1/7/4。沿用 spatial_v2 / spatial_answers_v2；本轮未修改生产代码、未调用下游模型。

实际轨迹：`hbb_detect → perceive:attributes → perceive:detect → finish_failed`。

| 轮次 | 动作 | 实际参数/结果 |
|---|---|---|
| 1 | hbb_detect | evidence_sufficient=False |
| 2 | perceive:attributes | {"mode": "attributes", "object_ids": ["o001", "o002", "o003", "o004", "o005", "o006", "o007"], "attributes": ["color"], "fallback_reason": "HBB does not provide color attribute"}；{"successful": ["o001", "o002", "o003", "o004", "o005", "o006", "o007"], "failed": []} |
| 3 | perceive:detect | {"mode": "detect", "categories": ["house"], "fallback_reason": "HBB full-vocabulary call returned no house detections despite visible houses in the image"}；{"detections": 0} |
| 4 | finish_failed | evidence_sufficient=False |

本轮交付候选：`{"vehicle": 7}`；车辆颜色可用 7/7。

![本轮真实候选](q0054_rerun_house22_20261217_105116/figures/extraction.png)

![本轮实际外观取证裁剪](q0054_rerun_house22_20261217_105116/figures/appearance_crops.png)

## HBB 与 MLLM 的本轮实际输出

| HBB轮次 | 完整词表类别数 | house已进入提示 | conf | 接收候选计数 | house最高原始分数 |
|---|---|---|---|---|---|
| 1 | 22 | True | 0.2 | {'vehicle': 7} | 0.03422138839960098 |

MLLM Observe 第 3 轮返回：`{}`。

原始可见依据：The provided image is an aerial view of a residential neighborhood showing roads, driveways, green lawns, trees, and several parked cars. However, the buildings (houses) are not clearly visible or identifiable as distinct structures in this view, possibly due to the camera angle, shadows, or image resolution. Therefore, no instances of the requested category 'house' can be confidently located.

[该轮真实观察](q0054_rerun_house22_20261217_105116/run_001/samples/thinkgeo_q0054/upstream/round_03/perception/observation.json)

## 当前缺失证据与结论

```json
{
  "failure": "budget_exhausted_with_incomplete_evidence",
  "missing_evidence": [
    {
      "code": "category_evidence_missing",
      "category": "house",
      "searches": [
        {
          "observation_id": "obs_01",
          "tool": "hbb_detect",
          "status": "no_detections"
        },
        {
          "observation_id": "vlm_009",
          "tool": "vlm_perception",
          "status": "no_detections"
        }
      ]
    }
  ]
}
```

本题本轮未通过上游，不将未检测到 house 解释为图中没有房屋，也不当作原题答案“No”。部分证据保留，未进入正常图转换或下游。

## 可复核记录

- [本轮摘要](q0054_rerun_house22_20261217_105116/summary.json)、[原生状态](q0054_rerun_house22_20261217_105116/run_001/samples/thinkgeo_q0054/upstream/status.json)、[原始执行轨迹](q0054_rerun_house22_20261217_105116/run_001/samples/thinkgeo_q0054/upstream/trace.json)。
- [本轮原生校验](q0054_rerun_house22_20261217_105116/run_001/validation.json)、[实际运行配置](q0054_rerun_house22_20261217_105116/run_001/config.json)、[真实推理日志](q0054_rerun_house22_20261217_105116/inference_run_001.log)。
- [生产源码与历史保留检查](q0054_rerun_house22_20261217_105116/provenance/preservation.json)、[覆盖前原报告原文备份](q0054_rerun_house22_20261217_105116/provenance/batch_report_before.md)。

调用与成本：

```json
{
  "acquisition_slots_used": 3,
  "action_attempts": 3,
  "actions_executed": 3,
  "main_decision_requests": 4,
  "vision_generation_requests": 8,
  "external_tool_calls": 1,
  "processed_images": 13,
  "input_tokens": 32743,
  "output_tokens": 881,
  "backend_generation_requests": 12,
  "backend_elapsed_seconds": 144.18630338087678
}
```

## 原十题批次历史记录

本轮只重新测试 q0054；其余9题未重跑。以下为原始21类版本的历史报告，保留原统计与原始链接，不与本轮单题结果混合计分。历史 q0054 记录以本报告上方的新复测为最新版本。

<details>
<summary>展开覆盖前的十题历史报告</summary>

# 固定全词表 HBB：随机十题真实上游测试

HBB 改为固定检测项目词表中的全部 21 类，Planner 调用不传 categories；只保留 conf/max_det 参数。全词表之外的类别允许 MLLM 补检，car 仍先用 HBB vehicle 粗类候选再补细类。全部真实检出对象保留，额外类别不成为必需证据。

本轮只改上游，图继续使用 spatial_v2、答案协议沿用 spatial_answers_v2；下游模型未调用，共享校验器未修改。

当前结果：**6/10 上游完成，4/10 失败，0/10 尚未结束**。完成表示要求的对象属性和图转换通过现有校验，并非整题 QA 正确率。

![本轮总览](overview.png)

随机抽样记录：[selection.json](selection.json)。随机种子 4036607858931966156；从此前未测的 45 题中一次抽取十题，未根据结果重抽。原题/中译/参考答案与本轮可视化均见逐题报告。

| 题号 | 上游状态 | 对象数 | 轨迹 | 报告 |
|---|---|---:|---|---|
| q0054 | failed | 22 | hbb_detect → invalid_output → perceive → invalid_output | [原图与中译](analysis/thinkgeo_q0054/report.md) |
| q0071 | failed | 0 | invalid_output → invalid_output → invalid_output → invalid_output | [原图与中译](analysis/thinkgeo_q0071/report.md) |
| q0095 | completed | 6 | obb_detect → invalid_output → finish | [原图与中译](analysis/thinkgeo_q0095/report.md) |
| q0114 | failed | 6 | obb_detect → invalid_output → invalid_output → invalid_output | [原图与中译](analysis/thinkgeo_q0114/report.md) |
| q0140 | completed | 2 | invalid_output → obb_detect → finish | [原图与中译](analysis/thinkgeo_q0140/report.md) |
| q0162 | completed | 14 | invalid_output → hbb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0162/report.md) |
| q0194 | completed | 14 | invalid_output → hbb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0194/report.md) |
| q0254 | completed | 1 | obb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0254/report.md) |
| q0294 | failed | 11 | obb_detect → hbb_detect → perceive → invalid_output | [原图与中译](analysis/thinkgeo_q0294/report.md) |
| q0331 | completed | 3 | hbb_detect → finish | [原图与中译](analysis/thinkgeo_q0331/report.md) |

本批含航向、道路取证和细类识别等能力边界，需按真实输出检查；不能只凭状态 completed 判断题目做对。保留全部失败及其原始响应。

[固定全词表审计](hbb_full_vocabulary_audit.json) · [逐题摘要](case_summary.json) · [代码差异](provenance/implementation.patch)

本轮逐题观察：

- q0054：HBB 全词表观测被正常接收，随后 Planner 尝试对 vehicle 对象执行 car 的 color 取证，被类别需求校验拒绝并消耗一次机会；最后虽补检到 car/house，car 的 color 仍全部未知，预算耗尽。
- q0071：连续四轮 requirements=[]，全部在动作执行前被拒绝；没有调用 HBB 或自身取证。此失败发生在需求声明阶段。
- q0095：真实调用 OBB，获得 6 个 vehicle 的轴向；第二轮 road 需求重复被拒绝，第三轮按已提交的 vehicle 轴向需求 finish。程序验证通过，但道路数如何由车辆轴向得到仍属于后续推理，未运行下游 QA。 参考按 northwest/southeast 两个有向行驶方向计为 2 条，本轮无向轴向集中在约 20–23°，不能区分相反车头方向；不能据此将车辆轴向的单簇直接当作答案 1。
- q0114：第一轮 OBB 交付 vehicle 粗类而非 car；后续属性请求与 car 需求不匹配，直接补检 car 时又因尚未进行可提供粗类候选的 HBB 尝试被拒绝。最终 car 缺失。
- q0140：第一轮 requirements 为空；第二轮用真实 OBB 取得两架飞机的 axis_length_px，随后完成。交付的是 OBB 长边及相关几何，未取得分割 mask 或实际轮廓面积，不将完成状态当作整题正确率。
- q0162：第一轮空 requirements 被拒绝，随后全词表 HBB 取得 7 个 vehicle；MLLM 独立补检 7 个 car。最终保留两组不同来源/类别的候选，既未把 vehicle 自动改名 car，也未跨类别合并；完成 bbox 取证与图转换。 对本轮 car 中心按原图宽度一半划分，左 1、右 6，与参考计数一致；这是图像几何复核，未运行下游模型。
- q0194：第一轮空 requirements 被拒绝，之后全词表 HBB 检出 14 架 airplane，对全部 14 个候选逐一执行机身颜色取证，再通过只读 finish。取得颜色/中心后才具备后续按黄色机身锚点和 GSD 推理的输入，颜色识别正确性仍需结合裁剪检查。 实际颜色为白色 11、dark grey 1、黄色 1、橙色 1；黄色锚点为 o011。按其中心 100 m 圆域复核有 3 架其他飞机，按参考所用的外扩框规则则有 4 架，后者与参考一致；两种邻域判据需区分，计数属于报告诊断，未作为上游或下游答案提交。
- q0254：直接调用 OBB 取得 1 架 airplane 的无向轴向，再对绑定裁剪取得 color，图转换通过。题目要求相对于正北的机首—机尾有向航向，当前 OBB 未交付 head/tail 或唯一航向；不能将上游 completed 视为已经正确解答航向题。 实测图像坐标无向轴角为 119.25°，不能直接和参考的 315° 单值比较；还需确认图像轴/正北、角度正方向与机头机尾约定，本轮没有这些有向证据。
- q0294：真实执行 OBB(vehicle) → 全词表 HBB → MLLM detect(car)，得到了 5 个 vehicle、5 个 car 和 1 个 bridge。car 框仍没有 axis_orientation_deg；同位置 vehicle 的轴向不会自动跨细类绑定，故按协议拒绝完成。东北/西南有向车头判定也未解决。
- q0331：全词表 HBB 返回 2 个 airplane 和额外 1 个 airport；额外 airport 被保留但未成为必需类别。两架飞机中心距离按 GSD=0.9 折算约 445.27 m，参考约 446.82 m，差约 1.55 m（0.35%）；这是本轮几何输入复核，未运行下游模型。

原生真实输出校验：`{"passed": true, "errors": [], "cases": 10, "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}`。

[原生运行验证](run_001/validation.json) · [源码与历史保留检查](provenance/preservation.json)

[本轮验收与全词表一致性检查](acceptance.json)

</details>
