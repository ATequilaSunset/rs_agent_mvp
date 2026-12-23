# q0129：全词表 HBB 与独立 MLLM 检测

**结果：项目当前 21 类全词表 HBB 检出 33 个 vehicle，局部复核包括真实轿车；加入 car 后仍为 33 个 vehicle、0 个 car。独立 Qwen4 承认看到车辆，但因无法确认细类而输出 0 个 car。**

> How many red cars are within 20 meters of the roundabout?

中文：环岛周围 20 米内有多少辆红色汽车？

![原图](inputs/q0129.png)

本轮仅测试原图上的车辆定位能力。默认 21 类词表含 vehicle，不含 car；另增加全词表 + car 对照。HBB 默认 conf=0.2、max_det=300，原有模型缩放保持不变。

MLLM 使用 Qwen4-35B-A3B，独立输入原图和 car 定位指令，沿用已有 perceive 检测算子、JSON 约束和 bbox 规范化；不接收 HBB 结果、历史响应或 GT。它是独立能力测试，未伪造 HBB 失败记录来经过 ReAct 回退门槛。为容纳多目标，输出预算单独设为 4096 tokens；生产配置未改。

| 本轮真实条件 | 执行状态 | 总输出框 | vehicle | car |
|---|---|---:|---:|---:|
| HBB full vocabulary (21) | completed | 33 | 33 | 词表无该类 |
| HBB full vocabulary + car (22) | completed | 33 | 33 | 0 |
| Qwen4 independent car detection | completed | 0 | 0 | 0 |

两次 HBB 均真实重新推理，共用已加载的模型；第二组 0.28 秒计时不含模型冷启动，不能直接与首组或 Qwen4 冷启动耗时比较。

检测框数指实际模型输出数量，不等同于整幅图真实汽车数；本题标注只覆盖特定颜色/距离条件，不能用来计算全图 car 的完整召回率。

## HBB full vocabulary (21)

原始候选中 vehicle 最高分：`0.3772004246711731`；car 最高分：`None`（未请求或未进入返回候选时为 null）。

![实际检测框](hbb_full_21/detections.png)

![输出框局部放大，仅用于结果检查](hbb_full_21/detection_crops.png)

[原始执行记录](hbb_full_21/execution.json)

## HBB full vocabulary + car (22)

原始候选中 vehicle 最高分：`0.37735068798065186`；car 最高分：`0.016286449506878853`（未请求或未进入返回候选时为 null）。

![实际检测框](hbb_full_21_plus_car/detections.png)

![输出框局部放大，仅用于结果检查](hbb_full_21_plus_car/detection_crops.png)

[原始执行记录](hbb_full_21_plus_car/execution.json)

## Qwen4 independent car detection

MLLM 原始可见依据：The provided image is a satellite view of a roundabout and adjacent roads. While numerous vehicles are visible on the roadways, none of them can be definitively identified as a 'car' based on the visual information available. The objects are too small and lack the necessary detail to distinguish them from other types of vehicles like trucks, buses, or motorcycles.

![实际检测框](mllm_car_independent/detections.png)

[原始执行记录](mllm_car_independent/execution.json)

## 目视复核与错误定位

HBB 的黄色框确实覆盖了大量真实车辆。例如默认全词表图中 #3、#4 是白色/深色轿车，#5、#10 对应可见红色轿车；#2、#6 则是较大的白色厢式车辆。这说明该模型在此图上可以完成车辆候选定位，但 vehicle 标签本身没有完成 car/其他车辆的细类区分。[复核样例及真实框坐标](hbb_visual_review.json)。

MLLM 的原始解释可译为：图中可见许多车辆，但目标太小、细节不足，无法确定为 car，也无法排除卡车、公交车或摩托车。因此它主动保留了空 detections。它不是没有识别出道路上的车辆，也没有在规范化时丢框；原始 JSON 就是空列表。本次正常结束，仅输出 83/4096 tokens，原图完整呈现，未应用 Planner 决策图的 1024 长边缩放；因此没有证据把本次空结果归因于输出截断或该预缩放。

## 结论与边界

全词表 HBB 在同一张图上检出 33 个 vehicle；加入 car 后，car 的有效输出为 0。结合局部放大检查可判断模型能否定位真实车辆。vehicle 是粗类别，保留原始标签，不在规范化层自动改写为 car。

独立 Qwen4 检测状态为 completed，实际接受 0 个 car 框。应结合框与局部放大判断定位质量；成功生成 JSON 只验证格式与来源，不代表检测正确或完整。

本轮未执行红色分类、20 米范围判定或下游作答。原图坐标的规范化结果经现有 extraction 校验器处理，并转换为现有 spatial_v2 图；未新增图或答案协议。

[检测汇总](detection_summary.json) · [运行记录](execution.json) · [源码和历史保留审计](provenance/preservation.json)

可继续验证的路径是先用 vehicle 提示取得候选，再对独立裁剪做 car 子类和颜色确认；本轮没有运行这一步，不能当作已验证的修复，也不能将 vehicle 自动重命名为 car。
