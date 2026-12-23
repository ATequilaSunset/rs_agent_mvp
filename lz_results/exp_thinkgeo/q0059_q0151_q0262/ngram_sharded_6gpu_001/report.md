# 六卡 n-gram 分片与三题复跑

模型加载并进入 READY：**True**；原始 checkpoint 严格校验：**True**。
三题上游完成：**2/3**。本轮不运行下游模型，不报告整题答案正确率。
q0262 首轮输入为 16,537 tokens，已超过当前 16,384 上下文预算，另需预留 1,024 输出 tokens；
因此被生成前的上下文检查拒绝，与 n-gram 分片显存无关。本轮保留该预算以控制变量。
显存是否足够、模型是否能生成、上游证据是否齐全分别判断；上游失败不自动归因于分片。

## 部署变化

使用 [六卡配置](/data/lz/pythonProjects/RS_Agent_MVP/configs/react_extraction_ngram_sharded.yaml)，
物理 GPU3/6/2/1 承载主模型，GPU7/4 承载 n-gram 表的两个连续行分片，各约 19.07 GiB。
BF16 权重、哈希索引和查表值保持原样，分片查表恢复原始索引顺序。
先在 CPU 完成原 checkpoint 转换及严格加载，再逐片搬到 GPU；没有任意一张 GPU 先装完整表的中间步骤。
主机 staging 内存和各卡余量均有加载前检查。

原 `react_extraction.yaml` 四卡配置保留，新方案通过独立 profile 显式启用。
只调整上游加载/放置及查表适配，不修改 Planner 提示、工具、实例关联、下游或图/答案协议。
仍使用 `spatial_v2` / `spatial_answers_v2`。

![模型权重分配；不含已有其他进程、CUDA 上下文、工具与激活](weight_placement.png)

## 验证

254 项离线测试通过，包含原始 Qwen4 n-gram 哈希/查表路径与分片后的逐值一致性。
真实跨卡 BF16 小表测试也完全一致，输入位于逻辑 cuda:0，分片位于 cuda:4/5。
这是查表等价性验证，不声称改变 GPU 分层后全模型浮点输出逐位完全一致，也不是吞吐量基准。

三题沿用先前已抽取的 inputs：q0059、q0151、q0262，没有重抽或传入 GT。
四卡失败记录及抽题信息见 [原报告](../report.md)。

| 题号 | 上游状态 | 对象数 | 实际轨迹 | spatial_v2 转换通过 |
|---|---|---:|---|---|
| q0059 | completed | 9 | hbb_detect → finish | True |
| q0151 | completed | 6 | hbb_detect → perceive → finish | True |
| q0262 | failed | 0 | invalid_output → invalid_output → invalid_output → invalid_output | False |

### thinkgeo_q0262

失败/不足：`ValueError: Full multimodal context exceeds budget; candidates were not truncated`

- ValueError: Full multimodal context exceeds budget; candidates were not truncated
- ValueError: Full multimodal context exceeds budget; candidates were not truncated
- ValueError: Full multimodal context exceeds budget; candidates were not truncated
- ValueError: Full multimodal context exceeds budget; candidates were not truncated

![thinkgeo_q0059 取证候选；非 GT、非最终目标选择](figures/thinkgeo_q0059_objects.png)
![thinkgeo_q0151 取证候选；非 GT、非最终目标选择](figures/thinkgeo_q0151_objects.png)

## 记录

- [结构化结果](summary.json)、[原生运行报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [加载/放置及实际分片审计](run_001/runtime/runtime.json)、[严格加载检查](run_001/runtime/loading_info.json)。
- [完整日志](inference.log)、[启动命令及退出状态](execution.json)、[显存时间序列](gpu_monitor.json)。
- [离线测试](offline_tests.log)、[真实跨卡等价测试](gpu_lookup_parity.json)、[改动补丁](upstream_changes.patch)。
- [源码/旧实验保护检查](preservation_checks.json)：下游、关联、共享图及既有提示/工具未改动，原四卡实验文件保持不变。

本轮进程退出后释放本次模型与工具占用，已有其他任务保持原状。
