# 完整 TEXT(E,V) 单步推理 v2

完整 TEXT(E,V) 单步回答；加入统一的类别→方向→距离→ID 检查指引。

## 控制变量

- 对照原始组：`exp1_full_text`。数据集、样本顺序、模型和生成参数沿用上层 `common_config.json`。
- 仅采用 v2 公共回答 prompt；两步分支额外采用 v2 E-only 定位 prompt 与四字段 JSON 协议。
- 保留原始 E，双向 incident V 原边筛选；不加入类别边过滤、地标语义纠正、重试或 thinking/阈值调整。
- 坐标、距离与 ID 语义保持原数据协议；Gold 仅用于生成结束后的评分。

## 运行

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp1_full_text_v2/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp1_full_text_v2/run.py
```

结果自动写入 `wrj_results/exp1_full_text_v2/<run_id>/`。不覆盖 v1 产物。
