# Exp7：native spatial_v2 自适应地标推理

本入口与上游共享现有 spatial_v2 图协议、原生 typed answer 校验；原 Center-v1 Exp7 历史程序已归档。直接使用真实上游 graph.jsonl，适用全图、独立单地标、多地标位置任务。不能安全投影的任务保留完整图。没有重新检测、重新构图或更改上游测量字段。

```bash
/data/wrj/sr_harness/bin/python wrj_experiments/exp7_landmark_roles/run.py \
  --input lz_results/exp1/upstream/graph.jsonl --dry-run --run-id upstream_preview
```

去掉 `--dry-run` 后，整个批次共用一个本地 Qwen4 实例，结束后自动释放。结果目录需要使用新的 run ID。参见 [统一运行说明](../../wrj_scripts/README.md)。
