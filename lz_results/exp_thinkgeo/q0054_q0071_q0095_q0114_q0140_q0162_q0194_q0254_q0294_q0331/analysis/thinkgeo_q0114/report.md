# thinkgeo_q0114

> How many cars are moving in a southeast direction?

中文：有多少辆汽车正向东南方向行驶？

![原图](../../inputs/images/q0114.png)

参考答案（仅报告分析时读取）：["There are 3 cars moving in a southeast direction."]

本轮上游状态：**failed**；图转换通过：False

实际轨迹：`obb_detect → invalid_output → invalid_output → invalid_output`。

对象计数：`{"vehicle": 6}`。

![实际候选与属性](evidence.png)

取证 requirements：

```json
[
  {
    "category": "car",
    "attributes": [
      "axis_orientation_deg",
      "bbox"
    ]
  }
]
```

缺失/异常：

```json
{
  "failure": "ValueError: finish must only declare evidence sufficiency, not supply new facts",
  "missing_evidence": [
    {
      "code": "category_evidence_missing",
      "category": "car",
      "searches": []
    }
  ]
}
```

实际 token/调用成本：

```json
{
  "acquisition_slots_used": 3,
  "action_attempts": 3,
  "actions_executed": 1,
  "main_decision_requests": 4,
  "vision_generation_requests": 0,
  "external_tool_calls": 1,
  "processed_images": 5,
  "input_tokens": 29604,
  "output_tokens": 497,
  "backend_generation_requests": 4,
  "backend_elapsed_seconds": 69.58435171097517
}
```

本轮观察：第一轮 OBB 交付 vehicle 粗类而非 car；后续属性请求与 car 需求不匹配，直接补检 car 时又因尚未进行可提供粗类候选的 HBB 尝试被拒绝。最终 car 缺失。

HBB 实际输出：

```json
[]
```

[每轮决策与执行审计](../../run_001/samples/thinkgeo_q0114/upstream/trace.json)
