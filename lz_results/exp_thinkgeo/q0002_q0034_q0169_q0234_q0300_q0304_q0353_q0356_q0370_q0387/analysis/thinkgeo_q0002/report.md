# thinkgeo_q0002

> Detect the helicopters in the aerial image, measure the pixel distance between them, and convert those distances to meters (rounded to integer) using a GSD of 0.14153 m/pixel.

中文：检测航拍图中的直升机，测量它们之间的像素距离，并使用 GSD=0.14153 米/像素将距离换算为米（四舍五入为整数）。

![原图](../../inputs/images/q0002.png)

参考答案（仅报告时读取，未输入模型）：["The pixel distance between the two helicopters is approximately 296.4 pixels, which converts to about 42 meters."]

本轮上游：**failed**；图转换：False；invalid_output：1次。

实际轨迹：`invalid_output → hbb_detect → perceive:detect → finish_failed`。

候选计数：`{"airplane": 5, "vehicle": 4}`。

## 错误原因概述

**感知识别未能确认直升机，缺少测距所需的两个中心点。**

- 第 1 轮还有 3 次取证机会，Planner 却误判预算耗尽，提前请求结束。程序拒绝了这次请求，消耗了 1 次机会。
- 第 2 轮 HBB 词表不含直升机，检出的 5 个 `airplane` 候选无法确认机型。第 3 轮[自主视觉补检](../../run_001/samples/thinkgeo_q0002/upstream/round_03/perception/generation/response.json)注意到图下方两架较小的飞行器，但未能确认它们是直升机，返回了 0 个直升机候选。
- 上游最终未能提供成对坐标，未进入下游，像素距离和米制距离均未计算。

## 逐轮取证记录

![实际候选及属性](evidence.png)

取证需求：

```json
[
  {
    "category": "helicopter",
    "attributes": [
      "bbox",
      "center"
    ]
  }
]
```

| 轮次 | 动作 | 实际参数/结束判断 | 异常 |
|---|---|---|---|
| 1 | invalid_output | evidence_sufficient=False | ValueError: Evidence incomplete: continue acquisition before the budget is exhausted |
| 2 | hbb_detect | evidence_sufficient=False | — |
| 3 | perceive:detect | {"mode": "detect", "categories": ["helicopter"], "fallback_reason": "helicopter不在HBB/OBB/SAM3支持类别中，HBB全词表调用未检出helicopter，需自身视觉检测补检"} | — |
| 4 | finish_failed | evidence_sufficient=False | — |

| 对象ID | 类别 | 本轮可用的关键属性 |
|---|---|---|
| o001 | airplane | {} |
| o002 | airplane | {} |
| o003 | airplane | {} |
| o004 | airplane | {} |
| o005 | airplane | {} |
| o006 | vehicle | {} |
| o007 | vehicle | {} |
| o008 | vehicle | {} |
| o009 | vehicle | {} |

## 证据边界

本题后续需要基于全部相关候选的中心坐标进行距离计算及 GSD 换算。本轮只取对象事实和生成现有图，没有提交最近目标选择或米制最终答案。

本轮 helicopter 候选少于2个，缺少直接计算直升机之间距离的成对输入；即使声明需求检查完成，也不能据此证明题目已解答。

可用轴向对象数：0；可用 mask 对象数：0。

缺失/失败：

```json
{
  "failure": "budget_exhausted_with_incomplete_evidence",
  "missing_evidence": [
    {
      "code": "category_evidence_missing",
      "category": "helicopter",
      "searches": [
        {
          "observation_id": "obs_02",
          "tool": "hbb_detect",
          "status": "unsupported",
          "reason": "category_outside_fixed_full_vocabulary"
        },
        {
          "observation_id": "vlm_002",
          "tool": "vlm_perception",
          "status": "no_detections"
        }
      ]
    }
  ]
}
```

真实工具/Observe摘要：

```json
[
  {
    "tool": "hbb_detect",
    "counts": {
      "airplane": 5,
      "vehicle": 4
    },
    "parameters": {
      "categories": [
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
        "river channel",
        "house"
      ],
      "conf": 0.2,
      "max_det": 300
    },
    "visual_evidence_prefix": "",
    "source": "run_001/samples/thinkgeo_q0002/upstream/round_02/observation.json"
  },
  {
    "tool": "vlm_perception",
    "counts": {},
    "parameters": null,
    "visual_evidence_prefix": "The image displays an aerial view of an airport tarmac. Visible aircraft include three large, four-engine fixed-wing airplanes (likely maritime patrol aircraft) and two smaller aircraft at the bottom which appear to be fixed-wing planes or ",
    "source": "run_001/samples/thinkgeo_q0002/upstream/round_03/perception/observation.json"
  }
]
```

调用及 token 计数：

```json
{
  "acquisition_slots_used": 3,
  "action_attempts": 2,
  "actions_executed": 2,
  "main_decision_requests": 4,
  "vision_generation_requests": 1,
  "external_tool_calls": 1,
  "processed_images": 6,
  "input_tokens": 32324,
  "output_tokens": 404,
  "backend_generation_requests": 5,
  "backend_elapsed_seconds": 73.9855204820633
}
```

[完整轨迹](../../run_001/samples/thinkgeo_q0002/upstream/trace.json) · [规范化事实](../../run_001/samples/thinkgeo_q0002/upstream/extraction_results.partial.json)
