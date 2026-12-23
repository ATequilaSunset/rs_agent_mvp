# q0010 清理、长度取证与场地占用修复

本轮仅修改上游；Qwen4 对 q0081、q0311 真实重新推理，q0129 单独真实调用 HBB 一次。下游、共享空间图校验器与历史实验保持不变。图协议继续使用 spatial_v2，答案协议维持 spatial_answers_v2；本轮未调用下游模型。

## 题库清理

q0010 已同步从主题库、分类题库/索引、保留题号清单、vis 卡片、图集索引与 PDF 移除。当前 87 题、87 张 vis、73 张原图。共享 P1492.png 仍供其他题使用，未删除。

完整原目录备份：`/data/lz/Bench/ThinkGeo/RGB_non_disaster_backup_before_q0010_mismatch_20261216_175841`。部署审计：[deployment_report.json](/data/lz/pythonProjects/RS_Agent_MVP/output/dataset_maintenance/20261216_175841_q0010_mismatch/deployment_report.json)。

## 修改内容

- 长度：新增可声明属性 axis_length_px；根据真实 OBB 四角经现有共用几何函数计算，逐对象记录属性状态与 OBB 来源。显式长度题若只声明 bbox，将在执行动作前拒绝，不可用 HBB 外包框或目测长度完成。Planner 仍自主选择工具和参数。
- 占用：球场/泳池占用题要求宿主 bbox + visible_condition，person 为可选辅助查询；禁止把 person 设为必须有正检出的类别。逐宿主裁剪，由 MLLM 直接取证 occupied / unoccupied / null。空 person 检测不能证明无人；null/冲突仍不能 finish。显式问人数的题继续要求人数相关证据。
- 无新增图或答案协议；规范化层继续输出对象自身属性，再进入现有 spatial_v2 过渡处理。

## q0081：长度取证

> Are all the planes of same length?

中文：所有飞机的长度都相同吗？

![q0081 原图](inputs/images/q0081.jpg)

本次状态：**completed**；长度取证验收：**True**。

实际动作：`invalid_output → obb_detect → finish`。

![q0081 本轮真实 OBB 证据](thinkgeo_q0081_evidence.png)

| 对象 | OBB 长边（px） | 属性状态 |
|---|---:|---|
| o001 | 110.10 | available |
| o002 | 91.36 | available |
| o003 | 111.34 | available |
| o004 | 115.16 | available |

第一轮 Planner 的 requirements 为空，执行器拒绝该决策并消耗一次机会，没有实际调用工具；第二轮自主恢复为 airplane 的 bbox + axis_length_px 并执行 OBB，第三轮 finish。这个已有的输出问题本轮未扩展修改。

这里交付的是图像平面的 OBB 长边，不保证等价于飞机机身长度，也没有在上游作等长判断。原题数据标注对长度的定义与 OBB 长边可能不同，应交由下游结合测量语义解释。

## q0129：只检测 car

> How many red cars are within 20 meters of the roundabout?

中文：环岛周围 20 米内有多少辆红色汽车？

![q0129 原图](inputs/images/q0129.png)

原图 1178×1232，单独传入 categories=[car]；真实文本提示为 `car .`，默认 conf=0.2、max_det=300，模型原有短边 800/长边上限 1333 缩放保持不变。只调用 HBB，不含 Planner/颜色取证/米制推理。耗时 38.13 秒。

结果：**0 个有效 car 框**；原始 300 个候选的最高置信度仅 **0.051471**，全部低于 0.2。原始类别与规范类别均为 car，不存在本次被 vehicle 合并或类别过滤丢失的情况。只请求 car 也未解除漏检；当前模型/原图尺度/文本提示/阈值组合下没有形成可靠 car 检测。开放词汇接受 car 并不保证这张图能检出。不能据此推断所有尺度/提示下都不具备 car 检测能力；本轮未降低阈值、切片或更换模型。

![q0129 原始候选及分数](q0129_hbb_car_only/diagnostic.png)

虚线为未通过阈值的原始候选，不能当作有效检测。最高分候选也不构成可靠 car 框；仅把阈值降低至 0.05 不等于问题得到解决。

## q0311：场地占用

> Is any of the basketball court occupied?

中文：是否有篮球场被人使用？

![q0311 原图](inputs/images/q0311.jpg)

本次状态：**completed**；占用取证验收：**True**；person 是否必需：**False**。

实际动作：`hbb_detect → perceive → finish`。

![q0311 本轮状态证据](thinkgeo_q0311_evidence.png)

| 场地 | visible_condition | 状态 |
|---|---|---|
| o001 | occupied | available |
| o002 | unoccupied | available |

**修复验收通过，参考答案一致性未通过。** 本次 HBB 请求了 basketballcourt + person，实际检出 2 个篮球场、0 个 person；person 不在 requirements 中，流程正常继续逐场地取证。两个场地分别被 Qwen4 判成 occupied 和 unoccupied。参考答案为两个篮球场均无人，因此本轮视觉事实与参考不一致，不能报告为这道题做对。

错误定位：发生在 round_02 的 MLLM 属性取证，o001 原始回复声称看到 several small, dark human figures，规范化层原样登记为 occupied，未把空 person 检测改写为无人，也未把两个场地合并。实际 o001 裁剪仅 172×125 像素；从裁剪中无法确认模型所声称的多人站立/移动，描述缺乏可核实的人体定位，更符合小尺度纹理误判/视觉幻觉。场地检测框与参考框接近，主要残留问题是自身视觉取证可靠性。

本轮修复了 person 必需性与逐场地取证，真实视觉误判及其来源完整保留，供后续独立迭代。

**o001 直接视觉依据：** Several small, dark human figures are visible standing and moving on the surface of the court, indicating active use.

![o001 实际送入模型的绑定裁剪](run_001/samples/thinkgeo_q0311/upstream/round_02/perception/o001/crop.png)

**o002 直接视觉依据：** The visible interior of the basketball court shows only painted markings on the surface, with no visible people or users present on the playing area.

![o002 实际送入模型的绑定裁剪](run_001/samples/thinkgeo_q0311/upstream/round_02/perception/o002/crop.png)

## 验收边界与审计

本轮真实小样本取证验收：2/2；原生运行校验 passed=True。这不是下游 QA 正确率或题库全量成绩。q0129 独立 HBB 的有效检测数为 0，按实际结果报告。

机器审计：[acceptance.json](acceptance.json)、[原生验证](run_001/validation.json)、[源代码差异](provenance/implementation.patch)、[历史与下游保留检查](provenance/preservation_report.json)。

执行参数、模型原始响应、每轮 context/decision/observation、真实工具输出及裁剪均保存在本目录。长度取证与占用取证的策略分支仅对显式题意匹配启用，未覆盖所有语言改写；本次 Planner 实际选择了可选 person 查询，零检出仍能完成的分支已真实覆盖；occupied/unoccupied 的图像判断正确性需另行评估。
