# DIOR12995：使用当前下游和正确标注TEXT复测旧exp2

问题：找到最上方那架飞机左下方最近的两架飞机。

本轮直接导入原XML全部对象：11架飞机+1辆车，E为标准id/category/bbox，按XML顺序编号。没有使用旧检测图的框，没有按答案或方位预筛对象。
完整GT V共485条，按当前query+E独立确定参照，保留全部10个候选飞机→参照的关系，得到38条V。E原样保留。
当前A方案：原基础system，无知识库、无额外流程提示。模型只接收query和正确标注TEXT，不接收gold答案、landmark或selection_rule。

| 项目 | 结果 |
|---|---|
| 模型最终目标 | `['o002', 'o001']` |
| GT规则正确目标 | `['o002', 'o001']` |
| 严格输出格式 | valid |
| 答案集合正确 | True |
| TP/FP/FN | 2/0/0 |
| 实际返回思考内容 | True |
| finish_reason | stop |
| 输入/输出tokens | 1416/629 |
| 生成耗时 | 28.468秒 |

## 与旧exp2的关系

旧exp2 thinking选择['o005', 'o002']，命中1/2。旧输入是检测图；本轮是原XML正确标注。新旧ID体系不同，不能直接按同名节点判断同一对象。
本轮沿用当前A的Qwen3-32B、BF16/TP=2、deepseek_r1、think=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=4096、上下文40960。
旧exp2输出预算16384、上下文30720，同时输入图和边组织不同；这是当前整体方案的单样本能力复测，不是单变量消融或稳定正确率证明。只发起一次请求，自动重试为0，不按正确性重采样。
准备阶段解析任务JSON后只用白名单问题/图片/来源元数据；答案及其他解答字段在完整原始响应保存后才用于评分。参照物由query+E选择，模型后续筛选排序，故不是LLM独立参照定位实验。

## 文件

- [可视化PNG](12995_gt_star_retest.png)
- [可视化SVG](12995_gt_star_retest.svg)
- [实际输入graph.jsonl](graph.jsonl)
- [完整GT图](full_GT_graph.jsonl)
- [模型思考文本](llm_thinking.txt)
- [最终答案](llm_final_answer.txt)
- [完整响应](response.json)
- [评分汇总](summary.json)
- [投影记录](projection_audit.json)

执行：`python scripts/run_dior12995_gt_star.py`；已请求时拒绝重采样。重绘：`python scripts/run_dior12995_gt_star.py --render-only`。

## 本轮观察

当前A方案在正确标注TEXT上命中2/2，严格JSON合法，28.468秒生成629个输出tokens。输入含全部12个对象、10架候选飞机和38条候选到参照的边，没有预先剔除更近但不符合左下方的飞机。该单次结果说明当前方案能答对本例，不证明稳定性或某个单因素的独立贡献。
