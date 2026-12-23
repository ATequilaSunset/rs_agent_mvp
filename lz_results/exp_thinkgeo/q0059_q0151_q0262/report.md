# 三题真实启动测试：当前显存占用条件

**结论：当前未修改的四卡配置不能启动 Qwen4，本次三道题均未进入推理。**
本次于 2026-12-14T11:36:24.453323+08:00 沿用原 `configs/react_extraction.yaml` 和物理 GPU3/6/2/7 实际启动一次三题批次。
进程在 14.60 秒后以退出码 1 结束。
失败发生于 `qwen4_placement` 的显存预检查，早于正式 checkpoint 加载、Planner 生成和任何工具调用。
没有发生实际权重分配阶段的 CUDA OOM；程序提前拒绝了当前放置方案。

```text
RuntimeError: GPU 3 lacks memory for its weights and activation headroom
```

报错中的 GPU3 是进程内逻辑编号。`CUDA_VISIBLE_DEVICES=3,6,2,7`，因此它对应的是**物理 GPU7**。

## 为什么利用率为 0 仍然不能运行

利用率表示采样窗口内的计算活动，显存占用表示已被进程持有的内存。已有进程即使暂时不计算，也不会自动释放显存。
当前四卡映射把解码器等权重分配到前三张卡，把 n-gram embedding 单独放在第四张卡。
该 embedding 在当前 BF16 运行时约为 **38.15 GiB**，程序另要求 256 MiB 余量，合计至少 **38.40 GiB**。
启动前物理 GPU7 只有 **30.50 GiB** 空闲，少约 **7.89 GiB**。
四张卡剩余显存相加不能替代这一个设备上的放置要求。

| 物理 GPU | 已用显存 GiB | 空闲显存 GiB | 启动前利用率 |
|---|---:|---:|---:|
| 3 | 11.32 | 28.06 | 0% |
| 6 | 11.93 | 27.45 | 0% |
| 2 | 12.80 | 26.58 | 0% |
| 7 | 8.88 | 30.50 | 0% |

![显存余量与 GPU7 要求](figures/free_vram.png)

## 抽题及结果

从当前与 vis 对齐的 92 题中排除初始路径扫描识别的 8 个已测题号，对剩余 84 题均匀无放回抽取 3 题；
seed=5127307549901270014，不按工具类别、题目难度或结果重抽。输入仅含 question、原图、ID 和尺寸；
完整题库快照只归档，GT/参考轨迹没有传给模型。初始排除扫描仅取路径首个题号，对多题目录存在漏计；
随后按历史 status.sample_id 完整复核，确认本次三题均未测过，没有重抽。详见
[selection.json](selection.json)、[历史题号复核](historical_selection_audit.json)。

| 题号 | 执行状态 | Planner 请求 | 工具调用 | extraction / 图 / 答案 |
|---|---|---:|---:|---|
| q0059 | 模型启动阻塞 | 0 | 0 | 未生成 |
| q0151 | 模型启动阻塞 | 0 | 0 | 未生成 |
| q0262 | 模型启动阻塞 | 0 | 0 | 未生成 |

三题共享一次模型启动失败，并非分别做题后答错。没有用单工具烟测或手写结果代替 Planner 输出；
无法据此判断这三题的取证质量、OpenRSD 参数选择或最终正确率。
下游模型没有调用，没有生成任何新图或答案；后续新运行仍沿用 `spatial_v2` / `spatial_answers_v2`。

![本次三道题原图预览；没有检测结果](figures/selected_originals.png)

### q0059

Given a ground sample distance (GSD) of 0.2621 meters per pixel, estimate the length (in meters) of the longest ship present in the imagery. Assume that all ships are docked horizontally (aligned parallel to the x-axis). Round your final estimate to the nearest whole number.

中文：给定地面采样距离（GSD）为每像素 0.2621 米，估计图像中最长船舶的长度（米）。假设所有船舶均水平停靠，即与 x 轴平行。最终结果四舍五入到最接近的整数。

![thinkgeo_q0059 原图](inputs/images/q0059.png)

### q0151

What is the color of the smallest car in the image?

中文：图像中最小的汽车是什么颜色？

![thinkgeo_q0151 原图](inputs/images/q0151.png)

### q0262

Considering the dimension of 4592x3072, which half, upper or lower, has more swimming pools?

中文：对于这幅尺寸为 4592×3072 的图像，上半部分和下半部分哪一半的游泳池更多？

![thinkgeo_q0262 原图](inputs/images/q0262.jpg)

## 复核材料与后续条件

- [实际启动命令与时间](execution.json)、[完整运行日志](inference.log)、[原生错误及调用栈](run_001/error.json)。
- [显存启动前快照](gpu_before.json)、[运行监测](gpu_monitor.json)、[退出后快照](gpu_after.json)。
- [checkpoint 元数据计算的 embedding 大小](ngram_memory_requirement.json)、[结构化结论](summary.json)。
- [源码及配置完整性](source_integrity.json)：本轮核对 48 个文件，全部保持不变。

保持现有四卡部署方案时，需要让物理 GPU7 的实际可用显存达到至少约 38.40 GiB（当前还差约 7.89 GiB），并考虑 CUDA 上下文开销；
最好待该卡接近空闲后复跑同一份 inputs，避免重新抽题改变对照。
若要在当前占用条件下继续运行，则需要另做上游模型放置/卸载方案的独立迭代。
本轮没有清理其他进程、改动模型放置策略、模型权重、上游/下游实现或历史实验产物。
