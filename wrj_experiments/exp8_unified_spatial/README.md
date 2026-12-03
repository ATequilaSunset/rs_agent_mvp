# Exp8：固定 HBB / OBB / SAM3 多源 Graph 的统一下游实验

## 目标与范围

固定上游感知，不再因问题或实验组重复选择工具。每张图像先独立执行 HBB、OBB 及 HBB 引导的 SAM3，以相同关联规则生成一份标准 Spatial_v2 Graph；同一图像的所有问题、所有下游条件读取完全相同的冻结图。源 Pilot 数据、`lz_results`、历史 Exp1–Exp7 不覆盖。Exp8 的运行配置和公共工具独立于历史 Center50 运行器。

```mermaid
flowchart TD
    I[55张去重后的原始图像] --> H[固定 HBB 观测]
    I --> O[固定 OBB 观测]
    H --> S[固定 HBB-guided SAM3 掩膜]
    H --> G[Spatial_v2 原生融合]
    O --> G
    S --> G
    G --> F[冻结每图一份 Graph + 哈希]
    Q[Center50 原题 + 最新 Pilot27] --> F
    F --> A[A：完整图直接推理]
    F --> B{B/C：规模和上下文路由}
    B -->|简单图| D[同A的直接请求]
    B -->|复杂图| R[查询角色解析]
    R -->|可支持| L[Step1：仅角色定位描述 + E]
    R -->|无固定地标/未支持语义| U[显式暂不支持]
    L -->|B| P[原始地标关联边并集]
    L -->|C| T[角色/类别/所需关系筛选]
    T --> K[安全方向去重与可逆输运编码]
    P --> E2[Step2：目标任务推理]
    K --> E2
    A --> Y[独立统一答案协议与评分]
    D --> Y
    E2 --> Y
```

## 数据准备（先上游一次，再只跑下游）

正式数据准备目录：`dataset/DIOR_unified_spatial/benchmark_77/`，包含原 Center50 全部50道原题及最新 Pilot27 全部27道（77道问题、55张独立图像）。两者有9张相同图像，逐文件哈希一致才合并；这些图像只执行一次上游构图，不因题目来源分成两种 Graph。最初的 Pilot-only 根目录准备产物仍保留供历史查看，不作为新版主要输入。历史按题选择工具的图只作覆盖审计或部分结构预览，不拼接为正式冻结数据。

- `images.jsonl`：图像 ID、路径、尺寸和哈希。
- `queries.jsonl`：公开 `sample_id/task_id/image_id/query/answer_kind/source_dataset`，不含答案及 private plan。
- `plan.json`：固定工具、配置、输入清单。
- `inventory.json`：历史观察覆盖，不能视作固定三源结果。
- `versions/<version_id>/observations/`：每图三个真实工具原始结果和必要掩膜文件。
- `versions/<version_id>/graphs.jsonl`：每图唯一 `{image_id,TEXT}`。
- `versions/<version_id>/manifest.json`：完整且通过验证才标记 frozen，保存图、问题、图像和采集清单哈希。

融合直接调用 `rs_agent.spatial_graph.spatial_nodes` / `build_spatial_graph`；保持原生 Spatial_v2 的 E、V、metadata 及测量来源，不把不同问题的旧 ID 合并。当前固定融合的 bbox/center 优先级与历史 HBB 真值可能不同；正式报告明确为预测图到原数据草稿答案的任务成绩，同时单独统计下游处理成本。

## 三组主对照（不再新增大量组合）

| 条件 | 简单图 | 复杂图 |
|---|---|---|
| A_full | 完整图 | 完整图；超过上下文显式失败 |
| B_landmark | 与 A 完全相同请求 | 角色定位 + 原始地标关联边并集（必要的候选对证据保守保留） |
| C_optimized | 与 A 完全相同请求 | 与 B 相同定位请求/预算，随后按任务角色/类别/关系类型筛选、安全去重并可逆编码 |

默认规模阈值 E>15 或 V>200 或完整请求加回答预算无法容纳。定位只接收参照描述及 E，不接收原问题后续目标条件、V 或答案；单地标/独立多地标/依赖多地标生成预算分别1024/1536/2048，B/C 一致。没有固定地标或未定义语义的复杂查询明确延期，不静默当作单地标。查询计划为公开 Pilot 题型的严格文本模板 + 可验证旧方向语法：原 Center50 的50题全部可构造角色计划，Pilot27中25题可构造，SR15全局无地标、SR16有向朝向（不能由无向长轴保证）明确不支持复杂分支；不宣称通用自然语言解析能力。

关系方向与类型严格以原图语义为准：center 左右上下互逆，中心距离/角差/交集/IoU 可使用原有对称证据；`dist_box_px`、`mask_coverage_fraction`、实际有向拓扑关系不能任意反转。掩膜筛选保留相关原始交集面积及属性证据；缺失边/测量不等价否定。保持全 E，不提前按具体距离/位置或候选值求解答案。C 保留真实选中边列表及原始索引；压缩只是输运编码，解码逐项精确还原选中关系；真实 tokenizer 计数包含编码说明，压缩无收益时回退到普通投影视图。

