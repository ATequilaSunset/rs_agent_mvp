# q0364：VLM 补检结构化输出修复

**本轮真实上游状态：completed；候选数：10；类别：{'vehicle': 4, 'house': 6}。**
轨迹：hbb_detect → perceive → finish。

## 原题

Question: Assuming each house has a parking spot in the image, how many free parking spots are available?

中文：假设图像中每栋房屋都配有一个停车位，目前有多少个空闲停车位？

![原图](inputs/images/q0364.png)

## 修复范围

仅修改上游 VLM detection 输出链路。现有 detections/visual_evidence payload 不变，生成时通过 XGrammar JSON Schema 约束顶层对象、请求类别、四个坐标及唯一字段。
使用本地 Qwen4 tokenizer.init_xgrammar 的原始字节词表，避免通用词表转换造成 token mask 不匹配。
保留严格 JSON、坐标范围/顺序和来源校验，不通过覆盖重复键或编造候选来修复响应。
若本轮补检仍校验失败，后续由 Planner 选择的补检动作会携带该次错误及原始输出；不增加自动工具调用或内部重试，不改变三次取证机会。
检测提示同步明确了“遍历所有请求类别实例、bbox_1000 先于 category、纳入边界截断对象”。约束仍允许合法的空列表，不硬编码房屋数、车辆数或答案。

主脑决策提示及动作协议、工具参数与阈值、1024 决策预览、上下文/输出预算、实例关联、下游和共享图/答案校验器均保持本轮开始时的状态。
仍使用 spatial_v2 / spatial_answers_v2，没有新增图或答案协议。

## 本轮两次真实运行

| 运行 | VLM 房屋候选 | 上游状态 | 说明 |
|---|---:|---|---|
| run_001 | 0 | failed | 仅加结构约束时生成了合法空列表，仍缺房屋证据；保留[第一次报告](attempt_001_report.md)及原始轨迹。 |
| run_002 | 6 | completed | 补充检测提示并调整为 bbox 在前的字段顺序，重新调用真实模型。 |

两次均使用当前原图和题目、同一模型及预算；没有把第一次响应或历史响应作为第二次输入。下表只按最终版本的新生成结果评分，同一道题不重复计为两个样本。

## 小样本真实评分（n=1）

| 项目 | 本轮分数 |
|---|---:|
| VLM 输出格式及事实入库 | 1/1 |
| 上游正常完成 | 1/1 |
| spatial_v2 构图与原生校验 | 1/1 |

这是当前 q0364 新生成结果的单例评分，不是全量准确率。没有运行离线测试、历史响应回放或下游模型。
错误反馈分支本轮是否触发：False；未触发的分支不计为已实测通过。

| 新生成响应 | 输出 tokens | grammar 正常终止 | 事实入库 |
|---|---:|---|---|
| run_002/samples/thinkgeo_q0364/upstream/round_02/perception/generation/response.json | 237 | True | True |

程序完整性校验与输出格式通过不证明全部检测框正确。候选定位质量需结合原图复核；完整原始数据见 objects.json。

![本轮候选：房屋红框，其他类别青框](objects_overlay.png)

人工查看本轮候选图：顶部、底部各有一栋边界截断房屋，已包含在 6 个房屋候选中；4 个车辆框分别覆盖可见车辆。按题设作诊断性计算为 6−4＝2，与参考答案一致。这是输出后的人工核对，不是下游模型结果，也没有将参考答案或人工判断回填到上游。

## 运行配置

Qwen4-35B-A3B，原图 1280×685，主脑决策预览长边 1024；上下文 16384 tokens，决策与感知输出上限各 1024 tokens，最多 3 次取证。使用 GPU 3/6/2/1/7/4，n-gram 表按行分到最后两张卡。最终运行正常退出；模型加载及取证全过程约 538 秒，其中样本上游约 140 秒。

## 可复核记录

- [本轮摘要](summary.json)、[原生状态](run_002/samples/thinkgeo_q0364/upstream/status.json)、[完整轨迹](run_002/samples/thinkgeo_q0364/upstream/trace.json)。
- [原生校验](run_002/validation.json)、[新生成对象](objects.json)、[模型输入与约束](run_002/samples/thinkgeo_q0364/upstream/round_02/perception/generation/request.json)。
- [源码改动](upstream_changes.patch)、[最终源码哈希](provenance/final_source_sha256.json)、[来源/历史保护检查](preservation_checks.json)、[最终真实日志](inference_run_002.log)。

错误记录：[]。
