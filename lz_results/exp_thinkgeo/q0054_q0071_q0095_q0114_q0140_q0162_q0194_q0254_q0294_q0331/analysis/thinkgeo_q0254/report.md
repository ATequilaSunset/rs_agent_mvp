# thinkgeo_q0254

> Detect white plane, and estimate the orientation (nose-to-tail heading in degrees relative to the north).

中文：检测白色飞机，并估计其相对于正北方向的机首—机尾航向角（度）。

![原图](../../inputs/images/q0254.jpg)

参考答案（仅报告分析时读取）：["315"]

本轮上游状态：**completed**；图转换通过：True

实际轨迹：`obb_detect → perceive → finish`。

对象计数：`{"airplane": 1}`。

![实际候选与属性](evidence.png)

![实际送入 MLLM 的裁剪及属性输出](vlm_crops.png)

取证 requirements：

```json
[
  {
    "category": "airplane",
    "attributes": [
      "axis_orientation_deg",
      "bbox",
      "color"
    ]
  }
]
```

缺失/异常：

```json
{
  "failure": null,
  "missing_evidence": []
}
```

实际 token/调用成本：

```json
{
  "acquisition_slots_used": 2,
  "action_attempts": 2,
  "actions_executed": 2,
  "main_decision_requests": 3,
  "vision_generation_requests": 1,
  "external_tool_calls": 1,
  "processed_images": 5,
  "input_tokens": 15821,
  "output_tokens": 294,
  "backend_generation_requests": 4,
  "backend_elapsed_seconds": 40.02931668236852
}
```

本轮观察：直接调用 OBB 取得 1 架 airplane 的无向轴向，再对绑定裁剪取得 color，图转换通过。题目要求相对于正北的机首—机尾有向航向，当前 OBB 未交付 head/tail 或唯一航向；不能将上游 completed 视为已经正确解答航向题。 实测图像坐标无向轴角为 119.25°，不能直接和参考的 315° 单值比较；还需确认图像轴/正北、角度正方向与机头机尾约定，本轮没有这些有向证据。

HBB 实际输出：

```json
[]
```

[每轮决策与执行审计](../../run_001/samples/thinkgeo_q0254/upstream/trace.json)
