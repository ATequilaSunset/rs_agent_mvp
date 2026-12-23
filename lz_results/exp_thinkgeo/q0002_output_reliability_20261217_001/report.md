# q0002：上游输出可靠性修复与真实单题复测

原题：Detect the helicopters in the aerial image, measure the pixel distance between them, and convert those distances to meters (rounded to integer) using a GSD of 0.14153 m/pixel.

中文：检测航拍图中的直升机，测量它们之间的像素距离，并使用 0.14153 米/像素的 GSD 将距离换算成米，结果取整数。

![原图](inputs/images/q0002.png)

参考答案（仅报告展示，未输入模型）：["The pixel distance between the two helicopters is approximately 296.4 pixels, which converts to about 42 meters."]

## 修改范围

仅修改 structured_generation.py、upstream.py 和 planner_extraction.txt；下游、图转换和共享图校验器不变。首次声明需求仍与动作在同一次请求内完成，没有新增规划轮次或错误修复重试。三次取证预算及错误扣次规则不变。

1. 按真实状态约束动作：需求未声明或证据缺失时不提供成功 finish；预算未耗尽时不提供失败 finish。预算耗尽后保留诚实失败，证据齐全时也允许模型报告覆盖疑虑。
2. XGrammar 0.1.18 不支持 minItems；对 Planner 必须非空的数组增加 prefixItems 显式首项，保留 minItems 供标准校验器使用。没有升级依赖。依据：[该版本官方转换器源码](https://github.com/mlc-ai/xgrammar/blob/v0.1.18/cpp/json_schema_converter.cc#L1762)。
3. 上下文区分整图 detect 与绑定已有对象裁剪的 attributes；首次空需求标为未初始化，明确词表外类别可直接自身检测。
4. 审计增加 error_code/error_stage，区分提前结束、空需求、JSON 解析错误和运行时问题，不新增图或答案协议。

## 实验配置与结果

使用本轮真实 Qwen4 新输出，不回放历史响应。配置与原批次逐字一致：GPU 3/6/2/1/7/4，工具 GPU6；decision/perception_tokens=1024，决策预览长边1024。模型只收到原图、question 和正常架构上下文；没有 GT 框、参考答案或人工提示目标位置。

| 指标 | 修复前历史记录（仅对照） | 本轮真实复测 |
|---|---|---|
| 第一轮 | invalid_output | decision_generation_failed |
| 第一轮需求非空 | False | False |
| 被拒绝轮次 | 1 | 3 |
| 上游状态 | failed | failed |
| 本轮 helicopter 候选 | — | 0 |

本轮实际轨迹：`decision_generation_failed → decision_generation_failed → decision_generation_failed → finish_failed`。

决策可靠性检查：**False**；上游状态：**failed**。两者独立记录，上游完成不等于原题答案正确。未调用下游 QA。

![本轮可视化](evidence.png)

| 轮次 | 动作 | 参数 | 模型给出的简要理由 | 错误 |
|---|---|---|---|---|
| 1 | decision_generation_failed | {} |  | ValueError: Model response was truncated or did not stop normally |
| 2 | decision_generation_failed | {} |  | ValueError: Model response was truncated or did not stop normally |
| 3 | decision_generation_failed | {} |  | ValueError: Model response was truncated or did not stop normally |
| 4 | finish_failed | {} | Budget exhausted (3/3 rounds consumed by generation errors). No helicopter candidates were detected or extracted. Cannot provide bounding boxes, centers, or distance measurements. Evidence insufficient for downstream processing. | — |

首次程序预算与动作约束：

```json
{
  "budget": {
    "used": 0,
    "remaining": 3,
    "read_only": false
  },
  "decision_policy": {
    "requirements_status": "uninitialized",
    "requirements_rule": "declare_nonempty_or_extend_existing",
    "acquisition_allowed": true,
    "successful_finish_allowed": false,
    "failed_finish_allowed": false,
    "budget_authority": "Use budget.used/remaining/read_only exactly; reason cannot change the budget"
  }
}
```

首次模型实际决定：

```json
null
```

最终需求、缺失证据和计数：

```json
{
  "sample_id": "thinkgeo_q0002",
  "status": "failed",
  "requirements": [],
  "category_policy": {
    "mapping": {
      "car": "vehicle",
      "truck": "vehicle",
      "bus": "vehicle"
    },
    "fine_classification": false,
    "requirement_merge": "union_of_required_attributes",
    "appearance": "only_when_required_by_question",
    "semantic_limit": "car/truck/bus distinctions are intentionally unavailable"
  },
  "missing_evidence": [
    {
      "code": "requirements_missing"
    },
    {
      "code": "valid_observation_missing"
    }
  ],
  "failure": "budget_exhausted_with_incomplete_evidence",
  "counters": {
    "acquisition_slots_used": 3,
    "action_attempts": 0,
    "actions_executed": 0,
    "main_decision_requests": 4,
    "vision_generation_requests": 0,
    "external_tool_calls": 0,
    "processed_images": 4,
    "input_tokens": 26700,
    "output_tokens": 3129,
    "backend_generation_requests": 4,
    "backend_elapsed_seconds": 403.43400302901864
  },
  "elapsed_seconds": 407.287,
  "objects": 0,
  "coverage": "unknown",
  "downstream_called": false,
  "transition_passed": false
}
```

## 结果边界

人工查看原图下半部可见两架带旋翼的直升机。这是测试后人工核对，不作为本轮模型证据，也不回填框或修改实际评分。

本轮交付的 helicopter 候选不足两个，仍不能交给下游计算直升机之间距离。即使首轮非法结束已经消失，也不能据此判定直升机检测能力已修复；后续感知改动应另开上游迭代。

仅进行此一道真实样本复测，没有离线测试、历史响应回放或全量评测。

[原生审计](run_001/validation.json) · [本轮验收](acceptance.json) · [完整轨迹](run_001/samples/thinkgeo_q0002/upstream/trace.json) · [规范化事实](run_001/samples/thinkgeo_q0002/upstream/extraction_results.partial.json)

[源码差异](provenance/upstream_changes.diff) · [历史和下游保留检查](provenance/preservation.json) · [真实执行日志](inference_run_001.log)
