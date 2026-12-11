# Exp8：固定多源 Spatial_v2 Graph 的下游对照结果

独立对应 `wrj_experiments/exp8_unified_spatial/`。正式输出只能在完整的三源数据版本冻结后生成；历史按题选择工具 Graph 只用于标记为 preview 的离线结构预检，不能作为正式实验数据集。

所有条件共享同一个固定图像 Graph 和 Query，结果存储于新 run ID 下，保留实际请求、响应、角色绑定、所选原始边、编码审计、用量和终止状态。Draft 评分仅在全部选定条件的真实推理终止后读取。缺少可核验草稿的样本单独报告，不填造准确率。

本次构造未运行 GPU 或 LLM；以未来实际 run 的 summary.json 为准。

新版主数据为原 Center50 + 最新 Pilot27，共77题/55张图像，读取 `dataset/DIOR_unified_spatial/benchmark_77/`。全77题 Query 规划见 [preflight_benchmark77_roles_001](preflight_benchmark77_roles_001/summary.json)。旧 Pilot-only 结构预检 [preflight_existing_graphs_003](preflight_existing_graphs_003/summary.json) 保留供历史查看，新版真实历史 Graph 预览 [preflight_benchmark77_existing_001](preflight_benchmark77_existing_001/summary.json) 覆盖14图36题，不混充完整数据。正式55图须先完成统一固定采集及冻结。
