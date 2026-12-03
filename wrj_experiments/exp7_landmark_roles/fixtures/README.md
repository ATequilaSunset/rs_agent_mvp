# Exp7 三路径 / 多地标开发结构夹具

本目录包含 **合成、确定性** 的小型开发验证用例，不是新的真实遥感数据集或独立测试集。合成坐标、对象类别、角色描述均由本目录的构造脚本明确给定；所有关系根据 Center50 的旧版 center_v1 语义生成（含 `center`、水平 `bbox`、双向严格方位边和中心欧氏距离）。原始 Center50 的文件未修改。

- `input.jsonl`：9条旧版 `{id,messages}` 输入，用户消息仅含 `query,TEXT(E,V)`；system 模板取自原始 Center50，不包含答案、地标ID或预期路由。
- `gold.jsonl`：独立几何规则计算的标签，每条标注预期路由；7条可解题标注 `landmarks`（`L1/L2/L3 → ID` 映射）、`reference_ids` 与 `target_ids`，2条暂不支持题只标注路由、不标最终答案。推理结束之后才可用来评分，不进入模型请求、路由或筛选。
- `verify_pipeline.py`：离线 mock 集成检查；用夹具标签模拟模型返回值，仅验证路由、调用次数、Prompt 输入隔离、角色绑定和 E/V 证据保留；不调用 LLM。
- `build_fixtures.py`：确定性构造与完整性验证脚本；根据明确给定的参照类别和极值条件独立确定真值，根据几何计算所有目标满足的方位交集，验证各候选的关联边和真值一致。`--write` 仅生成缺失文件，不覆盖已有产物。

| 用例 ID | 图规模 / 路由 | 用途 |
|---|---|---|
| `fixture-direct-two-roles` | 简单 / direct | 含两个地标的小图不产生额外定位调用 |
| `fixture-complex-single-role` | 复杂 / single_landmark | 单地标分支兼容 |
| `fixture-multi-cross-category` | 复杂 / multi_landmark | 两个不同类别地标、以目标为主体的联合约束 |
| `fixture-multi-same-category` | 复杂 / multi_landmark | 同类地标以不同极值条件区分角色 |
| `fixture-multi-target-matches-reference` | 复杂 / multi_landmark | 目标与地标同类别，须排除两个地标自身 |
| `fixture-multi-three-roles` | 复杂 / multi_landmark | 三地标约束交集，不可只保留前两个地标 |
| `fixture-multi-unique-diagonal` | 复杂 / multi_landmark | 唯一参照和双轴方位 |
| `fixture-unsupported-dependent` | 复杂 / unsupported | 依赖式地标，需要距离证据，不得降级为错误的单地标 |
| `fixture-unsupported-no-landmark` | 复杂 / unsupported | 全局最远对象任务，无固定参照 |

小图8个节点、168条边；复杂图16个节点、718条边（共享场景减少无关变量，存在同轴中心因此不生成该轴严格方位）。复杂分支由默认阈值 `E>15 或 V>200` 触发。

在项目根目录离线验证：

```bash
python3 wrj_experiments/exp7_landmark_roles/fixtures/build_fixtures.py
python3 wrj_experiments/exp7_landmark_roles/fixtures/verify_pipeline.py
```

验证通过仅证明构造与结构真值可复现，**不代表 LLM 实际准确率**。真实推理和预检结果应另存到 `wrj_results/exp7_landmark_roles/` 的新 run ID 下。