## 答案与评估

沿用 `spatial_answers_v2` 公共输出结构（`answer_type/answer/evidence/reason`，可选 reference_ids/relation）：对象、有序对象、布尔和面积数值直接调用现有 `spatial_downstream.decode_spatial_response`，保留原生证据、拓扑/轴及面积算术校验。原协议尚不支持的 count、direction、distance 仅在 Exp8 增加同结构的 typed 扩展，仍调用原有事实校验器，不修改上游协议。基于模型实际可见的、解码后的 Graph 核验引用边及节点属性，不拿隐藏的完整图补错误证据，也不修复答案。证据核验不等于对最终答案逻辑充分性的完整证明。

只在全部选定条件有终止记录后分别读取 Center50 标注和最新版 Pilot 草稿；原始题目/答案类型改变则标记不匹配，不将旧答案硬套新题。Center50 保持50题无序目标集合评价，但预测 Graph ID 不等于标注 ID，必须将预测目标映射为原图像素框和类别，使用完整一对一类别一致且 IoU≥0.5 匹配。Pilot 未完成分割真值或其他 pending 样本独立标记 unscored，现有 XML 草稿待人工复核；有序框逐项 IoU≥0.5，无序框一对一匹配，数量/方向/布尔与整数面积精确比较，距离固定1px绝对容差。报告 Center50、Pilot27 各自的准确率、评分覆盖、Token 与耗时，再给明确分母的组合指标。失败、拒答、截断计错于可评分范围。统一预测图的 bbox/center 可能不同于原 Center50 HBB 标注，因此不得与过去在 GT Graph 上的分数直接作公平对照，也不宣称独立泛化。

## 文件及运行命令

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python

# 已完成：纯离线准备及覆盖审计
"$PY" wrj_scripts/prepare_exp8_benchmark77.py --prepare --inventory

# 纯离线结构预检；仅使用已有真实历史 Graph 的覆盖子集，禁止正式推理
"$PY" wrj_experiments/exp8_unified_spatial/run.py --preview-existing --dry-run --run-id preflight_preview_new

# 后续：确认 CUDA 可见设备后，仅采集一次固定三源结果（不会自动执行）
"$PY" wrj_scripts/prepare_exp8_benchmark77.py --collect --version-id fixed_v1 --device 0
# 在完整 collection 的基础上离线融合，冻结数据
"$PY" wrj_scripts/prepare_exp8_benchmark77.py --build --version-id fixed_v1

# 同一正式 Graph 版本的结构预检和真实三组下游
"$PY" wrj_experiments/exp8_unified_spatial/run.py --version-id fixed_v1 --dry-run --run-id preflight_fixed_v1
"$PY" wrj_experiments/exp8_unified_spatial/run.py --version-id fixed_v1 --run-id live_fixed_v1
```

真实运行仅在存在冻结完整三源版本和兼容本地模型服务时进行；本入口不启动 GPU 检测或模型服务。所有输出放在 `wrj_results/exp8_unified_spatial/<run_id>/`，拒绝覆盖。模型配置独立保存为 `model_config.json`。

实现：`prepare_exp8_benchmark77.py`（新版77题数据准备，复用 `prepare_exp8_unified.py` 的固定采集及构图）、`spatial_query_roles.py`（角色计划）、`spatial_subgraph_projection.py`（严格原始边筛选/编码）、`spatial_adaptive_pipeline.py`（路由及阶段 Prompt）、`run_exp8_unified.py`（三组运行）、`exp8_benchmark_scoring.py`（两来源独立评分）、`exp8_runtime.py`（独立运行工具）。

本次只构造文件并离线核验。没有启动任何真实上游/LLM运行，没有生成虚假的正式 Graph 或准确率。

## 本次离线核验结果（77题新版）

- 当前原生 Spatial_v2 与 Exp8 各模块专项测试合计50/50通过（项目 rs_agent 环境）。
- 全77题 [Query 计划核验](../../wrj_results/exp8_unified_spatial/preflight_benchmark77_roles_001/summary.json)：Center50 50/50 可生成角色计划，Pilot27 25/27 可生成。无 LLM、无 Gold。
- 旧 Pilot-only 预检仍保留 [preflight_existing_graphs_003](../../wrj_results/exp8_unified_spatial/preflight_existing_graphs_003/summary.json)。新版[历史 Graph 预检](../../wrj_results/exp8_unified_spatial/preflight_benchmark77_existing_001/summary.json) 已通过，覆盖14张图像、36道题（Center50 中共享的9题 + 最新Pilot27）。B/C 各17个可枚举复杂查询、495种假设绑定均无异常或观察到的超限；另1题超出枚举上限。剩余41张图像没有使用旧 GT 图或伪造观测替补。正式55图需完成统一采集后重新做完整预检。
- 真实历史 SR29 的只读结构测试7E，320→170→16原始边；所选边可精确编码/解码（不是模型正确率）。
- 预览和正式输入入口严格区分；没有 `versions/<version_id>/manifest.json` 的 frozen 数据时，正式实验拒绝运行。
