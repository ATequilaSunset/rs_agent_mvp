# thinkgeo_q0114：当前架构正常上游复测

> How many cars are moving in a southeast direction?

中文：有多少辆汽车正向东南方向行驶？

![原图](../../inputs/images/q0114.png)

参考答案（仅报告时读取，未输入模型）：["There are 3 cars moving in a southeast direction."]

历史上游状态：**failed**；本轮状态：**completed**；本轮图转换：True。

本轮实际轨迹：`obb_detect → finish`。

对象候选计数：`{"vehicle": 6}`；invalid_output：0次。

![当前实际证据](evidence.png)

规范化取证需求：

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

| 轮次 | 动作 | 实际参数/终止判断 | 异常 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["vehicle"], "conf": 0.3} | — |
| 2 | finish | evidence_sufficient=True | — |

## 本题复核边界

本轮可用的 vehicle 无向轴向数量：6。车辆统一为 vehicle 后，无须再证明 car/truck/bus 细类；颜色/形状不因车辆类别自动成为必需属性。

OBB 仍是无向长轴，不能单凭它区分相反的行驶方向。本轮没有新增车头/车尾或运动方向能力，也没有调用下游计数；上游 completed 不等于已正确回答 southeast 或 northeast/southwest 的有向计数。

缺失证据与失败原因：

```json
{
  "failure": null,
  "missing_evidence": []
}
```

本轮调用与 token 计数：

```json
{
  "acquisition_slots_used": 1,
  "action_attempts": 1,
  "actions_executed": 1,
  "main_decision_requests": 2,
  "vision_generation_requests": 0,
  "external_tool_calls": 1,
  "processed_images": 3,
  "input_tokens": 13331,
  "output_tokens": 123,
  "backend_generation_requests": 2,
  "backend_elapsed_seconds": 18.51988737285137
}
```

[原始轨迹](../../run_001/samples/thinkgeo_q0114/upstream/trace.json) · [本轮规范化事实](../../run_001/samples/thinkgeo_q0114/upstream/extraction_results.json)

[共享 spatial_v2 转换结果](../../run_001/samples/thinkgeo_q0114/transition/graph.json)
