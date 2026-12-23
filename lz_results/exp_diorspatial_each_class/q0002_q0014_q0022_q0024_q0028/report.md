# DIOR Spatial 下游测试 · 五道新题

**运行完成情况**　下游处理了 5 道题，其中 3 道进入 Qwen4，3 道收到正常结束的最终回答。共调用模型 3 次。

**证据复核结论**　1/5 题通过下游校验。以模型提交的答案字段为准，结合协议校验与题库参考答案，完整答对 **0/5** 题。5 道题的参考答案标记为待人工复核。结果只代表本轮选定的五题。

**本轮没有触发子图筛选。** 最近车辆对和数值夹角两题在模型调用前停止。其余三题均使用完整图，其中储罐题的方向含义正确，但格式无效。飞机距离判断和三参照定位的解释都给出了正确结论，实际提交的答案字段却与之矛盾。尤其是 [q0028](#q0028)，校验器接受了一个超过距离上限的目标。

## 分类索引

| 题号 | 源题号 | 题型 | 实际路由 | 图边数（原图 → 答题） | 模型调用 | 结果 |
|---|---|---|---|---:|---:|---|
| [q0002](#q0002) | C32 | 最近车辆对 | 回退全图 | 1,818 → — | 0 | 超出上下文 |
| [q0014](#q0014) | C29 | 卡车与立交桥夹角 | 题型拦截 | 163 → — | 0 | 不支持数值夹角 |
| [q0022](#q0022) | C48 | 最小储罐的方位 | 全图直答 | 160 → 160 | 1 | 方向相符，格式无效 |
| [q0024](#q0024) | C46 | 飞机是否在 60 米内 | 回退全图 | 568 → 568 | 1 | 布尔值错误，校验不支持 |
| [q0028](#q0028) | SC-M01 | 三参照飞机定位 | 全图直答 | 196 → 196 | 1 | 校验通过，目标错误 |

**读表说明**　题号按题库的 `sequence` 补足四位，源题号可回查原始样本。右侧边数为实际送入答题模型的边数。横线表示没有发出请求。状态 `answered` 表示图证据通过项目校验，报告再单独核对是否答出了题目所需的对象、方向或数值。未调用模型的题目计入五题总数。

**看图说明**　点击原图或右侧动作图可放大。右图按原图坐标绘制，蓝色为复核参照，绿色为复核目标，灰色为其他对象。圆点对应水平框中心，橙色空心圆标记模型返回的错误对象，橙色虚线标出超限距离。没有发出请求的题目仅展示复核图。图像只供读者检查，模型接收英文原题和固定标注图。

<details>
<summary>抽样、运行配置与原始记录</summary>

本轮按题型选取 5 张不同原图，均与上轮样本不同。输入取自 `/data/lz/Bench/DIOR_Spatial_each_class/graphs/inputs.jsonl`，按原始行和 SHA-256 核对。只运行下游，沿用 `spatial_v2` 和 `spatial_answers_v2`。没有强制子图筛选，未执行上游检测或重试。命令处理完五题并写入汇总后，因存在未通过的状态而返回退出码 1。

2026 年 12 月 21 日使用 [f56c0e37](https://github.com/ATequilaSunset/rs_agent_mvp/commit/f56c0e3746ec4343da5b6b9610fb9cb913c6c0bc) 运行 `rs-downstream`，策略为 `C_optimized`。六张 A100 加载 Qwen4-35B-A3B，关闭思考，温度 0，种子 42，上下文上限 40,960 token，定位与答题生成上限分别为 1,024 和 2,048 token。

权重加载 211.8 秒，实际模型调用合计 319.5 秒。输入 45,477 token，生成 2,130 token。实际输入量不计未发送的提示。

逐轮表按原始顺序显示 `requirements`。本次只执行下游，缺失该字段时用横线表示。预检行仅记录调用前的流程。参考记录在本轮推理结束后用于评分。

[抽样清单](selection.json) · [原始输入](inputs.jsonl) · [启动命令](launch.json) · [设备配置](profile.yaml) · [运行日志](inference.log) · [模型加载](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [答案记录](run/answers.jsonl) · [逐题复核](review.json)

</details>

<a id="q0002"></a>

## q0002 · 最近车辆对 · C32

**原题**　Mark the two vehicles with the shortest center-to-center distance in the image.

**中文译文**　标出图中中心距离最短的两辆车。

| 原图 | 输入图复核（未调用模型） |
|---|---|
| <a href="images/12091.jpg"><img src="images/12091.jpg" alt="q0002 原图" width="360"></a> | <a href="views/q0002.svg"><img src="views/q0002.svg" alt="q0002 输入图复核（未调用模型）" width="360"></a> |

- **[参考答案](references/dior-spatial-C32.json)**　`[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[模型输出](run/samples/0001_dior-spatial-C32/steps.json)**　未调用模型。
- **[实际结果](run/samples/0001_dior-spatial-C32/answer.json)**　预检终止，未返回车辆框。

**错误原因概述**　下游解析器没有识别“从所有车辆中找最近一对”这种无参照物问法，未生成候选对筛选计划。路由回退到完整图，提示本身就有 56,912 个 token，超过 40,960 的上限。请求在生成前被拦截。

**报告复核**　图中有 3 辆车，其余 18 个节点是球场或停车位。对 3 个车辆对逐一核对水平框中心距离，`o008–o010` 为 320.14 像素，`o009–o010` 为 357.90 像素，`o008–o009` 为 387.62 像素。最近的一对与题库参考框一致。这一结论只用于复核。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 结果 |
|---|---|---|---:|---:|---:|---|
| [预检](run/samples/0001_dior-spatial-C32/prepared.json) | 解析与选路 | — | — | — | — | 回退全图后超过上下文上限。 |

<details>
<summary>路由、模型解释与原始记录</summary>

样本 `dior-spatial-C32`，路径 `full_fallback`，最终状态 `context_overflow`。预检统计的全图提示长度为 56,912 token。

[解析和答题图](run/samples/0001_dior-spatial-C32/prepared.json) · [运行配置](run/samples/0001_dior-spatial-C32/config.json) · [请求与原始响应](run/samples/0001_dior-spatial-C32/steps.json) · [证据校验](run/samples/0001_dior-spatial-C32/answer.json)

**下游反馈原文**

```json
[
  {
    "stage": "downstream",
    "code": "context_overflow",
    "message": "Full graph exceeds context budget"
  }
]
```

</details>

<a id="q0014"></a>

## q0014 · 卡车与立交桥夹角 · C29

**原题**　What is the undirected angle between the OBB long axes of the topmost truck and the overpass? Use the 0–90 degree angle and round to two decimal places.

**中文译文**　最上方卡车与立交桥的旋转框长轴无向夹角是多少？取 0° 至 90° 的夹角，保留两位小数。

| 原图 | 输入图复核（未调用模型） |
|---|---|
| <a href="images/18655.jpg"><img src="images/18655.jpg" alt="q0014 原图" width="360"></a> | <a href="views/q0014.svg"><img src="views/q0014.svg" alt="q0014 输入图复核（未调用模型）" width="360"></a> |

- **[参考答案](references/dior-spatial-C29.json)**　85.99°。
- **[模型输出](run/samples/0002_dior-spatial-C29/steps.json)**　未调用模型。
- **[实际结果](run/samples/0002_dior-spatial-C29/answer.json)**　下游未返回角度。

**错误原因概述**　题目要求返回以度为单位的具体数值。解析器的答案类型列表缺少 `angle_deg`，下游在选路前判定为不支持，图中的长轴测量未送入模型。现有平行和垂直关系判断无法给出题目要求的两位小数。

**报告复核**　最上方车辆 `o001` 和立交桥 `o004` 的 OBB 长轴方向角分别为 51.16299° 和 137.15408°。按无向夹角公式取角差与其补角的较小值，得到 85.99°，与图中的 `axis_angle_difference` 边一致。图中虚线框为 OBB，实线标出长轴。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 结果 |
|---|---|---|---:|---:|---:|---|
| [预检](run/samples/0002_dior-spatial-C29/prepared.json) | 解析与选路 | — | — | — | — | 不支持 `angle_deg`，停止选路。 |

<details>
<summary>路由、模型解释与原始记录</summary>

样本 `dior-spatial-C29`，路径 `unsupported`，最终状态 `unsupported_query`。预检统计的全图提示长度为 10,648 token。

[解析和答题图](run/samples/0002_dior-spatial-C29/prepared.json) · [运行配置](run/samples/0002_dior-spatial-C29/config.json) · [请求与原始响应](run/samples/0002_dior-spatial-C29/steps.json) · [证据校验](run/samples/0002_dior-spatial-C29/answer.json)

**下游反馈原文**

```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "未支持的公开答案类型。"
  }
]
```

</details>

<a id="q0022"></a>

## q0022 · 最小储罐的方位 · C48

**原题**　In which direction is the center of the storage tank with the smallest instance-mask area relative to the center of the leftmost white-topped storage tank?

**中文译文**　实例掩码面积最小的储罐中心位于最左侧白色顶部储罐中心的哪个方向？

| 原图 | 动作与复核图 |
|---|---|
| <a href="images/12996.jpg"><img src="images/12996.jpg" alt="q0022 原图" width="360"></a> | <a href="views/q0022.svg"><img src="views/q0022.svg" alt="q0022 动作与复核图" width="360"></a> |

- **[参考答案](references/dior-spatial-C48.json)**　右下方（`right_below`）。
- **[模型输出](run/samples/0003_dior-spatial-C48/steps.json)**　返回 `{"answer_type":"objects","answer":["right and below"]}`，解释中选取了 `o003` 和 `o001`。
- **[实际结果](run/samples/0003_dior-spatial-C48/answer.json)**　方位与参考答案一致。对象 ID 校验未通过，系统没有输出有效方向。

**错误原因概述**　模型在答题轮将 “right and below” 填入 `objects` 列表。该列表只能填写图内的对象 ID。校验器在解析答案时就拒绝了这条响应，未进入后续方位校验。

**报告复核**　按五个储罐的实例掩码面积比较，最小的 `o003` 为 19,003 平方像素。两个白顶储罐中，`o001` 的中心横坐标 99.5 小于 `o002` 的 319.5。再取同一目标和参照的 HBB 中心，分别为 (709.5, 324.5) 和 (99.5, 240)。坐标差为 (+610, +84.5) 像素，横向向右，纵向向下。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 结果 |
|---|---|---|---:|---:|---:|---|
| [预检](run/samples/0003_dior-spatial-C48/prepared.json) | 解析与选路 | — | — | — | — | 未解析出可校验的角色，使用全图。 |
| [第 1 轮](run/samples/0003_dior-spatial-C48/steps.json) | [回答原题](views/q0022.svg) | — | 5 / 160 | 10,361 / 394 | 57.7 秒 | 方向文字填入对象列表，校验失败。 |

<details>
<summary>路由、模型解释与原始记录</summary>

样本 `dior-spatial-C48`，路径 `full`，最终状态 `invalid_response`。预检统计的全图提示长度为 10,361 token。

[解析和答题图](run/samples/0003_dior-spatial-C48/prepared.json) · [运行配置](run/samples/0003_dior-spatial-C48/config.json) · [请求与原始响应](run/samples/0003_dior-spatial-C48/steps.json) · [证据校验](run/samples/0003_dior-spatial-C48/answer.json)

**模型解释原文**

The white-topped storage tanks are o001 and o002. The leftmost is o001 (center x=99.5 vs o002 center x=319.5). The storage tank with the smallest instance-mask area is o003 (19003 px², smaller than all others). Comparing o003 center (709.5, 324.5) to o001 center (99.5, 240.0): x increases (right) and y increases (below), so the direction is right and below.

**下游反馈原文**

```json
[
  {
    "stage": "spatial_evidence",
    "code": "invalid_final_JSON",
    "message": "模型输出未通过答案协议校验。",
    "details": {
      "error": "answer must contain unique IDs from the current graph"
    }
  }
]
```

</details>

<a id="q0024"></a>

## q0024 · 飞机是否在 60 米内 · C46

**原题**　Assuming a ground sampling distance of 0.5 meters per pixel, is there an airplane center within 60 meters of the red vehicle center?

**中文译文**　假设地面采样距离为 0.5 米/像素，有没有飞机中心距红色车辆中心不超过 60 米？

| 原图 | 动作与复核图 |
|---|---|
| <a href="images/17390.jpg"><img src="images/17390.jpg" alt="q0024 原图" width="360"></a> | <a href="views/q0024.svg"><img src="views/q0024.svg" alt="q0024 动作与复核图" width="360"></a> |

- **[参考答案](references/dior-spatial-C46.json)**　是（`true`）。
- **[模型输出](run/samples/0004_dior-spatial-C46/steps.json)**　答案字段为 `false`。解释末句写的是 “The answer is true.”。
- **[实际结果](run/samples/0004_dior-spatial-C46/answer.json)**　答案字段与参考结论相反，且未通过关系校验。

**错误原因概述**　模型找到了正确的车辆、飞机和距离，在解释中也得出了“是”，但最终提交的布尔值仍为 `false`。此外，当前布尔校验只覆盖长轴和已测量的掩码拓扑关系，无法核验距离阈值。即使补上这类校验，本轮提交的布尔值仍然错误。

**报告复核**　红车 `o006` 的 HBB 中心为 (564, 269)，飞机 `o004` 的 HBB 中心为 (633, 353)。按 0.5 米/像素换算，60 米对应 120 像素。四架飞机到红车的中心距离为 `o001` 149.54 米、 `o002` 184.39 米、 `o003` 128.41 米、 `o004` 54.35 米。只有 `o004` 落入半径 120 像素的范围。图中的蓝色虚线圆表示这一阈值。

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 结果 |
|---|---|---|---:|---:|---:|---|
| [预检](run/samples/0004_dior-spatial-C46/prepared.json) | 解析与选路 | — | — | — | — | 568 条边超过 200 条阈值，未解析出筛选计划，回退全图。 |
| [第 1 轮](run/samples/0004_dior-spatial-C46/steps.json) | [回答原题](views/q0024.svg) | — | 9 / 568 | 23,954 / 661 | 99.5 秒 | `false`，校验器不支持距离阈值关系。 |

<details>
<summary>路由、模型解释与原始记录</summary>

样本 `dior-spatial-C46`，路径 `full_fallback`，最终状态 `unsupported_relation`。预检统计的全图提示长度为 23,954 token。

[解析和答题图](run/samples/0004_dior-spatial-C46/prepared.json) · [运行配置](run/samples/0004_dior-spatial-C46/config.json) · [请求与原始响应](run/samples/0004_dior-spatial-C46/steps.json) · [证据校验](run/samples/0004_dior-spatial-C46/answer.json)

**模型解释原文**

The red vehicle is o006 (color=red). The 60-meter threshold at 0.5 m/px equals 120 pixels. The closest airplane to o006 is o004 at 108.71 px (54.35 m), which is within 60 m. However, the question asks whether there is an airplane center within 60 meters — o004 at 54.35 m qualifies. Wait, let me re-check: 108.706026 px × 0.5 m/px = 54.35 m, which is indeed within 60 m. So the answer should be true. But re-reading: the question is a yes/no boolean. o004 is 54.35 m from o006, which is within 60 m. The answer is true.

**下游反馈原文**

```json
[
  {
    "stage": "spatial_evidence",
    "code": "boolean_relation_not_implemented",
    "message": "当前布尔校验支持长轴与已测量掩码拓扑关系。"
  }
]
```

</details>

<a id="q0028"></a>

## q0028 · 三参照飞机定位 · SC-M01

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 动作与复核图 |
|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" alt="q0028 原图" width="360"></a> | <a href="views/q0028.svg"><img src="views/q0028.svg" alt="q0028 动作与复核图" width="360"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　`[363, 288, 519, 429]`。
- **[模型输出](run/samples/0005_dior-difficult-SC-M01/steps.json)**　答案字段为 `["o007"]`，对应框为 `[291, 478, 548, 742]`。解释的结论为 `o003`。
- **[实际结果](run/samples/0005_dior-difficult-SC-M01/answer.json)**　下游返回 `answered`，实际提交的框与参考框不符。

**错误原因概述**　模型识别了三个参照，并在解释中明确排除了 `o007`、选中了 `o003`，但答案字段仍写成 `o007`。它到最上方飞机 `o005` 的距离为 502.39 像素，超过 425 像素上限。下游未能解析这组三参照约束，只核验了引用的图事实，未检查所选目标是否满足全部阈值。原始记录中 `selection_completeness` 为 `not_certified`。

**报告复核**　按 HBB 中心的横坐标和纵坐标，最左、最右和最上方的飞机依次为 `o001`、`o008`、`o005`。排除三个参照后，对其余五架飞机逐一核对 `dist_center_px`。表中加粗数值超过阈值，只有 `o003` 满足全部条件。

| 候选飞机 | 到最左侧 ≤ 425 px | 到最右侧 ≤ 400 px | 到最上方 ≤ 425 px | 复核结果 |
|---|---:|---:|---:|---|
| `o002` | 157.77 | **459.54** | 354.12 | 超限 |
| `o003` | 312.01 | 335.23 | 262.02 | 满足 |
| `o004` | **475.15** | 276.27 | 219.99 | 超限 |
| `o006` | 246.50 | **455.08** | **599.55** | 超限 |
| `o007` | 382.94 | 230.26 | **502.39** | 超限 |

| 轮次 | 动作 | requirements | 可见节点 / 边 | 输入 / 生成 token | 耗时 | 结果 |
|---|---|---|---:|---:|---:|---|
| [预检](run/samples/0005_dior-difficult-SC-M01/prepared.json) | 解析与选路 | — | — | — | — | 三参照问法未生成约束计划，使用全图。 |
| [第 1 轮](run/samples/0005_dior-difficult-SC-M01/steps.json) | [回答原题](views/q0028.svg) | — | 8 / 196 | 11,162 / 1,075 | 162.3 秒 | 返回 `o007`，系统接受了该答案。 |

<details>
<summary>路由、模型解释与原始记录</summary>

样本 `dior-difficult-SC-M01`，路径 `full`，最终状态 `answered`。预检统计的全图提示长度为 11,162 token。

[解析和答题图](run/samples/0005_dior-difficult-SC-M01/prepared.json) · [运行配置](run/samples/0005_dior-difficult-SC-M01/config.json) · [请求与原始响应](run/samples/0005_dior-difficult-SC-M01/steps.json) · [证据校验](run/samples/0005_dior-difficult-SC-M01/answer.json)

**模型解释原文**

Leftmost airplane (smallest center x) is o001 (cx=129), rightmost (largest center x) is o008 (cx=649.5), topmost (smallest center y) is o005 (cy=131). Checking each non-reference airplane against all three thresholds (≤425 from o001, ≤400 from o008, ≤425 from o005): o002 fails (459.54&gt;400 from o008); o003 passes all (312.01≤425, 335.23≤400, 262.02≤425); o004 fails (475.15&gt;425 from o001); o006 fails (599.55&gt;425 from o005); o007 fails (502.39&gt;425 from o005). Only o003 satisfies all three conditions. Its HBB is [363,288,519,429].

</details>
