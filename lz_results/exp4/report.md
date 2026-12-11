# exp4：修复 SR30 的 SAM3 参数绑定问题

## 改动及测试设置

- Planner 的 SAM3 参数契约统一为 `categories`；不再向 Planner 暴露执行侧参数，更新 skill、系统提示及 capability。
- 执行器读取最新一次成功 HBB 的完整检测结果，绑定所请求类别的全部原始精度框与源 ID。如果 Planner 仍给出 `box_prompts`，保留原始 action 并记录 `ignored_planner_arguments`，但不使用其框。不放宽执行侧坐标、类别、来源、完整性、同图校验；缺框不回退纯文本分割。轨迹验证支持新协议及旧历史协议。
- 仅复测 SR30（18404），题干不改。与 exp3 相同的模型、采样、工具阈值、Graph 策略；`rs_agent` 主流程，GPU4/5 Planner、GPU5 感知工具。只测上游，GT 不进入运行输入。
- 181 项单元测试全部通过，exp2 最终版本及 exp3 历史产物重新校验仍通过。使用 exp1 的真实失败动作离线回放，原严格接口仍拒绝四舍五入的参数，新 Planner 接口成功重新绑定全部 6 个原始框并通过严格执行校验。见 `replay_sr30_arguments.json`。

## 真实模型复测

| 指标 | exp1 | exp4 |
|---|---|---|
| 状态 | failed | completed |
| 工具链 | HBB（SAM3 参数校验失败） | HBB → SAM3 → finish |
| HBB 框数 | 6 | 6 |
| SAM3 实例数 | 未执行 | 7（2 服务区 + 5 车辆） |
| Graph 节点 / 边 | 6 / 120 | 7 / 320 |
| 面积和像素拓扑测量 | 缺失 | 可用 |

真实 Planner 第二轮仅输出 `{"categories":["expressway-service-area","vehicle"]}`。执行器绑定 2 个服务区及 4 个车辆 HBB 框；核验全部坐标/源 ID 与原始观测精确一致，且 SAM3 的实际参数与 resolved_arguments 一致。运行校验通过（无 errors/warnings），1/1 工程完成，样本耗时 104.392 秒。GPU4/5 已释放，服务端口已关闭。

## 上游产物检查

- 对照 XML：2 个服务区和 3 辆标注车辆均匹配到实例掩码，未发现标注对象漏检或匹配对象缺少掩码；新增两辆位于图像上方道路上的小型疑似车辆，XML 未标注，不能据此判作误检。
- 目视检查对比图：上下服务区轮廓、场内车辆位置正确。轮廓与近似合并参考 mask 不完全一致（合并 IoU 0.8383；参考并非独立实例真值），但不影响本题相离和面积排序所需证据。
- 下方服务区 `o002` 与 `o004` 车辆掩码交集 189px²（车辆全部位于服务区内）；其余 4 辆车辆均与该区域相离（交集为 0）。
- 服务区之外的车辆面积排序：`o007` 218px²、`o003` 148px²、`o005` 120px²、`o006` 68px²。离线几何检查指向 `o007`，边界框 `[537,261,558,285]`，与 XML 中上方服务区较大的车辆 `o001` 对应。新增车辆不改变该排序结果。
- SR30 尚无经审核的最终实例级面积/答案真值。因此结论为原参数绑定错误已修复，Graph 具备本题所需推理证据，目视检查产物可用；不是下游 QA 准确率结论。

## 产物

- `audit/visuals/SR30.jpg`：带题干的 XML 与真实构图对比图。
- `audit/audit.jsonl`：各实例匹配及离线几何检查。
- `upstream/graph.jsonl`、`upstream/traces/dior-spatial-SR30.json`、`upstream/validation.json`：真实运行产物。
- `comparison.json`：exp1/exp4 前后对比。
