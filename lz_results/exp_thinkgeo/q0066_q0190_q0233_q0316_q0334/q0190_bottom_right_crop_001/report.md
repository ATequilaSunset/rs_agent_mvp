# q0190：右下停车区切片真实测试

**本轮上游：completed；候选数：8；人工标记的 8 辆清晰车辆匹配 8/8。**
这是新生成结果的单例检查，未做离线测试、历史响应回放或下游作答。

## 原题与输入

**Question:** What is the count of dark-colored versus light-colored vehicles in the parking area located at the bottom right quadrant of the image?

**中文：**图像右下象限的停车区域内，深色车辆与浅色车辆各有多少辆？

从原图 1160×881 目视裁出 `[500, 580, 880, 881]`，得到 380×301 输入。没有使用 GT 框选切片，没有缩放或旋转，题目原文、模型、提示词、工具默认阈值和三次取证预算保持原样。
停车区仍处于切片右下部分；模型接收未标注切片及原题，不接收人工框、参考数量或颜色答案。

![裁剪位置](crop_location.png)

![模型实际输入](inputs/images/q0190.png)

## 实际轨迹

**hbb_detect → perceive → finish**；取证机会 2/3。

| 轮次 | 动作 | 参数 | 结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["vehicle"]} | observed |
| 2 | perceive | {"mode": "attributes", "object_ids": ["o001", "o002", "o003", "o004", "o005", "o006", "o007", "o008"], "attributes": ["color"], "fallback_reason": "现有工具不提供颜色属性"} | observed |
| 3 | finish | — | finish 接受 |

程序缺失证据：`[]`。

## 漏检与属性检查

本轮 HBB 在默认 conf=0.2 下直接检出 8 辆车，逐车匹配并目视核对，8 个清晰车辆均有独立对应框，未见这 8 辆中的漏检或重复框。原图底边 P01 仅露出小部分，未检出，单独记录为边界局部目标遗漏。后续完成 8 次颜色取证：white 3 个、black 2 个、dark blue 2 个、dark 1 个。将 black/dark blue/dark 归为深色、white 归为浅色，事后归组得 5 深色、3 浅色，与题库参考一致；这只是本轮提取属性的诊断统计，不是下游答案。原生轨迹为 HBB → 属性取证 → finish，共两次取证机会，spatial_v2 构图与校验通过。历史原图运行没有检出车辆，本轮只改变输入裁剪，说明局部裁剪在本题上有效改善了车辆取证，尚不能据单例判断所有小目标场景的表现。

在查看本轮预测前，已独立标记 8 辆清晰车辆，另标注原图底边局部疑似车辆 P01。人工框为目视近似框，不是数据集逐实例 GT。辅助匹配阈值 IoU≥0.3；具体匹配 `{"M03": {"object_id": "o006", "approximate_iou": 0.8987542308666782}, "M01": {"object_id": "o005", "approximate_iou": 0.8918243802090042}, "M07": {"object_id": "o008", "approximate_iou": 0.8747275509451858}, "M08": {"object_id": "o007", "approximate_iou": 0.8620138153157204}, "M05": {"object_id": "o002", "approximate_iou": 0.8604706787970313}, "M04": {"object_id": "o003", "approximate_iou": 0.8346428328381248}, "M06": {"object_id": "o001", "approximate_iou": 0.8278287125691751}, "M02": {"object_id": "o004", "approximate_iou": 0.7906670218581964}}`，未匹配清晰车辆 `[]`。其余候选与 P01 的关系 `[]`。

![人工核对：青框为清晰车辆，橙框为底边局部候选](manual_inventory.png)

![本轮检测结果放大图；原生输入未放大](detections_zoom.png)

![按裁剪偏移映射回原图的候选](detections_on_original.png)

| 对象 | 类别 | 切片局部 bbox | 置信度 | 入库颜色 |
|---|---|---|---:|---|
| o001 | vehicle | [168.35902404785156, 264.9538879394531, 208.71340942382812, 299.08270263671875] | 0.29532235860824585 | white |
| o002 | vehicle | [181.50048828125, 247.78904724121094, 223.63368225097656, 283.11920166015625] | 0.28104016184806824 | white |
| o003 | vehicle | [197.95152282714844, 232.02186584472656, 240.30899047851562, 267.58416748046875] | 0.26989850401878357 | white |
| o004 | vehicle | [209.42642211914062, 211.8398895263672, 249.32077026367188, 245.55157470703125] | 0.25375816226005554 | black |
| o005 | vehicle | [239.47003173828125, 176.46142578125, 279.2242431640625, 209.46214294433594] | 0.2152486890554428 | dark blue |
| o006 | vehicle | [253.59188842773438, 223.9499969482422, 292.9103698730469, 262.4015808105469] | 0.2680603563785553 | dark blue |
| o007 | vehicle | [284.2501525878906, 274.29107666015625, 318.590087890625, 301.0] | 0.2144199013710022 | dark |
| o008 | vehicle | [296.3194580078125, 254.25634765625, 338.72991943359375, 290.74554443359375] | 0.2965521216392517 | black |

![实际颜色取证裁剪](attribute_crops.png)

## 复核资料

[摘要](summary.json) · [原生状态](run_001/samples/thinkgeo_q0190_crop/upstream/status.json) · [轨迹](run_001/samples/thinkgeo_q0190_crop/upstream/trace.json) · [对象](objects.json) · [原生校验](run_001/validation.json) · [裁剪元数据](crop_metadata.json) · [独立人工标记](manual_inventory.json) · [配置](config.yaml) · [真实日志](inference_run_001.log) · [代码及历史保护检查](preservation_checks.json)

本轮保持上下游源码、工具与共享 spatial_v2 / spatial_answers_v2 校验实现不变。新图仅描述切片局部坐标，映射回原图只用于上述展示。显存前后记录：[启动前](gpu_before_run_001.json)、[结束后](gpu_after_run_001.json)。
