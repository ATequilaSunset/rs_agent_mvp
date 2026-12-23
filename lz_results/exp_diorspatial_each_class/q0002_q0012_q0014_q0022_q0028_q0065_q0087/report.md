# 语义计划与角色绑定 · 七题复测 · D_graph_board

**运行完成情况**　处理 7/7 题。5 题收到正常结束的最终响应，选板、Gate 和回答在已落盘记录中共调用 Qwen4 18 次。前两段进程中断后仅续跑未落盘题目。没有自动重试或全图回退。

**证据复核结论**　选板集合吻合 7/7，按题干顺序核对参照 ID 命中 5/8，保留必要测量 20/33。最终答案与题库参考相符 5/7，通过现有校验 5/7，两项同时通过 5/7，进一步要求选板、参照、必要测量和解释一致后，**完整通过 4/7**。题库中 7 道参考答案待人工复核。

**主要发现**　q0065 将“左下方”用于定位服务区，只开拓扑板，6 项测量齐全。q0014 选板正确，单主体却开了三行。q0087 两板提案的列分别正确，第一轮漏写了上方服务区角色，执行被拒。q0028 框命中但最右侧参照选错，解释也与提交不一致。仅凭选板命中率或程序状态会高估效果。样本为定向复测，未重跑其他策略，不据此推断总体增益。

## 分类索引

