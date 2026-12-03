# Exp1 — 完整 TEXT(E,V) 单步推理

- 状态：已有真实运行入口；尚待本地 LLM 实验。
- 目标：作为全图对照组，保持完整 E 和 V、原 query 和 system 提示。
- 路由：`direct`（强制单步）；若完整请求超过模型上下文预算，记录 `context_error`，不会自动转入子图方案。
- 不执行地标定位，不使用 Step 1 的结果，也不进行类别或关系筛选。
- 公共数据、模型和请求参数继承上层 `common_config.json`，评估仍统一使用最终 target ID 集合与真实请求 token 数。

```bash
# 从项目根目录执行；输出进入 wrj_results/exp1_full_text/<run_id>/
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp1_full_text/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp1_full_text/run.py
```
