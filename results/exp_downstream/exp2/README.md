# exp2：12995 的 Qwen3-32B thinking 重测

## 实验结果

| 项目 | 结果 |
|---|---|
| 输入 | 同一份 graph，11节点、400边；原system/user消息保持一致 |
| 本次 thinking target_ids | `["o005", "o002"]` |
| 图规则正确target_ids（近到远） | `["o002", "o001"]` |
| 答案集合与gold匹配 | False |
| 上次 no-think target_ids | `["o005", "o006"]` |
| 上次答案集合与gold匹配 | False |
| 实际思考输出 | 1968字符；reasoning_content原文单独保存 |
| 结束原因 | stop |
| 严格最终JSON格式通过 | True |
| TP / FP / FN | 1 / 1 / 1 |
| 生成耗时 | 63.991秒 |

评分口径：同类别、连续坐标IoU≥0.5、最大一对一匹配；问题不要求输出顺序，按集合比较。gold只用于生成结束后的评分和可视化，不进入模型请求。

## 配置与可比性

thinking采用模型本地README推荐的temperature=0.6、top_p=0.95、top_k=20、min_p=0，seed=42，输出预算16384 tokens。输入与输出总预算不超过30720。

本次未使用response_format，以免当前vLLM 0.8.5 V1的结构化输出约束阻断思考token；最终content单独做严格JSON/节点ID校验，任何仅去除代码围栏的解析都会明确记录。

实际解析方式：strict final-content JSON。

本次是单次thinking模式能力重测，不是只改变thinking开关的严格单因素消融；采样参数、输出预算和格式约束也与上次不同，不能据此估计稳定正确率。

## 文件索引

- [input_graph.md](input_graph.md)：节点、派生量、边类型及全部400条边的Markdown表格。
- [input_record.json](input_record.json)：原始输入graph记录；request.json是实际API请求。
- [llm_thinking.txt](llm_thinking.txt)：Qwen实际输出的思考字段原文，未由助手重写。
- [llm_final_answer.txt](llm_final_answer.txt)：最终content原文。
- [response.json](response.json)：完整API响应（含reasoning_content、content及usage）。
- [summary.json](summary.json)：答案提取、IoU匹配和评估指标。
- [think_error_analysis.md](think_error_analysis.md)：本次思考中的有向边、方位阈值和距离口径错误分析。
- [12995_think_comparison.png](12995_think_comparison.png)：原图检测及两次答案与gold的对照。
- [12995_graph_relations.png](12995_graph_relations.png)：问题相关graph子图、方向筛选与距离排序。
- [question_geometry.md](question_geometry.md)：生成后独立核验的候选节点与几何规则，不属于模型输入。
- [detection_bbox_vs_obb.png](detection_bbox_vs_obb.png)：原始水平bbox/OBB对照。

## 复现

```bash
conda activate rs_agent
python scripts/start_planner.py --gpus 0,1 --max-model-len 30720 --reasoning-parser deepseek_r1
python scripts/run_exp2_think.py
python scripts/stop_planner.py
```

已有response.json时脚本拒绝重复采样；`--render-only`仅从已有响应恢复分析和图件。首次实验产物不会自动被新一轮采样覆盖。

## 执行中断记录

首次客户端推理进程以143退出，未收到或保存完整响应；随后以独立后台进程重新请求。中断记录见 [interrupted_attempt.json](interrupted_attempt.json)。本报告使用唯一一份完成的响应，没有按答案正确性筛选或重复采样。

## 服务状态

本次临时Qwen服务已关闭，GPU释放记录见 [service_shutdown.json](service_shutdown.json)。环境版本见 [runtime_versions.json](runtime_versions.json)。