| 题号 | 问法 | 模型选板 | 绑定命中 | 原始边 → 保留边 | 必要测量 | 校验状态 | 复核 |
|---|---|---|---:|---:|---:|---|---|
| [q0002 · C32](#q0002) | 最近车辆对 | metric | 无固定参照 | 1,818 → 6 | 3/3 | `answered` | 命中并通过 |
| [q0012 · SR35](#q0012) | 最大飞机 | 仅属性 | 无固定参照 | 1,054 → 0 | 不适用 | `answered` | 命中并通过 |
| [q0014 · C29](#q0014) | 长轴无向夹角 | metric | 1/1 | 163 → — | 0/1 | `invalid_bindings` | 未完成 |
| [q0022 · C48](#q0022) | 最小储罐相对方位 | direction | 1/1 | 160 → 8 | 2/2 | `answered` | 命中并通过 |
| [q0028 · SC-M01](#q0028) | 三参照飞机定位 | metric | 2/3 | 196 → 15 | 9/15 | `answered` | 框命中，证据不足 |
| [q0065 · SR31](#q0065) | 服务区内车辆 | topology | 1/1 | 713 → 6 | 6/6 | `answered` | 命中并通过 |
| [q0087 · SR29](#q0087) | 完全包含与最近距离 | topology、metric | 0/2 | 241 → — | 0/6 | `invalid_bindings` | 未完成 |

## 子图和调用成本

Gate 在 4/6 道关系题上执行成功。含纯属性路径共 5 题生成投影，合计 3,941 → 35 条原始边，减少 99.11%。需要关系证据的 6 题中，3 题保留所有必要测量。纯属性题不计入测量保留率。

已记录的请求合计输入 76,184 token，生成 4,910 token。执行 Gate 和答题时各读取一次完整节点，边数缩减比例不能直接换算为输入节省比例。本次只运行 D。

| 题号 | 选板输入 | Gate 输入 | 答题输入 | 总输入 | 总生成 | 调用耗时 |
|---|---:|---:|---:|---:|---:|---:|
| q0002 | 925 | 7,288 | 11,138 | 19,351 | 764 | 107.6 秒 |
| q0012 | 915 | — | 10,242 | 11,157 | 418 | 61.8 秒 |
| q0014 | 948 | 3,116 | — | 4,064 | 272 | 41.4 秒 |
| q0022 | 941 | 3,135 | 6,438 | 10,514 | 869 | 116.2 秒 |
| q0028 | 988 | 3,621 | 6,151 | 10,760 | 1,277 | 154.4 秒 |
| q0065 | 924 | 5,408 | 9,193 | 15,525 | 935 | 122.6 秒 |
| q0087 | 933 | 3,880 | — | 4,813 | 375 | 48.7 秒 |

**读表说明**　选板按集合完全相等计分。参照按题干指代顺序核对模型提交的角色 ID，被拒绝的 Gate 也按原提案核对，未绑定计为未命中。配对和纯属性题无固定参照。必要测量按题意与原始图独立列出，距离和对称夹角按无序对象对计数，方向分水平与垂直两项。边数按原始 V 字典计数，同一距离可能有两条有向记录。校验状态来自程序，语义复核以实际提交为准，解释不能替换错误的答案字段。

**评分口径**　定位题将 answer 内的 ID 映射回原图水平框，按框集合比较。q0065 返回对象列表，按去重后的 ID 集合、其数量和解释中的明确计数复核，未将原始提交改写为数值。q0022 的现有输出没有独立方向字段，按主体 ID、参照 ID 和 reason 明示的水平与垂直方向共同复核。q0028 的题库答案只给出框，模型的参照和解释另外核对。完整通过要求题库答案命中、通过程序校验、选板与绑定正确、必要证据完整且解释无冲突。允许保留多余原边。

**看图说明**　点击图片放大。Gate 图按原图节点顺序展示，绿色为已开启组合，橙色为未执行的提案，灰蓝对角线为自身。多板自上而下排列。复核图在图像坐标系中标出蓝色参照和绿色复核目标，圆环标记模型提交的对象。模型只接收文本。

<details>
<summary>运行配置、输入与原始记录</summary>

从 DIOR Spatial 每类一题取 4 题，从 DIOR Spatial77 取 3 题，题号使用各自题库的原始序号。使用 `f56c0e37` 基础上的本地改动，权重 Qwen4-35B-A3B，六张 GPU，温度 0、种子 42、关闭思考。上下文上限 40,960，选板和 Gate 每轮最多生成 1,024，最终回答最多生成 2,048 token。分段加载权重共 682.9 秒，已落盘的模型调用共 652.6 秒。仅运行下游，固定 `spatial_v2` 标注图并使用原 `spatial_answers_v2` 校验器。

[改动前源码快照](before_change.zip) · 已逐项核对原始输入、Markdown 摘要、按需加载的正文、两轮之间原样传递的语义计划、完整节点与元数据、保留边字典及原始顺序。各轮按实际调用顺序排列。本轮下游请求未单列 requirements，表中以横线表示。题库参考记录仅用于报告复核。

[抽样清单](selection.json) · [原始输入](inputs.jsonl) · [启动与源码哈希](launch.json) · [设备](profile.yaml) · [计分依据](review_criteria.json) · [评分明细](review.json)

前两次进程分别在 2 题和 3 题写入结果后收到终止信号（退出码 143），原因未确认。保留两段原始产物，逐段从尚未写入结果的题目继续。每段均核对源码哈希、模型配置和输入后缀。调用次数、耗时与 token 按已落盘步骤统计，未计入中断时可能已进行但未完整记录的调用。 第三段处理完两道题后，因 q0087 被校验拦截，命令返回 1。

[第 1 段启动](launch.json) · [输入](inputs.jsonl) · [日志](inference.log) · [加载与设备](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [原始答案](run/answers.jsonl)

[第 2 段启动](launch2.json) · [输入](inputs2.jsonl) · [日志](inference2.log) · [加载与设备](run2/runtime/runtime.json) · [执行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

[第 3 段启动](launch3.json) · [输入](inputs3.jsonl) · [日志](inference3.log) · [加载与设备](run3/runtime/runtime.json) · [执行汇总](run3/summary.json) · [原始答案](run3/answers.jsonl)

</details>

<a id="q0002"></a>

## q0002 · 最近车辆对 · C32

**原题**　Mark the two vehicles with the shortest center-to-center distance in the image.

**中文译文**　标出图中中心距离最短的两辆车。

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/12091.jpg"><img src="images/12091.jpg" width="307" alt="q0002 原图"></a> | <a href="views/q0002_gate.svg"><img src="views/q0002_gate.svg" width="307" alt="q0002 Gate 行列"></a> | <a href="views/q0002.svg"><img src="views/q0002.svg" width="307" alt="q0002 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C32.json)**　`[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[模型提交](run/samples/0001_dior-spatial-C32/steps.json)**　`o008`、`o010`，对应 `[96, 421, 112, 461]`、`[49, 743, 77, 774]`。
- **[实际结果](run/samples/0001_dior-spatial-C32/answer.json)**　通过校验。配对模式保留了三辆车的全部三对距离，提交的两个 ID 对应参考框。

**报告复核**　三辆车的 HBB 中心组成三对。o008 与 o010 相距 320.1363 px，另外两对分别为 357.9029 和 387.6239 px，取前一对。

**语义计划**　DIOR Spatial 每类一题。主体 中心到中心距离最短的两个车辆，范围 `all`。

- `metric` · target → target · 所有车辆两两之间的中心距离，找出距离最短的一对

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0001_dior-spatial-C32/steps.json) | 语义规划与选板 | — | 925 / 55 | 13.0 秒 | metric |
| [第 2 轮](run/samples/0001_dior-spatial-C32/steps.json) | 参照绑定与 Gate | — | 7,288 / 104 | 18.0 秒 | metric 3 × 3 |
| [第 3 轮](run/samples/0001_dior-spatial-C32/steps.json) | 回答原题 | — | 11,138 / 605 | 76.6 秒 | o008、o010 |

**[投影记录](run/samples/0001_dior-spatial-C32/prepared.json)**　metric · candidate_pair · dist_center_px，行 o008, o009, o010，列 o008, o009, o010。

### metric / dist_center_px (pixel)

| 主体 / 参照 | o008 | o009 | o010 |
|---|---|---|---|
| o008 | 自身 | 387.623851 | 320.136299 |
| o009 | 387.623851 | 自身 | 357.90292 |
| o010 | 320.136299 | 357.90292 | 自身 |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0001_dior-spatial-C32/prepared.json) · [完整请求与响应](run/samples/0001_dior-spatial-C32/steps.json) · [答案与状态](run/samples/0001_dior-spatial-C32/answer.json) · [配置](run/samples/0001_dior-spatial-C32/config.json)

**模型解释原文**

There are three vehicles: o008, o009, o010. Pairwise center-to-center distances are: o008–o009 = 387.62 px, o008–o010 = 320.14 px, o009–o010 = 357.90 px. The two shortest distances are o008–o010 (320.14 px) and o009–o010 (357.90 px). The two vehicles involved in these shortest distances are o008 and o010 (o010 appears in both shortest pairs, and o008 is the closest to o010).

</details>

<a id="q0012"></a>

## q0012 · 最大飞机 · SR35

**原题**　Find the largest airplane.

**中文译文**　找出面积最大的飞机。

| 原图 | 提交与复核 |
|---|---|
| <a href="images/12995.jpg"><img src="images/12995.jpg" width="307" alt="q0012 原图"></a> | <a href="views/q0012.svg"><img src="views/q0012.svg" width="307" alt="q0012 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR35.json)**　`[329, 399, 403, 470]`。
- **[模型提交](run/samples/0002_dior-spatial-SR35/steps.json)**　`o011`，对应 `[329, 399, 403, 470]`。
- **[实际结果](run/samples/0002_dior-spatial-SR35/answer.json)**　通过校验。按最大掩码面积选中 o011，未调用 Gate。

**报告复核**　按掩码面积排序，o011 为 1,983 px²，次大的 o003 为 1,094 px²。直接使用节点属性即可，关系边不参与比较。

**语义计划**　DIOR Spatial77。主体 面积最大的飞机，范围 `all`。


| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0002_dior-spatial-SR35/steps.json) | 语义规划与选板 | — | 915 / 30 | 3.9 秒 | 仅属性 |
| [第 2 轮](run/samples/0002_dior-spatial-SR35/steps.json) | 回答原题 | — | 10,242 / 388 | 57.9 秒 | o011 |

**[投影记录](run/samples/0002_dior-spatial-SR35/prepared.json)**　纯属性路径，跳过 Gate。

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0002_dior-spatial-SR35/prepared.json) · [完整请求与响应](run/samples/0002_dior-spatial-SR35/steps.json) · [答案与状态](run/samples/0002_dior-spatial-SR35/answer.json) · [配置](run/samples/0002_dior-spatial-SR35/config.json)

**模型解释原文**

Among all 11 airplane objects (o001–o011), o011 has the largest area_px2 at 1983, significantly larger than the next largest airplane o003 at 1094. o012 is excluded as it is a vehicle, not an airplane.

</details>

<a id="q0014"></a>

## q0014 · 长轴无向夹角 · C29

**原题**　What is the undirected angle between the OBB long axes of the topmost truck and the overpass? Use the 0–90 degree angle and round to two decimal places.

**中文译文**　最上方卡车与立交桥的旋转框长轴无向夹角是多少？取 0° 至 90° 的夹角，保留两位小数。

| 原图 | 被拒绝的 Gate 提案 | 提交与复核 |
|---|---|---|
| <a href="images/18655.jpg"><img src="images/18655.jpg" width="307" alt="q0014 原图"></a> | <a href="views/q0014_gate.svg"><img src="views/q0014_gate.svg" width="307" alt="q0014 被拒绝的 Gate 提案"></a> | <a href="views/q0014.svg"><img src="views/q0014.svg" width="307" alt="q0014 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C29.json)**　85.99°。
- **[模型提交](run2/samples/0001_dior-spatial-C29/steps.json)**　未进入最终回答。Gate 提案以 o004 为参照，主体行包含 o001、o002、o003。
- **[实际结果](run2/samples/0001_dior-spatial-C29/answer.json)**　第二轮被拦截，未生成子图。

**错误原因概述**　下游第一轮正确选了度量板，把最高处的卡车声明为单一主体。第二轮绑定的立交桥正确，却同时打开了三辆车的行，违反 scope=single。程序保留原提案，未执行投影，也未调用最终答题模型。本次无法据此判断模型能否提交正确角度。

**报告复核**　按 HBB 中心 y 最小定位 o001。它和立交桥 o004 的 OBB 长轴方向分别为 51.1630°、137.1541°。取差值和补角中的较小者，保留两位小数为 85.99°。

**语义计划**　DIOR Spatial 每类一题。主体 最顶部的卡车（topmost），范围 `single`。

| 角色 | 模型定位描述 | 提案绑定 ID | 按题序复核 ID |
|---|---|---|---|
| R1 | 题目指定的 overpass | o004 | o004 |

- `metric` · target → R1 · 计算 target 与 R1 的 OBB 长轴无向夹角（0–90 度）

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-spatial-C29/steps.json) | 语义规划与选板 | — | 948 / 165 | 26.7 秒 | metric |
| [第 2 轮](run2/samples/0001_dior-spatial-C29/steps.json) | 参照绑定与 Gate | — | 3,116 / 107 | 14.6 秒 | invalid_bindings |

**[投影记录](run2/samples/0001_dior-spatial-C29/prepared.json)**　无有效 Gate。

**未执行的 Gate 原文**

```json
{
  "bindings": {
    "R1": "o004"
  },
  "gates": [
    {
      "board": "metric",
      "layers": ["axis_angle_difference"],
      "mode": "single_reference",
      "rows": ["o001", "o002", "o003"],
      "columns": ["o004"]
    }
  ]
}
```

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run2/samples/0001_dior-spatial-C29/prepared.json) · [完整请求与响应](run2/samples/0001_dior-spatial-C29/steps.json) · [答案与状态](run2/samples/0001_dior-spatial-C29/answer.json) · [配置](run2/samples/0001_dior-spatial-C29/config.json)

```json
[
  {
    "stage": "downstream",
    "code": "invalid_bindings",
    "message": "All gates must use the same single subject",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>

<a id="q0022"></a>

## q0022 · 最小储罐相对方位 · C48

**原题**　In which direction is the center of the storage tank with the smallest instance-mask area relative to the center of the leftmost white-topped storage tank?

**中文译文**　实例掩码面积最小的储罐中心位于最左侧白色顶部储罐中心的哪个方向？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/12996.jpg"><img src="images/12996.jpg" width="307" alt="q0022 原图"></a> | <a href="views/q0022_gate.svg"><img src="views/q0022_gate.svg" width="307" alt="q0022 Gate 行列"></a> | <a href="views/q0022.svg"><img src="views/q0022.svg" width="307" alt="q0022 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C48.json)**　右下方（right_below）。
- **[模型提交](run2/samples/0002_dior-spatial-C48/steps.json)**　主体 o003，参照 o001。模型在 reason 中明确写出 right 和 below。
- **[实际结果](run2/samples/0002_dior-spatial-C48/answer.json)**　通过现有校验。按主体、参照和解释复核，方位正确。

**报告复核**　先按掩码面积取最小的 o003，面积为 19,003 px²。白顶储罐中最左的是 o001。两者 HBB 中心分别为 (709.5, 324.5) 与 (99.5, 240)，相对位移为 (+610, +84.5) px，在图像中为右下。 第一轮选择 all，第二轮保留所有五个储罐行。两条必要方位均可见，另有六条与最终比较无关的方位边。

**语义计划**　DIOR Spatial 每类一题。主体 instance-mask area 最小的储罐，范围 `all`。

| 角色 | 模型定位描述 | 提案绑定 ID | 按题序复核 ID |
|---|---|---|---|
| R1 | 最左侧的白色顶部储罐 | o001 | o001 |

- `direction` · target → R1 · target 中心相对 R1 中心的方向

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-spatial-C48/steps.json) | 语义规划与选板 | — | 941 / 150 | 21.6 秒 | direction |
| [第 2 轮](run2/samples/0002_dior-spatial-C48/steps.json) | 参照绑定与 Gate | — | 3,135 / 120 | 17.4 秒 | direction 5 × 1 |
| [第 3 轮](run2/samples/0002_dior-spatial-C48/steps.json) | 回答原题 | — | 6,438 / 599 | 77.2 秒 | o003 相对 o001 在右下 |

**[投影记录](run2/samples/0002_dior-spatial-C48/prepared.json)**　direction · single_reference · horizontal, vertical，行 o001, o002, o003, o004, o005，列 o001。

### direction / horizontal

| 主体 / 参照 | o001 |
|---|---|
| o001 | 自身 |
| o002 | right |
| o003 | right |
| o004 | right |
| o005 | right |

### direction / vertical

| 主体 / 参照 | o001 |
|---|---|
| o001 | 自身 |
| o002 | below |
| o003 | below |
| o004 | below |
| o005 | below |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run2/samples/0002_dior-spatial-C48/prepared.json) · [完整请求与响应](run2/samples/0002_dior-spatial-C48/steps.json) · [答案与状态](run2/samples/0002_dior-spatial-C48/answer.json) · [配置](run2/samples/0002_dior-spatial-C48/config.json)

**模型解释原文**

White-topped storage tanks are o001 (center x=99.5) and o002 (center x=319.5). The leftmost is o001. Among all five storage tanks, o003 has the smallest instance-mask area (19003 px²). o003&#x27;s center (709.5, 324.5) is to the right (x: 709.5 &gt; 99.5) and below (y: 324.5 &gt; 240.0) o001&#x27;s center (99.5, 240.0). The direction matrix confirms o003 is &#x27;right&#x27; and &#x27;below&#x27; relative to o001.

</details>

<a id="q0028"></a>

## q0028 · 三参照飞机定位 · SC-M01

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/19103.jpg"><img src="images/19103.jpg" width="307" alt="q0028 原图"></a> | <a href="views/q0028_gate.svg"><img src="views/q0028_gate.svg" width="307" alt="q0028 Gate 行列"></a> | <a href="views/q0028.svg"><img src="views/q0028.svg" width="307" alt="q0028 提交与复核"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　`[363, 288, 519, 429]`。
- **[模型提交](run2/samples/0003_dior-difficult-SC-M01/steps.json)**　`o003`，对应 `[363, 288, 519, 429]`。
- **[实际结果](run2/samples/0003_dior-difficult-SC-M01/answer.json)**　答案框与参考相符，程序校验通过。参照和解释有误，证据链复核未通过。

**错误原因概述**　第一轮正确拆出三个位置角色和各自阈值。第二轮把最右侧 R2 绑定为 o004（x=604），正确的是 o008（x=649.5）。列与错误绑定一致，因此通过结构检查。15 个距离中仅 9 个覆盖必要对象对。最终解释说 o002 与 o003 均满足且要返回两者，实际 answer 只提交了 o003。该框命中，推理依据仍有误。

**报告复核**　按中心 x 最小、x 最大、y 最小依次定位 o001、o008、o005。排除这三架后，逐行核对五架飞机到三个参照的 HBB 中心距离。仅 o003 的 312.0064、335.2290、262.0234 px 同时满足 425、400、425 px 上限。 例如 o002 到 o008 的真实距离为 459.5392 px，超过 400 px。误用 o004 后变成 318.6005 px，导致解释多选。

**语义计划**　DIOR Spatial 每类一题。主体 除最左、最右、最上三架之外的其他飞机，范围 `other`。

| 角色 | 模型定位描述 | 提案绑定 ID | 按题序复核 ID |
|---|---|---|---|
| R1 | 水平方向最左的飞机 | o001 | o001 |
| R2 | 水平方向最右的飞机 | o004 | o008 |
| R3 | 垂直方向最上的飞机 | o005 | o005 |

- `metric` · target → R1 · target 到 R1 的欧氏距离（基于水平包围盒中心）不超过 425 像素
- `metric` · target → R2 · target 到 R2 的欧氏距离（基于水平包围盒中心）不超过 400 像素
- `metric` · target → R3 · target 到 R3 的欧氏距离（基于水平包围盒中心）不超过 425 像素

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0003_dior-difficult-SC-M01/steps.json) | 语义规划与选板 | — | 988 / 373 | 46.0 秒 | metric |
| [第 2 轮](run2/samples/0003_dior-difficult-SC-M01/steps.json) | 参照绑定与 Gate | — | 3,621 / 155 | 19.3 秒 | metric 5 × 3 |
| [第 3 轮](run2/samples/0003_dior-difficult-SC-M01/steps.json) | 回答原题 | — | 6,151 / 749 | 89.1 秒 | o003 |

**[投影记录](run2/samples/0003_dior-difficult-SC-M01/prepared.json)**　metric · multi_reference · dist_center_px，行 o002, o003, o006, o007, o008，列 o001, o004, o005。

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o004 | o005 |
|---|---|---|---|
| o002 | 157.77278 | 318.600455 | 354.11933 |
| o003 | 312.00641 | 163.30646 | 262.023377 |
| o006 | 246.5 | 479.094197 | 599.554001 |
| o007 | 382.936679 | 320.035154 | 502.38755 |
| o008 | 582.048537 | 276.27251 | 496.248174 |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run2/samples/0003_dior-difficult-SC-M01/prepared.json) · [完整请求与响应](run2/samples/0003_dior-difficult-SC-M01/steps.json) · [答案与状态](run2/samples/0003_dior-difficult-SC-M01/answer.json) · [配置](run2/samples/0003_dior-difficult-SC-M01/config.json)

**模型解释原文**

Leftmost airplane is o001 (center x=129), rightmost is o004 (center x=604), topmost is o005 (center y=131). Checking remaining airplanes: o002 distances are 157.77, 318.60, 354.12 (all within thresholds but o002 is also a candidate); o003 distances are 312.01 ≤ 425, 163.31 ≤ 400, 262.02 ≤ 425 (all satisfied); o006 distances are 246.5, 479.09 (&gt;400, fails); o007 distances are 382.94, 320.04, 502.39 (&gt;425, fails); o008 distances are 582.05 (&gt;425, fails). Both o002 and o003 satisfy all three constraints. However, re-checking o002: dist to o001=157.77≤425, dist to o004=318.60≤400, dist to o005=354.12≤425 — all pass. Both o002 and o003 qualify. But the question asks for &#x27;which other airplane&#x27; (singular). Re-reading: o002 dist to o004 is 318.60≤400 ✓, o002 dist to o005 is 354.12≤425 ✓, o002 dist to o001 is 157.77≤425 ✓. Both o002 and o003 satisfy. Returning both.

</details>

<a id="q0065"></a>

## q0065 · 服务区内车辆 · SR31

**原题**　How many vehicles are in the service area at the lower left?

**中文译文**　左下方服务区内有多少辆车？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/06113.jpg"><img src="images/06113.jpg" width="307" alt="q0065 原图"></a> | <a href="views/q0065_gate.svg"><img src="views/q0065_gate.svg" width="307" alt="q0065 Gate 行列"></a> | <a href="views/q0065.svg"><img src="views/q0065.svg" width="307" alt="q0065 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR31.json)**　3 辆。
- **[模型提交](run3/samples/0001_dior-spatial-SR31/steps.json)**　提交 o004、o005、o006，解释中明确回答 3 辆。
- **[实际结果](run3/samples/0001_dior-spatial-SR31/answer.json)**　通过现有校验。参照和全部六项中心落入测量正确，列表长度与计数相符。

**报告复核**　以 HBB 中心定位左下方服务区 o002。原图中 o004、o005、o006 的中心落入该掩码，o007、o008、o009 对应的布尔测量均为假，共 3 辆。

**语义计划**　DIOR Spatial77。主体 位于左下角服务区域内的车辆，范围 `all`。

| 角色 | 模型定位描述 | 提案绑定 ID | 按题序复核 ID |
|---|---|---|---|
| R1 | 位于图像左下角的服务区域 | o002 | o002 |

- `topology` · target → R1 · 判断车辆中心是否落入左下角服务区域范围内

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run3/samples/0001_dior-spatial-SR31/steps.json) | 语义规划与选板 | — | 924 / 76 | 13.8 秒 | topology |
| [第 2 轮](run3/samples/0001_dior-spatial-SR31/steps.json) | 参照绑定与 Gate | — | 5,408 / 126 | 17.5 秒 | topology 6 × 1 |
| [第 3 轮](run3/samples/0001_dior-spatial-SR31/steps.json) | 回答原题 | — | 9,193 / 733 | 91.3 秒 | 3 辆（提交对象列表） |

**[投影记录](run3/samples/0001_dior-spatial-SR31/prepared.json)**　topology · single_reference · center_in_mask，行 o004, o005, o006, o007, o008, o009，列 o002。

### topology / center_in_mask

| 主体 / 参照 | o002 |
|---|---|
| o004 | true |
| o005 | true |
| o006 | true |
| o007 | false |
| o008 | false |
| o009 | false |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run3/samples/0001_dior-spatial-SR31/prepared.json) · [完整请求与响应](run3/samples/0001_dior-spatial-SR31/steps.json) · [答案与状态](run3/samples/0001_dior-spatial-SR31/answer.json) · [配置](run3/samples/0001_dior-spatial-SR31/config.json)

**模型解释原文**

The lower-left service area is o002 (center [345.5, 517.5], bbox [153,378,538,657]). Using the center_in_mask topology table, o004, o005, and o006 have their centers inside o002&#x27;s mask (true), while o007, o008, and o009 are outside (false). Therefore, 3 vehicles are in the lower-left service area.

</details>

<a id="q0087"></a>

## q0087 · 完全包含与最近距离 · SR29

**原题**　Among the vehicles completely inside the upper service area, which has the shortest center distance to the lower service area?

**中文译文**　在完全位于上方服务区内的车辆中，哪一辆到下方服务区的中心距离最短？

| 原图 | 被拒绝的 Gate 提案 | 提交与复核 |
|---|---|---|
| <a href="images/18404.jpg"><img src="images/18404.jpg" width="307" alt="q0087 原图"></a> | <a href="views/q0087_gate.svg"><img src="views/q0087_gate.svg" width="307" alt="q0087 被拒绝的 Gate 提案"></a> | <a href="views/q0087.svg"><img src="views/q0087.svg" width="307" alt="q0087 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR29.json)**　`[522, 278, 536, 290]`。
- **[模型提交](run3/samples/0002_dior-spatial-SR29/steps.json)**　未提交最终对象。第二轮提案将拓扑列设为 o004，距离列设为 o005。
- **[实际结果](run3/samples/0002_dior-spatial-SR29/answer.json)**　两板提案未执行。上方服务区缺少独立的参照角色。

**错误原因概述**　第一轮选对了两块板，却仅声明了下方服务区 R1，且把上方包含、下方测距都指向 R1。第二轮正确定位了下方 o005，也为拓扑板提出了正确的上方列 o004，但该列没有对应的已声明角色，与第一轮冲突。程序拒绝执行，未进入最终答题。按题干顺序要求 R1 为上方、R2 为下方，严格对位为 0/2。只按描述看，下方的定位本身正确。

**报告复核**　上方服务区为 o004，下方为 o005。三辆车与 o004 的掩码交集面积依次为 233、112、0 px²，前两辆的交集面积等于自身面积。到 o005 的中心距离分别为 317.8919、301.9690、82.4697 px。排除不在上方服务区内的 o003 后，o002 最近。

**语义计划**　DIOR Spatial77。主体 完全位于上方服务区内部，范围 `other`。

| 角色 | 模型定位描述 | 提案绑定 ID | 按题序复核 ID |
|---|---|---|---|
| R1 | 下方服务区 | o005 | o004 |
| R2 | 未声明 | — | o005 |

- `topology` · target → R1 · 判断车辆掩码是否完全位于上方服务区掩码内
- `metric` · target → R1 · 计算候选车辆中心到下方服务区的中心距离，取最短

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run3/samples/0002_dior-spatial-SR29/steps.json) | 语义规划与选板 | — | 933 / 201 | 24.5 秒 | topology、metric |
| [第 2 轮](run3/samples/0002_dior-spatial-SR29/steps.json) | 参照绑定与 Gate | — | 3,880 / 174 | 24.2 秒 | invalid_bindings |

**[投影记录](run3/samples/0002_dior-spatial-SR29/prepared.json)**　无有效 Gate。

**未执行的 Gate 原文**

```json
{
  "bindings": {
    "R1": "o005"
  },
  "gates": [
    {
      "board": "topology",
      "layers": ["mask_inside"],
      "mode": "single_reference",
      "rows": ["o001", "o002", "o003"],
      "columns": ["o004"]
    },
    {
      "board": "metric",
      "layers": ["dist_center_px"],
      "mode": "single_reference",
      "rows": ["o001", "o002", "o003"],
      "columns": ["o005"]
    }
  ]
}
```

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run3/samples/0002_dior-spatial-SR29/prepared.json) · [完整请求与响应](run3/samples/0002_dior-spatial-SR29/steps.json) · [答案与状态](run3/samples/0002_dior-spatial-SR29/answer.json) · [配置](run3/samples/0002_dior-spatial-SR29/config.json)

```json
[
  {
    "stage": "downstream",
    "code": "invalid_bindings",
    "message": "Gate 0: columns disagree with ordered bindings",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>
