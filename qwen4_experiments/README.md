# Qwen4 下游实验归档

> 当前问答入口为 [rs-downstream](../docs/qwen4_architecture.md)。以下内容按实验时间保留，文中旧命令对应[改造前源码](https://github.com/ATequilaSunset/rs_agent_mvp/tree/7bf167bf3aadd81feff5adcd09ae16f585556c9d)。

## 历史主线 · 原 Exp9 分步推理

[第一阶段第 3 步重跑 · Qwen4 Planner 按题取证](exp9_spatial_roles/phase1_step3_planner_002/index.html) · [结果报告](exp9_spatial_roles/phase1_step3_planner_002/结果报告.md) · [工具调用](exp9_spatial_roles/phase1_step3_planner_002/工具调用.csv) · [三轮逐题对照](exp9_spatial_roles/phase1_step3_planner_002/comparison.json)

[第一阶段第 3 步 · 预测图与 GT 图同题对照](exp9_spatial_roles/phase1_step3_pred_001/index.html) · [结果报告](exp9_spatial_roles/phase1_step3_pred_001/结果报告.md) · [对照数据](exp9_spatial_roles/phase1_step3_pred_001/paired_comparison.json) · [审核表](exp9_spatial_roles/phase1_step3_pred_001/审核表.csv)

[第一阶段第 2 步 · GT 空间图七题审核](exp9_spatial_roles/phase1_step2_gt_001/index.html) · [结果报告](exp9_spatial_roles/phase1_step2_gt_001/结果报告.md) · [逐题评分](exp9_spatial_roles/phase1_step2_gt_001/benchmark_evaluation.json) · [缺失标注](exp9_spatial_roles/phase1_step2_gt_001/缺失标注.csv)

[第一阶段第 1 步 · 真实预测图三题审核](exp9_spatial_roles/phase1_step1_pred_001/index.html) · [结果报告](exp9_spatial_roles/phase1_step1_pred_001/结果报告.md) · [评分汇总](exp9_spatial_roles/phase1_step1_pred_001/summary.json)

[原 Exp9 入口](../wrj_experiments/exp9_spatial_roles/run.py) · [分步推理流程图](../docs/diagrams/qwen4_exp9.svg) · [运行方式](../wrj_experiments/exp9_spatial_roles/README.md) · [3 题真实推理结果](exp9_spatial_roles/README.md)

[此前三题人工图审核](exp9_spatial_roles/live_gt_hbb_003_resume/index.html) · [地标继承与证据选择验证报告](exp9_spatial_roles/live_gt_hbb_003_resume/结果报告.md) · [上轮独立评分及字段来源](exp9_spatial_roles/live_gt_hbb_002/结果报告.md) · [历史严格评分](exp9_spatial_roles/live_gt_hbb_001/结果报告.md)

保留原 A 全图、B 地标关联、C 优化子图三种条件。Step1 和 Step2 使用同一份本地 Qwen4 权重。每轮重新调用模型，按本轮输出评分。默认只选 7 题，也可指定更少的用例。

下方是上一轮使用 Exp7 或全图问答的独立记录，与 Exp9 结果分开。

## 历史回放记录

[7 题审核页](phase1_fixed_graph/run_smoke_replay_001/review/index.html) · [逐题结果和原图复核](phase1_fixed_graph/run_smoke_replay_001/review/结果报告.md) · [Excel](phase1_fixed_graph/run_smoke_replay_001/review/审核表.xlsx)

方向引用修复后，同一批已保存的模型响应从 1 题匹配标注提高到 4 题。该记录仅供排查，不计入新推理成绩。

## 第一阶段 · 固定空间图

[逐题审核](phase1_fixed_graph/run_001/review/index.html) · [实验报告](phase1_fixed_graph/run_001/review/结果报告.md) · [Excel 审核表](phase1_fixed_graph/run_001/review/审核表.xlsx) · [离线审核包](phase1_fixed_graph/run_001/Qwen4_phase1_review.zip) · [运行与评分说明](phase1_fixed_graph/README.md)

2026-12-14 完成 91 题推理。Center50 正式准确率为 **19/50（38.0%）**。Pilot27 与草稿的一致率为 6/17，ThinkGeo 参考判据初核为 4/14，两项均单列供复核。
