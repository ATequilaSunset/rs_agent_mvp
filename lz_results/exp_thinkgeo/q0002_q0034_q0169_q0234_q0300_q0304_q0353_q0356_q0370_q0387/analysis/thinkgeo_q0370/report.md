# thinkgeo_q0370

> How many vehicles are heading in the same direction?

中文：有多少辆车朝同一方向行驶？

![原图](../../inputs/images/q0370.png)

参考答案（仅报告时读取，未输入模型）：["Yes, both vehicles are heading in the same direction — southwest."]

本轮上游：**completed**；图转换：True；invalid_output：0次。

实际轨迹：`obb_detect → finish`。

候选计数：`{"vehicle": 3}`。

![实际候选及属性](evidence.png)

取证需求：

```json
[
  {
    "category": "vehicle",
    "attributes": [
      "axis_orientation_deg",
      "bbox"
    ]
  }
]
```

| 轮次 | 动作 | 实际参数/结束判断 | 异常 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["vehicle"], "conf": 0.2} | — |
| 2 | finish | evidence_sufficient=True | — |

| 对象ID | 类别 | 本轮可用的关键属性 |
|---|---|---|
| o001 | vehicle | {"axis_orientation_deg": 136.27129925018733, "axis_length_px": 49.389910757789046} |
| o002 | vehicle | {"axis_orientation_deg": 140.969007416245, "axis_length_px": 54.62710414069116} |
| o003 | vehicle | {"axis_orientation_deg": 164.08094534891657, "axis_length_px": 42.991109986211484} |

## 证据边界

OBB 提供无向长轴，不能单凭它区分相反行驶方向；本轮没有新增车头/车尾或运动方向证据，也未运行下游同向计数。

可用轴向对象数：3；可用 mask 对象数：0。

缺失/失败：

```json
{
  "failure": null,
  "missing_evidence": []
}
```

真实工具/Observe摘要：

```json
[
  {
    "tool": "obb_detect",
    "counts": {
      "vehicle": 3
    },
    "parameters": {
      "categories": [
        "vehicle"
      ],
      "conf": 0.2,
      "max_det": 300
    },
    "visual_evidence_prefix": "",
    "source": "run_001/samples/thinkgeo_q0370/upstream/round_01/observation.json"
  }
]
```

调用及 token 计数：

```json
{
  "acquisition_slots_used": 1,
  "action_attempts": 1,
  "actions_executed": 1,
  "main_decision_requests": 2,
  "vision_generation_requests": 0,
  "external_tool_calls": 1,
  "processed_images": 3,
  "input_tokens": 11431,
  "output_tokens": 186,
  "backend_generation_requests": 2,
  "backend_elapsed_seconds": 26.50135026499629
}
```

[完整轨迹](../../run_001/samples/thinkgeo_q0370/upstream/trace.json) · [规范化事实](../../run_001/samples/thinkgeo_q0370/upstream/extraction_results.json)

[现有 spatial_v2 图](../../run_001/samples/thinkgeo_q0370/transition/graph.json)
