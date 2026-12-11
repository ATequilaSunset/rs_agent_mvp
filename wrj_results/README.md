# WRJ 实验结果目录

最新独立实验：[Exp9 角色化定位与语义核验](exp9_spatial_roles/)；仅完成代码构造，不运行验证实验。仍使用 [Exp8 固定多源 Spatial_v2](exp8_unified_spatial/) 的77题/55图数据计划，待完成真实固定三源采集后方可执行正式实验。

每个实验与 `wrj_experiments/` 下的同名脚本目录对应，真实运行和离线预检均使用独立 run ID。

- [exp1_full_text](exp1_full_text/)
- [exp2_landmark](exp2_landmark/)
- [exp3_adaptive_threshold](exp3_adaptive_threshold/)
- [exp4_target_category](exp4_target_category/)（已实现，基于 Exp3-v3）
- [exp_step2_prompt](exp_step2_prompt/)（固定 E/V 的 Step2 提示词消融）
- [exp5_relation_types](exp5_relation_types/)（方向与类型筛选两个独立条件）
- [exp6_text_compression](exp6_text_compression/)（可逆紧凑关系编码）
- [exp7_landmark_roles](exp7_landmark_roles/)（三路径、两阶段角色化 Prompt；已离线预检）

原有 `landmark_adaptive_*` 预检目录保留在原位置，其中 `landmark_adaptive_structural_001` 属于 Exp3 的前期离线验证。参阅其 [report.md](landmark_adaptive_structural_001/report.md)。后续实验产物自动写入对应实验目录，无需手动搬移文件。

## 已完成的统一离线预检

50 题、相同 Qwen3-32B tokenizer、同一配置；输入 tokens 计入所有阶段的提示。以下为全部请求正常执行时的结构测算，**不代表真实推理结果、生成耗时或准确率**。

| 实验 | 单步题数 | 两步题数 | 计划调用次数 | 输入 tokens 范围（含两步） | 预检详情 |
|---|---:|---:|---:|---:|---|
| Exp1 | 50 | 0 | 50 | 344,820 | [summary.json](exp1_full_text/preflight_001/summary.json) |
| Exp2 | 0 | 50 | 100 | 144,502–146,014 | [summary.json](exp2_landmark/preflight_001/summary.json) |
| Exp3 | 21 | 29 | 79 | 149,199–150,503 | [summary.json](exp3_adaptive_threshold/preflight_001/summary.json) |

Exp2 和 Exp3 的差异主要体现在小图避免额外调用，而不是保证 Exp3 的输入 token 数总比 Exp2 更少。下一阶段应比较实际总耗时、答案准确率以及错误传播情况。

## 正式实验：2026-12-01（已完成）

Exp1–Exp3 共150题、227次真实请求，全部有终止记录。准确率分别为96%、92%、94%；Exp3相对Exp1总 tokens降低47.87%，平均 API 耗时增加12.43%，相对Exp2减少21次请求和11.31%耗时。

- [正式实验详细分析、分层和错题诊断](initial_ablation_20261201_001/detailed_analysis_live_20261201_001.md)
- [原始对照报告](initial_ablation_20261201_001/comparison_live_20261201_001.md)
- [批量执行与释放状态](initial_ablation_20261201_001/batch_status.json)

本轮未证实准确率提升或实际窗口溢出场景的收益，后续优先验证地标可靠性、类别绑定和 Step1 推理开销。

## v2 实验

- [Exp1-v2](exp1_full_text_v2/)：公共回答提示改进，固定全图。
- [Exp2-v2](exp2_landmark_v2/)：同一公共回答提示 + 改进地标定位协议，固定两步。
- [Exp3-v2](exp3_adaptive_threshold_v2/)：Exp2-v2 的定位/回答逻辑 + 原始阈值。

本轮不改动 v1 结果；[批次运行目录](initial_ablation_v2_20261202_001/)记录服务、预运行及正式比较产物。保持 thinking=True、节点/边阈值 15/200，不加入后续语义校验或类别边筛选。

### v2 正式结果（2026-12-02 已结束）

全部150个样本已终止，195次真实请求，GPU服务已释放。v2准确率 Exp1/Exp2/Exp3 = 88%/58%/68%，相对v1的96%/92%/94%均退步。地标阶段误拒答、矛盾协议、过度思考截断是主要瓶颈；总tokens下降受大量提前终止影响，不代表效率改善。

- [v2详细分析及逐题错误诊断](initial_ablation_v2_20261202_001/detailed_analysis_live_20261202_001.md)
- [v2横向对照](initial_ablation_v2_20261202_001/comparison_live_20261202_001.md)
- [v1→v2纵向对照](initial_ablation_v2_20261202_001/comparison_v1_live_20261201_001_to_v2_live_20261202_001.md)

建议保留v1作为主基线，单独验证地标任务范围与thinking设置，不继续堆叠v2改动。

### 独立 Step 1 子任务隔离

