# q0262 单题诊断：图像 token 超出上游上下文预算

**本次是执行失败：Qwen4 尚未生成决策，工具没有执行，没有得到泳池数量或最终答案。**
根因发生在六卡模型已成功加载之后、首次模型生成之前，不应归因于 n-gram 分片、OpenRSD 漏检或下游统计错误。
本报告只做历史请求复核和 CPU 预处理对照，没有修改架构、预算、原始记录或运行新的模型推理。

## 原题与图像

原文：Considering the dimension of 4592x3072, which half, upper or lower, has more swimming pools?

中文：对于这幅尺寸为4592×3072的图像，上半部分和下半部分哪一半的游泳池更多？

原图 4592×3072，中线为 y=1536。下图只叠加分析用分界线，没有检测框或模型答案。

![上下半图分界](figures/image_halves.png)

[未标记原图](../inputs/images/q0262.jpg)。
题库参考答案是上半部分 4 个、下半部分 1 个，因此上半部分更多。这是离线诊断时读取的参考记录，
不属于本架构的输出，也未传入之前的推理。见 [参考记录](reference_for_diagnosis.json)。

从图像可见，街道和庭院存在大量积水，泳池水面偏暗，池体附近还存在小型圆形附属池。
后续检测应依靠泳池边缘及庭院结构区分泳池和周围积水，不能只按蓝色区域计数。
这些是图像本身的识别难点；本次没有发生检测，不能把它们认定为已发生的漏检/误检原因。

## 实际失败位置

原图 + question → build_context → Processor 展开图像 tokens → **长度检查拒绝**。

[生成入口检查](/data/lz/pythonProjects/RS_Agent_MVP/src/rs_agent/vlm_backend.py:199) 在调用 `model.generate` 之前判断：

```python
input_tokens + max_new_tokens > max_context_tokens
```

首轮的精确构成为：

| 项目 | tokens |
|---|---:|
| 图像占位 tokens | 13,824 |
| 系统提示、工具摘要、用户请求、状态及其他结构 tokens | 2,713 |
| 输入合计 | 16,537 |
| 预留决策输出 | 1,024 |
| 总需求 | 17,561 |
| 当前 harness 预算 | 16,384 |
| 超出量 | 1,177 |

图像 tokens 占输入约 83.6%。首轮 extraction_results 为空，尚无对象列表，故本次超长不是候选对象积累造成的。
模型 Processor 的图像像素上限允许这张约 1,411 万像素的原图基本保持原分辨率。
实际 image_grid_thw 为 [1,192,288]，共有 55,296 个 patch，经 merge_size=2 合并后得到 13,824 个图像 tokens。
缺少把图像像素/视觉 token 数与剩余文本预算联动的策略，是这里的工程问题。

16,384 是当前上游配置中的 `max_context_tokens`，不是通过本次实验测得的模型理论上下文极限。
增加 GPU 解决了权重放置，未自动改变这个程序长度限制。
`perception_tokens` 不参与本次决策检查；只减小 `decision_tokens` 也不够，因为输入自身 16,537 已大于 16,384。

原始 [首轮请求](../ngram_sharded_6gpu_001/run_001/samples/thinkgeo_q0262/upstream/round_01/decision/request.json)
被离线 Processor 完整复现，input token IDs 逐项完全一致，排除了本次 token 统计只靠尺寸估算的情况。

## 为什么会连续失败四轮

[异常分支](/data/lz/pythonProjects/RS_Agent_MVP/src/rs_agent/upstream.py:178) 将这个 ValueError 按可继续反馈的错误处理，
前三轮各消耗一次取证机会；第三轮后仍有一次只读检查。图像没有变化，错误历史却进入了下一轮上下文。

| 轮次 | 图像 tokens | 其他输入 tokens | 输入+输出预留 | 超出预算 |
|---|---:|---:|---:|---:|
| round_01 | 13,824 | 2,713 | 17,561 | 1,177 |
| round_02 | 13,824 | 2,830 | 17,678 | 1,294 |
| round_03 | 13,824 | 2,947 | 17,795 | 1,411 |
| round_04 | 13,824 | 3,064 | 17,912 | 1,528 |

