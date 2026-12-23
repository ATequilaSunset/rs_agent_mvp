# q0202：车辆细类语义修复与真实重测

**本轮上游程序 completed；候选标签统计 {'truck': 3, 'car': 4}；轨迹 hbb_detect → perceive → finish。**
归一化修复与实际检测质量分别评估。若人工车型/卡车范围复核未通过，即使程序完成，也不能认为原题正确解决；本轮未运行下游模型。

## 原题

**Question:** How many cars are within 20 meters of the truck (gsd = 0.3)?

**中文：**卡车周围 20 米范围内有多少辆汽车？GSD＝0.3。

![原图](inputs/images/q0202.png)

## 改动

新增独立 semantic_categories 层，保留 car、truck、bus、small_vehicle、large_vehicle 等细类，仅统一真正同义名称和拼写。原 categories.canonical_category 的固定模型粗类行为保持原样。
上游需求、HBB 输出和 SAM3 框绑定通过 HBB 语义词表获得相同细类名，重复需求校验保持严格，不通过合并两个 vehicle 需求绕过报错。
OpenRSD 继续按已有缓存类别工作：细类不能被静默改成 vehicle；Planner 可按能力描述显式请求 vehicle 粗类几何，其来源和类别保留为 vehicle，不能满足 car/truck 细类需求，也不跨标签自动绑定几何。
Planner 提示和工具摘要已明确上述区别。下游、共享图/答案校验器、模型权重、图像、阈值和预算保持原样，继续使用 spatial_v2 / spatial_answers_v2。

## 单例真实结果（n=1）

| 检查 | 结果 |
|---|---|
| no_duplicate_requirement_error | True |
| external_tool_executed | True |
| car_and_truck_both_extracted | True |
| upstream_completed | True |
| spatial_v2_transition_pass | True |
| semantic_categories_preserved_in_graph | True |
| subtype_and_truck_extent_visual_pass | False |

| 轮次 | 动作 | 参数 | 执行结果 |
|---|---|---|---|
| 1 | hbb_detect | {"categories": ["car", "truck"]} | observed |
| 2 | perceive | {"mode": "detect", "categories": ["car"], "fallback_reason": "HBB有效调用未检出car类别，需要通过自身视觉能力补充检测"} | observed |
| 3 | finish | — | finish 接受 |

程序仍缺的证据：`[]`。

![新生成候选：car 青框、truck 红框](objects_overlay.png)

## 生成后复核

原来的检测前 car/truck 重名冲突已消除：首轮 requirements 保留 car 与 truck，真实 HBB 请求 category_mapping 为 0→car、1→truck；没有 Duplicate requirement category，HBB 已执行。随后 VLM 补检获得 4 个 car 候选，位置对应原图四辆小汽车，原生上游完成并生成保留两类名称的 spatial_v2 图。但 HBB 返回的 3 个 truck 标签中，o001、o002 实为小汽车，分别与 VLM 的 o005、o007 指向同一实体；o003 只覆盖真正长卡车的驾驶室，没有包括货厢/拖挂。故 4 car / 3 truck 只是候选标签统计，不是实际车型数量，车型和卡车几何证据仍不可靠。此次归一化修复通过，上游控制流程完成，人工车型/卡车范围复核未通过，不能认定原题已答对。

题库参考在生成后核对：真正卡车框为 [850,202,1094,324]，参考将该框向外扩展 67 像素后计数，得到 1 辆车。该口径是扩展框范围计数，并非中心到中心的 20 米圆半径；参考框、范围和数量没有传给本轮模型。

根据本轮对象中心按 GSD=0.3 米/像素做的诊断距离：`[{"truck": "o001", "car": "o004", "center_distance_px": 213.2012192377333, "center_distance_m_assuming_gsd_0_3": 63.96036577131999, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 180.986179, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 54.295853699999995, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o001", "car": "o005", "center_distance_px": 1.7826881911139796, "center_distance_m_assuming_gsd_0_3": 0.5348064573341939, "within_20_m_center_to_center": true, "car_center_to_truck_bbox_px": 0.0, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 0.0, "within_20_m_car_center_to_truck_bbox": true}, {"truck": "o001", "car": "o006", "center_distance_px": 285.7671545410233, "center_distance_m_assuming_gsd_0_3": 85.73014636230698, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 247.725458, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 74.3176374, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o001", "car": "o007", "center_distance_px": 543.6812448166531, "center_distance_m_assuming_gsd_0_3": 163.10437344499593, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 507.017762, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 152.1053286, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o002", "car": "o004", "center_distance_px": 753.9879600651235, "center_distance_m_assuming_gsd_0_3": 226.19638801953704, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 717.017457, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 215.1052371, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o002", "car": "o005", "center_distance_px": 544.5091889757468, "center_distance_m_assuming_gsd_0_3": 163.35275669272406, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 506.798032, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 152.0394096, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o002", "car": "o006", "center_distance_px": 264.5345145673529, "center_distance_m_assuming_gsd_0_3": 79.36035437020587, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 229.466746, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 68.8400238, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o002", "car": "o007", "center_distance_px": 1.1190317043440592, "center_distance_m_assuming_gsd_0_3": 0.33570951130321774, "within_20_m_center_to_center": true, "car_center_to_truck_bbox_px": 0.0, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 0.0, "within_20_m_car_center_to_truck_bbox": true}, {"truck": "o003", "car": "o004", "center_distance_px": 939.9478334181231, "center_distance_m_assuming_gsd_0_3": 281.9843500254369, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 897.232935, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 269.1698805, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o003", "car": "o005", "center_distance_px": 728.7464099722599, "center_distance_m_assuming_gsd_0_3": 218.62392299167797, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 685.40295, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 205.62088500000002, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o003", "car": "o006", "center_distance_px": 453.07855310558034, "center_distance_m_assuming_gsd_0_3": 135.9235659316741, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 413.327934, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 123.9983802, "within_20_m_car_center_to_truck_bbox": false}, {"truck": "o003", "car": "o007", "center_distance_px": 190.33049232547327, "center_distance_m_assuming_gsd_0_3": 57.09914769764198, "within_20_m_center_to_center": false, "car_center_to_truck_bbox_px": 152.551248, "car_center_to_truck_bbox_m_assuming_gsd_0_3": 45.76537439999999, "within_20_m_car_center_to_truck_bbox": false}]`。
同时列出 spatial_v2 已有的中心距 dist_center_px 和汽车中心到卡车框的 dist_box_px；“距卡车 20 米”的具体口径不能在本轮上游中预先强制替下游选择。
这是生成后的数值核对，没有向 Planner 传参考框、答案或历史响应，也没有调用下游模型。与历史原图失败的比较仅说明旧问题的背景，不使用旧响应替代本轮测试。

本轮是否实际触发粗类 OBB 适配分支：False。未触发的分支不计为实测通过；粗细类跨工具关联和重复候选处理没有在本轮新增策略。

## 复核资料

[摘要](summary.json) · [原生状态](run_001/samples/thinkgeo_q0202/upstream/status.json) · [轨迹](run_001/samples/thinkgeo_q0202/upstream/trace.json) · [对象与来源](objects.json) · [原生校验](run_001/validation.json) · [当前词表映射审计](run_001/samples/thinkgeo_q0202/upstream/tool_capabilities.json) · [测量核对](measurement_diagnostic.json) · [源码改动](upstream_changes.patch) · [历史和下游保护检查](preservation_checks.json) · [配置](config.yaml) · [真实日志](inference_run_001.log)
