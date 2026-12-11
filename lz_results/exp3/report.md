# Exp3：SR17 长轴判断阈值修复

## 本轮修改

- `min_axis_aspect_ratio` 从 1.5 设置为 0。只要 OBB 的四角几何有效，即采用真实最长边角度并标记 `axis_status=valid`，不再因长宽比或原始歧义标志排除。原始长宽比、工具标志仍可追溯。
- 不产生 HBB/SAM3 的虚假长轴，不放宽 OBB 坐标及角度一致性验证；平行、垂直容差保持10°。历史正阈值图仍按原规则解析。
- 沿用exp2的分割说明、Planner参数、模型、阈值、词表及GPU4/5和rs_agent环境；本次真实复测仅SR17上游。另对exp1的保存观测离线重构图以单独核实策略变化（不是新的模型推理）。

## 结果

- Planner实际调用 HBB→OBB→finish，1/1工程完成，Graph及原始测量来源重算校验通过。
- 与exp1相比，原始7个对象定位、角度、长宽比一致；有效长轴从4/7变为7/7，夹角边从6条增加到21条，总关系边174→189。

| 节点 | 类别 | 长宽比 | 长轴角度 | exp1 | exp3 |
|---|---|---:|---:|---|---|
|o001|basketballcourt|1.5199|55.14°|valid|valid|
|o002|basketballcourt|1.4628|55.55°|ambiguous|valid|
|o003|basketballcourt|1.4924|54.10°|ambiguous|valid|
|o004|basketballcourt|1.4710|55.25°|ambiguous|valid|
|o005|vehicle|2.1809|87.23°|valid|valid|
|o006|vehicle|2.2126|28.07°|valid|valid|
|o007|vehicle|2.4433|56.21°|valid|valid|

## 产物检查

4个篮球场共同长轴约55.01°；3辆车与之夹角分别约32.22°、26.94°、1.20°。按题目既有10°平行容差，仅o007符合，目标框与XML草稿IoU=0.7549，离线几何诊断与草稿一致。没有调用下游LLM。
本轮目标问题已解决，未把“近方形长轴有效”解释成物理朝向绝对可靠；该行为是用户明确指定的测量策略。

## 文件

- [可视化](audit/visuals/SR17.jpg)；[真实Graph](upstream/graph.jsonl)；[校验报告](upstream/validation.json)。
- [exp1同观测策略重放](replay_axis_policy_comparison.json)；[结构化对照](comparison.json)。
- 180项回归测试通过；本次GPU4/5 Planner服务已停止、GPU已释放。
