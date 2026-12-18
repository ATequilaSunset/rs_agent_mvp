# Qwen4 接入原 Exp9 的真实小样本记录

[流程图](../../docs/diagrams/qwen4_exp9.svg) · [原入口与参数](../../wrj_experiments/exp9_spatial_roles/README.md) · [模型配置](../../wrj_experiments/exp9_spatial_roles/model_config.json)

## 下游专项验证 · GT 空间图上的地标、距离排名与子图筛选

[逐题看图](phase2_downstream_gt_001/index.html) · [结果报告](phase2_downstream_gt_001/结果报告.md) · [关键关系核对](phase2_downstream_gt_001/focus_audit.json) · [真实推理入口](run_downstream_focus.py) · [本轮结果复核](audit_downstream_focus.py)

Qwen4 使用原 Exp9 C 分步路径，4 题共 8 次真实调用。原题匹配 2/2（SR24 为参考草稿），两道补充题按 DIOR XML 几何复核，匹配 2/2。共 7 个地标角色绑定正确，4 题的距离排名及目标集合均符合参考。完整图合计 3,062 条边，实际回答请求保留 109 条，逐题核对的 92 项关键事实都能在子图中找到。14431 完整输入估算 58,162 个 token，分步后定位和回答分别使用 873 和 5,653 个。两道球场题均未覆盖上方有非平行球场的情形。本轮仅评价选取的样例。

## 第一阶段第 3 步重跑 · 真实 Qwen4 Planner 按题取证

[按需图、三源图、GT 图与原图](phase1_step3_planner_002/index.html) · [实验报告](phase1_step3_planner_002/结果报告.md) · [实际工具清单](phase1_step3_planner_002/工具调用.csv) · [逐题对照](phase1_step3_planner_002/comparison.json) · [运行入口](run_phase1_planner.py)

Planner 读取每题原图和问题，按需调用工具，生成 6 张新图。原 Exp9 C 下游与 Planner 共享一份权重。Center50 匹配 2/2，Pilot27 草稿匹配 4/5，证据通过 6/6。SR10 缺少桥梁角度，上游停止，计入 7 题分母。SR22 已选中不同飞机，SR18 仍有车辆漏检。

## 第一阶段第 3 步 · 同七题真实预测图

[预测图、GT 图与原图](phase1_step3_pred_001/index.html) · [实验报告](phase1_step3_pred_001/结果报告.md) · [逐题对照](phase1_step3_pred_001/paired_comparison.json) · [本轮评分](phase1_step3_pred_001/benchmark_evaluation.json)

沿用第 2 步的 C 优化配置。预测图下 Center50 匹配 1/2，Pilot27 草稿匹配 2/5，联合通过 3/7。3 题定位歧义，1 题返回空答案。3 份有效答案均通过图内证据校验，其中 SR22 的方向与草稿一致，但模型选中了同一架飞机的两个框。

## 第一阶段第 2 步 · GT 空间图七题

[逐题审核](phase1_step2_gt_001/index.html) · [实验报告](phase1_step2_gt_001/结果报告.md) · [逐题评分](phase1_step2_gt_001/benchmark_evaluation.json) · [标注缺口](phase1_step2_gt_001/缺失标注.csv) · [本轮入口](run_phase1_step2_gt.py)

仅运行 C 优化路径，10 次真实调用。Center50 标注匹配 2/2，Pilot27 草稿匹配 5/5，证据校验 7/7。7 个任务覆盖 5 种答案类型。面积、面积差及按面积筛选后求距离的题缺少逐实例掩码，未运行。

## 第一阶段第 1 步 · 同三题真实预测图

[逐题看图与引用](phase1_step1_pred_001/index.html) · [实验报告](phase1_step1_pred_001/结果报告.md) · [逐题评分](phase1_step1_pred_001/benchmark_evaluation.json) · [运行汇总](phase1_step1_pred_001/summary.json)

仅将下方三题的人工图换成冻结的三源预测图。B、C 各答对 2/3，证据各通过 1/2，严格联合各通过 1/3。15624 在定位时遇到未映射类别，21589 答案正确但重复引用边编号，12223 分步推理成功。未作答题计入答案和联合指标，证据标为未评估。

