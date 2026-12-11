# 独立 Step1 参照任务隔离结果

对应 [实验说明](../../wrj_experiments/exp_step1_reference_scope/README.md)。每次定位-only实验使用独立运行目录，不产生第二步最终答案，不覆盖 v1/v2 原实验。离线预检只代表输入语法和范围验证；真实地标准确率须通过模型调用后评分。

## 50题离线预检

使用相同本地 Qwen3-32B tokenizer、thinking=True 和1024输出预算；没有模型调用或 Gold 读取。

| 模式 | 可构造定位任务 | 输入 tokens 合计 | 上下文超限 |
|---|---:|---:|---:|
| [v1_full_query](preflight_v1_full_query_001/summary.json) | 50/50 | 45,108 | 0 |
| [reference_only](preflight_reference_only_001/summary.json) | 50/50 | 38,128 | 0 |

定位请求输入压缩15.47%；新模式的50个请求均严格只含 `landmark_query` 与完整 E，未包含原始目标子句或 V。完整的子任务及实际模板 token 统计保存在各自预检目录，并通过43项离线单元测试（19原版、13 v2、11子任务隔离）。这些指标并非实际地标准确率或模型思考长度。
