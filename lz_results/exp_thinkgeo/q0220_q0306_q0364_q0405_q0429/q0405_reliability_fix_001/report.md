# q0405：Planner 输出可靠性修复与真实验证

主脑 JSON 格式问题在本题两种输入条件下均未复现。原图仍因空检测及第三轮类别与需求不一致而失败；按既定规则切出 320×320 GT 邻域后，OBB 一次检出飞机并完成 spatial_v2 构图，候选与参考框 IoU 约 0.781。

## 原题

**Question:** Identify the aircraft located on the flight deck and determine its heading direction in degrees relative to north.

**中文：**找出位于飞行甲板上的飞机，并确定其相对于正北方向的航向角（单位：度）。

![原图](inputs/full/images/q0405.png)

## 改动与边界

此前首轮主脑决策多输出了一个右花括号，被严格解析器拒绝并消耗取证机会。本轮将 q0364 已用的 XGrammar 生成约束扩展到既有 Planner 决策，按当前工具能力动态构建动作及参数结构。
约束要求单个 JSON 对象、规定字段、真实工具名及允许参数；HBB 保留开放类别，OpenRSD 使用已有缓存类别。保留现有 requirements 单调增加、工具优先、坐标/来源校验及三次取证预算。
若本轮决策解析仍失败，下一次既定决策请求携带本次错误及原始输出，不做无预算重试或字符串拼接修复。
finish 允许表达 evidence_sufficient=false，但现有执行器仍将其判为证据不足的失败。格式约束不会强制把不足证据改成充分证据。
本轮只改上游；下游、工具、阈值和图/答案校验器保持原样。继续使用 spatial_v2 / spatial_answers_v2。

## 小样本真实评分（同一题 n=1，条件分开记录）

| 条件 | 所有主脑决策格式 | 上游状态 | 候选类别/数量 | 目标框匹配 IoU≥0.5 | spatial_v2 构图 |
|---|---|---|---|---|---|
| full | 通过 | failed | {} | 未通过 | 未通过 |
| crop | 通过 | completed | {'airplane': 1} | 通过 | 通过 |

“格式通过”表示本条件下每次真实主脑响应都正常结束且语法约束完成；不等于动作执行、候选质量或问题答案正确。
原图第三轮的 fighter jet、military aircraft 不在当轮 requirements 中：这属于跨字段语义不一致，仍由现有执行器拒绝，格式约束本身没有解决该问题。只读轮次的 evidence_sufficient=false 结束请求同样按现有规则记为失败，未被强制改写为成功。
没有运行离线测试、历史响应回放或全量评测。没有调用下游模型；本轮不新增有向航向能力，也不评分最终 120° 答案。
下一次决策错误反馈分支本轮是否触发：False；未触发的分支不计为已实测。

## full 条件的真实输出

轨迹：**obb_detect → hbb_detect → hbb_detect → finish**。取证机会：3/3。
程序仍缺的证据：`[{"code": "category_evidence_missing", "category": "airplane", "searches": [{"observation_id": "obs_01", "tool": "obb_detect", "status": "no_detections"}, {"observation_id": "obs_02", "tool": "hbb_detect", "status": "no_detections"}]}]`。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["airplane"], "conf": 0.3} | observed |
| 2 | hbb_detect | {"categories": ["airplane"], "conf": 0.2} | observed |
| 3 | hbb_detect | {"categories": ["airplane", "fighter jet", "military aircraft"], "conf": 0.05, "max_det": 300} | ValueError: HBB categories must belong to declared requirements |
| 4 | finish | {} | ValueError: finish must only declare evidence sufficiency, not supply new facts |

| 决策响应 | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---|---|
| run_full/samples/thinkgeo_q0405/upstream/round_01/decision/response.json | 68 | True | True |
| run_full/samples/thinkgeo_q0405/upstream/round_02/decision/response.json | 77 | True | True |
| run_full/samples/thinkgeo_q0405/upstream/round_03/decision/response.json | 93 | True | True |
| run_full/samples/thinkgeo_q0405/upstream/round_04/decision/response.json | 78 | True | True |

