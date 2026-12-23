# exp8：ThinkGeo 三题上游测试

日期：2026-12-12（Asia/Shanghai）。状态：首轮三题和 q0138 的独立设备修复复测均已结束。

首轮 2/3 完成；修复上游 SAM3 设备绑定后，q0138 复测也完成了取证及构图。q0016 的离线距离诊断、q0372 的颜色与参考一致；q0138 的掩码面积高于参考容许区间。取证完成与测量精度分别记录。

## 样本与设置

按不同取证需求选择三题，在运行前固定样本；这不是随机抽样的准确率评估。全部使用当前工具优先、多模态 ReAct 上游，最多三次取证机会及一次只读终止检查。实际输入只有原图、question、当前证据、工具说明与动作历史。

| 题号 | 原问题 | 上游应获取的对象证据 |
| --- | --- | --- |
| q0016 | Using a ground sampling distance (GSD) of 0.514 meters per pixel, compute the center to center distance in meters between tennis court and baseball diamond | 网球场与棒球场候选的 bbox/center |
| q0138 | A parking zone has an available area of 40 m sq. Using the vehicle's segmented pixel footprint and a GSD of 0.1403 m/pixel, determine how many such vehicles can fit into that zone, rounding down to the nearest whole number. | 车辆 bbox、真实 mask 和像素面积 |
| q0372 | What are the colors of all basketball court ground? | 全部篮球场候选的 bbox 和 color |

主脑与视觉属性取证共用 `/data/Qwen4-35B-A3B`，使用 `sr_harness` 中的 Transformers BF16 参考后端。沿用 `configs/react_extraction.yaml`、GPU3/6/2/7，以及既有 HBB/SAM3 独立 worker。三题首轮共用一套主模型权重；复测单独加载同样配置。

图协议仍为 `spatial_v2`；下游实现、提示词、模型和 `spatial_answers_v2` 均未调整，下游模型调用数为 0。所有空间关系由独立 Python 过渡层计算，上游仅导出对象自身属性。

## 首轮结果：run_001

| 题号 | 实际动作轨迹 | 上游状态 | 对象数 | 主脑生成 | 视觉属性生成 | 工具调用 | 耗时 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| q0016 | HBB → finish | completed | 2 | 2 | 0 | 1 | 94.46 s |
| q0138 | HBB → SAM3 运行异常 | failed | 1（部分结果） | 2 | 0 | 2 | 76.61 s |
| q0372 | HBB → perceive(2 个候选) → finish | completed | 2 | 3 | 2 | 1 | 84.21 s |

首轮完成 2/3。全部轨迹的原始观测、来源、预算与失败边界检查通过；这不把失败样本计为取证成功。q0138 未生成正常图，保留 `extraction_results.partial.json`、mask/area 缺失项和异常堆栈。没有更换样本或覆盖失败记录。

### q0016：多类别位置取证

Qwen4 声明需要 `tenniscourt`、`baseballfield` 的 bbox 和 center，显式传入这两个 HBB 类别。实际检出各 1 个，第二次主脑决策提出 finish，程序检查通过。转换层保留 2 个实体、生成 8 条既有关系。

中心距离边为 154.222845 像素。事后乘题目 GSD 0.514 得到约 79.27 米，在参考容许区间 69.73–85.23 米内。这是离线诊断，未写入上游属性，也没有生成下游 LLM 答案。

![q0016 检测候选](figures/thinkgeo_q0016_objects.png)

### q0372：场地颜色取证

Qwen4 先请求 `basketballcourt` 的 bbox/color，通过 HBB 检出 2 个候选，再因工具不提供颜色而选择属性模式 `perceive`。执行器绑定全部对象，各向四边扩展 bbox 宽/高的 25% 后裁剪，由同一 Qwen4 分别观察颜色。

o001、o002 的 `color` 都为 `blue`，与数据集参考答案一致（2/2）。程序保留两个候选、逐属性来源与实际裁剪，构图得到 2 个实体、8 条关系。一次批量颜色取证实际包含 2 次视觉生成。

![q0372 实际颜色取证裁剪](figures/thinkgeo_q0372_color_crops.png)

### q0138：真实运行问题及边界行为

Planner 正确声明 `vehicle` 的 bbox/mask/area_px2，先由 HBB 检出 1 辆车，再请求 SAM3。SAM3 已加载原权重，但首次 grounding 在 decoder 的坐标缓存与输入框相减时触发 `cuda:0`/`cuda:1` 设备混用异常。

