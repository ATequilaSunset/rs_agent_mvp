# q0364：VLM 补检结构化输出修复

**本轮真实上游状态：failed；候选数：4；类别：{'vehicle': 4}。**
轨迹：hbb_detect → perceive → hbb_detect → finish。

## 原题

Question: Assuming each house has a parking spot in the image, how many free parking spots are available?

中文：假设图像中每栋房屋都配有一个停车位，目前有多少个空闲停车位？

![原图](inputs/images/q0364.png)

## 修复范围

仅修改上游 VLM detection 输出链路。现有 detections/visual_evidence payload 不变，生成时通过 XGrammar JSON Schema 约束顶层对象、请求类别、四个坐标及唯一字段。
使用本地 Qwen4 tokenizer.init_xgrammar 的原始字节词表，避免通用词表转换造成 token mask 不匹配。
保留严格 JSON、坐标范围/顺序和来源校验，不通过覆盖重复键或编造候选来修复响应。
若本轮补检仍校验失败，后续由 Planner 选择的补检动作会携带该次错误及原始输出；不增加自动工具调用或内部重试，不改变三次取证机会。

Planner、工具参数与阈值、1024 预览、上下文/输出预算、实例关联、下游和共享图/答案校验器均保持本轮开始时的状态。
仍使用 spatial_v2 / spatial_answers_v2，没有新增图或答案协议。

## 小样本真实评分（n=1）

| 项目 | 本轮分数 |
|---|---:|
| VLM 输出格式及事实入库 | 1/1 |
| 上游正常完成 | 0/1 |
| spatial_v2 构图与原生校验 | 0/1 |

这是当前 q0364 新生成结果的单例评分，不是全量准确率。没有运行离线测试、历史响应回放或下游模型。
错误反馈分支本轮是否触发：False；未触发的分支不计为已实测通过。

| 新生成响应 | 输出 tokens | grammar 正常终止 | 事实入库 |
|---|---:|---|---|
| run_001/samples/thinkgeo_q0364/upstream/round_02/perception/generation/response.json | 24 | True | True |

程序完整性校验与输出格式通过不证明全部检测框正确。候选定位质量需结合原图复核；完整原始数据见 objects.json。

![本轮候选：房屋红框，其他类别青框](attempt_001_objects_overlay.png)

## 可复核记录

- [本轮摘要](attempt_001_summary.json)、[原生状态](run_001/samples/thinkgeo_q0364/upstream/status.json)、[完整轨迹](run_001/samples/thinkgeo_q0364/upstream/trace.json)。
- [原生校验](run_001/validation.json)、[新生成对象](attempt_001_objects.json)、[模型输入与约束](run_001/samples/thinkgeo_q0364/upstream/round_02/perception/generation/request.json)。
- [源码改动](attempt_001_upstream_changes.patch)、[来源/历史保护检查](attempt_001_preservation_checks.json)、[真实日志](inference.log)。

错误记录：['ValueError: HBB categories must belong to declared requirements', 'ValueError: finish must only declare evidence sufficiency, not supply new facts']。
