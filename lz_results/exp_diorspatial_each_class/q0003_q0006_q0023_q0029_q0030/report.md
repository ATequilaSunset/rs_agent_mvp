# DIOR Spatial 每类一题 · Graph-Board 五题计时

**运行完成情况**　处理 5/5 道未测原题，3 道进入最终回答，3 道通过程序校验。已记录 11 次真实 Qwen4 调用。

**证据复核结论**　答案与参考相符 3/5。结合程序状态与证据复核，**完整通过 3/5**。四道关系题共保留 26/33 项必要测量。五道题库答案均标记为待人工复核。

**关键观察**　q0030 实际触发了第二轮计划修订，保留了全部 10 项必要距离，正确完成双条件筛选。q0023 在选择节点算子时用了未支持的过滤字段，q0029 的 Gate 响应无法解析。两题都没有进入最终回答。

## 分类索引与耗时

<a href="views/timings.svg"><img alt="各题分阶段耗时" src="views/timings.svg" width="880"></a>

深蓝、绿色和橙色依次对应选板、Gate 和回答的耗时，最右列包含其他处理时间。下载[逐题耗时 CSV](timings.csv)。

| 题号 | 问法 | 选板 | 端到端（秒） | 必要测量 | 程序状态 | 复核 |
|---|---|---|---:|---:|---|---|
| [q0003 · center-11896](#q0003) | 最上方棒球场左下方的网球场 | direction | 96.157 | 16/16 | `answered` | 通过 |
| [q0006 · C01](#q0006) | 按机翼根部颜色选飞机 | 仅属性 | 40.340 | 不适用 | `answered` | 通过 |
| [q0023 · C49](#q0023) | 指定两块网球场的长轴是否垂直 | — | 24.892 | 0/1 | `invalid_semantic_plan` | 未通过 |
| [q0029 · SC-E01](#q0029) | 近似等距的棒球场 | metric | 75.568 | 0/6 | `invalid_gates` | 未通过 |
| [q0030 · SC-X05](#q0030) | 同时满足距离上限与排除条件的网球场 | metric | 186.171 | 10/10 | `answered` | 通过 |

五题累计 **423.128 秒**，平均 84.626 秒，中位数 75.568 秒。进入回答的 3 题平均 107.556 秒。模型加载合计 613.313 秒，另计。

| 题号 | 选板 | Gate | 回答 | 模型合计 | 其他 | 端到端 | 输入 / 生成 token |
|---|---:|---:|---:|---:|---:|---:|---:|
| q0003 | 26.316 | 12.241 | 57.528 | 96.085 | 0.072 | 96.157 | 16,356 / 668 |
| q0006 | 5.819 | — | 34.494 | 40.313 | 0.027 | 40.340 | 7,052 / 298 |
| q0023 | 24.852 | — | — | 24.852 | 0.040 | 24.892 | 1,242 / 195 |
| q0029 | 33.841 | 41.685 | — | 75.526 | 0.042 | 75.568 | 4,296 / 573 |
| q0030 | 34.394 | 54.607 | 97.136 | 186.137 | 0.034 | 186.171 | 11,108 / 1,503 |

**读表说明**　全部耗时单位为秒。使用单调时钟对每道题的 execute_record 计时，包含图准备、模型调用、算子、投影、答案校验和逐题文件写入。其他耗时是端到端减去逐轮调用之和。模型调用耗时取自原始 steps.json，显示值有舍入差。空白阶段用横线标明。进程启动、权重加载、汇总写入、模型释放和报告复核不计入单题。

**评分说明**　参照和必要测量由报告按题意独立核对。中心距离按无序对象对计一次。方位按水平和垂直两项计，纯属性题无需关系边。定位题按原图 ID 和 HBB 集合比较，布尔题另外核对参与的两个场地与夹角。程序在规划阶段拒绝的题目按本次执行实际耗时计入均值。进程中断且未完成计时的尝试单列，不叠加到完整执行耗时。

**看图说明**　点击图片可放大。Board 行是主体，列是参照，顺序与原图节点一致。绿色表示实际开启，橙色表示未执行的提案，紫色表示报告独立复核的预期位置。浅灰为关闭，灰蓝对角线为自身。纯属性题不启用关系板。几何复核图中蓝色为参照，绿色为复核目标或待比较主体，彩色圆环标出模型提交对象。q0023 的数字为场地 ID 后缀，q0030 的绿圈和橙圈分别表示纳入和排除半径。

<details>
<summary>运行配置、计时和原始记录</summary>

定向抽样自 DIOR_Spatial_each_class/graphs/inputs.jsonl，排除本实验目录中已有的 sample_id。沿用当前 D_graph_board、spatial_v2 与 spatial_answers_v2，仅做下游固定图推理。Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考，上下文 40,960，规划轮与回答轮生成上限分别为 1,024 与 2,048。未向模型传入答案或报告复核数据。

第一段在 q0029 首次推理途中收到终止信号（退出码 143），原因未确认。首次尝试只有开始记录，无完整计时，未并入耗时表。第二段重新加载模型，只处理 q0029 与 q0030。q0023 和 q0029 的下游执行失败均如实保留。两段运行使用相同模型配置和下游源码，未回放或替换历史答案。逐轮表按真实顺序展示，本次请求未提供独立 requirements 字段。

[逐题计时 CSV](timings.csv) · [汇总与复核明细](review.json) · [独立计分依据](review_criteria.json) · [抽题清单](selection.json) · [输入](inputs.jsonl) · [运行参数](profile.yaml) · [计时入口](timed_downstream.py)

**run1**　加载 301.035 秒。[输入与源码哈希](run1_launch.json) · [起止时刻](run1_time.jsonl) · [推理日志](run1.log) · [设备与加载](run1/runtime/runtime.json) · [执行汇总](run1/summary.json) · [原始答案](run1/answers.jsonl)

**run2**　加载 312.278 秒。[输入与源码哈希](run2_launch.json) · [起止时刻](run2_time.jsonl) · [推理日志](run2.log) · [设备与加载](run2/runtime/runtime.json) · [执行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

</details>

<a id="q0003"></a>

## q0003 · 最上方棒球场左下方的网球场

**原题**　Mark all tennis courts below and to the left of the topmost baseball field.

**中文译文**　标出最上方的棒球场左下方的所有网球场。

| 原图 | Board · 实际 Gate | 几何复核 |
|---|---|---|
| <a href="images/11896.jpg"><img alt="q0003 原图" src="images/11896.jpg" width="312"></a> | <a href="views/q0003_gate.svg"><img alt="q0003 实际 Gate" src="views/q0003_gate.svg" width="312"></a> | <a href="views/q0003_review.svg"><img alt="q0003 复核" src="views/q0003_review.svg" width="312"></a> |

**Board 读图**　同一组 8 行 × 1 列同时查询水平、垂直两层，共保留 16 条方向边。

- **[参考答案](references/dior-center-11896.json)**　`o002` [244, 223, 295, 336]、`o003` [174, 223, 225, 336]、`o007` [95, 222, 146, 335]、`o008` [25, 223, 76, 336]
- **[模型提交](run1/samples/0001_dior-center-11896/steps.json)**　["o002", "o003", "o007", "o008"]，参照 o010
- **[实际结果](run1/samples/0001_dior-center-11896/answer.json)**　`answered`，耗时 96.157 秒。方向板以 o010 为参照，保留 8 行的水平、垂直共 16 条原始关系。提交的四个 ID 与参考框逐一对应。

**报告复核**　两块棒球场的 HBB 中心 y 分别为 544 和 193，参照是 o010，中心 (611.5, 193)。8 块网球场都在左侧。再按 y > 193 选下方，保留 o002、o003、o007、o008。应比较 8 组水平与垂直方位。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 秒 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0001_dior-center-11896/steps.json) | 节点定位计划与选板 | — | 1215 / 160 | 26.316 | direction |
| [第 2 轮](run1/samples/0001_dior-center-11896/steps.json) | 制定 Gate | — | 5791 / 77 | 12.241 | direction 8 × 1 |
| [第 3 轮](run1/samples/0001_dior-center-11896/steps.json) | 最终回答 | — | 9350 / 431 | 57.528 | ["o002", "o003", "o007", "o008"]，参照 o010 |

**[投影记录](run1/samples/0001_dior-center-11896/prepared.json)**　原图 693 条边，保留 16 条。

### direction / horizontal

| 主体 / 参照 | o010 |
|---|---|
| o001 | left |
| o002 | left |
| o003 | left |
| o004 | left |
| o005 | left |
| o006 | left |
| o007 | left |
| o008 | left |

### direction / vertical

| 主体 / 参照 | o010 |
|---|---|
| o001 | above |
| o002 | below |
| o003 | below |
| o004 | above |
| o005 | above |
| o006 | above |
| o007 | below |
| o008 | below |

<details>
<summary>原始请求、语义计划、模型解释及校验反馈</summary>

[完整请求和响应](run1/samples/0001_dior-center-11896/steps.json) · [配置](run1/samples/0001_dior-center-11896/config.json) · [子图和计划](run1/samples/0001_dior-center-11896/prepared.json) · [答案与校验](run1/samples/0001_dior-center-11896/answer.json)

**模型解释原文**

There are two baseball fields: o010 (center y=193) and o009 (center y=544). The topmost is o010. &#x27;Below and to the left&#x27; means center_y &gt; 193 AND center_x &lt; 611.5. All 8 tennis courts have center_x &lt; 611.5 (left). Among them, o002 (y=279.5), o003 (y=279.5), o007 (y=278.5), and o008 (y=279.5) have center_y &gt; 193 (below). The other four (o001, o004, o005, o006) have center_y ≈ 105.5, which is above o010. Thus 4 tennis courts satisfy both conditions.


```json
{
  "semantic_plan": {
    "target": {
      "category": "tennis_court",
      "description": "候选网球场",
      "operator": "all"
    },
    "references": [
      {
        "role_id": "R1",
        "category": "baseball_field",
        "description": "最上方的棒球场",
        "operator": "topmost"
      }
    ],
    "relations": [
      {
        "board": "direction",
        "subject": "target",
        "reference": "R1",
        "description": "target 在 R1 的下方且左方"
      }
    ]
  },
  "revision": null,
  "bindings": {
    "R1": "o010"
  },
  "gate_expressions": [
    {
      "board": "direction",
      "layers": [
        "horizontal",
        "vertical"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "warnings": []
}
```

</details>

<a id="q0006"></a>

## q0006 · 按机翼根部颜色选飞机

**原题**　Mark the airplane with clearly visible red components on the wings near the fuselage.

**中文译文**　标出机翼靠近机身处有明显红色部件的飞机。

| 原图 | Board · 纯属性 | 几何复核 |
|---|---|---|
| <a href="images/13775.jpg"><img alt="q0006 原图" src="images/13775.jpg" width="312"></a> | <a href="views/q0006_gate.svg"><img alt="q0006 未启用 Board" src="views/q0006_gate.svg" width="312"></a> | <a href="views/q0006_review.svg"><img alt="q0006 复核" src="views/q0006_review.svg" width="312"></a> |

**Board 读图**　本题只读飞机节点属性。灰色矩阵表示跳过 Gate，四架飞机的节点均保留。

- **[参考答案](references/dior-spatial-C01.json)**　`o002` [472, 465, 587, 580]
- **[模型提交](run1/samples/0002_dior-spatial-C01/steps.json)**　["o002"]
- **[实际结果](run1/samples/0002_dior-spatial-C01/answer.json)**　`answered`，耗时 40.340 秒。纯属性路径跳过 Gate。模型逐一核对四架飞机，选中 o002，定位框相符。

**报告复核**　四架飞机中，只有 o002 的 red_wing_root_components_visible 为 true，且 part_colors.wing_root_components 为 red。无需读取关系边。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 秒 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0002_dior-spatial-C01/steps.json) | 节点定位计划与选板 | — | 1215 / 41 | 5.819 | 仅属性 |
| [第 2 轮](run1/samples/0002_dior-spatial-C01/steps.json) | 最终回答 | — | 5837 / 257 | 34.494 | ["o002"] |

**[投影记录](run1/samples/0002_dior-spatial-C01/prepared.json)**　原图 93 条边，保留 0 条。

<details>
<summary>原始请求、语义计划、模型解释及校验反馈</summary>

[完整请求和响应](run1/samples/0002_dior-spatial-C01/steps.json) · [配置](run1/samples/0002_dior-spatial-C01/config.json) · [子图和计划](run1/samples/0002_dior-spatial-C01/prepared.json) · [答案与校验](run1/samples/0002_dior-spatial-C01/answer.json)

**模型解释原文**

题目要求找出机翼靠近机身处有明显红色组件的飞机。逐一检查四架飞机的属性：o001、o003、o004 的 red_wing_root_components_visible 均为 false；只有 o002 的 red_wing_root_components_visible 为 true，且 part_colors 明确标注 wing_root_components 为 red。因此答案为 o002。


```json
{
  "semantic_plan": {
    "target": {
      "category": "airplane",
      "description": "机翼靠近机身处有明显红色部件的飞机",
      "operator": "all",
      "filters": {
        "part_colors.top": "red"
      }
    },
    "references": [],
    "relations": []
  },
  "bindings": {}
}
```

</details>

<a id="q0023"></a>

## q0023 · 指定两块网球场的长轴是否垂直

**原题**　Are the OBB long axes of the left horizontal tennis court in the upper row and the rightmost tennis court in the bottom row approximately perpendicular? Use a tolerance of 10 degrees from 90 degrees.

**中文译文**　上排靠左的水平网球场与最下排最右侧网球场的旋转框长轴是否近似垂直？与 90° 相差不超过 10° 即可。

| 原图 | Board · 复核示意 · 未执行 | 几何复核 |
|---|---|---|
| <a href="images/20496.jpg"><img alt="q0023 原图" src="images/20496.jpg" width="312"></a> | <a href="views/q0023_gate.svg"><img alt="q0023 复核示意 · 未执行" src="views/q0023_gate.svg" width="312"></a> | <a href="views/q0023_review.svg"><img alt="q0023 复核" src="views/q0023_review.svg" width="312"></a> |

**Board 读图**　第一轮计划未通过。紫色仅标出复核所需的 o002 行与 o005 列，模型没有生成 Gate。

- **[参考答案](references/dior-spatial-C49.json)**　是（true）
- **[模型提交](run1/samples/0003_dior-spatial-C49/steps.json)**　未提交最终答案
- **[实际结果](run1/samples/0003_dior-spatial-C49/answer.json)**　`invalid_semantic_plan`，耗时 24.892 秒。第一轮语义计划被拒绝，未进入 Gate 和最终回答。24.892 秒为中止前耗时。

**错误原因概述**　下游选板时，模型正确提出度量板与 OBB 夹角，但在主体选择器中使用 orientation=horizontal。当前属性过滤器只支持 subtype、color、part_colors.top，校验器在定位前拒绝了整个计划。此外，模型只在文字描述中提及最下排，参照算子仅写 rightmost，未编码先选最下排的步骤。该潜在歧义尚未执行，触发本次中止的是主体过滤字段。

**优化建议**　让节点选择器支持有序筛选。主体先按 HBB 中心 y 分排，取上排，再用有效 OBB 筛水平长轴，最后按中心 x 取最左。参照先取最下排，再取最右。上排两块场地的中心 y 分别为 555.5 和 556.5，不能用 y 完全相同判断同排。全图最右侧的 o005、o009 同为 x = 464.5，先分排才能消歧。验收时核对 o002 与 o005 的原始夹角边及最终布尔答案。

**报告复核**　上排水平网球场 o002 与 o003 中，靠左的是 o002。最下排四块的中心 y 均为 706.5，其中 o005 的 x 最大，为 464.5。两者 OBB 无向夹角为 90°，落在容差内。全图最右侧网球场还包含 o009，单独对全图使用 rightmost 无法唯一确定参照。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 秒 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0003_dior-spatial-C49/steps.json) | 节点定位计划与选板 | — | 1242 / 195 | 24.852 | — |

**[投影记录](run1/samples/0003_dior-spatial-C49/prepared.json)**　原图 1654 条边，未执行投影。

<details>
<summary>原始请求、语义计划、模型解释及校验反馈</summary>

[完整请求和响应](run1/samples/0003_dior-spatial-C49/steps.json) · [配置](run1/samples/0003_dior-spatial-C49/config.json) · [子图和计划](run1/samples/0003_dior-spatial-C49/prepared.json) · [答案与校验](run1/samples/0003_dior-spatial-C49/answer.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "Invalid target selector"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "invalid_semantic_plan",
    "message": "Invalid target selector",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0029"></a>

## q0029 · 近似等距的棒球场

**原题**　Which other baseball field is approximately equidistant from the topmost baseball field and the rightmost baseball field? The absolute difference between the two distances must be at most 25 pixels. Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最右侧的棒球场为参照。其余棒球场中，哪个到两者的距离近似相等，即两段距离之差的绝对值不超过 25 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | Board · Gate 提案 · 未执行 | 几何复核 |
|---|---|---|
| <a href="images/09864.jpg"><img alt="q0029 原图" src="images/09864.jpg" width="312"></a> | <a href="views/q0029_gate.svg"><img alt="q0029 Gate 提案 · 未执行" src="views/q0029_gate.svg" width="312"></a> | <a href="views/q0029_review.svg"><img alt="q0029 复核" src="views/q0029_review.svg" width="312"></a> |

**Board 读图**　橙色 3 × 2 区域按第二轮原文末尾的集合表达式及算子定位记录绘制。该提案被拒，未生成子图。

- **[参考答案](references/dior-difficult-SC-E01.json)**　`o003` [135, 490, 316, 686]
- **[模型提交](run2/samples/0001_dior-difficult-SC-E01/steps.json)**　未提交最终答案
- **[实际结果](run2/samples/0001_dior-difficult-SC-E01/answer.json)**　`invalid_gates`，耗时 75.568 秒。算子定位 o002、o005，候选 o001、o003、o004 均正确。Gate 响应未通过格式校验，6 项必要距离未投影。

**错误原因概述**　本题第一次尝试因进程中断未写出结果。完整续跑在下游第二轮遇到独立的格式错误。模型在普通 JSON 前附加了英文解释和未经图边核验的距离估算，末尾 JSON 未用代码块包裹。当前解析器只接受纯 JSON、单个 JSON 代码块或普通说明后唯一的末尾 JSON 代码块。行列意图虽正确，程序没有执行这条提案，也没有进入答题。前缀提到 o003 不能计为正式答案。

**优化建议**　先限制 Gate 轮只输出集合表达式。若仍有说明前缀，只允许提取唯一、完整、位于末尾的 JSON 对象，并沿用严格字段、角色和候选覆盖校验。保留原始响应和格式警告，拒绝多份候选、截断、重复键及尾部附加内容。前缀中估算的距离不进入答题轮。复测应确认 3 × 2 个中心距离全部投影，再按两列距离差的绝对值核对 25 px 阈值。

**报告复核**　参照依次为 o002（最上）和 o005（最右）。o001、o003、o004 到两者的中心距离绝对差依次为 194.9537、1.3785、165.3286 px。仅 o003 满足不超过 25 px。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 秒 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-difficult-SC-E01/steps.json) | 节点定位计划与选板 | — | 1268 / 250 | 33.841 | metric |
| [第 2 轮](run2/samples/0001_dior-difficult-SC-E01/steps.json) | 制定 Gate | — | 3028 / 323 | 41.685 | invalid_gates |

**[投影记录](run2/samples/0001_dior-difficult-SC-E01/prepared.json)**　原图 70 条边，未执行投影。

<details>
<summary>原始请求、语义计划、模型解释及校验反馈</summary>

[完整请求和响应](run2/samples/0001_dior-difficult-SC-E01/steps.json) · [配置](run2/samples/0001_dior-difficult-SC-E01/config.json) · [子图和计划](run2/samples/0001_dior-difficult-SC-E01/prepared.json) · [答案与校验](run2/samples/0001_dior-difficult-SC-E01/answer.json)


```json
{
  "semantic_plan": {
    "target": {
      "category": "baseball_field",
      "description": "候选棒球场地（排除最顶部和最右侧两个）",
      "operator": "exclude"
    },
    "references": [
      {
        "role_id": "R1",
        "category": "baseball_field",
        "description": "最顶部的棒球场地",
        "operator": "topmost"
      },
      {
        "role_id": "R2",
        "category": "baseball_field",
        "description": "最右侧的棒球场地",
        "operator": "rightmost"
      }
    ],
    "relations": [
      {
        "board": "metric",
        "subject": "target",
        "reference": "R1",
        "description": "中心欧氏距离"
      },
      {
        "board": "metric",
        "subject": "target",
        "reference": "R2",
        "description": "中心欧氏距离"
      }
    ]
  },
  "error": {
    "stage": "board_gating",
    "reason": "Expecting value: line 1 column 1 (char 0)"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "invalid_gates",
    "message": "Expecting value: line 1 column 1 (char 0)",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>

<a id="q0030"></a>

## q0030 · 同时满足距离上限与排除条件的网球场

**原题**　Use the topmost tennis court and the leftmost tennis court as references. From the other tennis courts, keep those at most 325 pixels from the first reference. Exclude any that are 275 pixels or less from the second. Which tennis court remains? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最左侧的网球场为第一、第二参照。在其余网球场中，先选出到第一参照不超过 325 像素的目标，再排除到第二参照不超过 275 像素的目标。剩下哪个？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | Board · 实际 Gate · 两组 | 几何复核 |
|---|---|---|
| <a href="images/09655.jpg"><img alt="q0030 原图" src="images/09655.jpg" width="312"></a> | <a href="views/q0030_gate.svg"><img alt="q0030 实际 Gate · 两组" src="views/q0030_gate.svg" width="312"></a> | <a href="views/q0030_review.svg"><img alt="q0030 复核" src="views/q0030_review.svg" width="312"></a> |

**Board 读图**　上下两图是同一度量板上的两组 Gate。先看 o007 列，再看 o002 列，各保留相同的 5 行。

- **[参考答案](references/dior-difficult-SC-X05.json)**　`o001` [460, 161, 551, 357]
- **[模型提交](run2/samples/0002_dior-difficult-SC-X05/steps.json)**　["o001"]，参照 o007、o002
- **[实际结果](run2/samples/0002_dior-difficult-SC-X05/answer.json)**　`answered`，耗时 186.171 秒。第二轮根据“其余网球场”把 all 修订为 exclude。程序重新执行节点定位，排除 o007 和 o002。两个单参照 Gate 各保留 5 个距离，模型正确选出 o001。

**报告复核**　最上方 o007、最左侧 o002。到 o007 不超过 325 px 的其他网球场为 o001 和 o006。两者到 o002 的距离分别为 413.401742 和 149.013422 px。排除不超过 275 px 的 o006，剩下 o001。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 秒 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-difficult-SC-X05/steps.json) | 节点定位计划与选板 | — | 1285 / 284 | 34.394 | metric |
| [第 2 轮](run2/samples/0002_dior-difficult-SC-X05/steps.json) | 制定 Gate | — | 3783 / 457 | 54.607 | metric 5 × 1、metric 5 × 1 |
| [第 3 轮](run2/samples/0002_dior-difficult-SC-X05/steps.json) | 最终回答 | — | 6040 / 762 | 97.136 | ["o001"]，参照 o007、o002 |

**[投影记录](run2/samples/0002_dior-difficult-SC-X05/prepared.json)**　原图 147 条边，保留 10 条。

### metric / dist_center_px (pixel)

| 主体 / 参照 | o007 |
|---|---|
| o001 | 256.632032 |
| o003 | 583.412376 |
| o004 | 497.298703 |
| o005 | 398.252433 |
| o006 | 268.268522 |

### metric / dist_center_px (pixel)

| 主体 / 参照 | o002 |
|---|---|
| o001 | 413.401742 |
| o003 | 552.58755 |
| o004 | 412.442723 |
| o005 | 552.767582 |
| o006 | 149.013422 |

<details>
<summary>原始请求、语义计划、模型解释及校验反馈</summary>

[完整请求和响应](run2/samples/0002_dior-difficult-SC-X05/steps.json) · [配置](run2/samples/0002_dior-difficult-SC-X05/config.json) · [子图和计划](run2/samples/0002_dior-difficult-SC-X05/prepared.json) · [答案与校验](run2/samples/0002_dior-difficult-SC-X05/answer.json)

**模型解释原文**

Topmost court is o007 (center y=163), leftmost is o002 (center x=130.5). Step 1: keep candidates within 325 px of o007 — o001 (256.63) and o006 (268.27) pass; o003, o004, o005 exceed 325. Step 2: exclude those within 275 px of o002 — o006 (149.01) is excluded; o001 (413.40) is not. Only o001 remains. Its HBB is [460, 161, 551, 357].


```json
{
  "semantic_plan": {
    "target": {
      "category": "tennis_court",
      "description": "候选网球场，排除最上方和最左侧的，且距R1≤325px、距R2>275px",
      "operator": "all"
    },
    "references": [
      {
        "role_id": "R1",
        "category": "tennis_court",
        "description": "最上方的网球场",
        "operator": "topmost"
      },
      {
        "role_id": "R2",
        "category": "tennis_court",
        "description": "最左侧的网球场",
        "operator": "leftmost"
      }
    ],
    "relations": [
      {
        "board": "metric",
        "subject": "target",
        "reference": "R1",
        "description": "中心欧氏距离 ≤ 325 像素"
      },
      {
        "board": "metric",
        "subject": "target",
        "reference": "R2",
        "description": "中心欧氏距离 > 275 像素"
      }
    ]
  },
  "revision": {
    "reason": "Target should exclude R1 and R2 (topmost and leftmost tennis courts) since the query says 'from the other tennis courts'. Changed operator from 'all' to 'exclude'.",
    "plan": {
      "target": {
        "category": "tennis_court",
        "description": "候选网球场，排除最上方和最左侧的，且距R1≤325px、距R2>275px",
        "operator": "exclude"
      },
      "references": [
        {
          "role_id": "R1",
          "category": "tennis_court",
          "description": "最上方的网球场",
          "operator": "topmost"
        },
        {
          "role_id": "R2",
          "category": "tennis_court",
          "description": "最左侧的网球场",
          "operator": "leftmost"
        }
      ],
      "relations": [
        {
          "board": "metric",
          "subject": "target",
          "reference": "R1",
          "description": "中心欧氏距离 ≤ 325 像素"
        },
        {
          "board": "metric",
          "subject": "target",
          "reference": "R2",
          "description": "中心欧氏距离 > 275 像素"
        }
      ]
    }
  },
  "bindings": {
    "R1": "o007",
    "R2": "o002"
  },
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    },
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R2"
      ]
    }
  ],
  "warnings": []
}
```

</details>
