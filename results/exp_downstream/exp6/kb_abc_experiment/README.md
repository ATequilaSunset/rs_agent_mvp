# exp6：接入冻结知识库的 A/B/C 对照

本次实际运行三组 Qwen3-32B thinking，请求均保留同一原顺序 query/TEXT：7 个节点、152 条边。
A 原始 system；B 在其后追加已冻结方案中的固定流程；C 在其后追加冻结检索器产生的 knowledge_context。

问题：找到那辆车的左下方最近的三艘船。
图规则及 gold 的正确集合：`['o016', 'o011', 'o008']`。

知识库版本：v0.1.0；命中 19 条，顺序见 retrieval.json。
注入内容不含场景 ID、案例、正确答案、检索审计字段或来源快照。原知识库文件未修改，并保留完整快照。

## 实际结果

| 条件 | 模型目标 ID | 严格解析 | 严格 TP/3 | 去单层围栏后 TP/3 | 输入/输出 tokens | 耗时 |
|---|---|---|---:|---:|---|---|
| A 原输入 | `['o011', 'o008', 'o004']` | invalid_response | 0/3 | 2/3 | 4186/517 | 31.781s |
| B 固定简短流程 | `['o016', 'o011', 'o008']` | valid | 3/3 | 3/3 | 4283/711 | 39.956s |
| C 冻结知识库检索 | `['o016', 'o011', 'o008']` | valid | 3/3 | 3/3 | 7667/1426 | 77.634s |

主评分沿用严格 parse_target_ids：Markdown 围栏也会导致 invalid_response。辅助分析仅统一去除唯一外层围栏，不修改任何 ID；用于区分格式遵循与目标选择。两套原始评分分别保存在各组 summary.json 中。
A 与历史原顺序运行的完整 message 一致：True。

## 方法与控制

Qwen3-32B BF16、TP=2、max_model_len=40960、deepseek_r1，enable_thinking=true。
temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=11487；无 response_format 干预。
每组采样一次，自动重试为 0，不按正确性重采样。全部请求完成并保存后才读取 gold，模型不接收 gold。
三组的 user 消息逐字一致，E/V 次序、中心字段和坐标不变。输入保留既有实验的 center 扩展，没有将其迁移为标准三字段 schema。
输入加固定输出预算超过上下文时记录 context_error，不裁剪 TEXT 或知识条目。

## 结果解释的范围

这是已见单题、单 seed 的开发性对照，不代表整体准确率或稳定成功率。C 同时增加规则细节和上下文长度，不能把变化全部归因于检索。
格式合法性与选目标的改善分开解释；较长思考内容不自动等于推理正确。知识库未改变任何上游事实。

## 产物

- [框可视化](kb_abc_comparison.png) / [SVG](kb_abc_comparison.svg)
- [选择矩阵](selection_matrix.png)
- [汇总](summary.json)
- [实际检索及命中原因](retrieval.json)
- [实际注入的知识区块](knowledge_context.txt)
- [预先保存的计划与参数](plan.json)
- [A 思考内容](A_baseline/llm_thinking.txt)
- [B 思考内容](B_workflow/llm_thinking.txt)
- [C 思考内容](C_retrieved_kb/llm_thinking.txt)

每组目录还保存 request.json、response.json、最终答案、严格/辅助预测、完整评分和输入校验。
执行入口：`python scripts/run_exp6_kb_abc.py`；已有请求时拒绝重复采样。
重绘：`python scripts/run_exp6_kb_abc.py --render-only`。

## 本次观察

A 原输入的目标选择命中 2/3，B 固定流程与 C 知识库均为 3/3。本题尚未观察到知识库相对简短流程的额外选择收益；C 比 B 多 3384 个输入 tokens。详见 [结果分析](analysis.md)。
