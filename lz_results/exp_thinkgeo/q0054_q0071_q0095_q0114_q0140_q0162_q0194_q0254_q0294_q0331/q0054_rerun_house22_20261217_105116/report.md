# q0054：house 加入全词表后的正常上游复测

本次单题真实复测日期：2026-12-17。上游状态：**failed**；原生审计校验：**True**。审计通过表示执行预算与原始证据等记录合规，不代表上游完成或整题 QA 正确。

本轮 invalid_output 次数：0；预算耗尽后的正常失败出口接受：True。

原题：Is there a house located within 50 meters of the red car using GSD 0.3?

中文：使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？

![原图](inputs/images/q0054.png)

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

![本轮真实候选](figures/extraction.png)

![本轮实际外观取证裁剪](figures/appearance_crops.png)

## HBB 与 MLLM 的本轮实际输出

| HBB轮次 | 完整词表类别数 | house已进入提示 | conf | 接收候选计数 | house最高原始分数 |
|---|---|---|---|---|---|
| 1 | 22 | True | 0.2 | {'vehicle': 7} | 0.03422138839960098 |

MLLM Observe 第 3 轮返回：`{}`。

原始可见依据：The provided image is an aerial view of a residential neighborhood showing roads, driveways, green lawns, trees, and several parked cars. However, the buildings (houses) are not clearly visible or identifiable as distinct structures in this view, possibly due to the camera angle, shadows, or image resolution. Therefore, no instances of the requested category 'house' can be confidently located.

[该轮真实观察](run_001/samples/thinkgeo_q0054/upstream/round_03/perception/observation.json)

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

- [本轮摘要](summary.json)、[原生状态](run_001/samples/thinkgeo_q0054/upstream/status.json)、[原始执行轨迹](run_001/samples/thinkgeo_q0054/upstream/trace.json)。
- [本轮原生校验](run_001/validation.json)、[实际运行配置](run_001/config.json)、[真实推理日志](inference_run_001.log)。
- [生产源码与历史保留检查](provenance/preservation.json)、[覆盖前原报告原文备份](provenance/batch_report_before.md)。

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
