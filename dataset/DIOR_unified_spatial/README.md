# Exp8 固定统一场景图数据集

**状态：仅构造公开题目、图像清单与采集入口，尚未进行任何新的真实上游检测。**

将 `DIOR_spatial_reasoning_pilot` 的 27 道最新审阅题目映射到 14 张唯一原始图像。每张图像固定使用三种观测（HBB、OBB、HBB 引导 SAM3），统一执行 `spatial_nodes` + `build_spatial_graph`；各下游方法读取完全相同的冻结 Graph，不按问题重新选择上游工具。

## 当前文件

| 文件 | 內容 |
|---|---|
| `queries.jsonl` | 27 条公开最新 Query，字段 `sample_id/task_id/image_id/query/answer_kind/requires_masks`。来自 `questions_modified.jsonl`，不包含答案。 |
| `images.jsonl` | 14 张唯一图像，原图路径、宽高及 SHA-256；`inputs.jsonl` 仅用于核对图像链接。 |
| `plan.json` | 固定工具、参数、源文件及上游实现哈希，明确 `prepared_no_inference`。 |
| `inventory.json` | 历史 `lz_results/exp*` 中的证据来源覆盖率（仅历史审计，不能作为固定同一版本观测）。 |

已有历史记录覆盖 HBB 14/14、OBB 6/14、分割 5/14；仅一张图的跨题记录同时包含三种来源，仍不能保证同一模型参数、完整类别范围及相同预测实例。因此不拼接不同问题 Graph 或伪造缺失观测。

## 使用方式

在项目目录运行，Python 为项目已配置 `rs_agent` 环境。

```bash
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python

# CPU：准备公开输入，核对已有历史记录；同内容可重复执行。
$PY wrj_scripts/prepare_exp8_unified.py --prepare --inventory

# 真实检测：本轮仅构造文件，以下为未来得到明确运行授权后的执行方式。
# CUDA_VISIBLE_DEVICES 由使用者指定已获准的物理 GPU，--device 是可见逻辑设备。
CUDA_VISIBLE_DEVICES=<已确认可用物理GPU> \
  $PY wrj_scripts/prepare_exp8_unified.py --collect --version-id fixed_v1 --device 0

# CPU：仅从该次完整、已验证的三工具原始观测融合成统一 Graph。
$PY wrj_scripts/prepare_exp8_unified.py --build --version-id fixed_v1
```

固定上游规则：

- 每张图像都执行一次 HBB（LAE-DINO，`conf=0.2, max_det=300`）、一次 OBB（YOLO26，`conf=0.25, imgsz=1024, max_det=300`）、一次 HBB 引导 SAM3（使用 `configs/spatial_v2.yaml` 的固定参数）。不访问 Query 或答案选择工具。
- SAM3 请求类别为该张图 HBB 真实检测到的全部类别，且使用每个类别全部有效 HBB 框。出现无框或未覆盖类别时明确标记不完整，不能伪造分割观测。OBB 与 SAM3 成功但无检测也只代表真实空输出，不保证类别不存在。
- 沿用当前 Spatial_v2 生产逻辑：同类别一对一 bbox IoU 关联（阈值 0.5），未匹配观测保留；融合空间定义为当前 `multi_measurement_center_v1`，主 bbox 按 mask extent > OBB envelope > HBB，center 为主 bbox 中点；角度、面积、交集等保留相应物理来源。
- 每次真实采集必须使用新的 `version_id`，保存原始工具返回、模型/配置摘要、框提示、掩膜文件与哈希。只允许完整成功的三个工具观测构造固定版本；失败无自动重试。原始图像、配置、SHA-256 或绑定证据变化均停止构图。

## 冻结版本目录（实际采集、构图后生成）

```text
versions/fixed_v1/
  queries.jsonl
  images.jsonl
  plan.json
  spatial_v2.yaml
  capabilities.json
  observations/
    03308/
      hbb_detect.json
      obb_detect.json
      segment_objects.json
      artifacts/<tool>/...  # 掩膜等原始产物
  collection_manifest.json
  graphs.jsonl               # 每行 {image_id, TEXT}，每图唯一
  manifest.json              # status=frozen，图/题/观测哈希
```

仅 `versions/<version_id>/manifest.json` 的 `status=frozen` 且文件哈希匹配才可作为正式下游输入。此目录的 `graphs.jsonl` 不应出现在尚未真实采集阶段。所有角度、面积和拓扑值为上游预测测量，不是人工标注真值。

本数据准备阶段不读取 `private_plan.jsonl`、`ground_truth_draft.jsonl` 或人工草稿答案。评分时再使用经过验证的草稿或真值，并明确尚未复核的任务及缺少逐实例真值掩膜的任务。不要把模型预测掩膜当作评分真值。

CPU 测试：`$PY -m unittest wrj_scripts.test_prepare_exp8_unified -v`。其中模拟工具结果仅在临时目录验证图构造及完整性，不构成真实数据集或准确率证据。
