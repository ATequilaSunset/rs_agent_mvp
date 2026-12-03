# 阈值自适应地标子图筛选 v2

小图全图直答，大图使用 Exp2-v2 的地标定位与子图；节点阈值15、边阈值200保持不变。

## 控制变量

- 对照原始组：`exp3_adaptive_threshold`。数据集、样本顺序、模型和生成参数沿用上层 `common_config.json`。
- 仅采用 v2 公共回答 prompt；两步分支额外采用 v2 E-only 定位 prompt 与四字段 JSON 协议。
- 保留原始 E，双向 incident V 原边筛选；不加入类别边过滤、地标语义纠正、重试或 thinking/阈值调整。
- 坐标、距离与 ID 语义保持原数据协议；Gold 仅用于生成结束后的评分。

## 运行

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold_v2/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp3_adaptive_threshold_v2/run.py
```

结果自动写入 `wrj_results/exp3_adaptive_threshold_v2/<run_id>/`。不覆盖 v1 产物。
