# q0262：Planner 长边 1024 像素真实上游测试

**上游状态：completed；图已生成：True；原生校验：True。**
轨迹：hbb_detect → finish。最终保留 5 个对象。
本轮只测试上游与独立 spatial_v2 构图，不运行下游模型，不以完成状态代替答案正确率。

## 单一变量

相对于已验证的六卡配置，只新增 `upstream.backend.decision_image_longest_edge: 1024`。
上下文仍为 16,384，decision_tokens/perception_tokens 均为 1,024，取证机会仍为 3。
模型、六卡行分片、工具、提示、实例关联与下游保持不变。

Planner 全图决策实际收到 1024×685 的等比预览，原图仍为 4592×3072。
每轮保存 planner_preview.png、预览尺寸/哈希、原图路径/尺寸/哈希；原图没有覆盖。
属性裁剪与 VLM 检测取证不应用此决策预览限制。
实际工具请求核对 1 次，全部保持原图尺寸和相同文件哈希。

## 上下文与执行

原分辨率基线首轮输入为 16,537 tokens，加 1,024 输出预留后超过预算，因此没有进入模型生成。
本轮实际请求如下，图像 tokens 从归档输入中的 image token ID 精确统计：
新目录原图路径使首轮其他输入为 2,731 tokens，比归档基线多 18；图像 tokens 为 672。

| 轮次 | 图像 tokens | 输入 tokens | 输入+输出预留 |
|---|---:|---:|---:|
| round_01 | 672 | 3,403 | 4,427 |
| round_02 | 672 | 5,056 | 6,080 |

实际模型/工具计数及不足见 [status](run_001/samples/thinkgeo_q0262/upstream/status.json)、
[轨迹](run_001/samples/thinkgeo_q0262/upstream/trace.json) 与 [结构化摘要](summary.json)。

## 候选检查

按现有对象框中心与原图 y=1536 作离线核对，泳池类别候选的上/下半图分布为 {'upper': 4, 'lower': 1}。
这一步只是诊断统计，没有写回上游事实、图或模型答案。
题库参考记录为上半图 4、下半图 1；参考只在运行后的诊断中使用。
程序证据检查通过并不保证候选的识别、召回和分类完全正确，应结合可视化复核。

**目视复核发现 o005 是带太阳能板的屋顶误检，右侧真实泳池未被框到。**
所以候选中心恰好上 4 下 1，并不能验证对象定位正确，也不能当作完整准确率通过。
这一问题已存在于原始 HBB 响应。本次没有原分辨率成功取证的对照，HBB 又确实读取原图，不能归因于 1024 预览。
复核仅作实验分析，没有修改原始观测、extraction results 或图。

![o005 实际检测区域：太阳能板屋顶](lower_candidate_crop.png)

[目视检查记录](manual_visual_review.json)。

![上游候选；蓝框与 ID，红线为分析用中线](objects_overlay.png)

## 材料

- [实验配置](config.yaml)、[单变量说明](experiment.json)、[启动命令与退出状态](execution.json)。
- [日志](inference.log)、[原生校验](run_001/validation.json)、[六卡加载审计](run_001/runtime/runtime.json)。
- [对象列表](objects.json)、[源码补丁](upstream_changes.patch)、[258 项离线回归](offline_tests.log)。
- [保护检查](preservation_checks.json)：共享图/答案协议及校验器、下游、工具、关联与原实验保持不变。