参考框匹配（只做生成后诊断）：`[]`。
实际检测属性：`[]`。axis_orientation_deg 是图像坐标中的无向长轴角，不能当作相对正北的有向航向答案。

![本轮对象；青色为参考框，红色为候选 HBB，绿色为 OBB 轮廓（只提供无向轴）](run_full_objects.png)

[完整轨迹](run_full/samples/thinkgeo_q0405/upstream/trace.json) · [状态](run_full/samples/thinkgeo_q0405/upstream/status.json) · [对象](run_full_objects.json) · [原生校验](run_full/validation.json)
## crop 条件的真实输出

轨迹：**obb_detect → finish**。取证机会：1/3。
程序仍缺的证据：`[]`。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
| 1 | obb_detect | {"categories": ["airplane"], "conf": 0.3} | observed |
| 2 | finish | {} | finish 接受 |

| 决策响应 | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---|---|
| run_crop/samples/thinkgeo_q0405_crop/upstream/round_01/decision/response.json | 70 | True | True |
| run_crop/samples/thinkgeo_q0405_crop/upstream/round_02/decision/response.json | 69 | True | True |

参考框匹配（只做生成后诊断）：`[{"id": "o001", "bbox_on_original": [460.36474609375, 236.6077117919922, 532.8250732421875, 295.58811950683594], "reference_iou": 0.7807504699051119}]`。
实际检测属性：`[{"id": "o001", "confidence": 0.38247665762901306, "axis_orientation_deg": 23.355549783028778, "axis_status": "valid"}]`。axis_orientation_deg 是图像坐标中的无向长轴角，不能当作相对正北的有向航向答案。

![本轮对象；青色为参考框，红色为候选 HBB，绿色为 OBB 轮廓（只提供无向轴）](run_crop_objects.png)

[完整轨迹](run_crop/samples/thinkgeo_q0405_crop/upstream/trace.json) · [状态](run_crop/samples/thinkgeo_q0405_crop/upstream/status.json) · [对象](run_crop_objects.json) · [原生校验](run_crop/validation.json)


## GT 邻域预处理

GT 邻域切片采用参考工具框 `[459, 236, 535, 285]`，裁剪区域 `[337, 100, 657, 420]`，尺寸 `[320, 320]`。
规则为以参考框为中心、边长 max(320, 4×参考框最长边) 的正方形，边界裁切；不缩放、不旋转，原题 question 不变。
模型实际输入只有无标注切片像素和原题，未接收参考坐标或 120° 答案。裁剪位置使用了 GT，属于 oracle 位置条件，不能当作原图检测能力提升。
切片中的 bbox 为局部坐标；本报告匹配检查按裁剪左上角偏移转换回原图，原生 extraction/graph 保持局部图像坐标与来源。

![切片位置：红框为裁剪邻域，青框为参考对象](crop_location.png)

![模型实际接收的无标注切片](inputs/crop/images/q0405.png)

[裁剪元数据](crop_metadata.json) · [切片公开输入](inputs/crop/inputs.jsonl)

## 运行设置及复核

Qwen4-35B-A3B，sr_harness 环境；GPU3/6/0/1 为主干，GPU7/4 为 n-gram 行分片，工具使用 GPU6。GPU2 因当前显存不足替换为 GPU0。
决策预览长边 1024，工具继续读取本条件下原始输入图；上下文 16384 tokens，决策/感知上限各 1024 tokens，最多三次取证加一次只读检查。

[摘要](summary.json) · [配置](config.yaml) · [真实日志](inference.log) · [执行记录](execution.json) · [源码改动](upstream_changes.patch) · [历史及下游保护检查](preservation_checks.json)

进程正常退出，本次占用的显存已释放；前后各卡显存占用恢复至启动前水平，见 [GPU 启动前](gpu_before.json) 与 [GPU 结束后](gpu_after.json)。
