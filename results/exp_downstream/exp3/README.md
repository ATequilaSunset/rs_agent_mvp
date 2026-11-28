# exp3：为12995显式补充中心点，再调用thinking LLM

## 输入修改

已直接更新 `output/runs/dior39_001/graph.jsonl` 中的本样本：11个节点新增 `center=[cx,cy]`（原图像素，完整浮点精度）。
中心点按 `[(xmin+xmax)/2,(ymin+ymax)/2]` 计算。其余38条源记录字节保持一致；原文件完整备份为 graph_before_centers_39.jsonl。
问题、system指令、节点ID/类别/bbox、全部400条边及其顺序均与exp2一致。exp2实验产物保持原样。

## 实验结果

| 项目 | 结果 |
|---|---|
| exp2 thinking（无显式center） | `["o005", "o002"]` |
| exp3 thinking（显式center） | `["o005", "o002"]` |
| 按图规则正确目标（近到远） | `["o002", "o001"]` |
| exp3与gold集合匹配 | False |
| TP / FP / FN | 1 / 1 / 1 |
| Precision / Recall / F1 | 0.5 / 0.5 / 0.5 |
| 实际思考文本 | 2424字符 |
| finish_reason | stop |
| 严格最终JSON格式通过 | True |
| 输入tokens / 输出tokens | 9500 / 1758 |
| 本次生成耗时 | 77.788秒 |

输出tokens包含思考与最终答案；服务未单列思考token数。评分沿用同类别、连续坐标IoU≥0.5的最大一对一匹配，按答案集合比较。gold只在完整响应保存后读取，未输入LLM。

## 控制设置

实际API请求除messages中的新增center字段之外，与exp2完全一致：Qwen3-32B，thinking=true，temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=16384。保留原response_format设置（未指定）。
服务沿用BF16、TP=2、max_model_len=30720及deepseek_r1思考解析器。自动请求重试为0，完成一次采样后不依据正确性重采样。
这是两种graph表示各一次采样的比较。输入变化后生成路径也会变化，单次结果不足以判断中心点字段对稳定准确率的影响。

## 产物

- [graph.jsonl](graph.jsonl)：此次实际送入LLM的单样本graph。
- [graph_before_centers_39.jsonl](graph_before_centers_39.jsonl)：修改前完整39条graph备份。
- [input_graph.md](input_graph.md)：包含center的11节点及400条边的Markdown表格。
- [llm_thinking.txt](llm_thinking.txt)：外部Qwen实际返回的思考原文。
- [llm_final_answer.txt](llm_final_answer.txt)：最终答案原文。
- [response.json](response.json)：完整API响应。
- [12995_center_think_comparison.png](12995_center_think_comparison.png)：exp2与exp3的选择框对照。
- [summary.json](summary.json)：提取结果、IoU匹配和评分。
- [input_integrity.json](input_integrity.json)：新增字段和源文件修改范围核验。

## 复现与恢复分析

```bash
conda activate rs_agent
python scripts/start_planner.py --gpus 0,1 --max-model-len 30720 --reasoning-parser deepseek_r1
python scripts/run_exp3_centers.py --detach
python scripts/stop_planner.py
```

已有response.json时脚本拒绝再次采样；`--render-only`仅基于已保存响应恢复分析和可视化。

## 思考核验与服务状态

模型读取了新增center，但仍采用中心对中心的方位条件并误用dist_center_px，答案与exp2相同。详见 [analysis.md](analysis.md)。

可视化中的十字标记均由bbox计算；exp2面板的中心点标记仅供对照展示，未作为exp2模型输入。

本次临时服务已关闭，GPU 0、1显存各恢复到14MiB；详见 [service_shutdown.json](service_shutdown.json)。完整执行记录见 [execution_trace.json](execution_trace.json)。
