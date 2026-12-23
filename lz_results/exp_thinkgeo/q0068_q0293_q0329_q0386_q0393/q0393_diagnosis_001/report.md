# q0393 独立诊断

**结论：HBB 已定位泳池，流程失败在分割调用前的类别匹配，以及后续无效的属性回退。当前配置还存在分割类别覆盖与 shape 取证入口的限制。原运行从未执行泳池分割，也未执行 VLM 属性取证。**

原题：Detect every above-ground swimming pool, infer its shape (rectangular, oval, or circular).

中文：检测图中所有地上式游泳池，并判断各自的形状：矩形、椭圆形或圆形。

![定位与事后裁剪分析](01_localization_and_shape.png)

目视原图，明显可见一个蓝色地上泳池；在题目给出的三类中，其长条且两端圆弧的轮廓更符合 oval。此判断是事后图像检查，不能记为 Qwen4 在原实验中已识别形状。诊断图中的裁剪也未送给原运行。

| 轮次 | Planner 动作 | 实际结果及原因 |
|---|---|---|
| 1 | HBB 检测 above-ground swimming pool | 成功：1 个候选 o001，置信度约 0.5198，框住蓝色泳池；需求声明 bbox、mask、area_px2。 |
| 2 | segment_objects 同一原始英文类别 | 执行前失败：HBB 观测类别已规范化为 above_ground_swimming_pool，绑定函数按字符串精确匹配，找不到原始英文类别对应框。没有调用 SAM3。 |
| 3 | perceive:attributes，o001，color | 执行前失败：需求中只有 bbox/mask/area_px2，没有 color；校验报 Perception must address declared evidence requirements。没有生成裁剪或调用属性 VLM。颜色也不能补齐形状/掩码证据。 |
| 4 | 预算已耗尽；finish 且 evidence_sufficient=false | 上游 failed，mask 与 area_px2 仍 unknown；只保存 partial extraction，没有进入图转换及下游。 |

**第二轮的直接问题是类别名称边界不一致。** HBB 收到 `above-ground swimming pool`，返回对象类别 `above_ground_swimming_pool`；SAM3 绑定侧未对请求做同样规范化。错误 “HBB has no boxes” 不能解读为 HBB 没有检测到泳池。CPU 离线重放原参数可复现拒绝；只将参数换为规范名后能绑定 1 个真实框。

**仅修正类别名称还不足以跑通。** 原运行给 Planner 的 SAM3 supported_categories 列表不包含 `above_ground_swimming_pool`；适配器还会要求类别必须属于配置词表。因此规范名能通过框绑定，但当前配置仍不允许泳池类别进入分割。这里描述的是项目配置/适配层限制，不能据此断言 SAM3 模型本身无法分割泳池。

代码位置：`src/rs_agent/sam3_backend.py:60` 按类别精确选框；`:125` 检查配置词表；`configs/sam3_dior20_river.json` 保存当前分割类别。

**第三轮存在 Planner 的回退规划错误，以及当前取证范围的限制。** Planner 想用自身视觉能力辅助判断形状，却实际请求了 color，且未在 requirements 声明 color。当前属性白名单只有 color、fuselage_color、material、visible_condition，没有 shape；即使把本轮 color 改成 shape，也会被现有需求/属性校验拒绝。当前提示词对轮廓问题要求真实 mask，Planner 又在首轮锁定 mask 和 area_px2，后续不允许删除缺失需求；因此无法用颜色补齐这条证据链。面积标量和 bbox 本身也不能可靠区分椭圆/圆形/矩形。

代码位置：`src/rs_agent/extraction.py:13` 定义允许属性；`:81` 保持 requirements 只增不减；`src/rs_agent/upstream.py:59` 校验视觉取证；`prompts/planner_extraction.txt` 声明轮廓证据策略。

**最终错误文案不是实际根因。** “finish must only declare evidence sufficiency, not supply new facts” 来自共用条件分支。本次 finish 没有补写事实，而是 evidence_sufficient=false，所以被该分支拒绝。真实终局是预算用尽、mask/area_px2 缺失。失败出口保持了证据约束，但错误文案缺少区分。

所有 4 次 Planner 决策都正常结束，分别输出 90、77、108、96 tokens，预算均为 1024。视觉取证请求数为 **0**。本题没有发生输出 token 截断，增大 perception_tokens 无法解决此次失败，也不能从此轨迹判断 Qwen4 是否具备形状识别能力。

后续若单独迭代上游，建议先统一类别规范化，并让 Planner 在规划时核对工具对该类别的真实支持。然后按研究目标选择证据策略：保持真实 mask 要求时，补齐并验证泳池的分割调用路径；若希望 MLLM 对形状做直接取证，则在现有协议可扩展字段、共用校验器及提示词内增加有来源的对象 shape 属性，并从初始需求阶段支持这一路径。不得把颜色当作形状、伪造 mask/area，或仅为 finish 删除缺失需求。下游与现有 spatial_v2 / spatial_answers_v2 协议保持独立。

本次仅诊断，未改代码、提示词、配置，也未重跑模型；原运行保持原样。

可复核材料：[原生轨迹](../run_001/samples/thinkgeo_q0393/upstream/trace.json)、[原生部分交付](../run_001/samples/thinkgeo_q0393/upstream/extraction_results.partial.json)、[原生工具能力](../run_001/samples/thinkgeo_q0393/upstream/tool_capabilities.json)、[离线重放与完整审计](audit.json)。

![原图](original_q0393.png)
