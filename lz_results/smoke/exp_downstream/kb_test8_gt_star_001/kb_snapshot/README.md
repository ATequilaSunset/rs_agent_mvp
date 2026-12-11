# RS Graph QA 规则知识库 v0.1.0

为 `query + TEXT → target_ids` 提供可检索的通用判定规则。当前场景事实只来自 TEXT 或规范允许的 bbox 推导。本版本有 **27 条规则、10 个来源记录、0 个训练样例**；只完成建库与自检，没有运行 LLM 或证明准确率提升。

## 入口

- [规则条目](entries.jsonl)
- [版本与来源哈希](manifest.json)
- [来源清单及定位](sources.jsonl)
- [冲突和未定口径](conflicts.jsonl)
- [覆盖缺口与来源隔离说明](coverage_gaps.md)
- [自拟 query + TEXT](selfcheck_cases.jsonl)
- [自检命中、原因与预期处理](selfcheck_results.json)
- [验证记录](validation_report.json)
- [后续 A/B/C 实验方案](experiment_plan.md)
- [构建访问范围记录](build_access_log.json)
- [冻结校验清单](checksums.sha256)

## 检索

在项目根目录执行，只有 Python 标准库依赖，无 GPU、网络或模型请求：

```bash
python3 knowledge_base/rs_graph_qa/v0.1.0/retrieve.py \
  --query '找到那辆车左下方最近的两艘船。'

# 只输出可供后续注入的规则正文，去除来源与检索审计字段。
python3 knowledge_base/rs_graph_qa/v0.1.0/retrieve.py \
  --query '把体育场里面的网球场标出来。' --context-only

# 冻结后只读复核，不改写记录。
python3 knowledge_base/rs_graph_qa/v0.1.0/validate.py
```

可选 `--text <JSON文件>` 接收 TEXT，但当前检索版本不使用其内容排名、不读取候选 ID 或排序距离。因此即使缺少证据或 E/V 改序，query 命中的规则仍相同。该脚本只检索规则，不是问答求解器。

种子得分为 query 中匹配触发词长度之和，每个触发词只计一次、长度上限 12。按得分降序和条目 ID 升序取最多 6 个种子，再按声明次序深度优先展开依赖，最后补充未知/输出协议规则；依赖在调用条目前呈现，稳定去重。条目 ID 的同分排序只用于检索，绝不作为目标距离并列的答案规则。

`seed_top_k=6` 不等于最终只返回 6 条。完整几何自检展开到 19 条，语义缺证据案例为 6 条。CLI 默认输出命中条目、原因和完整条目；`knowledge_context`/`--context-only` 是去掉管理字段的规则包。没有静默截断或已标定 token 预算；接入 LLM 前必须测量完整上下文。

## 两条自检

| 人工案例 | 关键命中 | 预期处理 |
|---|---|---|
| 车左下方最近两艘船，合格候选有三个且最近目标排在后面 | RGQ-010 斜方位、RGQ-015 完整枚举、RGQ-016 距离口径、RGQ-018 有向框距离、RGQ-019 最近 top-k、RGQ-025 输出 | `{"target_ids":["synth_near","synth_mid"]}` |
| 体育场里面的网球场，几何框包含但缺少 inside 语义边 | RGQ-022 语义包含、RGQ-024 未知证据、RGQ-025 输出 | `{"target_ids":null}` |

完整案例在 E 单独反转、V 单独反转后，预期答案集合和命中条目保持不变。缺语义案例有两个不同的语义补全可导致不同答案，不能从框包含确定 inside。两条案例都是从零人工构造，标记为 synthetic，不是训练或评测样本。

这些结果由检索和独立人工案例核验得到，**不是模型实际输出**。所有命中 ID、命中原因及歧义见证均保存在自检记录。

## 来源与冻结

使用当前源码、任务规范、适用配置和选定架构片段；未读取具体测试样例、gold、预测或既有实验的答案/思考文本作为建库来源。评分源码只用于确认评估契约，不进入规则检索内容。

system 的唯一特殊来源是 `configs/default.yaml` 指向的 `output/full.jsonl`：仅解码并隔离提取所有记录一致的首个 system 对象，不解码 sample ID 或 user.content。容器未确认数据划分，未作为训练数据；本例外及文件哈希完整记录在来源和 manifest 中。`sources/` 保存用于冻结的规范/代码片段，不保存场景数据或评测表。

由于方法提出前已查看过测试实验，本库是开发版本，不宣称未接触测试设计。没有已确认训练集，训练样例使用量为 0。并列、候选不足 k、冲突输入优先级、center 扩展等尚未明确，已列入缺口，未创造默认答案策略。

版本冻结标记以 manifest 为准。`build.py`、`freeze.py` 和 `validate.py --write-report` 均拒绝改写已冻结版本；`validate.py` 默认只读。`checksums.sha256` 覆盖所有文件（含 manifest，清单自身除外），验证同时检查是否有新增/丢失文件。冻结是版本约定和校验机制，不依赖 chmod 或 Git；当前工作区没有 Git 仓库元数据。

归档的 `validation_report.json` 是冻结前准入检查，故其阶段标记为 `pre_freeze_admission`；冻结脚本生成最终哈希后执行只读复核。再次运行 `validate.py` 会在标准输出报告 `frozen_read_only_recheck` 和最终文件完整性，不改写已归档的准入记录。

冻结后的改动必须另建版本目录；不要根据测试答案修改本目录。构建脚本保留为来源提取和重建审计记录，已冻结版本不应再次执行构建。
