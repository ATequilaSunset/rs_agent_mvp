# thinkgeo_q0331

> Detect airplanes, compute the straight line distance between their centroids in meters (assuming GSD 0.9 m/px).

中文：检测飞机，并计算它们质心之间的直线距离（假设 GSD 为 0.9 米/像素，结果以米为单位）。

![原图](../../inputs/images/q0331.jpg)

参考答案（仅报告分析时读取）：["The straight-line distance between the centroids of the two airplanes is approximately 446.82 meters."]

本轮上游状态：**completed**；图转换通过：True

实际轨迹：`hbb_detect → finish`。

对象计数：`{"airplane": 2, "airport": 1}`。

![实际候选与属性](evidence.png)

取证 requirements：

```json
[
  {
    "category": "airplane",
    "attributes": [
      "bbox",
      "center"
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
  "acquisition_slots_used": 1,
  "action_attempts": 1,
  "actions_executed": 1,
  "main_decision_requests": 2,
  "vision_generation_requests": 0,
  "external_tool_calls": 1,
  "processed_images": 3,
  "input_tokens": 10757,
  "output_tokens": 129,
  "backend_generation_requests": 2,
  "backend_elapsed_seconds": 18.505109149962664
}
```

本轮观察：全词表 HBB 返回 2 个 airplane 和额外 1 个 airport；额外 airport 被保留但未成为必需类别。两架飞机中心距离按 GSD=0.9 折算约 445.27 m，参考约 446.82 m，差约 1.55 m（0.35%）；这是本轮几何输入复核，未运行下游模型。

HBB 实际输出：

```json
[
  {
    "sample_id": "thinkgeo_q0331",
    "round": "round_01",
    "requested_parameters": {
      "conf": 0.2,
      "max_det": 300
    },
    "actual_categories": [
      "airplane",
      "airport",
      "groundtrackfield",
      "harbor",
      "baseballfield",
      "overpass",
      "basketballcourt",
      "ship",
      "bridge",
      "stadium",
      "storagetank",
      "tenniscourt",
      "expressway service area",
      "trainstation",
      "expressway toll station",
      "vehicle",
      "golffield",
      "windmill",
      "chimney",
      "dam",
      "river channel"
    ],
    "conf": 0.2,
    "counts": {
      "airplane": 2,
      "airport": 1
    },
    "vocabulary_mode": "fixed_full_vocabulary",
    "source": "run_001/samples/thinkgeo_q0331/upstream/round_01/raw_tool_observation.json"
  }
]
```

[每轮决策与执行审计](../../run_001/samples/thinkgeo_q0331/upstream/trace.json)
