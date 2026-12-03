# Exp3 — 阈值自适应地标子图筛选

- 状态：已有真实运行入口；先前离线预检和单元测试已完成，尚待真实 LLM 准确率验证。
- 目标：在 Exp2 的基础上，避免小图额外的模型调用。
- 路由：`adaptive`。E ≤ 15 且 V ≤ 200、原始请求满足上下文预算时直接推理，其余进入唯一地标分支。
- 两阶段使用与 Exp2 相同的定位与子图投影逻辑；没有类别过滤或关系类型过滤。
- 通过本目录 `experiment.json` 修改阈值参数；每次运行记录配置快照。
- 评估：最终准确率、实际路由比例、两步合计 token 和耗时；与 Exp1/Exp2 采用相同样本。

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold/run.py
```

历史离线结果保留于 [wrj_results/landmark_adaptive_structural_001](../../wrj_results/landmark_adaptive_structural_001/report.md)，没有当作真实生成结果。
