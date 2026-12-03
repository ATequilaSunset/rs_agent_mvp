# Step2 Prompt 独立消融

## 核心问题

单地标定位正确时，模型是否因为过度关注地标关联 V 而忽略 E 中的任务目标类别？Exp3-v3 存在类别误读；Exp4 通过目标类别筛边改善准确率，但关系方向错误仍存在。本实验不改变图结构，只改变目标选择阶段的提示词。

## 两组固定图对照

| 条件 | 固定历史来源 | 每组新调用 | 改变项 |
|---|---|---:|---|
| `prompt_v3` | `exp3_adaptive_threshold_v3/live_v3_integrated_20261202_001` | 29 | Step2 projection note |
| `prompt_exp4` | `exp4_target_category/live_exp4_20261202_001` | 29 | Step2 projection note |

- 使用上述真实历史运行的复杂图 Step2 请求。每题的地标都是原本 **Step1 的真实模型预测**，不是 Gold，不重新定位；每组 29 个新 Step2 请求，不重跑简单图及 Step1。
- 编写 `wrj_scripts/step2_prompt_ablation.py`：`adapt_step2_prompt(messages, landmark_id, category_filtered=...)` 严格匹配旧投影说明、地标 ID 及 Exp4 的实际类别筛选说明。原任务 system 前缀和用户消息均原样保留；用户消息不重新序列化。
- 两组均保留原 V 的双方向关系、完整 E、原 Query、固定地标及所有实际历史生成参数。Exp4 中原记录的规范类别、观察类别名称及筛选范围说明也原样保留。仅替换旧 Step2 说明并增加简明的任务顺序。
- 新 Step2 Prompt 强调：从 E 确认目标类别和候选 ID → 排除地标及非目标类别对象 → 读 `[候选ID,关系,地标ID]` → 按方位筛选 → 按距离及数量选择 → 输出前核对类别与方位。它不提供候选 ID 列表、最终答案或额外几何证据。
- Gold 在实际推理结束后用于评分。失败、空答案仍进入分母。不存在自动重试、生成答案修补或任务方向/距离排序的 Python 预计算。

## 评估和可比性

主要报告真实新运行的 29 道复杂图 Step2 的准确率、类别误读、方向误读、Token、API 耗时和同题配对增损。`prompt_v3` 与历史 Exp3-v3 的固定图请求对照；`prompt_exp4` 与历史 Exp4 对照，并作为后续 Exp5 统一方向及关系类型筛选的共同 Prompt 基准。

若报告 50 题整体指标，21 道简单图历史实际结果及 29 道地标 Step1 的历史成本仅作为组合项，必须注明“历史+新 Step2 的组合指标”，与新执行 79 次调用的端到端结果区别。历史与本轮运行之间的随机生成波动、时间环境差异仍然存在，不能仅凭单次差异宣称显著因果效应或泛化。

## 验证

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest wrj_scripts.test_step2_prompt_ablation -v
```

5 项测试覆盖逐字保留用户消息、固定原始 system 前缀、拒绝错误地标／筛选范围／重复变换，并校验两组的全部 58 个历史 Step2 请求。测试不调用 LLM、不读取 Gold。统一控制器 `wrj_experiments/run_step2_ablation_batch.py` 依次组织两个 Prompt 对照及后续 Exp5、Exp6；实际运行产物写入 `wrj_results/exp_step2_prompt/` 的新 run ID，不覆盖历史实验。
