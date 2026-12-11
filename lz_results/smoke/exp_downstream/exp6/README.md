# exp6：为23416显式补充中心点，再调用thinking LLM

## 输入修改

已直接更新 `output/runs/dior39_001/graph.jsonl` 中的本样本：16个节点新增 `center=[cx,cy]`（原图像素，完整浮点精度）。
中心点按 `[(xmin+xmax)/2,(ymin+ymax)/2]` 计算。其余38条源记录字节保持一致；原文件完整备份为 graph_before_centers_39.jsonl。
问题、system指令、节点ID/类别/bbox、全部861条边及其顺序均与本样本原始graph一致。12995、15114、18001此前添加的center保持不变，exp2–exp5产物保持原样。

## 实验结果

本次仅命中1/3。模型虚构了部分below边，并混用了反向dist_box_px数值；详见 [analysis.md](analysis.md) 与 [reasoning_edge_audit.md](reasoning_edge_audit.md)。

| 项目 | 结果 |
|---|---|
| 本题历史no-think（无显式center） | `["o005", "o006", "o007"]` |
| exp6 thinking（显式center） | `["o015", "o016", "o014"]` |
| 按图规则正确目标（最近3个，近到远） | `["o016", "o011", "o008"]` |
| 图规则答案与gold匹配 | True |
| exp6与gold集合匹配 | False |
| TP / FP / FN | 1 / 2 / 2 |
| Precision / Recall / F1 | 0.3333333333333333 / 0.3333333333333333 / 0.3333333333333333 |
| 实际思考文本 | 6540字符 |
| finish_reason | stop |
| 严格最终JSON格式通过 | True |
| 输入tokens / 输出tokens | 19280 / 4428 |
| 本次生成耗时 | 209.94秒 |

输出tokens包含思考与最终答案；服务未单列思考token数。评分沿用同类别、连续坐标IoU≥0.5的最大一对一匹配，按答案集合比较。gold只在完整响应保存后读取，未输入LLM。

## 控制设置

沿用exp5的Qwen3-32B、thinking=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42，未指定response_format。
本题完整输入为19280 tokens，max_tokens=11487，与exp5输出预算一致。总预算小于模型原生上下文上限40960；保留所有节点、边和浮点精度，没有裁剪graph、提供答案提示或启用RoPE扩展。
服务沿用BF16、TP=2及deepseek_r1思考解析器，使用GPU 2、3，max_model_len=40960、显存利用率0.95。自动请求重试为0，完成一次采样后不依据正确性重采样。
本样本此前仅有历史no-think结果；本次同时增加center并开启thinking，不能把结果差异单独归因于center。之前其他样本的实验结果不作为本题准确率基线。

## 产物

- [graph.jsonl](graph.jsonl)：此次实际送入LLM的单样本graph。
- [graph_before_centers_39.jsonl](graph_before_centers_39.jsonl)：修改前完整39条graph备份。
- [input_graph.md](input_graph.md)：包含center的16节点及861条边的Markdown表格。
- [llm_thinking.txt](llm_thinking.txt)：外部Qwen实际返回的思考原文。
- [llm_final_answer.txt](llm_final_answer.txt)：最终答案原文。
- [response.json](response.json)：完整API响应。
- [23416_center_think_comparison.png](23416_center_think_comparison.png)：输入节点、历史no-think与exp6选择框对照。
- [summary.json](summary.json)：提取结果、IoU匹配和评分。
- [input_integrity.json](input_integrity.json)：新增字段和源文件修改范围核验。

## 复现与恢复分析

```bash
conda activate rs_agent
python scripts/start_planner.py --gpus 2,3 --max-model-len 40960 --gpu-memory-utilization 0.95 --reasoning-parser deepseek_r1
python scripts/run_exp6_centers.py --detach
python scripts/stop_planner.py
```

已有response.json时脚本拒绝再次采样；`--render-only`仅基于已保存响应恢复分析和可视化。

## 服务及归档状态

本次临时模型服务已关闭，GPU 2、3显存各恢复到14MiB；见 [service_shutdown.json](service_shutdown.json)。完整执行记录见 [execution_trace.json](execution_trace.json)。

图件显示x=10至800、y=80至740的区域，包含全部16个节点。十字标记表示bbox中心；历史no-think面板的中心点仅供对照展示，未输入该历史请求。

## 历史清单差异记录

最终归档时，历史清单仅有exp3/readme.txt从空文件变为57字节；本次未写入该路径，已保留现状。其他历史实验生成文件均匹配原SHA-256，历史清单未被重写。详见 [prior_manifest_differences.json](prior_manifest_differences.json)。
