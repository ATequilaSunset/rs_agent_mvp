# Exp8 正式公共题目准备：原 Center50 + 最新 Pilot27

这是经更正后的 Exp8 主要输入，不是此前只含 Pilot27 的试验目录。只使用公共题目与原图；不从 Center50 的旧 GT `TEXT`、`full_graphs.jsonl`、旧答案或 Pilot private plan 构造预测 Graph。

## 固定题目与图像集合

| 来源 | 题数 | 图像数 | 公共输入 |
|---|---:|---:|---|
| Center50 原50题 | 50 | 50 | `dataset/DIOR_center_relative_50/inputs.jsonl` |
| Pilot 最新27题 | 27 | 14 | `dataset/DIOR_spatial_reasoning_pilot/questions_modified.jsonl`；由其 `inputs.jsonl` 核对图像路径 |
| 合计 | **77** | **55** | 9 张原图共享 |

共享图像 `12011,12091,12129,12301,12996,13775,13930,14762,17162` 的两个来源文件，逐一验证 SHA256 与图像尺寸一致后按 `image_id` 合并，保留两个来源路径。每图仅执行一次固定 HBB、OBB、HBB 引导 SAM3；同一图像的两套题及所有下游条件共用这一份 Graph，不产生问题专用的上游图。

- `queries.jsonl`：77 条，`source_dataset` 区分 `center50/pilot27`，Center50 保留原问题文本、原任务类型，`task_id=sample_id`，`answer_kind=bboxes`。其历史 ID 集合评估是无序匹配；预测图上返回的对象 ID 不能与原 GT ID 直接等同。Pilot 保留最新公开答案类型。
- `images.jsonl`：55 条，唯一 `image_id`、代表原图路径、SHA256、尺寸、`source_datasets/source_image_paths`。
- `plan.json`：来源公开输入哈希、题目/图像清单哈希、固定工具与构图代码配置哈希；状态 `prepared_no_inference`。
- `inventory.json`：历史已存上游 Graph 的只读覆盖审计。该审计从现有问题相关 lz_results 中可见 HBB14、OBB6、SAM3 5 张；不是本集合的统一采集产物。
- `versions/<version_id>/observations/`：后续按图固定采集的原始预测与掩膜文件。
- `versions/<version_id>/graphs.jsonl`：全部完成并验证后，每个图像独立生成一条原生 `{image_id,TEXT}` Spatial_v2 记录；`manifest.json` 状态必须为 `frozen`。

## 运行入口

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python

# 本次已执行：纯 CPU 整理公共数据、历史覆盖审计
$PY wrj_scripts/prepare_exp8_benchmark77.py --prepare --inventory

# 后续得到明确 GPU 授权时，固定采集 55 图 x 3 种工具观测
# CUDA_VISIBLE_DEVICES=<物理卡> $PY wrj_scripts/prepare_exp8_benchmark77.py --collect --version-id fixed77_v1 --device 0

# 后续已完成真实三源采集后，CPU-only 融合、检查、冻结 Graph
# $PY wrj_scripts/prepare_exp8_benchmark77.py --build --version-id fixed77_v1
```

准备文件幂等且不可静默覆盖；若公开问题版本或图像内容发生改变，需要重新审核准备集合，不得覆盖历史试验快照。采集前再次核验全部公共输入哈希与共享图像两份文件。收集阶段保留真实预测和观测身份，不读取答案，也不根据 Query 选择工具。未完成真实采集则没有正式冻结的 Graph 数据集；此目录不包含虚构上游输出或推理成绩。
