# exp6 重跑：删除最上方九艘船，开启 thinking

直接使用父目录已编辑的 graph.jsonl：7 个节点、152 条边，保留车上方靠近车的 o014、o015。
问题与系统提示不变；模型为 Qwen3-32B，enable_thinking=true，采样参数及输出预算与原 exp6 完全一致。
temperature=0.6, top_p=0.95, top_k=20, min_p=0, seed=42, max_tokens=11487；没有 response_format 约束。

问题：找到那辆车的左下方最近的三艘船。

| 项目 | 结果 |
|---|---|
| 原完整图 thinking 答案 | `['o015', 'o016', 'o014']` |
| 本次 LLM 答案 | `['o011', 'o008', 'o004']` |
| 图规则期望（近到远） | `['o016', 'o011', 'o008']` |
| 与 gold 集合匹配 | False |
| TP / FP / FN | 2 / 1 / 1 |
| Precision / Recall / F1 | 0.6666666666666666 / 0.6666666666666666 / 0.6666666666666666 |
| 返回思考内容 | True（708 字符） |
| finish_reason | stop |
| 输入 / 输出 tokens | 4186 / 517 |
| 生成耗时 | 26.313 秒 |

本次只采样一次且不按正确性重试。单次实验不能确定目标数量是否是错误的原因。
Gold 和规则核验只在模型响应保存后读取，没有发送给 LLM。原图像未修改，仅文字图删除节点和关联边。

- [可视化](23416_top9_removed_think.png)
- [模型最终答案](llm_final_answer.txt)
- [完整 API 响应](response.json)
- [结果与评分](summary.json)
- [实际输入](graph.jsonl)
- [请求参数](request.json)

复现：`python scripts/rerun_exp6_top9_removed.py`；已有请求记录时拒绝重复采样。
重绘：`python scripts/rerun_exp6_top9_removed.py --render-only`。
