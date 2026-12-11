# 冻结知识库：8 个 test 样本 A/B/C 诊断

保持知识库 v0.1.0 冻结，排除之前 exp6 的样本。仅根据 query 的最近/最远、k、方位类型和参照类型做 seed=42 的贪心覆盖选题，最近/最远各四题；未利用 gold、预测、节点数量或正确率选题。
每题三组保留相同原始 user.content 和 E/V 排列；A 原 system，B 追加固定流程，C 追加冻结检索规则。全部条件结束后才读取 gold。

Qwen3-32B thinking，temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=11487，上下文 40960、BF16、TP=2、deepseek_r1。每条件一次，无自动重试；超上下文显式失败，不裁剪。

## 总体结果

| 条件 | 严格集合正确 | 去单层围栏后集合正确 | 辅助 micro P/R/F1 | null | 无效/上下文失败 |
|---|---:|---:|---|---:|---:|
| A 原输入 | 2/8 | 2/8 | 1.000/0.250/0.400 | 3 | 0 |
| B 固定流程 | 0/8 | 0/8 | 0.000/0.000/0.000 | 3 | 1 |
| C 检索规则 | 1/8 | 1/8 | 1.000/0.083/0.154 | 3 | 1 |

主评分为原始内容严格 JSON。辅助分析统一只移除唯一外层 Markdown 围栏，不改 ID；两种结果分开保存。所有八题保持在各组分母中。

## 逐题目标命中（辅助解析）

| 样本 | query | E/V | 规则充分 | A | B | C |
|---|---|---|---|---|---|---|
| [15114](samples/dior-15114-distance_top_k/comparison.png) | 找到最左侧那个港口右上方最远的两艘船。 | 20/1361 | True | 2/2 (['o020', 'o018']) | context_error | context_error |
| [16924](samples/dior-16924-distance_top_k/comparison.png) | 找到田径场右上方最远的两座桥梁。 | 5/80 | False | 0/2 ([]) | 0/2 ([]) | 0/2 ([]) |
| [17147](samples/dior-17147-distance_top_k/comparison.png) | 找到距离那辆车最远的一块棒球场。 | 2/8 | False | null | null | null |
| [18001](samples/dior-18001-distance_top_k/comparison.png) | 找到最上方那个篮球场下方最近的一块网球场。 | 6/102 | True | 1/1 (['o006']) | 0/1 (['o005']) | 1/1 (['o006']) |
| [15776](samples/dior-15776-distance_top_k/comparison.png) | 找到距离最下方那座桥梁最近的一座桥梁。 | 1/0 | False | 0/1 ([]) | 0/1 ([]) | 0/1 ([]) |
| [18609](samples/dior-18609-distance_top_k/comparison.png) | 找到最上方那台风力发电机右下方最远的一台风力发电机。 | 0/0 | False | null | null | null |
| [19503](samples/dior-19503-distance_top_k/comparison.png) | 找到最下方那艘船的左上方最近的三艘船。 | 3/24 | False | 0/3 ([]) | 0/3 ([]) | 0/3 ([]) |
| [19996](samples/dior-19996-distance_top_k/comparison.png) | 找到最上方那台风力发电机下方最近的一台风力发电机。 | 0/0 | False | null | null | null |

“规则充分”表示能从当前图和 query 唯一确定参照及几何 top-k，且图规则答案与 gold 匹配。它在所有请求结束后核验，不用于选题。答案节点覆盖充分本身不保证参照物或几何排序充分。
规则充分子集共 2 题：['dior-15114-distance_top_k', 'dior-18001-distance_top_k']。

三组共同可运行子集共 7 题：['dior-15776-distance_top_k', 'dior-16924-distance_top_k', 'dior-17147-distance_top_k', 'dior-18001-distance_top_k', 'dior-18609-distance_top_k', 'dior-19503-distance_top_k', 'dior-19996-distance_top_k']。完整八题分母结果保留上下文失败，公平配对的共同可运行指标见各条件 common_runnable_*_metrics。

其中共同可运行且图规则充分的交集仅 1 题：['dior-18001-distance_top_k']；不能据此估计总体推理准确率。

## 证据和失败类型

- dior-15114-distance_top_k：图核验=determinate，图规则与 gold 匹配=True；A=correct；B=context_error；C=context_error
- dior-16924-distance_top_k：图核验=reference_ambiguous，图规则与 gold 匹配=False；A=input_missing_gold_answer_nodes,graph_oracle_unavailable:reference_ambiguous,requested_count_not_met；B=input_missing_gold_answer_nodes,graph_oracle_unavailable:reference_ambiguous,requested_count_not_met；C=input_missing_gold_answer_nodes,graph_oracle_unavailable:reference_ambiguous,requested_count_not_met
- dior-17147-distance_top_k：图核验=reference_not_observed，图规则与 gold 匹配=False；A=graph_oracle_unavailable:reference_not_observed,abstained；B=graph_oracle_unavailable:reference_not_observed,abstained；C=graph_oracle_unavailable:reference_not_observed,abstained
- dior-18001-distance_top_k：图核验=determinate，图规则与 gold 匹配=True；A=correct；B=model_failed_with_rule_sufficient_graph,selected_ineligible_nodes；C=correct
- dior-15776-distance_top_k：图核验=fewer_known_candidates_than_k，图规则与 gold 匹配=False；A=graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met；B=graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met；C=graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met
- dior-18609-distance_top_k：图核验=empty_graph，图规则与 gold 匹配=False；A=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained；B=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained；C=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained
- dior-19503-distance_top_k：图核验=fewer_known_candidates_than_k，图规则与 gold 匹配=False；A=input_missing_gold_answer_nodes,graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met；B=input_missing_gold_answer_nodes,graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met；C=input_missing_gold_answer_nodes,graph_oracle_unavailable:fewer_known_candidates_than_k,requested_count_not_met
- dior-19996-distance_top_k：图核验=empty_graph，图规则与 gold 匹配=False；A=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained；B=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained；C=input_missing_gold_answer_nodes,graph_oracle_unavailable:empty_graph,abstained

## 产物与解释边界

- [8 题框总览](all_samples_overview.png)
- [逐题结果矩阵](result_matrix.png)
- [完整汇总](summary.json)
- [选题算法与轨迹](selection.json)
- [预先保存的请求计划](plan.json)
每题目录含原图记录、检索命中和规则正文、A/B/C 请求、完整模型响应、思考文本、最终答案、严格/辅助预测与评分、图规则核验和 PNG/SVG 可视化。
这是已知 test 池中的八题、单 seed 的开发性诊断，不是独立未见最终测试。结果不能证明总体效果、固定排序策略或模型内部机制。C 同时改变内容细节和长度，不能把差异全部归因于检索。
知识库不能恢复当前图缺失的目标或参照物；这些限制与模型在规则充分图上的错误分开记录。图规则审计对未核实类别词、参照歧义、候选不足 k 和并列保持不可判定，不强行制造标准答案。

运行：`python scripts/run_kb_test8.py`；已有请求时拒绝重复采样。重绘：`python scripts/run_kb_test8.py --render-only`。

## 本轮观察

完整八题的集合正确数为 A=2、B=0、C=1；共同可运行七题为 A=1、B=0、C=1。没有观察到知识库相对原输入的提升。图规则充分且共同可运行的交集仅一题，不足以估计一般推理效果。详见 [结果分析](analysis.md)。

实际执行 22 次模型请求，另两项为预检上下文超限。实际 API token 与耗时汇总见 [execution_statistics.json](execution_statistics.json)；summary 中 total_input_tokens 包含预定义但未发送的超限输入。
