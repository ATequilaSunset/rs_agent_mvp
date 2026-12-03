# Step 1 独立实验：参照子任务隔离

v2 失败显示，模型即使读到“只定位地标”，只要同时收到完整原问题和 E，仍可能继续筛选、计算距离和排序最终目标。因此本轮将**任务范围限制落实到模型实际可见的输入**。v1/v2 原实验保持不变。

## 两种对照模式

- `v1_full_query`：原始 v1 Step1，输入完整 query + 全量 E，无 V，双字段输出。
- `reference_only`：使用项目已存在的 `rs_agent.query_graph.parse_query` 验证当前支持的 Center50 单参照题语法，然后 **仅取参照描述及明确的参照并列规则**，不调用该模块的几何定位或子图构造。LLM 输入参照定位子问题 + 全量 E，不包含原始完整 query、目标子句、目标筛选条件、V 或 Gold。由 LLM 而非 Python 选择地标 ID。无法可靠提取参照描述的查询标记 unsupported，不猜测或降级推理。

例如原 query：
`找到最上方那架飞机下方最近的两辆车。`

Step1 实际 user 输入：

```json
{
  "landmark_query": "找到最上方那架飞机",
  "TEXT": {"E": ["原 E 对象列表"]}
}
```

返回协议沿用 v1：

```json
{"status":"found","landmark_ids":["真实地标ID"]}
```

无固定参照返回 no_landmark，参照本身歧义返回 ambiguous，两者 landmark_ids 为 []。只执行协议与 ID 存在性校验；不替模型定位，不根据 Gold 修复。没有最终目标 ID 输出，没有第二步回答请求。原完整 query 和 E/V 可在后续下游推理中保留，不进入该隔离定位请求。

**其他简单约束任务**（类别、方向、距离排序类型、k 等）属于 query 的语义抽取而非执行。未来如需这类任务，应使用只含 query 的独立抽取接口，不提供图关系和最终目标选择权限。本次只验证参照定位隔离，不合并 Exp4、语义校验、回退或最终答题。

## 实验范围

- 仅测定位准确率、协议合法率、拒答/截断、API token、定位耗时。
- 同一 Center50 完整图，默认保持 v1 的 thinking=True、40960 上下文、1024定位输出预算和 seed/model/采样设置。
- 明确记录所有样本结果，Gold 只在所有定位结束后用于离线评分。
- 首轮验证 reference_only 相对已有 v1 定位结果；此方法增加了**规则提取参照描述**和相应的专用提示，不能把差异归因于单个提示词。它适用于已验证语法，不是任意自然语言中的通用参照解析。若需消融 thinking，使用同一模式另建 run ID。

## 运行方式

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python

# Offline：仅检查50题参照子任务、E保持和实际模板token；无模型、无Gold。
"$PY" wrj_experiments/exp_step1_reference_scope/run.py --dry-run --run-id preflight_001

# Live：只执行Step1，需要已有本地 Qwen 服务。
"$PY" wrj_experiments/exp_step1_reference_scope/run.py --mode reference_only --run-id reference_only_001

# 同一子任务关闭thinking（单独的条件）。
"$PY" wrj_experiments/exp_step1_reference_scope/run.py --mode reference_only --no-thinking --run-id reference_only_nothink_001

# 原版完整query+E定位的对照。
"$PY" wrj_experiments/exp_step1_reference_scope/run.py --mode v1_full_query --run-id v1_replay_001
```

结果保存至 `wrj_results/exp_step1_reference_scope/<run_id>/`。本轮不启动/停止模型服务，也不改动原先 Exp1–3 名下结果。
