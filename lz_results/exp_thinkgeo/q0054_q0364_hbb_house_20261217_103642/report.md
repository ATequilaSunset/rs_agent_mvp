# house 加入 HBB 固定全词表：真实单独检测

已将 house 追加到全词表末尾：21 类扩至 22 类，原有类别顺序与 ID 不变，house 的 raw class ID 为 21。版本为 dior20_plus_river_house_experimental_v2。默认阈值保持 0.2。

Planner 提示同步改为读取实际 supported_categories，移除“house 在词表外”的旧假设；能力元数据按实际语义映射标记类别，不再把 house 错列为 unmapped。该提示改动本轮未做完整 Planner 推理验收。

## 本轮真实 HBB 结果（2 张原图）

两张图先以默认 conf=0.2 独立真实检测；默认均零检出后，再以 conf=0.02 重新真实调用作诊断。四次调用都使用完整 22 类词表、同一模型与图像，无 GT 裁剪、无历史响应回放、无 Planner/下游模型调用。使用 GPU6。

| 用例 | conf=0.2 房屋候选 | house 最高原始分数 | conf=0.02 房屋候选 | 可视化 |
|---|---|---|---|---|
| q0054 | 0 | 0.03422 | 9 | [原图、题目与检测框](q0054_report.md) |
| q0364 | 0 | 0.05690 | 10 | [原图、题目与检测框](q0364_report.md) |

![house 原始分数与阈值](figures/house_scores.png)

新增词表后，模型已输出 house 类别的低分框，其中部分覆盖可见屋顶；但最高分仍显著低于默认阈值，因而全部过滤。低阈值结果存在重叠/局部框，同时其他类别候选明显增多，不能把 9/10 个候选解释为检出了 9/10 栋独立房屋。人工查看还发现 q0054 右下及下部中间的房屋仍漏检，q0364 的 h8 把中央道路框为 house。

本轮结论：加入 house 使该类别真正进入检测提示，但尚未让当前模型在默认阈值下可靠交付房屋框。不能仅凭大目标可见，就推定其类别分数一定足够高；也不据此全局降低生产阈值。

## q0364 的历史来源核查

> Assuming each house has a parking spot in the image, how many free parking spots are available?

中文：假设每栋房屋都有一个停车位，图中有多少空闲停车位？

历史成功运行中，HBB 的实际类别提示是 house + vehicle，返回 **0 house、4 vehicle**；随后 **Qwen4 Observe 补检返回6个 house**，最终交付10个对象。你记得房屋曾被检出是对的，但这6个房屋框来自 MLLM，不能据此判断 HBB 当时成功检测了房屋。

历史题目附带的 CountGivenObject 工具示例也不是本架构的 HBB 输出；这里的来源结论依据真实实验 observation/trace，而非题库参考计数。

[历史报告](../q0220_q0306_q0364_q0405_q0429/q0364_schema_fix_001/report.md) · [历史 HBB 观测：房屋0](../q0220_q0306_q0364_q0405_q0429/q0364_schema_fix_001/run_002/samples/thinkgeo_q0364/upstream/round_01/observation.json) · [历史 MLLM 观测：房屋6](../q0220_q0306_q0364_q0405_q0429/q0364_schema_fix_001/run_002/samples/thinkgeo_q0364/upstream/round_02/perception/observation.json)

历史数据仅用于只读来源核查，不作为本轮检测成绩，也没有输入本轮模型。

[词表修改及提示改动](provenance/implementation.patch) · [本轮完整结果](results.json) · [历史保护检查](provenance/preservation.json)
