# Exp5：关系方向及类型独立消融

**状态：实现完成，结构验证通过；真实模型结果单独记录。**

原先规划见 [original_design_v1.md](original_design_v1.md) 与 [design_config.json](design_config.json)。当前实验按照最新要求拆为两个独立条件，并保持 Step1 冻结，不要求定位模型额外提取任务关系。关系需求由现有 Center-v1 严格 Query 解析器给出。

## 对照条件

固定 Exp4 真实历史预测的地标（不使用真值选参照）、同一 29 个复杂图、类别筛选后的 V、完整 E、原 query、模型及生成参数。Step2 Prompt 独立消融的 Exp4 条件为共同前置基线。21 个简单图不需重复运行，必要时在报告中独立标注复用历史直接推理结果的组合指标；本组的真实新请求仅针对 Step2。

1. **Exp5-1 / direction**：只保留 `[候选ID,关系,地标ID]` 方向的原始边。必须先逐值、逐重复次数验证原图逆关系或对称距离确实存在；验证失败（未知类型、缺少边或数值不一致、非地标边等）保守回退到原输入。绝不推断或添加新边，也不改变原始边的相对次序。
2. **Exp5-2 / relation_types**：以 Exp5-1 为对照。根据严格解析得到方向轴类别，保留任务所需整个关系族（`left/right` 或 `above/below`），即使反向符号对应不满足题意的候选也仍保留。仅在最近/最远排名任务需要时保留 `dist_center_px`。不使用任何候选值、坐标、真值或排序结果筛候选；无法验证时保守回退。未知关系原样保留；不将省略关系视为不存在。

两个条件均只对必要的 Prompt 范围说明做最小同步修改，保持 Step2 目标选择任务、输出 `target_ids` 及完整 E 不变。

## 结构核验（非真实模型结果）

以历史 Exp4 的 29 个真实 Step2 请求和实际预测地标为来源，不读 Gold。对方向精确互逆事实及查询类型筛选做检查：全部 29 个样本两条件均成功应用，无回退。保留边数 1240 → 620 → 474；第二次减少 23.55% 的边。8 项测试通过，涵盖距离差异、重复关系、非地标边、双符号保留、未知类型及历史实际请求。

## 实现

- `wrj_scripts/step2_relation_ablation.py`：`orient_step2_messages(messages, landmark_id)` 和 `select_step2_relation_types(messages, landmark_id)`，均返回 `(messages, audit)`。
- `wrj_scripts/test_step2_relation_ablation.py`：独立结构测试，不调用 LLM、不读 Gold。
- `experiment.json`：当前方法与对照条件配置；真实实验入口由独立 Step2 消融 runner 统一管理。
- 新结果保存至 `wrj_results/exp5_relation_types/`，不覆盖任何历史实验。

评估重点为真实 Step2 新请求的严格答案集合正确率、类别及方向错误数、输入/输出 token、延迟及回退率。Gold 仅在实验全部推理记录终止后评分；不得将结构测试当作模型准确率。