当前四卡映射为 `CUDA_VISIBLE_DEVICES=3,6,2,7`，工具配置为逻辑 `cuda:1`（物理 GPU6）。原 SAM3 构造函数以 `device="cuda"` 创建未注册的坐标缓存；worker 默认 CUDA 设备仍为逻辑 0，后续 `model.to(cuda:1)` 只移动参数和注册 buffer，未移动这些缓存。堆栈及原始 runtime 记录在 `run_001/samples/thinkgeo_q0138/upstream/round_02/tool/`。

架构将该后端异常提前记录为失败，未让缺失 mask/area 的状态 finish，没有用 bbox 面积替代真实面积，也没有调用下游。

## 独立运行修复及复测：run_002

仅修改上游 `src/rs_agent/sam3_worker.py`：在导入/构造 SAM3 前绑定配置的当前 CUDA 设备，并在 runtime 中记录 `cuda_current_device`。模型权重、检测/分割阈值、Planner、提示词、公开输入和下游均保持不变。

新增的回归检查模拟原生 SAM3 构造阶段的默认 CUDA 缓存：修复前在 cuda:1 重现设备不一致，修复后 cuda:0/cuda:1 均通过。`sr_harness` 和原 `rs_agent` 环境各 223 项测试通过。修复前后源码、补丁和日志见 `runtime_fix/`。

q0138 复测轨迹为 HBB → SAM3 → finish，取证动作 2 次、主脑生成 3 次、外部工具调用 2 次；耗时 126.65 秒（不含本轮模型加载）。车辆 HBB 检测与首轮完全一致，runtime 确认 `device=cuda:1`、`cuda_current_device=1`，设备混用异常消除。

SAM3 返回 1 个真实掩码。规则重算前景像素为 **669 像素²**，不是 mask 外接框的 792 像素²，也不是原 HBB 框面积。对象 ID 保持 o001，bbox/mask/area_px2 均为 available，保留完整 HBB 与 SAM3 测量来源；构图得到 1 个实体、0 条对象间关系，符合单对象情况。独立来源、预算、证据完成和构图校验通过。

数据集该题的 `SegmentObjectPixels` 参考轨迹给出 **409 像素²**，本次结果为 669 像素²，相差 +260 像素²（约 +63.6%）。669 × 0.1403² ≈ **13.17 m²**，高于参考容许区间 **7.25–8.86 m²**（参考点值约 8.05 m²）。因此该题在复测中通过了取证和交接检查，**面积证据与参考仍存在明显差异**。没有为了匹配参考而调整 mask 阈值或裁剪面积。本轮读取的参考只提供面积标量，未使用对应的逐像素参考掩码，不能进一步报告 mask IoU。

![q0138 复测的实际掩码放大图](retest_review/figures/thinkgeo_q0138_mask_zooms.png)

| 样本 | 最终采用记录 | 取证与构图 | 离线参考检查 |
| --- | --- | --- | --- |
| q0016 | run_001 | 完成，1 个网球场和 1 个棒球场 | 距离诊断 79.27 m，在参考范围内 |
| q0138 | run_002；run_001 失败保留 | 修复后完成，1 个车辆掩码，669 px² | 面积诊断 13.17 m²，高于参考范围 |
| q0372 | run_001 | 完成，2 个篮球场均取到颜色 | blue/blue，与参考一致 2/2 |

这张表跨两个明确记录的运行阶段，不将首轮失败改写成成功，也不将三题视为全部使用同一源码版本跑过。原始配置、模型、提示词及阈值保持一致，唯一运行源码变化是 SAM3 worker 的设备绑定修复。复测真实调用已完成；仅新增工程回归测试不足以作为本次复测结论。

## 文件索引与结论范围

- `selection.json`、`inputs/`：运行前的选题理由、原图副本、哈希和仅含公开输入的 JSONL。
- `run_001/`、`inference.log`：三题首轮的完整配置、请求/响应、原始观测、轨迹和结果。
- `summary.json`、`independent_validation.json`：首轮机器可读汇总与独立校验。
- `figures/`：首轮全部候选、颜色裁剪及真实请求数图。
- `runtime_fix/`：设备错误定位、源码前后快照、补丁、失败重现及回归日志。
- `run_002/`、`retest.log`：q0138 的独立修复复测，未覆盖首轮。
- `retest_review/`：复测的独立汇总、全部候选图及真实 mask 放大图。
- `final_summary.json`、`offline_diagnostics.json`：跨阶段结果索引、实际取证状态与分别记录的参考精度检查。
- `offline_reference.json`：首轮推理结束后读取的参考答案，仅用于离线评估；复测模型输入和提示词没有加入这些内容。

完成状态代表上游所需证据已取得并通过工程检查，检测召回和属性预测的准确性仍需分别评估。三个定向选择的样本不能作为总体准确率或新架构优于其他策略的证据。本轮没有进行下游问答。
