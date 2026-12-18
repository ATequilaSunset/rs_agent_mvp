# WRJ 下游推理（统一 spatial_v2）

当前统一图协议为上游已经使用的 `spatial_v2`，不另建下游图协议，也不将 V 转为列表/三元组格式。直接读取上游 `graph.jsonl` 的 `messages[1].content`，其 `TEXT` 使用现有 `schema_version`、`E`、`V`、`metadata`。节点属性、来源与单位均保持不变。

## 当前主线 · Exp9

使用 [Exp9 入口](../wrj_experiments/exp9_spatial_roles/README.md) 运行 Qwen4 分步问答。模型和分词器由该实验的 [model_config.json](../wrj_experiments/exp9_spatial_roles/model_config.json) 指定，任务解析、定位、证据投影、回答和校验由原 `spatial_*_v9.py` 执行。

## 独立 Exp7 链路

[地标实验流程图](../docs/diagrams/qwen4_landmark.svg) · [共享模型与下游校验说明](../docs/qwen4_architecture.md)

- `landmark_pipeline.py`：调用上游共用的 `validate_spatial_graph`。共用现有 `prompts/downstream_spatial_system.txt` 和 `rs_agent.spatial_downstream` 的 `spatial_answers_v2` 答案校验。旧图及旧答案格式不进入新运行。
- `landmark_roles_query.py`：仅解析可明确判别的独立位置地标角色，不从图中选择答案。
- `landmark_roles_pipeline.py`：直接全图 / 单地标 / 多地标三种路径。小图直接推理；可安全识别的独立中心方位或距离任务可定位地标后投影。Step1 使用同一个 spatial_v2 图（保留 E、metadata、schema_version，V 为空）；Step2 仍使用同一图格式，V 仅筛选原始完整端点对的关系字典，保留交集、单位及对称性等测量。投影后重新调用同一图校验器；最终答案按模型实际可见的图进行证据验证。
- 面积、朝向、拓扑、依赖式多参照及其他未能安全解析的题不能通过裁剪丢掉必要证据：保留全图，超上下文预算时明确失败，不自动降级或采用旧协议。
- `run_landmark_roles_experiment.py` 为统一入口；`run_landmark_experiment.py` 和 `exp7_pilot_multi.py` 仅委托该入口，不再独立构图。默认需显式指定真实上游文件，不再默认读取 Center50 的旧 GT 图。

## 运行

地标实验默认读取 [公共配置](../wrj_experiments/common_config.json)，直接使用本地 Qwen4-35B-A3B 和六卡分片配置。全图、地标定位与投影后回答共用同一实例。预检仅加载 Qwen4 分词器。Exp8 和 Exp9 的冻结对照实验独立配置模型。

在项目根目录运行以下命令。

```bash
PY=/data/wrj/sr_harness/bin/python
# 结构、路由和真实 tokenizer 预算检查；不会调用下游 LLM
"$PY" wrj_experiments/exp7_landmark_roles/run.py \
  --input lz_results/exp1/upstream/graph.jsonl --dry-run --run-id spatial_check
# 实际下游推理，按配置加载一次本地 Qwen4，结束后释放
"$PY" wrj_experiments/exp7_landmark_roles/run.py \
  --input lz_results/exp4/upstream/graph.jsonl --run-id sr30_live
# 直接全图对照
"$PY" wrj_experiments/exp7_landmark_roles/run.py \
  --input lz_results/exp1/upstream/graph.jsonl --route-policy direct --dry-run --run-id spatial_full
```

可用 `--sample-id`、`--limit` 选择样本，`--max-nodes`、`--max-edges` 设置分流阈值。`--route-policy landmark` 尝试地标路径，但不安全的题仍保留全图。结果输出到 `wrj_results/exp7_landmark_roles/<run-id>/`，不得覆盖历史结果。默认不读 Gold；可显式提供已审核的 object-set Gold（`--gold`），使用类别/边界框 IoU 匹配，不比较 GT 与检测图的内部节点 ID。数值/布尔题不应使用目标集合 GT 评分。

## 不再使用的历史协议

早期 Center-v1 未版本化 E/V 图、列表关系边、专用 target_ids 模型应答及改编码的实验源码已完整归档到 `archive/legacy_center_v1_sources.zip`。历史数据和所有实验结果保留；旧的实验配置、文档仅供查阅，不再作为当前运行入口。禁止为了某一数据集或消融实验再定义新的 Graph 格式；新增测量字段和关系必须遵循现有 spatial_v2 合同及共用校验器。

**并行开发说明**：本次同步期间另有 Exp8 相关文件新增，未覆盖其独立开发中的源码；Exp8 的模型传输与答案协议需要单独检查是否满足上述统一约束。
