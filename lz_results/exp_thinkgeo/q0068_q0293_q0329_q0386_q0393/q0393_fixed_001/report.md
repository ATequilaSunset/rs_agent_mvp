# q0393 上游修复与真实验收

原题：Detect every above-ground swimming pool, infer its shape (rectangular, oval, or circular).

中文：检测所有地上式泳池，并判断各自的形状是矩形、椭圆形还是圆形。

**旧状态：failed；新状态：completed。** 新交付 1 个候选：o001=oval。

本轮只迭代上游，包含以下改动：

1. 分割请求与 HBB 共用类别规范化，英文别名和下划线规范名可绑定同一批真实框；保留全部候选、原始精度和来源校验。
2. SAM3 接收已获 HBB 框的新英文类别。已知词表作为提示词映射，新类别使用规范类别的英文词组；必须先有同图 HBB 框，不执行纯文本回退。
3. 支持对象自身 shape 取证，保留对象绑定裁剪、原始模型响应、属性来源及未知/冲突状态。只问形状类别时初始需求为 bbox + shape；需要面积或精确轮廓时仍必须取得真实 mask。shape 不替代 mask/area_px2，不删除未完成需求。

配置继续使用上轮已授权的 perception_tokens=1024，本轮未改运行配置。Qwen4、GPU3/6/2/7、三次取证预算及工具默认阈值保持现有设置。没有调用下游；图协议为 spatial_v2，答案协议仍为 spatial_answers_v2。共用图校验器仅补充 shape 属性值验证，下游代码和提示词保持不变。

![实际裁剪、候选与工具级掩码验收](01_acceptance.png)

| 轮次 | 动作 | 参数 | 执行结果 |
|---|---|---|---|
| 1 | call_tool / hbb_detect | `{"categories": ["above-ground swimming pool"]}` | observed |
| 2 | perceive /  | `{"mode": "attributes", "object_ids": ["o001"], "attributes": ["shape"], "fallback_reason": "HBB工具未提供shape属性，需要自身视觉能力判断游泳池的形状"}` | observed |
| 3 | finish /  | `{}` | finish accepted |

实际 requirements：

```json
[
  {
    "category": "above_ground_swimming_pool",
    "attributes": [
      "bbox",
      "shape"
    ]
  }
]
```

原生 shape 视觉取证：

输出 63/1024 tokens；complete=True。

```text
```json
{
  "attributes": {
    "shape": "oval"
  },
  "visual_evidence": "The object is a swimming pool with a rounded, elongated outline that is wider than it is tall, fitting the description of an oval shape."
}
```
```

事后检查：shape=oval 与图像轮廓一致，但 VLM 自然语言依据中的 “wider than it is tall” 与该裁剪的纵向延伸不一致。原始响应已保留；本轮仅将有来源的 shape 类别入库，不把这段描述当作实测长宽或方向。

SAM3 工具级验收：

```json
{
  "source": "fixed tool probe; not added to native upstream state",
  "status": "ok",
  "canonical_categories": [
    "above_ground_swimming_pool"
  ],
  "bound_hbb_boxes": 1,
  "detections": 1,
  "original_hbb_unchanged": true
}
```

若 SAM3 是独立工具探测，其掩码只作为适配器验收材料，不注入 Planner 的 extraction results 或图，主流程结果完全保留原生轨迹。

离线回归共 231 项通过，包含新增 8 项针对性检查。真实上游独立校验 passed=True；校验覆盖来源、预算、属性与图转换，不认证模型判断或检测召回完整性。开放词汇入口也不保证所有类别均能成功分割。

代码与验证材料：[本轮代码改动](../../../../output/upstream_migration/q0393_fixes_20261212_001/change.patch)、[离线回归日志](../../../../output/upstream_migration/q0393_fixes_20261212_001/regression_tests.log)、[汇总与完整路径](summary.json)、[独立校验](independent_validation.json)、[原生轨迹](run_001/samples/thinkgeo_q0393/upstream/trace.json)、[原生状态](run_001/report.json)、[SAM3 工具验收](sam3_tool_probe/report.json)。历史实验产物未改动。

![原图](original_q0393.png)
