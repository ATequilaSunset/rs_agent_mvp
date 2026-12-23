# 固定全词表 HBB：随机十题真实上游测试

HBB 改为固定检测项目词表中的全部 21 类，Planner 调用不传 categories；只保留 conf/max_det 参数。全词表之外的类别允许 MLLM 补检，car 仍先用 HBB vehicle 粗类候选再补细类。全部真实检出对象保留，额外类别不成为必需证据。

本轮只改上游，图继续使用 spatial_v2、答案协议沿用 spatial_answers_v2；下游模型未调用，共享校验器未修改。

当前结果：**6/10 上游完成，4/10 失败，0/10 尚未结束**。完成表示要求的对象属性和图转换通过现有校验，并非整题 QA 正确率。

![本轮总览](overview.png)

随机抽样记录：[selection.json](selection.json)。随机种子 4036607858931966156；从此前未测的 45 题中一次抽取十题，未根据结果重抽。原题/中译/参考答案与本轮可视化均见逐题报告。

| 题号 | 上游状态 | 对象数 | 轨迹 | 报告 |
|---|---|---:|---|---|
| q0054 | failed | 22 | hbb_detect → invalid_output → perceive → invalid_output | [原图与中译](analysis/thinkgeo_q0054/report.md) |
| q0071 | failed | 0 | invalid_output → invalid_output → invalid_output → invalid_output | [原图与中译](analysis/thinkgeo_q0071/report.md) |
| q0095 | completed | 6 | obb_detect → invalid_output → finish | [原图与中译](analysis/thinkgeo_q0095/report.md) |
| q0114 | failed | 6 | obb_detect → invalid_output → invalid_output → invalid_output | [原图与中译](analysis/thinkgeo_q0114/report.md) |
| q0140 | completed | 2 | invalid_output → obb_detect → finish | [原图与中译](analysis/thinkgeo_q0140/report.md) |
| q0162 | completed | 14 | invalid_output → hbb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0162/report.md) |
| q0194 | completed | 14 | invalid_output → hbb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0194/report.md) |
| q0254 | completed | 1 | obb_detect → perceive → finish | [原图与中译](analysis/thinkgeo_q0254/report.md) |
| q0294 | failed | 11 | obb_detect → hbb_detect → perceive → invalid_output | [原图与中译](analysis/thinkgeo_q0294/report.md) |
| q0331 | completed | 3 | hbb_detect → finish | [原图与中译](analysis/thinkgeo_q0331/report.md) |

本批含航向、道路取证和细类识别等能力边界，需按真实输出检查；不能只凭状态 completed 判断题目做对。保留全部失败及其原始响应。

[固定全词表审计](hbb_full_vocabulary_audit.json) · [逐题摘要](case_summary.json) · [代码差异](provenance/implementation.patch)

本轮逐题观察：

- q0054：HBB 全词表观测被正常接收，随后 Planner 尝试对 vehicle 对象执行 car 的 color 取证，被类别需求校验拒绝并消耗一次机会；最后虽补检到 car/house，car 的 color 仍全部未知，预算耗尽。
- q0071：连续四轮 requirements=[]，全部在动作执行前被拒绝；没有调用 HBB 或自身取证。此失败发生在需求声明阶段。
- q0095：真实调用 OBB，获得 6 个 vehicle 的轴向；第二轮 road 需求重复被拒绝，第三轮按已提交的 vehicle 轴向需求 finish。程序验证通过，但道路数如何由车辆轴向得到仍属于后续推理，未运行下游 QA。 参考按 northwest/southeast 两个有向行驶方向计为 2 条，本轮无向轴向集中在约 20–23°，不能区分相反车头方向；不能据此将车辆轴向的单簇直接当作答案 1。
- q0114：第一轮 OBB 交付 vehicle 粗类而非 car；后续属性请求与 car 需求不匹配，直接补检 car 时又因尚未进行可提供粗类候选的 HBB 尝试被拒绝。最终 car 缺失。
- q0140：第一轮 requirements 为空；第二轮用真实 OBB 取得两架飞机的 axis_length_px，随后完成。交付的是 OBB 长边及相关几何，未取得分割 mask 或实际轮廓面积，不将完成状态当作整题正确率。
- q0162：第一轮空 requirements 被拒绝，随后全词表 HBB 取得 7 个 vehicle；MLLM 独立补检 7 个 car。最终保留两组不同来源/类别的候选，既未把 vehicle 自动改名 car，也未跨类别合并；完成 bbox 取证与图转换。 对本轮 car 中心按原图宽度一半划分，左 1、右 6，与参考计数一致；这是图像几何复核，未运行下游模型。
- q0194：第一轮空 requirements 被拒绝，之后全词表 HBB 检出 14 架 airplane，对全部 14 个候选逐一执行机身颜色取证，再通过只读 finish。取得颜色/中心后才具备后续按黄色机身锚点和 GSD 推理的输入，颜色识别正确性仍需结合裁剪检查。 实际颜色为白色 11、dark grey 1、黄色 1、橙色 1；黄色锚点为 o011。按其中心 100 m 圆域复核有 3 架其他飞机，按参考所用的外扩框规则则有 4 架，后者与参考一致；两种邻域判据需区分，计数属于报告诊断，未作为上游或下游答案提交。
- q0254：直接调用 OBB 取得 1 架 airplane 的无向轴向，再对绑定裁剪取得 color，图转换通过。题目要求相对于正北的机首—机尾有向航向，当前 OBB 未交付 head/tail 或唯一航向；不能将上游 completed 视为已经正确解答航向题。 实测图像坐标无向轴角为 119.25°，不能直接和参考的 315° 单值比较；还需确认图像轴/正北、角度正方向与机头机尾约定，本轮没有这些有向证据。
- q0294：真实执行 OBB(vehicle) → 全词表 HBB → MLLM detect(car)，得到了 5 个 vehicle、5 个 car 和 1 个 bridge。car 框仍没有 axis_orientation_deg；同位置 vehicle 的轴向不会自动跨细类绑定，故按协议拒绝完成。东北/西南有向车头判定也未解决。
- q0331：全词表 HBB 返回 2 个 airplane 和额外 1 个 airport；额外 airport 被保留但未成为必需类别。两架飞机中心距离按 GSD=0.9 折算约 445.27 m，参考约 446.82 m，差约 1.55 m（0.35%）；这是本轮几何输入复核，未运行下游模型。

原生真实输出校验：`{"passed": true, "errors": [], "cases": 10, "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"}`。

[原生运行验证](run_001/validation.json) · [源码与历史保留检查](provenance/preservation.json)

[本轮验收与全词表一致性检查](acceptance.json)