## 人工标注空间图 · 继承地标 ID 与按编号取证

[逐题看图和证据](live_gt_hbb_003_resume/index.html) · [验证报告](live_gt_hbb_003_resume/结果报告.md) · [统一评分](live_gt_hbb_003_resume/benchmark_evaluation.json) · [运行汇总](live_gt_hbb_003_resume/summary.json) · [续跑记录](live_gt_hbb_003_resume/continuation.json)

同三题 B、C 的答案、证据、严格联合指标均为 **3/3**。15624 从已完成的分步记录恢复，21589、12223 续跑完成。原始中断目录 `live_gt_hbb_003` 保持不变。新目录 `live_gt_hbb_003_resume` 包含整轮结果。编号只在当前可见图中有效，模型选边，程序取回原始事实并继承已核验的地标 ID。

## 人工标注空间图 · 答案与证据独立评分

[逐题看图审核](live_gt_hbb_002/index.html) · [关系边和参照 ID 来源](live_gt_hbb_002/结果报告.md) · [逐题评分](live_gt_hbb_002/benchmark_evaluation.json) · [运行汇总](live_gt_hbb_002/summary.json)

Qwen4 再次真实推理同三题。B 和 C 的答案正确率各为 **3/3**，证据校验通过率各为 **0/3**，严格联合正确率各为 **0/3**。7 次调用的输入和输出哈希均与上一轮一致。新运行的 `accuracy` 为答案正确率，与历史严格成绩比较请使用 `joint_accuracy`。

## 人工标注空间图 · 历史严格评分

[逐题看图审核](live_gt_hbb_001/index.html) · [结果报告](live_gt_hbb_001/结果报告.md) · [正式评分](live_gt_hbb_001/benchmark_evaluation.json) · [图输入适配](run_gt_hbb.py)

仅将输入换成 DIOR 人工水平框构建的空间图。B、C 各 **0/3**。两条路径在三题上选出的目标类别和框坐标均与标注完全一致，但方向引用、地标 ID 字段或距离证据有误，六份回复均未通过原校验。下文单列此前的预测图结果。

## 预测空间图 · 两轮记录

**3 道不同题目，B、C 各 0/3。** 两轮共 6 次真实生成，均以 `stop` 正常结束。完成生成仅表示模型正常返回，原 Exp9 的地标校验和答案校验仍可拒绝结果。未运行 A 全图对照、全量评测或历史回放。

| 题号 | 路径 | B 地标关联 | C 优化投影 |
| --- | --- | --- | --- |
| 15624 | 单地标 | 类别未映射，定位停止 | 同一定位结果，停止 |
| 21589 | 简单图直接推理 | 顶层关系名不受支持 | 顶层关系名不受支持 |
| 12223 | 单地标 → 子图 → 回答 | 引用了反向关系 | 角色名被用作实体 ID |

本次沿用 `fixed_20261208_001` 三源预测图，重新调用本地 Qwen4-35B-A3B，不重新检测。B 保留地标关联边，C 采用原 Exp9 优化投影。单个运行中，两个条件共享同题、同参数、同消息的真实定位请求，分别生成最终回答。简单图按原规则直接作答。每个条件单独评分，避免把 B/C 的相同样本重复计为不同题。

## 模型适配边界

对照 [Qwen3 时期的运行配置](../../wrj_results/exp9_spatial_roles/smoke4_20261208_001/config.json) 和 [本次配置](live_qwen4_001/config.json)，以下文件的 SHA-256 一致。

| 环节 | 文件 |
| --- | --- |
| 任务解析与地标绑定 | `spatial_query_roles_v9.py`、`spatial_locator_v9.py` |
| 子图投影与压缩 | `spatial_projection_v9.py`、`spatial_subgraph_projection.py` |
| 流程、提示词和答案校验 | `spatial_adaptive_pipeline_v9.py`、`spatial_adaptive_pipeline.py`、`spatial_answer_v9.py` |
| 评分及实验参数 | `exp8_benchmark_scoring.py`、`exp9_spatial_roles/experiment.json` |

