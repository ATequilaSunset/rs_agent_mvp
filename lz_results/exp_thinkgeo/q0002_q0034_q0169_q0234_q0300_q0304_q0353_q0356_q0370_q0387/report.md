# 当前架构：随机十道新题真实上游测试

从当前87题题库中，排除已有历史路径记录的54题，在剩余33题中均匀无放回抽取10题；抽样固定在模型输出之前，不根据结果重抽。

[抽样记录](selection.json)；随机种子：13232536943381840126。原图来自题库 image，不使用 vis 标注图或 GT 裁剪。参考答案仅用于报告展示，未输入模型。

当前配置：car/truck/bus → vehicle；HBB 固定完整22类词表（含 house），默认 conf=0.2；OBB 使用已有 OpenRSD 缓存类别；最多3次取证和一次只读结束判断；decision/perception_tokens=1024，决策预览长边1024。GPU 3/6/2/1/7/4。

本轮没有修改生产代码、参数或下游；全部采用真实 Qwen4/工具新输出，使用现有 spatial_v2 / spatial_answers_v2，共享图校验器不变，没有下游 QA 推理。

本轮已结束 **10/10**：上游完成 **3/10**，失败 **7/10**，未结束 **0/10**。该统计是上游执行完成情况，不是原题答题正确率。

![本轮概览](overview.png)

| 题号 | 上游状态 | 候选计数 | invalid_output | 实际轨迹 | 报告 |
|---|---|---|---|---|---|
| q0002 | failed | {'airplane': 5, 'vehicle': 4} | 1 | invalid_output → hbb_detect → perceive:detect → finish_failed | [原图、中译与逐轮分析](analysis/thinkgeo_q0002/report.md) |
| q0034 | failed | {'stadium': 1, 'tenniscourt': 2, 'vehicle': 2} | 1 | hbb_detect → perceive:detect → invalid_output → finish_failed | [原图、中译与逐轮分析](analysis/thinkgeo_q0034/report.md) |
| q0169 | failed | {'vehicle': 5} | 2 | invalid_output → invalid_output → hbb_detect → finish_failed | [原图、中译与逐轮分析](analysis/thinkgeo_q0169/report.md) |
| q0234 | completed | {'harbor': 13, 'vehicle': 3} | 0 | hbb_detect → finish | [原图、中译与逐轮分析](analysis/thinkgeo_q0234/report.md) |
| q0300 | failed | {'baseballfield': 2, 'overpass': 1, 'stadium': 1} | 1 | invalid_output → hbb_detect → segment_objects → finish_failed | [原图、中译与逐轮分析](analysis/thinkgeo_q0300/report.md) |
| q0304 | failed | {'vehicle': 43} | 3 | invalid_output → hbb_detect → invalid_output → invalid_output | [原图、中译与逐轮分析](analysis/thinkgeo_q0304/report.md) |
| q0353 | completed | {'vehicle': 3} | 0 | hbb_detect → segment_objects → finish | [原图、中译与逐轮分析](analysis/thinkgeo_q0353/report.md) |
| q0356 | failed | {'stadium': 1, 'tenniscourt': 4, 'vehicle': 9, 'umbrella': 14} | 1 | hbb_detect → perceive:detect → invalid_output | [原图、中译与逐轮分析](analysis/thinkgeo_q0356/report.md) |
| q0370 | completed | {'vehicle': 3} | 0 | obb_detect → finish | [原图、中译与逐轮分析](analysis/thinkgeo_q0370/report.md) |
| q0387 | failed | {'overpass': 1, 'vehicle': 14} | 3 | invalid_output → invalid_output → hbb_detect → invalid_output | [原图、中译与逐轮分析](analysis/thinkgeo_q0387/report.md) |

本轮上游完成的是 q0234、q0353、q0370。失败分类为：4题缺少必要证据，q0304 完整上下文超过预算，q0356/q0387 在 Planner 请求时发生 CUDA OOM。两起 OOM 的日志逻辑 GPU1 对应物理 GPU6；这些资源故障不等于检测器未检出目标。

q0356 已有14个 umbrella 候选，尚未取颜色/形状；q0387 已有车辆 bbox，但最后结束判断 OOM，不能记录为正常 completed。q0300 已取得棒球场 mask，仍缺 dirt/grass 分区证据；q0353 的车辆面积来自真实分割，不是 HBB 框面积。


方向、入口连通性、像素轮廓面积、区域组成或因果判断等题目，仍须检查所需语义证据是否齐全，不能只凭 completed 判断做对。逐题报告保留失败、原始响应和能力边界。

原生审计：

```json
{
  "passed": true,
  "errors": [],
  "cases": 10,
  "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"
}
```

[本轮验收](acceptance.json) · [逐题摘要](case_summary.json) · [真实日志](inference_run_001.log) · [历史及源码保留检查](provenance/preservation.json)
