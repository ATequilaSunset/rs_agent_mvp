# center50 A/B/C 实验结果

| 条件 | 严格集合/50 | 新图/49 | 12995控制/1 | 辅助剥围栏集合/50 | 距离题顺序/40 | 计划输入tokens | 已观测输出tokens | 已观测生成秒 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 48/50 | 47/49 | 1/1 | 48/50 | 39/40 | 61583 | 32780 | 1349.48 |
| B | 50/50 | 49/49 | 1/1 | 50/50 | 40/40 | 66433 | 33284 | 1364.54 |
| C | 50/50 | 49/49 | 1/1 | 50/50 | 40/40 | 222465 | 30348 | 1262.47 |

[图文入口](index.html) · [结果分析](analysis.md) · [逐题CSV](comparisons.csv) · [汇总JSON](summary.json)

严格集合为主，围栏归一化为辅助；50题/49新图/12995控制均分列，所有终态失败保留。

源数据：`/data/lz/pythonProjects/RS_Agent_MVP/dataset/DIOR_center_relative_50`；知识库：`v0.2.0_center`。

离线重算与重绘：`python scripts/analyze_center50_experiment.py --output-dir /data/lz/pythonProjects/RS_Agent_MVP/results/exp_downstream/kb_center50_001`。该命令不调用模型，且仅在150条attempt全部终态后读取gold。
