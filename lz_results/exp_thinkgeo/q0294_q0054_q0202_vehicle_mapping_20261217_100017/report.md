# 车辆类别统一为 vehicle：真实上游验收

按用户选择，car/truck/bus 及已有同义词/复数统一为 vehicle；多个同类需求的属性取并集。原始检测标签和测量来源保留，不再触发车型细化或创建细类子节点。

颜色、形状等仅按题意取证，动作生成只开放当前对象尚缺的已声明外观属性。上游三次取证预算、正常失败出口保留。原 vehicle 的实际 OBB 测量继续可用。

使用原始图片与原题重新进行三道真实 Qwen4/工具推理；未按 GT 裁剪，未输入参考答案，未回放历史响应。沿用 decision/perception_tokens=1024，GPU 3/6/2/1/7/4。

| 用例 | 上游状态 | 对象候选计数 | 视觉取证生成次数 | 报告 |
|---|---|---|---|---|
| thinkgeo_q0294 | completed | {'vehicle': 5} | 0 | [原题、中译与可视化](analysis/thinkgeo_q0294/report.md) |
| thinkgeo_q0054 | failed | {'vehicle': 7} | 8 | [原题、中译与可视化](analysis/thinkgeo_q0054/report.md) |
| thinkgeo_q0202 | completed | {'bridge': 1, 'vehicle': 6} | 0 | [原题、中译与可视化](analysis/thinkgeo_q0202/report.md) |

q0294 现为 OBB(vehicle) → finish，使用 1 次取证机会，5 个 vehicle 的原 OBB 轴向保留，没有车型/颜色取证。q0054 的 7 个 vehicle 颜色均已取得，仍因 house 零检出而正常失败。q0202 最终完成粗粒度提取，但中间有两次 finish 清空 requirements 的参数错误，最后一轮才成功；它也不能证明原题中的 car/truck 区分已得到解决。

q0294 的东北/西南属于有向行驶方向；无向 OBB 轴不能单独证明它们。本轮 planner 也未声明或检测 bridge，缺少参照对象证据。q0202 的 car/truck 区别按本轮选择主动丢弃。因此这里只评价上游执行与证据协议，不提供原题答题正确率。

沿用 spatial_v2 / spatial_answers_v2，共享图/答案校验器和下游不变。仅在现有图 metadata.category_normalization 中记录此次类别策略。

组件验收：

```json
{
  "all_requirements_use_no_car_truck_bus": true,
  "all_extractions_use_no_car_truck_bus": true,
  "no_refine_vehicle_action": true,
  "q0294_no_color_option": true,
  "q0294_no_visual_generation": true,
  "q0294_axes_available": 5,
  "q0294_completed": true,
  "q0294_bridge_detected": false,
  "q0294_original_question_direction_validated": false,
  "q0054_all_vehicle_colors_available": true,
  "q0202_vehicle_requirement_count": 1,
  "invalid_action_counts": {
    "thinkgeo_q0294": 0,
    "thinkgeo_q0054": 0,
    "thinkgeo_q0202": 2
  },
  "native_validation": {
    "passed": true,
    "errors": [],
    "cases": 3,
    "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"
  },
  "scope": "fresh upstream only; intentional category coarsening; not original-question QA accuracy",
  "downstream_model_calls": 0
}
```

[设计说明](design.md) · [源码改动](provenance/implementation.patch) · [原生校验](run_001/validation.json) · [历史和源码保留检查](provenance/preservation.json)

首次启动脚本的项目根路径有误，未加载模型、未生成样本；修正后完成本轮运行。失败启动日志保存在 launch_attempt_001，未作为模型实验计分。
