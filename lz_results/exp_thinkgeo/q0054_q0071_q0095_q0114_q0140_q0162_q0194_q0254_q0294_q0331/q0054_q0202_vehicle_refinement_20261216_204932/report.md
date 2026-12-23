# vehicle 候选联合取证与正常失败出口：真实验收

按用户确认的三项方案实现：已有 vehicle 裁剪内联合确认 car/truck/bus 与所需颜色；保留三次取证预算；仅预算耗尽时允许 finish=false 正常 failed 退出。

HBB 固定全词表、原始 vehicle 观测、共享图校验器和下游保持不变。细类节点使用已有框和真实分类输出，原始类别、置信度与来源均保留；不新增图/答案协议，不修改关系边编码，不跨类借用 OBB 轴向。

一次 refine_vehicle 处理全部待确认候选，每个真实视觉生成分别计数。未知/冲突仍阻止成功 finish。正常失败保存 partial 证据且不进入图转换或下游。

| 用例 | 本轮上游状态 | 对象类型计数 | 报告 |
|---|---|---|---|
| thinkgeo_q0054 | failed | {'vehicle': 7, 'car': 6} | [原图、中译与裁剪](analysis/thinkgeo_q0054/report.md) |
| thinkgeo_q0202 | completed | {'bridge': 1, 'vehicle': 6, 'car': 4, 'truck': 2} | [原图、中译与裁剪](analysis/thinkgeo_q0202/report.md) |
| thinkgeo_q0294 | failed | {'bridge': 1, 'vehicle': 5, 'car': 2} | [原图、中译与裁剪](analysis/thinkgeo_q0294/report.md) |

组件验收：

```json
{
  "q0054_completed": false,
  "q0054_no_invalid_output": true,
  "q0054_three_legal_acquisitions": true,
  "q0054_joint_color_evidence": true,
  "q0054_normal_failure": true,
  "q0202_distinct_car_and_truck": true,
  "q0202_physical_truck_count_validated": false,
  "q0294_normal_failure": true,
  "q0294_no_invalid_output": false,
  "native_validation": {
    "passed": true,
    "errors": [],
    "cases": 3,
    "scope": "budget, raw observation integrity, intrinsic facts, required-attribute completion, downstream integrity and deterministic spatial_v2 transition; not accuracy"
  },
  "scope": "fresh real upstream and existing spatial_v2 transition, not full QA accuracy",
  "downstream_calls": 0,
  "bus_positive_case_tested": false
}
```

q0054/q0202 是功能回归；q0294 用于核查缺少 car 轴向时的失败出口，合规 failed 可以是该组件的正确行为。上游完成率和组件验收不能当作下游 QA 正确率。

[设计说明](design.md) · [代码差异](provenance/implementation.patch) · [本轮验收](acceptance.json) · [原生校验](run_003/validation.json) · [源码和历史保留检查](provenance/preservation.json)

本轮原题上游完成 1/3。q0054 的原有协议错误消除，取得 6 个 car 的颜色（含 red），但仍因 1 个未知细类和 house 零检出而失败。q0202 完成且保留 car/truck 区分，但两个 truck 候选疑似同一辆整车与车头，不代表两辆物理货车。q0294 的正常失败出口生效，但第三轮仍有一次错误属性调用。

bus 分支已接入，本轮没有 bus 正例，不能据此评价其识别准确率。三题均使用原始图像与 question，未按 GT 裁剪；参考答案仅报告阶段读取。decision/perception_tokens 均为 1024；启动器返回码 1 表示存在 failed 样本，原生审计校验 passed=true 不代表三题均完成。

尝试记录：第一次接入在后端用途白名单处被拒绝，分类请求未进入生成；修复后第二次真实推理中分类器过于保守。这两次输出保留供审计，不混入最终评分。以上验收仅采用 run_003 的全新模型输出。[首次尝试中止原因](attempt_001_interruption.json)。

最终运行前额外做了同一新检测裁剪的两次真实控制调用，仅改变旧 nullable 枚举是否显式声明 type，两次均返回 null，不能把该现象归因于缺少 type。最终实现同时改为字符串 unknown 枚举，并调整为俯视图分类提示、独立判断颜色；本轮不能分离两项修改各自的贡献。[控制调用结果](schema_probe_003/comparison.json)。
