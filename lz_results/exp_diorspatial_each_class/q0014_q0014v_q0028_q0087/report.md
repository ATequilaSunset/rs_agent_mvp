# Graph-Board 节点算子与集合表达式 · 四题复测

**运行完成情况**　处理 4/4 题，3 题完成子图投影，3 题收到完整最终响应，3 题通过程序校验。已记录 11 次 Qwen4 调用。

**证据复核结论**　选板命中 4/4，参照角色命中 7/7，必要测量覆盖 10/25。最终答案匹配 3/4，综合证据与解释后 **完整通过 3/4**。三道题库原题完整通过 2/3，用户提出的变体单列为 1/1。

**同题复测**　修复 Gate 包装解析后，q0028 重新推理通过，15/15 项距离完整。该次结果计为 1/1，首轮四题统计不变。

**主要发现**　两种夹角问法在同一张图上分别开启 1 行和 3 行。服务区题两块板共用车辆行，使用不同参照。三参照飞机题的定位算子选对了最右飞机，首次 Gate 输出却带有解释前缀，投影未执行。见[格式修复复测](#format-check)。

## 分类索引

| 题号 | 任务 | 所选 Board | 参照 | 必要测量 | 原始边 → 保留 | 程序状态 | 复核 |
|---|---|---|---:|---:|---:|---|---|
| [q0014 · C29](#q0014) | 最上方卡车与立交桥的无向夹角 | metric | 1/1 | 1/1 | 163 → 1 | `answered` | 通过 |
| [q0014v · C29-variant](#q0014v) | 与立交桥夹角最小的车辆 | metric | 1/1 | 3/3 | 163 → 3 | `answered` | 通过 |
| [q0028 · SC-M01](#q0028) | 三参照飞机定位 | metric | 3/3 | 0/15 | 196 → — | `invalid_gates` | 未通过 |
| [q0087 · SR29](#q0087) | 上方区域包含与下方区域测距 | topology、metric | 2/2 | 6/6 | 241 → 8 | `answered` | 通过 |

## 读表与看图

题库原题取各自来源序号。q0014v 是同图变体，沿用用户中文原题，英文为报告译文。原题参考来自题库，仍待人工复核。变体参考由报告复核计算。模型仅看图的文本表示，未读取参考答案或原图像素。

参照按题序和真实对象 ID 核对。必要测量取自原始图，对称夹角和中心距离按对象对计一次。完全包含按车辆与区域的交集面积核对，额外成立的标签另计为原始边。未执行投影的题目计零覆盖。定位题通过 ID 还原 HBB 比较。完整通过还要求程序校验、选板、角色、测量覆盖和解释均正确。

点击图片放大。Gate 图按完整节点顺序排列，绿色为开启的行列组合，蓝灰色对角线为自身。多板分别绘制。复核图按原图坐标绘制，蓝色表示参照，绿色表示复核目标，圆环表示实际提交的目标 ID。角度题标出 OBB 长轴。

第二轮提交显式计划修订 0 次，候选冗余警告 0 条。本组未触发角色修订和冗余候选，两项分支未经过本组真实推理验证。复测完成后又将仅涉及冗余候选的缺测单列为 missing_extra_candidates，保留必要测量缺失的拦截。该细分未另跑模型。本组只运行 D，样本按问题定向选择。

<details>
<summary>运行配置、用量与原始记录</summary>

在本地 f56c0e37 工作区运行 D_graph_board。Qwen4-35B-A3B，六张 A100。温度 0，种子 42，关闭思考。上下文上限 40,960，计划和 Gate 每轮生成上限 1,024，回答生成上限 2,048。沿用 spatial_v2 和 spatial_answers_v2，数值校验增加 degree。未调用上游、历史响应或全图回退。

已记录输入 40,511 token，生成 2,750 token，模型调用累计 366.1 秒，不含加载。各轮按请求顺序列出，requirements 字段未出现时标为横线。

四题使用同一次模型加载。因 q0028 在制定 Gate 时失败，首轮命令退出码为 1。后续只对该题重新推理，单列在报告末尾，不改写本轮记录。

[抽样与出处](selection.json) · [改造前源码](before_change.zip) · [四题运行时源码](initial_run_sources.zip) · [设备配置](profile.yaml) · [计分依据](review_criteria.json) · [评分明细](review.json)

[第 1 段输入](inputs.jsonl) · [命令和源码哈希](launch.json) · [日志](inference.log) · [模型运行信息](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [答案](run/answers.jsonl)

</details>

<a id="q0014"></a>

## q0014 · 最上方卡车与立交桥的无向夹角

**原题**　What is the undirected angle between the OBB long axes of the topmost truck and the overpass? Use the 0–90 degree angle and round to two decimal places.

**中文译文**　最上方卡车与立交桥的旋转框长轴无向夹角是多少？取 0° 至 90° 的夹角，保留两位小数。

| 原图 | 实际 Gate | 几何与提交复核 |
|---|---|---|
| <a href="images/18655.jpg"><img alt="q0014 原图" src="images/18655.jpg" width="308"></a> | <a href="views/q0014_gate.svg"><img alt="q0014 实际 Gate" src="views/q0014_gate.svg" width="308"></a> | <a href="views/q0014.svg"><img alt="q0014 几何与提交复核" src="views/q0014.svg" width="308"></a> |

- **[参考答案](references/dior-spatial-C29.json)**　85.99°
- **[模型提交](run/samples/0001_dior-spatial-C29/steps.json)**　`85.99` degree
- **[实际结果](run/samples/0001_dior-spatial-C29/answer.json)**　`answered`。程序将 topmost 与 unique 展开为 o001 和 o004，只打开一个单元格。模型按两位小数提交无向夹角，通过数值和原始边核验。

**报告复核**　三辆卡车的 HBB 中心 y 为 100、662、709.5，最上方是 o001。o001 和 o004 的 OBB 长轴方向约为 51.1630° 与 137.1541°。差值与补角取小，85.99108984° 保留两位小数为 85.99°。只需一行一列。

| 角色 | 类别 | 属性筛选 | 算子 | 程序定位 | 复核期望 |
|---|---|---|---|---|---|
| target | truck | `{}` | topmost | o001 | o001 |
| R1 | overpass | `{}` | unique | o004 | o004 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0001_dior-spatial-C29/steps.json) | 选择算子与板 | — | 1237 / 161 | 27.0 秒 | metric |
| [第 2 轮](run/samples/0001_dior-spatial-C29/steps.json) | 制定 Gate | — | 3430 / 76 | 12.1 秒 | metric 1 × 1 |
| [第 3 轮](run/samples/0001_dior-spatial-C29/steps.json) | 模型回答 | — | 6443 / 299 | 39.7 秒 | `85.99` degree |

**[实际展开的行列](run/samples/0001_dior-spatial-C29/prepared.json)**

- metric · single_reference · axis_angle_difference，行 o001，列 o004

### metric / axis_angle_difference (degree)

| 主体 / 参照 | o004 |
|---|---|
| o001 | 85.99108983965431 |

<details>
<summary>模型原始解释、Gate 表达式、修订与校验记录</summary>

[逐轮输入输出](run/samples/0001_dior-spatial-C29/steps.json) · [计划与子图](run/samples/0001_dior-spatial-C29/prepared.json) · [答案与反馈](run/samples/0001_dior-spatial-C29/answer.json) · [配置](run/samples/0001_dior-spatial-C29/config.json)

**模型解释原文**

The topmost truck is o001 (center y=100, the smallest y among all trucks). The overpass is o004. The undirected angle between their OBB long axes is given by the axis_angle_difference edge as 85.99108983965431°, which rounds to 85.99°.


```json
{
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "axis_angle_difference"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "revision": null,
  "warnings": []
}
```

</details>

<a id="q0014v"></a>

## q0014v · 与立交桥夹角最小的车辆

**原题**　图中所有的车中，哪一辆与立交桥的旋转框长轴无向夹角最小？

**英文译文**　Among all vehicles in the image, which one has the smallest undirected angle between its OBB long axis and that of the overpass?

| 原图 | 实际 Gate | 几何与提交复核 |
|---|---|---|
| <a href="images/18655.jpg"><img alt="q0014v 原图" src="images/18655.jpg" width="308"></a> | <a href="views/q0014v_gate.svg"><img alt="q0014v 实际 Gate" src="views/q0014v_gate.svg" width="308"></a> | <a href="views/q0014v.svg"><img alt="q0014v 几何与提交复核" src="views/q0014v.svg" width="308"></a> |

- **[参考答案](references/dior-spatial-C29-min-angle.json)**　o003，水平框 `[640.0, 645.0, 746.0, 774.0]`
- **[模型提交](run/samples/0002_dior-spatial-C29-min-angle/steps.json)**　`["o003"]`，参照 o004
- **[实际结果](run/samples/0002_dior-spatial-C29-min-angle/answer.json)**　`answered`。主体使用 all，同图三辆车的夹角均保留，最终由模型比较并选择 o003。

**报告复核**　三辆车到 o004 的无向夹角依次为 85.99108984°、86.10384289°、85.92824964°。比较未舍入的值，o003 最小。此题必须保留全部三辆车，前一题定位出的 o001 并非本题答案。

| 角色 | 类别 | 属性筛选 | 算子 | 程序定位 | 复核期望 |
|---|---|---|---|---|---|
| target | vehicle | `{}` | all | o001、o002、o003 | o001、o002、o003 |
| R1 | overpass | `{}` | unique | o004 | o004 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0002_dior-spatial-C29-min-angle/steps.json) | 选择算子与板 | — | 1219 / 148 | 18.6 秒 | metric |
| [第 2 轮](run/samples/0002_dior-spatial-C29-min-angle/steps.json) | 制定 Gate | — | 3394 / 76 | 10.7 秒 | metric 3 × 1 |
| [第 3 轮](run/samples/0002_dior-spatial-C29-min-angle/steps.json) | 模型回答 | — | 6482 / 430 | 55.0 秒 | `["o003"]`，参照 o004 |

**[实际展开的行列](run/samples/0002_dior-spatial-C29-min-angle/prepared.json)**

- metric · single_reference · axis_angle_difference，行 o001、o002、o003，列 o004

### metric / axis_angle_difference (degree)

| 主体 / 参照 | o004 |
|---|---|
| o001 | 85.99108983965431 |
| o002 | 86.1038428858711 |
| o003 | 85.9282496443441 |

<details>
<summary>模型原始解释、Gate 表达式、修订与校验记录</summary>

[逐轮输入输出](run/samples/0002_dior-spatial-C29-min-angle/steps.json) · [计划与子图](run/samples/0002_dior-spatial-C29-min-angle/prepared.json) · [答案与反馈](run/samples/0002_dior-spatial-C29-min-angle/answer.json) · [配置](run/samples/0002_dior-spatial-C29-min-angle/config.json)

**模型解释原文**

图中有三辆车（o001、o002、o003），参照物为立交桥（o004）。三辆车与立交桥旋转框长轴的无向夹角分别为：o001=85.99°、o002=86.10°、o003=85.93°。其中o003的夹角最小（85.93°），因此答案为o003。


```json
{
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "axis_angle_difference"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "revision": null,
  "warnings": []
}
```

</details>

<a id="q0028"></a>

## q0028 · 三参照飞机定位

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 几何与提交复核 |
|---|---|
| <a href="images/19103.jpg"><img alt="q0028 原图" src="images/19103.jpg" width="308"></a> | <a href="views/q0028.svg"><img alt="q0028 几何与提交复核" src="views/q0028.svg" width="308"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　o003，水平框 `[363.0, 288.0, 519.0, 429.0]`
- **[模型提交](run/samples/0003_dior-difficult-SC-M01/steps.json)**　未提交有效答案
- **[实际结果](run/samples/0003_dior-difficult-SC-M01/answer.json)**　`invalid_gates`。第一轮三个参照和五个候选均正确。第二轮输出无法按首轮格式读取，未生成子图，未调用最终模型。

**错误原因概述**　下游第二轮的程序已通过节点算子定位最右飞机 o008。模型在 Gate JSON 前输出了英文分析，还给出与原图不符的距离估算。初始解析器要求整段响应为 JSON 或单一代码块，因此在首字符处拒绝。尾部提案使用 target 和三个角色，未实际执行，本轮不能据此算作保留 15 条距离或答题命中。下方的格式修复复测单列。

**报告复核**　飞机 HBB 中心 x 最小值 129 对应 o001，最大值 649.5 对应 o008，y 最小值 131 对应 o005。排除参照后还有五架飞机。按该列顺序，只有 o003 的 312.0064、335.2290、262.0234 px 满足 425、400、425 px 上限。o002 到最右飞机为 459.5392 px，超过第二项上限。

| 角色 | 类别 | 属性筛选 | 算子 | 程序定位 | 复核期望 |
|---|---|---|---|---|---|
| target | airplane | `{}` | exclude | o002、o003、o004、o006、o007 | o002、o003、o004、o006、o007 |
| R1 | airplane | `{}` | leftmost | o001 | o001 |
| R2 | airplane | `{}` | rightmost | o008 | o008 |
| R3 | airplane | `{}` | topmost | o005 | o005 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0003_dior-difficult-SC-M01/steps.json) | 选择算子与板 | — | 1277 / 339 | 42.9 秒 | metric |
| [第 2 轮](run/samples/0003_dior-difficult-SC-M01/steps.json) | 制定 Gate | — | 4283 / 417 | 55.5 秒 | invalid_gates |

**[实际展开的行列](run/samples/0003_dior-difficult-SC-M01/prepared.json)**


未执行。

<details>
<summary>模型原始解释、Gate 表达式、修订与校验记录</summary>

[逐轮输入输出](run/samples/0003_dior-difficult-SC-M01/steps.json) · [计划与子图](run/samples/0003_dior-difficult-SC-M01/prepared.json) · [答案与反馈](run/samples/0003_dior-difficult-SC-M01/answer.json) · [配置](run/samples/0003_dior-difficult-SC-M01/config.json)


```json
{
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

<a id="q0087"></a>

## q0087 · 上方区域包含与下方区域测距

**原题**　Among the vehicles completely inside the upper service area, which has the shortest center distance to the lower service area?

**中文译文**　在完全位于上方服务区内的车辆中，哪一辆到下方服务区的中心距离最短？

| 原图 | 实际 Gate | 几何与提交复核 |
|---|---|---|
| <a href="images/18404.jpg"><img alt="q0087 原图" src="images/18404.jpg" width="308"></a> | <a href="views/q0087_gate.svg"><img alt="q0087 实际 Gate" src="views/q0087_gate.svg" width="308"></a> | <a href="views/q0087.svg"><img alt="q0087 几何与提交复核" src="views/q0087.svg" width="308"></a> |

- **[参考答案](references/dior-spatial-SR29.json)**　o002，水平框 `[522.0, 278.0, 536.0, 290.0]`
- **[模型提交](run/samples/0004_dior-spatial-SR29/steps.json)**　`["o002"]`，参照 o004、o005
- **[实际结果](run/samples/0004_dior-spatial-SR29/answer.json)**　`answered`。两块板分别选中 o004 与 o005，共用三辆候选车。模型先排除 o003，再比较两辆合格车辆到 o005 的距离，选出 o002。

**报告复核**　上方服务区 o004 的 y 为 263.5，下方 o005 的 y 为 579。三辆车的掩码面积依次为 233、112、218 px²，与 o004 的交集为 233、112、0 px²。前两辆完全包含，第三辆排除。它们到 o005 的 HBB 中心距离为 317.891884、301.968955、82.469691 px，合格车辆中 o002 最近。6 项必要测量包括 3 条交集边、3 条距离边。原图还记录 2 条成立的 mask_inside 标签，完整投影应保留 8 条原始边。

| 角色 | 类别 | 属性筛选 | 算子 | 程序定位 | 复核期望 |
|---|---|---|---|---|---|
| target | vehicle | `{}` | all | o001、o002、o003 | o001、o002、o003 |
| R1 | service_area | `{}` | topmost | o004 | o004 |
| R2 | service_area | `{}` | bottommost | o005 | o005 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0004_dior-spatial-SR29/steps.json) | 选择算子与板 | — | 1222 / 234 | 29.4 秒 | topology、metric |
| [第 2 轮](run/samples/0004_dior-spatial-SR29/steps.json) | 制定 Gate | — | 4298 / 64 | 9.6 秒 | topology 3 × 1、metric 3 × 1 |
| [第 3 轮](run/samples/0004_dior-spatial-SR29/steps.json) | 模型回答 | — | 7226 / 506 | 65.6 秒 | `["o002"]`，参照 o004、o005 |

**[实际展开的行列](run/samples/0004_dior-spatial-SR29/prepared.json)**

- topology · single_reference · mask_inside，行 o001、o002、o003，列 o004
- metric · single_reference · dist_center_px，行 o001、o002、o003，列 o005

### topology / mask_inside

| 主体 / 参照 | o004 |
|---|---|
| o001 | mask_inside |
| o002 | mask_inside |
| o003 | 未记录标签 |

### topology / intersection_area_px2 (pixel^2)

| 主体 / 参照 | o004 |
|---|---|
| o001 | 233 |
| o002 | 112 |
| o003 | 0 |

### metric / dist_center_px (pixel)

| 主体 / 参照 | o005 |
|---|---|
| o001 | 317.891884 |
| o002 | 301.968955 |
| o003 | 82.469691 |

<details>
<summary>模型原始解释、Gate 表达式、修订与校验记录</summary>

[逐轮输入输出](run/samples/0004_dior-spatial-SR29/steps.json) · [计划与子图](run/samples/0004_dior-spatial-SR29/prepared.json) · [答案与反馈](run/samples/0004_dior-spatial-SR29/answer.json) · [配置](run/samples/0004_dior-spatial-SR29/config.json)

**模型解释原文**

Upper service area is o004 (center y=263.5), lower service area is o005 (center y=579.0). Vehicles completely inside o004 are o001 (mask_inside) and o002 (mask_inside). o003 has intersection_area_px2=0 with o004, so it is not inside. Comparing distances to o005: o001 is 317.89 px, o002 is 301.97 px. o002 has the shortest center distance to the lower service area.


```json
{
  "gate_expressions": [
    {
      "board": "topology",
      "layers": [
        "mask_inside"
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
  "revision": null,
  "warnings": []
}
```

</details>

<a id="format-check"></a>

## q0028 · 格式修复复测（同题单列）

**运行完成情况**　单题复测首次加载收到终止信号（退出码 143），未产生回答。确认显存释放后重新启动。见[首次加载日志](q0028/inference.log)。固定图、原题、模型配置和提示词与首轮一致。仅放宽 Gate 阶段的响应包装，允许普通文字后紧跟唯一末尾 JSON 代码块。前缀不参与投影或回答。

**证据复核结论**　复测通过 1/1。第二轮仍有说明前缀，程序记录 gate_prose_before_json_fence，读取唯一的末尾 JSON 后校验角色与集合。Gate 展开为 5 行 × 3 列，命中 15/15 项必要测量。最终请求不含前缀估算，模型按原始距离排除 o002，唯一提交 o003，解释与答案一致。

<details>
<summary>复测配置与原始记录</summary>

[输入](q0028/inputs2.jsonl) · [启动命令与哈希](q0028/launch2.json) · [日志](q0028/inference2.log) · [配置](q0028/profile.yaml) · [加载](q0028/run2/runtime/runtime.json) · [执行汇总](q0028/run2/summary.json) · [原始答案](q0028/run2/answers.jsonl) · [评分](q0028/review.json) · [复测运行时源码](q0028/followup_sources.zip)

</details>

<a id="q0028_retest"></a>

### q0028_retest · 三参照飞机定位

**原题**　Use the leftmost, rightmost and topmost airplanes as references. Which other airplane is at most 425 pixels from the first, 400 pixels from the second and 425 pixels from the third? Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　依次以最左侧、最右侧和最上方的飞机为参照。其余飞机中，哪个到三个参照的距离分别不超过 425、400、425 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Gate | 几何与提交复核 |
|---|---|---|
| <a href="images/19103.jpg"><img alt="q0028_retest 原图" src="images/19103.jpg" width="308"></a> | <a href="views/q0028_retest_gate.svg"><img alt="q0028_retest 实际 Gate" src="views/q0028_retest_gate.svg" width="308"></a> | <a href="views/q0028_retest.svg"><img alt="q0028_retest 几何与提交复核" src="views/q0028_retest.svg" width="308"></a> |

- **[参考答案](references/dior-difficult-SC-M01.json)**　o003，水平框 `[363.0, 288.0, 519.0, 429.0]`
- **[模型提交](q0028/run2/steps.json)**　`["o003"]`，参照 o001、o008、o005
- **[实际结果](q0028/run2/answer.json)**　`answered`。复测通过 1/1。第二轮仍有说明前缀，程序记录 gate_prose_before_json_fence，读取唯一的末尾 JSON 后校验角色与集合。Gate 展开为 5 行 × 3 列，命中 15/15 项必要测量。最终请求不含前缀估算，模型按原始距离排除 o002，唯一提交 o003，解释与答案一致。

**报告复核**　飞机 HBB 中心 x 最小值 129 对应 o001，最大值 649.5 对应 o008，y 最小值 131 对应 o005。排除参照后还有五架飞机。按该列顺序，只有 o003 的 312.0064、335.2290、262.0234 px 满足 425、400、425 px 上限。o002 到最右飞机为 459.5392 px，超过第二项上限。

| 角色 | 类别 | 属性筛选 | 算子 | 程序定位 | 复核期望 |
|---|---|---|---|---|---|
| target | airplane | `{}` | exclude | o002、o003、o004、o006、o007 | o002、o003、o004、o006、o007 |
| R1 | airplane | `{}` | leftmost | o001 | o001 |
| R2 | airplane | `{}` | rightmost | o008 | o008 |
| R3 | airplane | `{}` | topmost | o005 | o005 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](q0028/run2/steps.json) | 选择算子与板 | — | 1277 / 339 | 69.5 秒 | metric |
| [第 2 轮](q0028/run2/steps.json) | 制定 Gate | — | 4283 / 417 | 75.9 秒 | metric 5 × 3 |
| [第 3 轮](q0028/run2/steps.json) | 模型回答 | — | 6411 / 548 | 81.2 秒 | `["o003"]`，参照 o001、o008、o005 |

**[实际展开的行列](q0028/run2/prepared.json)**

- metric · multi_reference · dist_center_px，行 o002、o003、o004、o006、o007，列 o001、o008、o005

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o008 | o005 |
|---|---|---|---|
| o002 | 157.77278 | 459.539171 | 354.11933 |
| o003 | 312.00641 | 335.229026 | 262.023377 |
| o004 | 475.151555 | 276.27251 | 219.989204 |
| o006 | 246.5 | 455.081586 | 599.554001 |
| o007 | 382.936679 | 230.262893 | 502.38755 |

<details>
<summary>模型原始解释、Gate 表达式、修订与校验记录</summary>

[逐轮输入输出](q0028/run2/steps.json) · [计划与子图](q0028/run2/prepared.json) · [答案与反馈](q0028/run2/answer.json) · [配置](q0028/run2/config.json)

**模型解释原文**

Leftmost airplane is o001 (center x=129), rightmost is o008 (center x=649.5), topmost is o005 (center y=131). Checking each candidate against all three thresholds (≤425 from o001, ≤400 from o008, ≤425 from o005): o002 fails (459.54&gt;400 from o008); o003 passes all (312.01, 335.23, 262.02); o004 fails (475.15&gt;425 from o001); o006 fails (455.08&gt;400 from o008, 599.55&gt;425 from o005); o007 fails (502.39&gt;425 from o005). Only o003 satisfies all three conditions. Its HBB is [363,288,519,429].


```json
{
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "multi_reference",
      "rows": "target",
      "columns": [
        "R1",
        "R2",
        "R3"
      ]
    }
  ],
  "revision": null,
  "warnings": [],
  "transport_warning": "gate_prose_before_json_fence"
}
```

</details>
