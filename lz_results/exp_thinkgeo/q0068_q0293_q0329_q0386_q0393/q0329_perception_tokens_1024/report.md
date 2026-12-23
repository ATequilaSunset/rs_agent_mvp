# q0329：仅调整 perception_tokens 的复测

题目：How many cars are currently on the road in this image?

中文：图中当前道路上有多少辆汽车？

唯一配置调整：`upstream.perception_tokens: 384 → 1024`，修改于 `configs/react_extraction.yaml`。GPU 沿用物理 3、6、2、7；输入、Qwen4 模型、提示词、工具、检测默认参数、300 秒步骤超时、3 次取证预算均保持原配置。道路参照取证本轮暂不处理。未运行下游。

本次上游状态为 **completed**，规范化候选 **16** 个；perceive_detection: 764/1024 tokens, complete=True。

| 设置 | 上游状态 | VLM 实际输出 token | 正常结束 | 规范化候选数 | 已入库 VLM 观测 | 取证次数 | 生成 spatial_v2 图 |
|---|---|---:|---|---:|---:|---:|---|
| 旧：384 | failed | 384 | False | 1 | 0 | 3 | False |
| 新：1024 | completed | 764 | True | 16 | 1 | 2 | True |

视觉请求逐字段比较，唯一差异为 `max_new_tokens`；新输出的前 **384 tokens 与旧输出完全一致**，随后继续生成到 **764 tokens** 并正常结束。这直接支持本次原有视觉取证失败由输出预算不足造成。新流程为 `HBB（0 框）→ VLM 补检（16 框）→ finish`，使用 2 次取证，完成规范化及图转换。

事后查看原图和候选框，道路上方红车 `o015`、下方深色车 `o016` 均已交付；左上码头船只也被输出为 `vehicle`，类别精度仍存在问题。本次只记录这一现象。

`completed` 表示取证与协议校验通过，不代表本题数量答案正确。本次未增加道路范围证据，候选框也包含道路以外的目标；框数不能直接作为道路上的汽车数量。

![新旧规范化候选对照](01_before_after.png)

| 轮次 | 动作 | 参数 | 执行结果 | Planner 原始理由 |
|---|---|---|---|---|
| 1 | `call_tool` / `hbb_detect` | `{"categories": ["car"]}` | observed | 需要检测图像中所有汽车的位置，以确定哪些汽车在道路上 |
| 2 | `perceive` / `` | `{"mode": "detect", "categories": ["vehicle"], "fallback_reason": "HBB有效调用未检出vehicle类别的候选"}` | observed | HBB未检出车辆，使用自身视觉能力补检图像中的车辆 |
| 3 | `finish` / `` | `{}` | finish accepted | 已通过自身视觉能力补检获得所有车辆候选及其bbox，missing_evidence为空，证据齐全 |

独立上游校验：`True`；代码和提示词哈希保持一致；历史 43 个受保护文件哈希保持一致。全部配置逐字段对照，仅有本次 token 预算变化。VLM 请求逐字段差异见 [integrity.json](integrity.json)。协议继续使用 `spatial_v2`，下游源码未改动，也未调用下游。

单题耗时：原记录 151.487 秒，本次 279.477 秒。原题位于已加载工具的五题批次中，本次独立运行包含工具首次初始化；整体耗时不作为纯 token 参数性能对比。VLM 原始生成耗时见 [comparison.json](comparison.json)。

![原图](original_q0329.png)

可复核文件：[完整对照](comparison.json)、[独立校验](independent_validation.json)、[原生运行状态](run_001/report.json)、[新流程轨迹](run_001/samples/thinkgeo_q0329/upstream/trace.json)、[日志](inference.log)、[唯一配置差异](provenance/config_diff.json)。旧运行及此前诊断保持原样。