[exp_step1_reference_scope](exp_step1_reference_scope/) 专门测试第一步是否仅执行参照定位：LLM只接收参照描述和E，既不接收原始完整题目，也不接收V；保持v1双字段输出，不生成最终答案。该独立验证不改动上述v1/v2真实结果。

### v3 实验准备（2026-12-02）

[正式 v3 独立定位实验](exp_step1_reference_scope_v3/README.md) 已冻结模型请求相关配置、数据及代码。主条件50题预检输入38,128 tokens（相对v1定位请求45,108低15.47%），零超限；可选v1重跑和nonthinking也通过预检。当前无真实v3模型输出，后续先评估地标定位，不进行Step2。

#### v3 主实验正式完成（2026-12-02）

独立地标定位50/50（100%），历史v1/v2为48/50、28/50；零歧义、协议失败及截断，总tokens相较v1减少17.17%、API累计耗时减少23.17%。达到开发阶段预设门槛，GPU服务已释放。

[详细分析](exp_step1_reference_scope_v3/live_v3_20261202_001/detailed_analysis.md)；[三版Step1对照](exp_step1_reference_scope_v3/live_v3_20261202_001/step1_comparison.md)。本轮未执行最终回答，不代表端到端准确率100%。

#### v3 完整下游接入（独立于50题定位试验）

[Exp2-v3](exp2_landmark_v3/)、[Exp3-v3](exp3_adaptive_threshold_v3/) 将冻结独立地标子任务接入原v1最终回答流程；重新真实定位和答题，不复用已评分地标。Exp1 仍为历史v1完整图基线。50题离线预检均通过，阈值路由与v1一致。批次状态与报告位于 [initial_ablation_v3_integrated_20261202_001](initial_ablation_v3_integrated_20261202_001/)。

##### v3 完整下游正式结果（2026-12-02 已完成）

Exp2-v3 45/50（90%），Exp3-v3 46/50（92%）；实际地标定位分别50/50、29/29全正确，179次请求正常stop。Exp3-v3相对完整图基线总tokens减少50.21%，平均API耗时实测减少2.61%，但最终少答对2题。9个错误实例均在第二步，主要类别混淆及方位/关系误读；必要子图证据完整。

- [详细结果与错误分析](initial_ablation_v3_integrated_20261202_001/detailed_analysis.md)
- [正式对照报告](initial_ablation_v3_integrated_20261202_001/comparison_integrated_v3_live_v3_integrated_20261202_001.md)

优先保留v3地标定位，下一步独立测试目标类别约束及关系表达；所有完整图仍可放入上下文，尚未验证独立测试泛化。

### Exp4 正式结果（2026-12-02 已完成）

48/50（96%），29/29地标，79次真实模型调用全正常；类别错误由Exp3-v3的3题降为0，新出现2题反向边读取错误。大图关联边2056→1240，较全图总tokens减少52.49%，但平均API耗时45.416s。见[完整对照报告](exp4_target_category_20261202_001/comparison_exp4_live_exp4_20261202_001.md)。

### Exp7 三路径架构（2026-12-02 离线验证）

新增简单图直接推理、复杂单地标、复杂多地标三路径；复杂分支定位与答题各用专用 Prompt。原 Center50 路由 21/29，所有50个首阶段消息与历史 Exp3-v3 完全相同；新增9条合成结构夹具验证两/三地标、单地标、简单图及暂不支持的复杂任务。离线预检见 [Center50](exp7_landmark_roles/preflight_center50_002/summary.json) 和 [多地标夹具](exp7_landmark_roles/preflight_multi_fixtures_002/summary.json)。无真实 LLM 请求，不能据此报告准确率。

### Step2 Prompt、Exp5、Exp6 消融（2026-12-02）

固定历史 v3/Exp4 的实际预测地标与29道复杂图，共5个条件、145次新 Step2 请求。离线预检[详情](step2_ablation_preflight_20261202_001/preflight_summary.json)：29题均成功适配，Exp4 关系1240→方向统一620→类型筛选474→无损压缩（474事实不变）。实际输入token及正确率以正式对照结果为准。已启动[正式实验](step2_ablation_20261202_001/status.json)，完整终止后统一评估并释放本次自有服务。组合50题指标明确包含历史21道小图及历史Step1，不是完整新运行。 

### Exp7 正式实验与 Pilot 专项（2026-12-02）

已启动原版 Exp7 Center50 完整真实推理50道（79次成功路径调用），9道合成夹具（13次成功路径调用），以及真实 Pilot SR24/SR26 的3个独立测试条件（5次成功路径调用）。保持三组评分分开；Pilot 采用独立 typed-answer 适配和 XML 待复核草稿答案。详见 [实验计划](exp7_pilot_20261202_001/experiment_plan.md)、[当前运行状态](exp7_pilot_20261202_001/status.json) 和 [Pilot预检](exp7_landmark_roles/preflight_pilot_multi_001/summary.json)。
