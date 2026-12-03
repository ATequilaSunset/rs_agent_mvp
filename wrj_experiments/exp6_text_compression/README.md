# Exp6：地标子图关系文本压缩

**状态：已实现，待真实模型对照。** 原始计划保留为 [original_design_v1.md](original_design_v1.md) 和 `design_config.json`，当前可执行条件由 [experiment.json](experiment.json) 定义。

## 实验变量

以 Exp5-2 已选定的单向、按任务类型筛选关系为直接对照。固定已实际预测的 Step1 地标、query、完整 E、候选以及选定关系事实，不新增或删除任何关系，只改变 V 的表示格式与 Prompt 中必要的编码解释。与先前条件一样，不执行 Python 目标排序、答案修复或补全缺失关系。

本次使用相同 Center50 开发集中的29道复杂图题执行 Step2 回放；21道直接推理及历史 Step1 不重新请求。可另行报告由历史直接结果、历史 Step1 成本与本次新 Step2 组合而成的50题测算，但不能把该测算称为新的完整端到端实验。

## 紧凑编码

旧版 Exp5-2 的关系列表：

```json
[
  ["o002", "left", "o001"],
  ["o002", "below", "o001"],
  ["o002", "dist_center_px", "o001", 125.5],
  ["o003", "right", "o001"]
]
```

Exp6 的等价 `TEXT.V`：

```json
{
  "landmark_id": "o001",
  "rows": [
    ["o002", "left", "below", 125.5],
    ["o003", "right"]
  ]
}
```

- 全表共享同一个地标参照；每行首项为主体候选 ID，余项中方位字符串表示该候选相对于地标的原始关系，数字表示 `dist_center_px`（像素）。
- 只聚合原 V 中连续属于同一候选的边。如有交错、重复候选或重复关系，原顺序、出现次数及数值均保持不变。不因聚合隐式补齐缺失关系。
- 仅支持原始候选到固定地标的 `left`、`right`、`above`、`below`、`dist_center_px`；方向压缩由 Exp5 已完成且经过验证，本实验不再次推断逆边。
- 编码后按 JSON 序列化精确往返验证 V，连同原 E/query 一起校验。任何未知关系、非单向关系、错误数值、错误参照、编码说明不兼容或往返验证失败，整条请求回退到未修改的 Exp5-2 消息，审计记录 `status=fallback` 与具体原因。
- 对 Step2 的原始编码说明、候选关系读取说明、方向范围说明作精确替换；其他解题规则、类别及关系类型范围说明、`target_ids` 输出协议保持不变。

## 结构验证与评估

`wrj_scripts/step2_compression_ablation.py` 提供 `encode_landmark_relations`、`decode_landmark_relations` 和主变换 `compress_step2_messages(messages, landmark_id)`，返回新消息及审计信息。解码器适用于完整的 `TEXT.V` 对象，可传入预测 landmark ID 进行绑定核验。

目前7项单元测试通过，包括全部29个历史 Exp4 实际大型图请求经过新 Prompt、Exp5 方向和类型筛选后的压缩往返验证。该结构测算固定474条选定边，聚合为207个候选记录；V 的紧凑 JSON 字符总数从15,689降到8,101（约48.37%）。**这是关系表示本身的字符数，不代表整个 Prompt 的 token 压缩率，也不是模型准确率/耗时。** 实际 tokenizer 和模型评估由独立回放 runner 记录。

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest wrj_scripts.test_step2_compression_ablation -v
```

主指标为相同29道复杂图题的严格目标集合准确率、API 实测 Token 及耗时；另记录压缩成功率、精确往返校验、Prompt Token 变化、输出类别/方向错误。历史跨时段单次运行及重复使用开发集均限制因果和泛化结论。

结果写入 `wrj_results/exp6_text_compression/` 的独立运行目录。Gold 只在真实请求全部终止后读取，不进入任何预检、变换和模型消息。
