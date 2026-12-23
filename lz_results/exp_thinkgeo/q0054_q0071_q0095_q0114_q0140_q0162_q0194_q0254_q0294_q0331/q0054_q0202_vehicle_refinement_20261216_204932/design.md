# 本轮上游修复

采用用户确认的三项方案：在既有 vehicle 裁剪内同时确认 car/truck/bus 与所需外观；仅预算耗尽时接受 finish=false 为正常失败；仍保留三次取证预算和错误消耗机会。

HBB 保持固定 21 类全词表。粗类 vehicle 原始观测、框、置信度与节点均保留。MLLM 确认后产生使用原框坐标的细类节点，来源为真实裁剪分类响应；细类证据不伪装成检测器输出，不继承 vehicle 的 OBB 轴向。父候选绑定、裁剪、原始响应、颜色来源均可追溯。保持现有 spatial_v2 和 spatial_answers_v2，不新增图协议或关系边编码。

refine_vehicle 为现有 perceive 动作的新增模式。一次动作处理所有待确认候选，每次实际视觉生成分别计数。联合取证要求覆盖全部待确认候选及已声明的所需外观；未知/冲突阻止成功 finish。

预算耗尽且 finish.evidence_sufficient=false 时，接受为 failed_finish，记录 budget_exhausted_with_incomplete_evidence，无 validation error，保留 partial 证据，不进入 transition/下游。预算未耗尽时此动作仍被拒绝。

真实用例：q0054（细类、颜色与 house）；q0202（car/truck 区分）；q0294（缺少 car 轴向时的正常失败出口）。原题重新推理，不回放旧模型输出，不运行离线测试。下游、共享空间图校验器及历史产物保持不变。
