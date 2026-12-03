# Exp4：地标 + 目标类别关联边筛选（基于v3）

**状态：实现及正式实验。** 原v1时期设计保存于 `original_design_v1.md`、`design_config.json`；当前可执行条件以 `experiment.json` 为准。保留v3独立地标定位，不把原始目标条件重新送回Step1。

## 与Exp3-v3的单一受控改动

1. 同样的原阈值15/200和真实token预算；小图仍用原v1完整图直接回答。
2. 大图的Step1调用完全相同的冻结v3参照描述+全E，双字段地标输出；真实执行，不复用已评分地标。
3. Python 从原query的已验证角色解析获取 `target_category`，只使用语义类别，不计算任何目标排序或方向选择；通过canonical类别匹配E。没有额外LLM请求，没有Gold。保留**全部原始E**。
4. 对原始V先做地标关联投影，再仅保留地标与所有该类别候选相接的原边（入出方向均保留，原顺序、数值、单位不改）。排除地标自身；不按位置、距离、Top-k选择候选。目标类别无法可靠提取或E中无相应候选时，显式记录fallback并使用v3原地标关联边。不支持地标语法则沿用v3延期规则。
5. Step2仍输入原完整query及TEXT*；原v1答题提示后仅补充类别边筛选的说明，未提供候选ID白名单，不过滤/修复最终target_ids，不删除E。输出仍为原target_ids协议。

## 实验设计

- 数据、样本顺序、模型Qwen3-32B、thinking=True、temperature=.6、top_p=.95、seed42、40,960上下文、1024/4096预算均与v1/Exp3-v3一致。
- 50题正式执行（预计21直答、29两步共79请求），先用同一小图/大图做真实链路检查，不按smoke准确率调整参数。
- 评价：最终严格ID集合准确率、地标准确率、类别解析/fallback、保留边、总tokens、耗时、同题改善/退步；失败留在分母。Gold仅生成完成后评分。
- 主要对照为 Exp3-v3；历史Exp1-v1仅作为全图基线。相同50题已经用于多次开发，不能声称独立测试泛化。
- 本次仍为Center50文本图，不同时适配spatial_v2、裁剪E、关系类型筛选或其他优化。若类别V筛选不足以阻止类别错误，再单独测试允许候选ID/类别校验。

## 使用

从项目根目录：
```bash
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python
"$PY" wrj_experiments/exp4_target_category/run.py --dry-run --run-id preflight_new
"$PY" wrj_experiments/exp4_target_category/run.py --run-id live_new
```
结果保存在 `wrj_results/exp4_target_category/<run_id>/`；服务、对照和实验状态在单独批次目录。原v1–v3历史文件不覆盖。