因此是同一项不能通过原样重试恢复的预算错误被重复触发，而不是模型思考四次仍然答错。
实际状态记录为：main_decision_requests=4，但 backend_generation_requests=0、external_tool_calls=0、actions_executed=0，
objects=0、requirements=[]。processed_images=4 表示这四次请求做了图像预处理，不代表模型成功看图推理四次。
input_tokens/output_tokens 统计为 0，是因为该生成统计在预算检查通过后才递增，不代表预处理输入不存在。
没有 decision/response.json，是因为还没有进入模型生成；错误保存在每轮 audit 及上游 trace/status 中。

见 [原始轨迹](../ngram_sharded_6gpu_001/run_001/samples/thinkgeo_q0262/upstream/trace.json)、
[原始状态](../ngram_sharded_6gpu_001/run_001/samples/thinkgeo_q0262/upstream/status.json)。

## CPU 预处理对照

沿用首轮完全相同的 system prompt、用户上下文、输出预留和 Processor，仅调整模拟的 Planner 预览图长边。
没有加载 Qwen4 权重，没有 GPU 前向，没有工具调用，未将这些改动接入生产代码。

| Planner 输入图 | 图像 tokens | 输入+输出预留 | 首轮预算余量 | 预算检查 |
|---|---:|---:|---:|---|
| 原图 | 13,824 | 17,561 | -1,177 | 拒绝 |
| 4096 像素长边 | 11,008 | 14,745 | 1,639 | 通过 |
| 3072 像素长边 | 6,144 | 9,881 | 6,503 | 通过 |
| 2048 像素长边 | 2,752 | 6,489 | 9,895 | 通过 |

![不同 Planner 预览尺寸的 token 预算](figures/token_budget.png)

4096 像素预览已能通过首轮检查，但余量只有 1,639 tokens，后续对象事实和历史仍可能使其超长。
3072 像素预览的首轮余量是 6,503 tokens，适合作为下一次独立上游对照。
这些数据只证明预算检查可通过，不能证明缩图后模型识别准确或整轮一定完成。
推荐仅限制 Planner 全图预览的像素预算，让 HBB/SAM3 等继续读取原图；细节识别由实际工具和对象裁剪取证承接。

另一个可测选项是保留原图、单独提高 `max_context_tokens`（例如 24K）验证首轮能否生成；
这需要实测更长输入对应的激活显存与耗时，也不能保证后续全部轮次不会超预算。
两种改法应分开实验，不能同时调整后将结果归因于其中一种。

## 这题后续应收集什么证据

问题需要的是全部 swimming pool 候选的位置/中心，不要求颜色、OBB、长轴或实测面积。
先使用开放词汇 HBB 并显式传入 `categories=["swimming pool"]`，保留所有候选；
当前 OpenRSD 缓存不含 swimming pool，这题通常不需要 OBB。
上游只交付对象事实，按原图 y=1536 分上/下半图和比较数量属于后续作答阶段；
无需为本题新增图协议或让 Planner 直接交付“上半部分更多”的答案。
本次未验证该取证链路的实际召回或下游输出。

## 改动建议与材料

1. 优先把 Planner 图像预算纳入 build context/预处理的整体 token 预算；以上 3072 预览可以作单变量验证。
2. 将这种未改变输入就不能恢复的上下文预算错误明确分类，避免原样重试并耗尽取证次数；它不应成为“工具有效检测但无结果”的证据。
3. 保持原图、对象全集和既有 spatial_v2 / spatial_answers_v2；不通过删除候选、截断事实或提前选择答案来压缩上下文。

[逐轮 token 审计](round_token_audit.json) · [Processor 实测对照](processor_controls.json) ·
[诊断摘要](summary.json) · [原始文件完整性](preservation.json) · [CPU 诊断脚本](analyze.py)。
首次辅助脚本未加入项目 extra_python_path，导入 Processor 时缺少 xgrammar；补齐已有路径后完成对照，
未安装依赖，首次日志保留在 analysis_attempt_001.log。这与原六卡实验中发生的上下文错误不同。
