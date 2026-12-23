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

第一次修复后的真实测试未通过：前三轮均在属性数组中循环输出并耗尽 1024 tokens，零取证动作。该结果完整保留于[首次失败实验](../q0002_output_reliability_20261217_001/report.md)。本次在相同上游修复范围内继续处理解码兼容性，不用新结果覆盖该失败。

最终兼容处理仅补全非空数组重复项的前瞻收尾：在可空的重复尾部之后显式保留闭合方括号，其他规则主体和前瞻保持原样。此前的广泛移除/空前瞻方案已撤回，失败输出保留于[兼容尝试失败记录](../q0002_output_reliability_20261217_003/report.md)。保留 Python 语义校验，不补写模型输出，未升级依赖；截断另记 generation_truncated。

[中间启动记录](../q0002_output_reliability_20261217_002/report.md)：静态检查发现直接移除注解会被库重新加入，于权重加载阶段停止，尚未开始样本推理，不计入模型评分。

## 实验配置与结果

使用本轮真实 Qwen4 新输出，不回放历史响应。配置与原批次逐字一致：GPU 3/6/2/1/7/4，工具 GPU6；decision/perception_tokens=1024，决策预览长边1024。模型只收到原图、question 和正常架构上下文；没有 GT 框、参考答案或人工提示目标位置。

| 指标 | 修复前历史记录（仅对照） | 本轮真实复测 |
|---|---|---|
| 第一轮 | invalid_output | hbb_detect |
| 第一轮需求非空 | False | True |
| 被拒绝轮次 | 1 | 1 |
| 上游状态 | failed | failed |
| 本轮 helicopter 候选 | — | 0 |

本轮实际轨迹：`hbb_detect → perceive:detect → tool_execution_failed → finish_failed`。

原首轮问题验证：**True**；全部轮次决策合规：**False**；上游状态：**failed**。分别记录：首轮正常不代表后续动作都合法，也不代表原题已做对。未调用下游 QA。

![本轮可视化](evidence.png)

