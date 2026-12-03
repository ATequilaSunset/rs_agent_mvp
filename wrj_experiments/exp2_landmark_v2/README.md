# 固定两步地标关联边筛选 v2

所有题固定两步：采用更聚焦的 E-only 地标定位和结构化输出，再对原始关联边子图回答。

## 控制变量

- 对照原始组：`exp2_landmark`。数据集、样本顺序、模型和生成参数沿用上层 `common_config.json`。
- 仅采用 v2 公共回答 prompt；两步分支额外采用 v2 E-only 定位 prompt 与四字段 JSON 协议。
- 保留原始 E，双向 incident V 原边筛选；不加入类别边过滤、地标语义纠正、重试或 thinking/阈值调整。
- 坐标、距离与 ID 语义保持原数据协议；Gold 仅用于生成结束后的评分。

## 运行

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp2_landmark_v2/run.py --dry-run
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp2_landmark_v2/run.py
```

结果自动写入 `wrj_results/exp2_landmark_v2/<run_id>/`。不覆盖 v1 产物。
