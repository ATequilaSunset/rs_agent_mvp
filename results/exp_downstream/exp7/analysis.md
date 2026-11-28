# exp7：13993中心点与thinking测试

问题：找到距离最上方那辆车最远的一辆车。

已为3个节点新增center=[cx,cy]，其余bbox、类别、节点ID及24条边均保持原样。源graph仅本样本一条记录发生变化，另38条记录字节一致，完整备份见graph_before_centers_39.jsonl。

| 项目 | 结果 |
|---|---|
| 历史no-think答案 | o003，正确 |
| 本次thinking答案 | o003，正确 |
| TP / FP / FN | 1 / 0 / 0 |
| Precision / Recall / F1 | 1 / 1 / 1 |
| 匹配IoU | 0.864470 |
| 输入 / 输出tokens | 1177 / 548 |
| 思考原文字符数 | 825 |
| 推理耗时 | 25.222秒 |
| finish_reason | stop |

## 思考过程核验

模型读取了新增中心坐标，按中心y最小值选中地标o001，并排除地标自身。候选为o002、o003。

| 候选 | 到o001的dist_center_px | 排名（远到近） |
|---|---:|---:|
| o003 | 548.645595 | 1 |
| o002 | 372.645226 | 2 |

本题没有限定目标相对地标的方向，因此按原system应使用中心到中心的dist_center_px。模型明确引用了这一规则，读取的距离及最终大小比较均正确，选择o003与gold匹配。这里使用中心距离符合题意。

本次保存的思考在地标、候选、距离类型、距离数值及排序上均与输入graph和system一致。历史no-think本来就答对了本题，本次没有体现答案改善，不能据此推断中心点字段提高了稳定准确率。

## 配置与边界

生成参数与exp6一致：Qwen3-32B thinking，temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=11487，未指定response_format。服务为BF16、TP=2、max_model_len=40960及deepseek_r1解析器。本次GPU 2、3已有任务，选用空闲GPU 0、1；未改动其他任务。

只完成一次真实生成，自动请求重试为0；以stop结束，未触及输出上限。未向模型加入图像、gold、候选筛选结果或额外答案提示。gold仅用于响应保存后的评分。

- [输入graph](graph.jsonl)、[完整输入表格](input_graph.md)
- [Qwen思考原文](llm_thinking.txt)、[最终content](llm_final_answer.txt)
- [可视化对照](13993_center_think_comparison.png)、[规则核验](graph_rule_audit.json)
