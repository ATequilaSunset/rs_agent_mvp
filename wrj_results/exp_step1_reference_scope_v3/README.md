# v3 独立 Step1 地标定位结果

对应 [冻结方案、运行入口和条件](../../wrj_experiments/exp_step1_reference_scope_v3/README.md)。

每个run单独保留配置、准备任务、样本请求和响应、步骤状态与Gold离线定位评分。此阶段不生成任何最终目标答案，不具备最终任务准确率指标。历史基线v1和v2仅用于同题定位对照。

## 正式 v3 准备验证（2026-12-02）

所有条件完成正式50题 dry-run，七项冻结文件哈希核验通过；无Gold读取、无模型调用、无Step2。

| 条件 | 可构造 | 输入 tokens | 超上下文 | 产物 |
|---|---:|---:|---:|---|
| primary | 50/50 | 38,128 | 0 | [summary](preflight_primary_001/summary.json) |
| v1_replay | 50/50 | 45,108 | 0 | [summary](preflight_v1_replay_001/summary.json) |
| nonthinking | 50/50 | 38,328 | 0 | [summary](preflight_nonthinking_001/summary.json) |

进一步核验：
- 150个预检请求均保留原始E，无V；primary/nonthinking没有完整原query及目标条件。
- v1_replay 50个计划请求与历史v1 Exp2真实Step1请求参数完全相同（包含消息、生成预算及采样参数）。
- primary 与 nonthinking 消息逐题完全相同，只有模板 thinking 模式不同；关闭thinking的输入计数多200 tokens来自模板差异，不能据此推断生成消耗。
- primary 相对 v1_replay 的输入压缩为15.47%。
- 43项离线单元测试全部通过。

状态：**准备完成，真实模型实验尚未启动**。正式主条件默认只调用50次；其余两条件为独立可选对照。

## 正式主实验（2026-12-02 已启动）

- 运行 ID：`live_v3_20261202_001`；仅 primary 50题。
- [后台状态](session_live_v3_20261202_001/status.json)、[原始运行目录](live_v3_20261202_001/)。
- 运行结束后自动生成 `live_v3_20261202_001/step1_comparison.json` 和 Markdown 对照；完整核验后释放本次自有GPU服务。以上为运行入口和状态位置，不代表已得到正式准确率。

## 主实验正式结果

2026-12-02 13:35结束，50/50地标正确（100%），50次正常stop，零拒答/协议失败/截断；总tokens52,724，相对历史v1仅Step1的63,651减少17.17%，平均请求耗时从15.832s降至12.164s。已达到预设开发门槛，GPU服务已释放。

- [详细分析](live_v3_20261202_001/detailed_analysis.md)
- [三版Step1对照](live_v3_20261202_001/step1_comparison.md)

此结果仅为已知50题的地标定位表现，尚未执行下游最终答案推理。
