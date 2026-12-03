# v3：独立 Step1 地标定位（任务范围隔离）

## 实验目标

在 v1 基线和 v2 失败分析基础上，检验**不向 Step1 暴露原始问题中的待找目标与目标筛选约束**，能否提高地标定位可靠性、减少无关推理及 length/ambiguous 等问题。

本轮只执行地标定位，每题最多一次 LLM 调用，绝不执行 Step2。通过定位验证后，再考虑接入完整 Exp2/3；不提前构造虚假的最终答案准确率。

## 条件（冻结）

| condition | Step1 用户输入 | 输出协议 | Thinking | 计划请求数（50题） |
|---|---|---|---|---:|
| primary（默认正式v3） | 仅参照定位描述 + 全 E | v1 两字段 JSON | True | 50 |
| v1_replay（可选同环境重跑） | 原始完整 query + 全 E | v1 两字段 JSON | True | 50 |
| nonthinking（可选独立消融） | 同 primary | v1 两字段 JSON | False | 50 |

默认只跑 primary 50道题，不自动运行可选条件。历史参考为 Exp2-v1 地标48/50、Exp2-v2 28/50；历史数据不是当前重新生成的对照。若要减少跨时段生成波动影响，可单独运行 v1_replay；若要评估 thinking，单独运行 nonthinking，不和 primary 的主结果混报。

primary 利用已有的严格语法解析器从原题提取参照描述（只用于构造子任务，不定位对象、不选目标、不筛选方向/距离），保留完整 E，地标 ID 仍由 LLM 选择，V 不送入模型。对不支持的语法明确标记，不猜测。该方法并不是任意 query 语义抽取的纯 LLM 方案；当前语法验证覆盖 Center50，后续需独立测试真实开放查询。

例如原题「找到最上方那架飞机下方最近的两辆车」，primary 的模型请求只含：
```json
{"landmark_query":"找到最上方那架飞机","TEXT":{"E":["实际原始E对象列表"]}}
```
响应：
```json
{"status":"found","landmark_ids":["E中的真实ID"]}
```
其他条件抽取（目标类别、方位、排序类型、k）应作为未来独立的 query-only 任务，不在本轮执行，也不生成最终目标列表。

## 控制变量与评价

- 数据：Center50 完整图50题，样本顺序、模型 Qwen3-32B、40,960 context、1,024定位预算、temperature=.6、top_p=.95、top_k=20、seed=42 与 v1 一致；默认所有组均保持完整E、双字段协议，不重新排序、过滤或纠正模型输出。
- 生成前冻结 `experiment.json` 中的公共配置、完整图、规则解析器、定位核心和runner等输入/实现SHA-256；不读取Gold或在推理中使用答案标签。
- 主指标：全50题严格地标ID准确率。找不到、歧义、协议错误、截断、API/上下文失败均计错；不从 reasoning 或矛盾状态中恢复ID。次指标：各状态计数、真实 API 输入/输出/总 tokens、单次与累计耗时、同题改善/退步。
- 条件比较：v3 primary 对历史v1/v2、可选新生成v1_replay；v3 nonthinking 与 primary 比较时只改变 thinking。50题已用于v1/v2错误诊断，属于开发验证集；观察结果不可声称独立测试泛化。
- **进入完整Exp2/3的预先技术门槛**：50题覆盖，无API/上下文错误、无长度截断/非法协议，且primary在此开发集的严格准确率至少达到原v1的48/50；若执行同环境v1_replay，也应不低于该重跑对照。若未达到，先看具体失败，不在同一批题上反复调提示后宣称有效。达标也不能等同最终答案改善，需独立数据和下游测试。

## 运行方式

从项目根目录：

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python

# 无模型、无Gold的准备检查。
"$PY" wrj_experiments/exp_step1_reference_scope_v3/run.py --dry-run --run-id preflight_primary_new

# 真实正式v3，需已启动的本地模型服务。
"$PY" wrj_experiments/exp_step1_reference_scope_v3/run.py --condition primary --run-id live_v3_001

# 可选单独对照（需要新的run ID）。
"$PY" wrj_experiments/exp_step1_reference_scope_v3/run.py --condition v1_replay --run-id live_v1_replay_001
"$PY" wrj_experiments/exp_step1_reference_scope_v3/run.py --condition nonthinking --run-id live_nonthinking_001

# 正式运行结束后，与历史v1/v2的Step1产物比较（不调用模型）。
python3 wrj_experiments/exp_step1_reference_scope_v3/compare.py --run-id live_v3_001

# 如另行运行了同环境对照，加入该条件的同题配对。
python3 wrj_experiments/exp_step1_reference_scope_v3/compare.py --run-id live_v3_001 --control-run-id live_v1_replay_001
```

输出均位于 `wrj_results/exp_step1_reference_scope_v3/<run_id>/`。真实运行入口不启动/停止服务，不发Step2、无重试、不覆盖历史结果。修改冻结文件后应建立新实验版本，而不是修改冻结哈希掩盖变动。
对照脚本保存 `step1_comparison.json/.md`（可选对照时使用独立文件名），只读取已有产物，不访问 Gold 源文件或推理。未完成的运行明确标为 partial。

## 准备状态

- v3定位任务构造已通过完整50题离线验证。
- 原v1/v2产物不变。此目录与此前通用 `exp_step1_reference_scope` 区别在于正式版本、条件固定、输入/实现冻结及结果路径独立。
- 准备阶段不启动GPU；正式 primary 独立定位实验随后于2026-12-02完成，详见 [真实结果与分析](../../wrj_results/exp_step1_reference_scope_v3/live_v3_20261202_001/detailed_analysis.md)。可选对照尚未运行。

## 主实验后台调度

`run_background.py` 在已有、明确归属的模型服务上等待就绪、调用 primary 的正式入口（仅50题），然后自动执行同题历史对照。完整报告核验通过后，只释放本次记录的自有服务。运行状态与日志独立保存于 `wrj_results/exp_step1_reference_scope_v3/session_<运行ID>/`，不会启动可选条件或第二步。
