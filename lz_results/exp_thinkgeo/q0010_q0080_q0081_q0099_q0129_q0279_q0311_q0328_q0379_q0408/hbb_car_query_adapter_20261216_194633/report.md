# HBB car→vehicle 查询适配

已将映射放在 LAE-DINO/HBB 查询适配层。Planner 传 car 时实际提示 vehicle；car 与 vehicle 同时请求时去重。truck、bus 及全局语义规范化保持独立，避免把粗类检测结果直接登记为 car。

## 实现

- `lae_dino.resolve_hbb_query` 统一生成 requested_parameters、resolved_parameters 和 query_category_mapping。只有 car 及其真实同义名映射为 vehicle。
- 底层模型接收实际类别，返回仍保留 vehicle 和原始 raw_class_name。请求词、实际提示、映射、置信度和类别来源一起保存在审计记录中。
- 上游执行器按实际查询类别接收 observation，不再因请求 car、返回 vehicle 发生未声明类别异常。
- car 的搜索记录为 coarse_candidates，表示检测到了粗类候选，允许后续 MLLM 补取 car 细类证据；car 的必需证据仍不会被粗类自动满足。
- Planner 工具摘要和系统提示已更新。图继续使用 spatial_v2；共享校验器和下游未修改。

## 本轮真实验证

> How many red cars are within 20 meters of the roundabout?

中文：环岛周围 20 米内有多少辆红色汽车？

![原图](inputs/q0129.png)

仅在 q0129 原图进行三个代表性真实 HBB 调用，并补一组当前版本全词表对照，默认 conf=0.2，无切片、无阈值调整。通过真实 `_call_tool` 接收、ExtractionState 归一化及现有共享校验器验证。未运行完整 Qwen4 Planner 或下游 QA。

| 请求类别 | 实际类别 | 模型输出 | 观测/图结构校验 |
|---|---|---|---|
| ['car'] | ['vehicle'] | {} | passed |
| ['car', 'vehicle'] | ['vehicle'] | {} | passed |
| ['car', 'truck'] | ['vehicle', 'truck'] | {'vehicle': 2} | passed |
| ['airplane', 'airport', 'groundtrackfield', 'harbor', 'baseballfield', 'overpass', 'basketballcourt', 'ship', 'bridge', 'stadium', 'storagetank', 'tenniscourt', 'expressway service area', 'trainstation', 'expressway toll station', 'vehicle', 'golffield', 'windmill', 'chimney', 'dam', 'river channel', 'car'] | ['airplane', 'airport', 'groundtrackfield', 'harbor', 'baseballfield', 'overpass', 'basketballcourt', 'ship', 'bridge', 'stadium', 'storagetank', 'tenniscourt', 'expressway service area', 'trainstation', 'expressway toll station', 'vehicle', 'golffield', 'windmill', 'chimney', 'dam', 'river channel'] | {'vehicle': 33} | passed |

### car

实际文本提示：`vehicle .`。

![真实检测框](car/detections.png)

[请求与结果](car/result.json) · [类别适配审计](car/category_resolution.json)

### car_vehicle

实际文本提示：`vehicle .`。

![真实检测框](car_vehicle/detections.png)

[请求与结果](car_vehicle/result.json) · [类别适配审计](car_vehicle/category_resolution.json)

### car_truck

实际文本提示：`vehicle . truck .`。

![真实检测框](car_truck/detections.png)

[请求与结果](car_truck/result.json) · [类别适配审计](car_truck/category_resolution.json)

### full_21_plus_car

实际文本提示：`airplane . airport . groundtrackfield . harbor . baseballfield . overpass . basketballcourt . ship . bridge . stadium . storagetank . tenniscourt . expressway service area . trainstation . expressway toll station . vehicle . golffield . windmill . chimney . dam . river channel .`。

![真实检测框](full_21_plus_car/detections.png)

[请求与结果](full_21_plus_car/result.json) · [类别适配审计](full_21_plus_car/category_resolution.json)

## 检测结果解释

单独请求 car 和 car+vehicle 均实际只提示 vehicle，均为 0 个有效框；最高原始得分 0.158232，低于 conf=0.2。car+truck 实际提示 vehicle+truck，检出 2 个 vehicle、0 个 truck。补跑全词表+car 后，car 与已有 vehicle 去重，实际仍为原 21 类全词表，结果见上表。

这说明该图存在明显的文本词表上下文效应：指定映射已生效，但仅把 car 换成 vehicle 并不能复现此前的全词表检出表现。架构仍按 Planner 明确请求的类别查询；本轮全词表作为真实对照单独执行。


## 语义边界

本修改实现 car→vehicle 提示适配，并按真实返回登记 vehicle 候选。只提示 vehicle 在本图仍可能低于默认检测阈值，不能把映射成功等同于检测成功。候选可能包含轿车、厢式车和其他车辆，不能当作已经完成 car 细类判定。若 question 严格要求 car，仍需继续取细类证据；本次状态记录中 car 仍为缺失。单独的诊断图只展示实际观测候选，并不表示完整上游已接受 finish。

[代码差异](provenance/implementation.patch) · [真实执行记录](execution.json) · [历史与源码保留审计](provenance/preservation.json)
