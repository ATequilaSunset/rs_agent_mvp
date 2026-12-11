# WRJ 空间推理实验入口

当前上游与下游统一使用 `spatial_v2`（E 为对象节点，V 为关系字典）以及已有的 `spatial_answers_v2` 答案协议。新实验直接读取真实上游的 `graph.jsonl`；不再在 WRJ 中另造图协议、GT 替代构图或将关系转换成旧列表格式。

统一的直接 / 单地标 / 多地标三路径入口：

```bash
/data/wgq/anaconda3/envs/rs_agent/bin/python wrj_experiments/exp7_landmark_roles/run.py \
  --input lz_results/exp1/upstream/graph.jsonl --dry-run --run-id spatial_check
```

详见 [WRJ 当前运行说明](../wrj_scripts/README.md)。原 Exp1–Exp7 的旧协议消融实验源码及配置已完整归档至 [源码归档目录](../wrj_scripts/archive/)；本目录其余旧实验配置和报告用于历史查阅，原结果全部保留在 `wrj_results/`，不作为新的运行入口。

## Exp8 固定多源 Graph

[Exp8](exp8_unified_spatial/README.md) 已构造独立实验文件：先将 HBB、OBB、SAM3 固定观测融合为每图唯一的 Spatial_v2 Graph，再设置 A 完整图、B 地标关联、C 任务筛选/压缩三个下游条件。正式数据仍待固定三源采集；历史 Graph 仅用于离线结构预检。Exp8 原生支持的答案类型复用 `spatial_answers_v2` 解码，count/direction/distance 仅作同结构扩展，不修改现有上游协议和归档代码。

## Exp9 角色化定位与语义核验

[Exp9](exp9_spatial_roles/README.md) 是 Exp8 的独立下游迭代，共用原 Center50 + 最新 Pilot27（77题/55图）的冻结数据；增加角色候选与属性筛选、模型绑定语义校验、无地标属性任务、有限多目标组和 typed 见证核验。同一问题 B/C 默认共享真实 Step1 定位，区分物理调用与各组组合成本。只完成代码构造及单元测试，本轮未开展任何真实实验或正式预检。
