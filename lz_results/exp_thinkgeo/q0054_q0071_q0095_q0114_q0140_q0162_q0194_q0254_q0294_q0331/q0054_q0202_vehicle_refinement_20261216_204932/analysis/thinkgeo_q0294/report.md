# thinkgeo_q0294

> Estimate the count of cars going northeast and southwest on the bridge.

中文：估计桥上向东北和西南方向行驶的汽车数量。

![原图](../../inputs/images/q0294.png)

参考答案（仅报告阶段读取）：["There are 5 cars going northeast and 0 cars going southwest on the bridge."]

本轮状态：**failed**；失败原因：`budget_exhausted_with_incomplete_evidence`。

实际轨迹：`obb_detect → perceive:refine_vehicle → invalid_output:attributes → finish_failed`。

![本轮实际证据](evidence.png)

| 父 vehicle | 分类结果 | 细类节点 | 联合外观输出 |
|---|---|---|---|
| o002 | unknown | [] | {} |
| o003 | car | ['o007'] | {} |
| o004 | car | ['o008'] | {} |
| o005 | unknown | [] | {} |
| o006 | unknown | [] | {} |

![实际输入的裁剪](joint_crops.png)

原始类型 vehicle 保留；细类节点使用同一实测框并记录 VLM 分类来源，不自动继承 OBB 轴向或置信度。

缺失证据：

```json
[
  {
    "code": "vehicle_subtype_unknown",
    "object_id": "o002"
  },
  {
    "code": "vehicle_subtype_unknown",
    "object_id": "o005"
  },
  {
    "code": "vehicle_subtype_unknown",
    "object_id": "o006"
  },
  {
    "code": "attribute_missing",
    "object_id": "o007",
    "attribute": "axis_orientation_deg",
    "status": "unknown"
  },
  {
    "code": "attribute_missing",
    "object_id": "o008",
    "attribute": "axis_orientation_deg",
    "status": "unknown"
  }
]
```

调用与 token 成本：

```json
{
  "acquisition_slots_used": 3,
  "action_attempts": 3,
  "actions_executed": 2,
  "main_decision_requests": 4,
  "vision_generation_requests": 5,
  "external_tool_calls": 1,
  "processed_images": 10,
  "input_tokens": 36884,
  "output_tokens": 794,
  "backend_generation_requests": 9,
  "backend_elapsed_seconds": 134.04276756569743
}
```

[原始轨迹](../../run_003/samples/thinkgeo_q0294/upstream/trace.json)

本题分析：

本题第一轮实际调用 OBB，取得 bridge 和 vehicle 候选。第二轮联合细化后，2 个候选确认为 car，3 个候选仍 unknown。细化只复用原框，不跨类继承 vehicle 的 OBB 轴向，两个 car 节点的 axis_orientation_deg 因而仍缺失。

第三轮 planner 的 reason 表示需要方向，实际参数却是 attributes=[color]；本题声明需要轴向而未声明颜色，校验器拒绝该动作：Perception must address declared evidence requirements。错误消耗第三次机会，不能称为全程无 invalid_output。

第四轮 finish=false 被正常接受，无新增校验错误；保存部分证据且没有进入图转换或下游。因此“预算耗尽后正常失败出口”验收通过，而方向取证与第三轮动作参数选择仍存在问题。

第 3 轮实际错误：`ValueError: Perception must address declared evidence requirements`。

裁剪图红框为原始检测候选框，每边保留 25% 周边区域。未知细类不视为证据齐全。
