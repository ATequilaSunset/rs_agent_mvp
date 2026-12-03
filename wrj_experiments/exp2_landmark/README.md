# Exp2 — 固定两步地标关联边筛选

- 状态：已有真实运行入口；尚待本地 LLM 实验。
- 目标：隔离“地标关联边筛选”的效果，所有样本固定执行地标分支。
- Step 1：只向模型发送 query 和全量 E，解析唯一地标 ID；无地标或歧义时显式延期。
- Python：保持 E 不变、仅保留 V 中所有与地标相接的原始入边和出边。
- Step 2：原 query + 子图 TEXT*；与 Exp1 使用相同答案模型与生成参数。
- 路由：`landmark`（强制两步），不根据阈值绕过 Step 1。即使小图也进入该分支，以便与 Exp3 比较阈值的贡献。
- 评估：地标准确率、最终答案准确率、两步合计输入/输出 token、总耗时与失败率。

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp2_landmark/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp2_landmark/run.py
```