| 轮次 | 动作 | 参数 | 模型给出的简要理由 | 错误 |
|---|---|---|---|---|
| 1 | hbb_detect | {} | Need to detect helicopters and obtain their bounding boxes and centers to measure pixel distance. Helicopter is not in HBB vocabulary, but will attempt HBB first as required, then use self-detect if needed. | — |
| 2 | perceive:detect | {"mode": "detect", "categories": ["helicopter"], "fallback_reason": "helicopter is outside HBB fixed vocabulary; direct self-detect needed"} | HBB does not support helicopter category. Using self-perception detect mode to find helicopter candidates with bbox and center. | — |
| 3 | tool_execution_failed | {"categories": ["airplane"]} | Helicopter not in HBB vocabulary and self-detect returned 0 detections. However, HBB detected 5 airplane objects, two of which (o003, o005) visually appear to be helicopters based on their rotor-like structure. Using SAM3 segmentation on airplane category to get precise masks and centroids for all airplane candidates, which will allow downstream to identify helicopters and measure distances. | ValueError: Undeclared SAM3 category |
| 4 | finish_failed | {} | Budget exhausted (3/3 used, read_only=true). Helicopter category is outside HBB vocabulary; self-detect returned 0 detections; SAM3 call failed due to undeclared category error. No helicopter candidates with bbox/center were successfully obtained. Evidence insufficient for distance measurement. | — |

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
{
  "requirements": [
    {
      "category": "helicopter",
      "attributes": [
        "bbox",
        "center"
      ]
    }
  ],
  "action": "call_tool",
  "name": "hbb_detect",
  "arguments": {},
  "evidence_sufficient": false,
  "reason": "Need to detect helicopters and obtain their bounding boxes and centers to measure pixel distance. Helicopter is not in HBB vocabulary, but will attempt HBB first as required, then use self-detect if needed."
}
```

实际工具/自身观测：

```json
[
  {
    "source": "run_001/samples/thinkgeo_q0002/upstream/round_01/observation.json",
    "tool": "hbb_detect",
    "detections": {
      "airplane": 5,
      "vehicle": 4
    },
    "visual_evidence": null
  },
  {
    "source": "run_001/samples/thinkgeo_q0002/upstream/round_02/perception/observation.json",
    "tool": "vlm_perception",
    "detections": {},
    "visual_evidence": "The image displays an aerial view of an airport tarmac. Visible aircraft include three large, four-engine fixed-wing airplanes (likely maritime patrol aircraft) and two smaller aircraft at the bottom which appear to be fixed-wing planes or possibly tiltrotors, but none are clearly identifiable as helicopters (which would typically have a main rotor and tail rotor configuration). Therefore, no instances of the category 'helicopter' are detected."
  }
]
```

最终需求、缺失证据和计数：

```json
{
  "sample_id": "thinkgeo_q0002",
  "status": "failed",
  "requirements": [
    {
      "category": "helicopter",
      "attributes": [
        "bbox",
        "center"
      ]
    }
  ],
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
      "code": "category_evidence_missing",
      "category": "helicopter",
      "searches": [
        {
          "observation_id": "obs_01",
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
  ],
  "failure": "budget_exhausted_with_incomplete_evidence",
  "counters": {
    "acquisition_slots_used": 3,
    "action_attempts": 3,
    "actions_executed": 2,
    "main_decision_requests": 4,
    "vision_generation_requests": 1,
    "external_tool_calls": 1,
    "processed_images": 6,
    "input_tokens": 37797,
    "output_tokens": 473,
    "backend_generation_requests": 5,
    "backend_elapsed_seconds": 90.4263700991869
  },
  "elapsed_seconds": 164.871,
  "objects": 9,
  "coverage": "unknown",
  "downstream_called": false,
  "transition_passed": false
}
```

## 结果边界

人工查看原图下半部可见两架带旋翼的直升机。这是测试后人工核对，不作为本轮模型证据，也不回填框或修改实际评分。

首轮已合法输出非空需求并调用 HBB。按用户明确的“先定位候选，再逐框核验类别”预期，HBB 输出 airplane 框可以作为直升机类别复核的候选来源；该阶段本身不能一概视作预算浪费。当前接口没有对这些已有候选逐框核验类别的动作，实际转入了整图 helicopter 检测。HBB 标签仍保留 airplane，不能在未获类别复核证据时自动改名。

第3轮另一个动作错误：Planner 从图像和已有候选中怀疑两个 airplane 框实际上是直升机，尝试对 airplane 调用 SAM3；但 requirements 只声明 helicopter，airplane 也不是可选辅助类别，调用被拒绝，SAM3 并未实际运行。分割本身也不会自动把 airplane 标签确认成 helicopter。此问题涉及候选类别复核/关联，不作为本轮首轮结束约束已修复的证据，也未扩大范围去改下游或隐式重标类别。

本轮交付的 helicopter 候选不足两个，仍不能交给下游计算直升机之间距离。即使首轮非法结束已经消失，也不能据此判定直升机检测能力已修复；后续感知改动应另开上游迭代。

仅进行此一道真实样本复测，没有离线测试、历史响应回放或全量评测。

[原生审计](run_001/validation.json) · [本轮验收](acceptance.json) · [完整轨迹](run_001/samples/thinkgeo_q0002/upstream/trace.json) · [规范化事实](run_001/samples/thinkgeo_q0002/upstream/extraction_results.partial.json)

[本次兼容修正差异](provenance/upstream_changes.diff) · [方案 A 累计源码差异](provenance/cumulative_changes.diff) · [历史和下游保留检查](provenance/preservation.json) · [真实执行日志](inference_run_001.log)

## 错误原因概述

本轮失败发生在上游取证，尚未进入直升机间的距离计算。此前首轮提前结束、空需求和截断的问题此次均未再出现。

1. **主要原因是直升机类别没有被正确确认。** HBB 词表不含 helicopter，虽然给出了两架直升机对应位置的框（o003、o005），标签却是 airplane。随后独立 Observe 将图中下方目标判断为固定翼飞机或可能的倾转旋翼机，未确认其为直升机，返回 0 个 helicopter。已有位置候选，但没有形成类别正确的目标证据。
2. **缺少候选框上的类别复核环节。** 用户期待 HBB 先提供全部 airplane 候选，再逐框裁剪交给 VLM 判断是否为 helicopter；这一路径中 HBB 是合理的候选生成步骤。当前只有整图 detect 和外观 attributes，没有开放候选类别核验动作，导致已有位置框未被用于逐框类别确认。Planner 后来怀疑两个 airplane 框实际是直升机，却转而尝试分割补救。
3. **补救动作没有执行成功。** airplane 未在 requirements 或可选辅助类别中声明，SAM3 调用被校验器拒绝，分割并未实际运行。分割即使成功，也不能自动完成 airplane 到 helicopter 的类别确认；本轮没有走通从已有粗类框到目标类别确认的补证路径。

**实际后果：** 三次取证机会用尽，仍缺少被确认的 helicopter bbox/center，上游以证据不足结束，未进入正常图转换或下游推理。

以上为本轮真实输出的报告补充；原报告版本已备份，原始模型响应、轨迹和评分未修改。

## 取证流程澄清

用户期望的流程为：HBB 全词表检测 → 取得全部 airplane 候选框 → 对每个候选绑定原始 ID 和框并裁剪 → VLM 核验是否为 helicopter → 规范化类别证据 → 按原协议交付对象事实。该流程尚未在本次运行中实现或验证。

本次实际 Observe 为整图 detect：输入原图和 helicopter 类别，没有候选 ID、已有框或逐框裁剪。attributes 模式虽有真实框裁剪，但只接收颜色、形状、材质等外观字段，不接收类别核验。Observe 返回的“固定翼或可能的倾转旋翼机”是 visual_evidence 字段中的模型描述，没有任何约束要求它输出这两个类别。

因此需要补充的是按题意触发的候选类别核验和对应证据规范化，不是只禁止这两个词，也不是把类别判断交给下游。本次模型输出、失败状态和评分保持原样。
