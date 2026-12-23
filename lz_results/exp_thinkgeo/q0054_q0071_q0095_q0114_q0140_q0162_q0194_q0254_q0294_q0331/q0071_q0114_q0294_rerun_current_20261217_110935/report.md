# q0071 / q0114 / q0294：当前架构失败题复测

依据原十题批次的上游 failed 状态，选取 q0071、q0114、q0294；按用户要求排除 q0054。三题均重新执行真实 Qwen4 正常上游流程，由 Planner 自行决定动作；不回放历史响应、不预设轨迹、不使用 GT 裁剪或参考答案。

当前配置：car/truck/bus → vehicle；HBB 完整22类词表含 house，默认 conf=0.2；最多3次取证和一次只读结束检查，decision/perception_tokens=1024，决策预览长边1024。GPU 3/6/2/1/7/4。

本轮只复测上游，没有生产代码/参数改动，没有下游模型调用；继续使用 spatial_v2 / spatial_answers_v2 和共享校验器。原批次及此前 q0054 复测记录保持原样。

本轮上游完成 **2/3**，失败 **1/3**。这是少量用例的执行完成情况，不是整题答题正确率。

| 题号 | 历史上游 | 本轮上游 | 候选计数 | invalid_output | 实际轨迹 | 报告 |
|---|---|---|---|---|---|---|
| q0071 | failed | failed | {} | 1 | invalid_output → perceive:detect → perceive:detect → finish_failed | [原图、中译与逐轮分析](analysis/thinkgeo_q0071/report.md) |
| q0114 | failed | completed | {'vehicle': 6} | 0 | obb_detect → finish | [原图、中译与逐轮分析](analysis/thinkgeo_q0114/report.md) |
| q0294 | failed | completed | {'vehicle': 5, 'bridge': 1} | 0 | obb_detect → hbb_detect → finish | [原图、中译与逐轮分析](analysis/thinkgeo_q0294/report.md) |

q0071：首次提前结束被拒绝；之后两次 Observe 均返回空框，虽然文字中识别了环岛和道路。最后按证据不足正常 failed 退出，仍未取得入口道路候选。

q0114：OBB(vehicle) → finish，6个 vehicle 的真实轴向保留，消除了原先 car/vehicle 需求不一致导致的阻塞。

q0294：OBB(vehicle) → HBB全词表补桥梁 → finish，交付5个 vehicle 和1个 bridge，车辆轴向继续来自原 OBB 测量。本轮已补取桥梁参照，但尚无有向车头/行驶方向证据。


q0114/q0294 仍涉及有向行驶方向，OBB 无向轴本身不能证明题目答案；q0071 还需要入口道路与环岛连接证据。即使上游状态变成 completed，也须按实际交付证据解释其限制。

原生审计校验：

```json
{
  "passed": true,
  "errors": [],
  "cases": 3,
  "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"
}
```

[本轮验收摘要](acceptance.json) · [逐题结果](case_summary.json) · [本轮原始日志](inference_run_001.log) · [源码与历史保留检查](provenance/preservation.json)

[历史原批次摘要（仅来源对照）](historical_baseline.json)。历史结果不计入本轮评分。
