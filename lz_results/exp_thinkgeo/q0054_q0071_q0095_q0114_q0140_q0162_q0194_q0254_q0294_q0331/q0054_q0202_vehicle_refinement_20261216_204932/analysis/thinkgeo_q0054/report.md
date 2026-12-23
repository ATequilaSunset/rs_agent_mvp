# thinkgeo_q0054

> Is there a house located within 50 meters of the red car using GSD 0.3?

中文：使用 GSD 0.3 米/像素，红色汽车周围 50 米内是否有房屋？

![原图](../../inputs/images/q0054.png)

参考答案（仅报告阶段读取）：["No, there is no house located within 50 meters of the red car."]

本轮状态：**failed**；失败原因：`budget_exhausted_with_incomplete_evidence`。

实际轨迹：`hbb_detect → perceive:refine_vehicle → perceive:detect → finish_failed`。

![本轮实际证据](evidence.png)

| 父 vehicle | 分类结果 | 细类节点 | 联合外观输出 |
|---|---|---|---|
| o001 | car | ['o008'] | {'color': 'white'} |
| o002 | car | ['o009'] | {'color': 'white'} |
| o003 | car | ['o010'] | {'color': 'white'} |
| o004 | car | ['o011'] | {'color': 'black'} |
| o005 | car | ['o012'] | {'color': 'red'} |
| o006 | car | ['o013'] | {'color': 'white'} |
| o007 | unknown | [] | {'color': None} |

![实际输入的裁剪](joint_crops.png)

原始类型 vehicle 保留；细类节点使用同一实测框并记录 VLM 分类来源，不自动继承 OBB 轴向或置信度。

缺失证据：

```json
[
  {
    "code": "vehicle_subtype_unknown",
    "object_id": "o007"
  },
  {
    "code": "category_evidence_missing",
    "category": "house",
    "searches": [
      {
        "observation_id": "obs_01",
        "tool": "hbb_detect",
        "status": "unsupported",
        "reason": "category_outside_fixed_full_vocabulary"
      },
      {
        "observation_id": "vlm_022",
        "tool": "vlm_perception",
        "status": "no_detections"
      }
    ]
  }
]
```

调用与 token 成本：

```json
{
  "acquisition_slots_used": 3,
  "action_attempts": 3,
  "actions_executed": 3,
  "main_decision_requests": 4,
  "vision_generation_requests": 8,
  "external_tool_calls": 1,
  "processed_images": 13,
  "input_tokens": 41587,
  "output_tokens": 953,
  "backend_generation_requests": 12,
  "backend_elapsed_seconds": 161.24841534346342
}
```

[原始轨迹](../../run_003/samples/thinkgeo_q0054/upstream/trace.json)

本题分析：

本题原有的三类协议问题已修复：不再用 vehicle 的普通颜色动作满足 car.color；细类与颜色合为同一次取证；预算耗尽后的 finish=false 被正常接受。四轮没有 invalid_output。

实际轨迹是 HBB 全词表 → refine_vehicle（7 个候选）→ MLLM 检测 house → 正常 failed 终止。6 个候选确认为 car 并取得颜色，其中 o005 为 red；o007 仍 unknown。house 补检返回空列表。

因此本题仍未通过上游，不能把修复理解为本题已经做对。原图可见房屋，house 为空暴露的是当前全图 MLLM 定位能力/提示的限制。本轮没有扩大到房屋定位优化，没有使用 GT 框或答案引导取证。

裁剪图红框为原始检测候选框，每边保留 25% 周边区域。未知细类不视为证据齐全。
