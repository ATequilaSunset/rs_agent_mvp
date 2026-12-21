# 空间几何测量、计算和下游证据校验

本轮沿用 `spatial_v2` 图协议与 `spatial_answers_v2` 答案协议。所有距离测量必须采用原图 HBB 中点之间的欧氏距离。禁止框边界、掩码边界和其他距离端点。新的图构建版本为 `multi_measurement_hbb_obb_center_v4`。历史图按原有几何版本校验。

## 统一测量

| 测量 | 定义 |
| --- | --- |
| `center` | 有观测 HBB 时取其在原图坐标系中的中点，缺少 HBB 时优先取 OBB 外接框或已观测水平框的中点。仅有已确认区域掩码时派生水平框并保留来源。`provenance.measurements` 保留实际来源。 |
| `bbox` | HBB 优先，其次为 OBB 外接框和已观测水平框。用于定位和输出边界框。 |
| `attributes.mask_bbox` | 实际掩码的外接框，独立记录，供掩码面积与交集计算。 |
| `dist_center_px` | 两个 `center` 的欧氏距离，所有距离数值、最近/最远、距离阈值、邻接和分组统一使用这套中心定义。 |
| `area_px2` | 实例掩码中值为 1 的前景像素数，保留孔洞。 |
| `center_in_mask` | 主体中心坐标向下取整后，在参照实例掩码中是否为前景，有向，显式记录 true 或 false。 |
| `mask_coverage_fraction` | 两掩码交集像素数除以主体前景像素数，有向。 |
| OBB 长轴 | 原始四点最长边的无向角度，模 180 度，夹角范围为 0 到 90 度。 |

位置、方位、距离、定位输出以 HBB/OBB 几何为依据。面积相关计算使用掩码。混合题先使用 `attributes.area_px2` 确定目标 ID，再从同一实体读取 `bbox`、`center` 和 OBB 测量。掩码外接框独立存储，实际交叠与覆盖计算使用真实掩码和其外接框范围。上游对已明确的纯框/长轴任务排除分割要求，调用 SAM3 的类别必须有掩码或面积取证需求。像素距离保留六位小数的图级精度，数值答案验证容差为 0.05 像素。米制距离还需要问题给出的明确 GSD。

## 通用空间算子

`src/rs_agent/spatial_operators.py` 从公开问题识别操作及类别范围。算子在模型输出后独立复算所有已观察候选。未知题型继续走原有任务规划。

| 题型 | 计算规则 |
| --- | --- |
| 类别计数 | 按指定类别统计唯一实体 ID。 |
| 面积最大/最小 | 对全部同类候选比较实际掩码像素面积，要求唯一极值。随后以选中实体的 HBB 定位框输出，并引用面积和定位框。 |
| 最大与最小物体的中心间距 | 先按掩码面积确定两个唯一极值对象，再计算其 HBB 中心点的欧氏距离。当前 SR42 的中心间距为 423.14 像素。 |
| 密集排布的车群、船群 | 同类所有 HBB 长边的中位数为邻接半径，中心距离小于等于半径即连边，选择唯一最大的非单例连通分量。 |
| 水平长轴计数 | 对实际 OBB 测量，长短轴比至少 1.5 且与水平轴夹角不超过 10 度，统计唯一实体 ID。 |
| 服务区车辆计数 | 指定区域掩码中包含车辆 HBB 中心。 |
| 桥梁/道路车辆计数 | 车辆 HBB 中心落在指定表面掩码中，且车辆掩码至少 50% 被该表面覆盖。多个无指定方位的区域取满足任一区域的车辆 ID 并集。 |
| 港口计数及比较 | 每艘船依据实际观察的 `berthed_at` 泊位关系确定唯一归属，统计各港停靠船只 ID，再比较数量。 |
| 两类对象的位置比较 | 按原图中心坐标比较题述类别的所有观测候选，要求唯一位置极值。 |
| 已绑定地标的筛选与排序 | 按角色类别、中心方位、实际长轴夹角、掩码拓扑筛选完整候选集合，再按面积或中心距离排序。支持全部、唯一、top-k 和有序 top-k 的已解析题型。 |

港口归属按图中真实视觉泊位观察核算。缺少 `berthed_at` 关系时输出 `needs_evidence`，实际泊位检测仍需上游视觉关系获取。私有参考关系标注仅用于参考答案和评分。道路上车辆计数要求有真实的道路表面掩码；预测图若缺少该区域，应报告所需证据缺失。

## 下游证据校验

- 原生文本下游在 `spatial_downstream.py` 核验现有答案协议、ID、属性、关系、单位、操作数、计数和排序，再对已识别题型调用共享算子。
- Exp9 在 `spatial_query_roles_v9.py` 识别全局算子任务。B/C 子图保留每个所需类别的全部原始实体和必要的候选间关系，包括掩码交集等依赖事实。节点、测量、边、单位和元数据均继承原图。
- Exp9 在 `spatial_answer_v9.py` 验证模型引用的索引所对应的原边、见证 ID 集合、参照绑定、数值及排名。旧的已解析地标任务也可独立核算完整候选集合。
- 校验结果记录 `operator_calculation` 或 `bound_selection_calculation`。缺测、并列无法唯一决策、错误引用、漏选或数量不一致均保留原始模型答复供审核。完整性范围限于图中已观测候选，检测覆盖仍待验证。

## 已审核标注图输入

新导出的 Bench 输入目录为 `/data/lz/Bench/DIOR_Spatial77_20261217/graphs/reviewed_hbb_obb_geometry_v4`。包含 55 个图、88 个公开问题、509 个 HBB 实例和 15 个补充区域的 524 个掩码节点。488 个 OBB 与 HBB 构成了唯一可靠关联，另外 21 个原始 OBB 的身份关联尚不明确，图元数据记录 ID 并保留完整源标注路径。缺少关联的节点不提供虚构长轴。历史预测图和标签用于原有历史数据流程。

通过脚本可重新生成独立的输入目录，选取部分题时增加一个或多个 `--sample-id`。

```bash
python scripts/build_reviewed_bench_graphs.py \
  --bench-root /data/lz/Bench/DIOR_Spatial77_20261217 \
  --output-dir /data/lz/Bench/DIOR_Spatial77_20261217/graphs/reviewed_hbb_obb_geometry_v4_new
```

新 `inputs.jsonl` 可直接用于原生 `rs-downstream live --input ... --output-dir ...`。Exp9 支持使用同一公开输入进行证据校验，默认取少量题，也可以直接指定代表用例。

```bash
python wrj_scripts/run_exp9_spatial.py \
  --reviewed-input /data/lz/Bench/DIOR_Spatial77_20261217/graphs/reviewed_hbb_obb_geometry_v4/inputs.jsonl \
  --run-id reviewed_operator_v2 \
  --condition C_optimized \
  --sample-id dior-spatial-SR36 \
  --sample-id dior-spatial-SR37 \
  --sample-id dior-spatial-SR42
```

`--reviewed-input` 运行记录真实模型的预测及证据校验，历史 benchmark77 评分器仍使用其原有冻结题目和标签。本次导出的所有图通过构建器内置校验。当前执行环境 NVIDIA 驱动无法通信，本地 Qwen4 依赖 CUDA，尚未进行真实模型推理，也没有生成模型得分。
