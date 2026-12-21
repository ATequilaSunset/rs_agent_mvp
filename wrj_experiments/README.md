# WRJ 空间推理实验入口归档

> 当前问答入口为 [rs-downstream](../docs/qwen4_architecture.md)。以下内容按实验时间保留，文中旧命令对应[改造前源码](https://github.com/ATequilaSunset/rs_agent_mvp/tree/7bf167bf3aadd81feff5adcd09ae16f585556c9d)。

## 历史主线与最终对比实验

**当前优先提升 Qwen4 方案的实际答题能力。** 先固定上游输出，在同一批开发样本上改进下游。逐题检查参照物是否选对、每个限制条件是否有证据、最终答案是否符合题意。若错误来自上游漏取证，单独记录，在下一轮固定下游后再改上游。

例如，`q0329` 要求统计在路上的车辆。空间图中有 16 个车辆节点，但缺少判断车辆是否位于道路上的证据。下游应识别缺失的位置条件。另用有位置证据的样本检查模型能否筛出并数对目标，避免靠增加弃答获得表面改善。

按各题型的评分规则，用离线标注评估全部开发样本，保留失败和弃答样本，同时报告分题型表现、弃答率和缺少证据却给出确定答案的比例。工程测试和图内证据校验单独记录。方案选择优先看答题质量，耗时和 token 消耗作为辅助指标。

**最终对比实验**安排在主方案实验全部完成、方案定型之后。届时对比 Qwen3 与 Qwen4 的下游表现。两组使用同一批问题、相同的上游空间图、推理策略和评分规则，分别使用各自的原生模型模板。记录生成预算、上下文超限和运行配置，报告整体与分题型得分、弃答率、耗时和 token 消耗。

## 运行入口

当前上游与下游统一使用 `spatial_v2`（E 为对象节点，V 为关系字典）以及已有的 `spatial_answers_v2` 答案协议。新实验直接读取真实上游的 `graph.jsonl`；不再在 WRJ 中另造图协议、GT 替代构图或将关系转换成旧列表格式。

当前 Qwen4 分步实验沿用 [Exp9 入口与推理流程](exp9_spatial_roles/README.md)。从项目根目录可只指定一个样本。

```bash
/data/wrj/sr_harness/bin/python -B wrj_experiments/exp9_spatial_roles/run.py \
  --version-id fixed_20261208_001 --run-id exp9_single_001 \
  --sample-id dior-center-15624 --condition C_optimized
```

详见 [WRJ 当前运行说明](../wrj_scripts/README.md)。原 Exp1–Exp7 的旧协议消融实验源码及配置已完整归档至 [源码归档目录](../wrj_scripts/archive/)；本目录其余旧实验配置和报告用于历史查阅，原结果全部保留在 `wrj_results/`，不作为新的运行入口。

## Exp8 固定多源 Graph

[Exp8](exp8_unified_spatial/README.md) 已构造独立实验文件：先将 HBB、OBB、SAM3 固定观测融合为每图唯一的 Spatial_v2 Graph，再设置 A 完整图、B 地标关联、C 任务筛选/压缩三个下游条件。正式数据仍待固定三源采集；历史 Graph 仅用于离线结构预检。Exp8 原生支持的答案类型复用 `spatial_answers_v2` 解码，count/direction/distance 仅作同结构扩展，不修改现有上游协议和归档代码。

## Exp9 角色化定位与语义核验

[Exp9](exp9_spatial_roles/README.md) 使用 Center50 和 Pilot27 的冻结数据，支持角色候选与属性筛选、地标绑定校验、无地标属性任务、多目标组和证据核验。同一问题的 B/C 默认共享相同的 Step1 定位请求，区分真实调用与各组组合成本。[Qwen4 结果](../qwen4_experiments/exp9_spatial_roles/) 和原实验记录分别保存。