模型适配使用本地分片权重、Qwen4 聊天模板和原生分词器。输入预算和实际生成用同一套 token 计数，思考与最终文本按模型控制 token 分离。只有正常结束的最终答复能进入协议解析。程序保留原始输出，不代选 ID、不改写关系、不重试。通用校验器对 Exp9 的纯图校验上下文跳过第一阶段新增的方向修正。

## 第一轮 · 直答及定位失败路径

[运行汇总](live_qwen4_001/summary.json) · [逐题评分](live_qwen4_001/benchmark_evaluation.json) · [权重加载记录](live_qwen4_001/runtime/loading_info.json)

两个条件各 **0/2**。共发出 3 次真实模型请求，其中 1 次为共享定位。两个条件下，未作答和校验失败均计为错误。

| 题号 | 原题 | 运行记录 |
| --- | --- | --- |
| 15624 | 找到最左侧那个篮球场右下方最近的两个篮球场。 | 原图 11 个节点、691 条边。Step1 只收到 8 个篮球场候选，模型给出 `L1=o001`。图中另有 3 个 `unmapped:soccer ball field` 节点，触发原有的 `unmapped_observed_categories` 校验，两个条件均在 Step1 终止。见 [绑定校验](live_qwen4_001/B_landmark/samples/dior-center-15624/locator_validation.json) 和 [C 的共享请求记录](live_qwen4_001/C_optimized/samples/dior-center-15624/01_landmark/attempt.json)。 |
| 21589 | 找到最上方那架飞机右下方最近的一架飞机。 | 4 个节点、96 条边，B/C 均走直接回答。模型输出 `o003`，但顶层 `relation` 写成协议未定义的 `nearest_lower_right`。两次都被原校验器拒绝。见 [B 记录](live_qwen4_001/B_landmark/samples/dior-center-21589/result.json) 和 [C 记录](live_qwen4_001/C_optimized/samples/dior-center-21589/result.json)。 |

## 第二轮 · 完整定位和分步回答

[运行汇总](live_qwen4_002/summary.json) · [逐题评分](live_qwen4_002/benchmark_evaluation.json) · [权重加载记录](live_qwen4_002/runtime/loading_info.json)

第一轮没有进入分步回答，补选 12223 验证这条分支。题目要求找到最下方那块网球场上方最近的两个篮球场。B、C 各 **0/1**，共发出 3 次真实模型请求。

1. 图中有 7 个节点、334 条边。Step1 输入 494 个 token，模型将 `L1` 绑定到 `o006`。原绑定校验通过，[B 的校验记录](live_qwen4_002/B_landmark/samples/dior-center-12223/locator_validation.json) 记载了 `binding_corrected=false`，[C 的请求记录](live_qwen4_002/C_optimized/samples/dior-center-12223/01_landmark/attempt.json) 标示了 `shared_locator`。
2. B、C 的目标任务请求分别使用各自的投影。完整输入预算为 15,985 个 token。C 仅保留 10 条边，尝试可逆压缩后需要 6,865 个 token，多于保留原关系字典所需的 6,772 个，程序按原规则使用更短的原字典表示。
3. 两次回答都选择了 `o002`、`o003`，均未通过校验。不将原始候选折算为正确答案。

| 条件 | 关系边 | Step2 输入 token | 首个校验错误 |
| --- | ---: | ---: | --- |
| [B 投影](live_qwen4_002/B_landmark/samples/dior-center-12223/projection_audit.json) | 96 | 9,261 | [B 答复](live_qwen4_002/B_landmark/samples/dior-center-12223/result.json) 引用了 `o006 above o007`，图中是 `o007 above o006`。 |
| [C 投影](live_qwen4_002/C_optimized/samples/dior-center-12223/projection_audit.json) | 10 | 6,772 | [C 答复](live_qwen4_002/C_optimized/samples/dior-center-12223/result.json) 在 `reference_ids` 中填写角色名 `L1`，该字段要求图里存在的实体 ID。 |

以上是按路径选择的小样本，不据此推算 Center50 成绩或比较两个模型的优劣。未验证多地标、依赖地标、无地标属性题和 A 条件的真实表现。
