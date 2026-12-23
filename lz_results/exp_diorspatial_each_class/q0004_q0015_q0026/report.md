# DIOR Spatial · Graph-Board 下游节点工具三题复测

**运行完成情况**　处理 3/3 题，3 题进入答题，3 题通过程序校验。共 7 次 Qwen4 真实调用。

**证据复核结论**　模型提交的答案值命中 3/3，结合工具结果、程序校验和原始证据后，完整通过 **3/3**。仅统计本轮三题，题库参考答案均待人工复核。

本轮实际调用 read 两次、edit 一次。程序重新计算了三次工具结果。q0004 的属性路径由模型直接正确提交，未走短路径补全分支。q0026 的平移只出现在临时视图，复核确认完整 E、图元数据和保留的原始关系字典与输入一致。

## 分类索引与逐题耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 复核 |
|---|---|---:|---:|---:|---:|---:|---|
| [q0004 · C21](#q0004) | 船头朝向 | 10.490 | — | 27.612 | 38.160 | 336 → 0 | 通过 |
| [q0015 · C26](#q0015) | 飞机长轴极值 | 3.501 | — | 34.663 | 38.219 | 1918 → 0 | 通过 |
| [q0026 · C2-03](#q0026) | 平移后统计邻近储罐 | 13.183 | 7.069 | 52.529 | 72.894 | 105 → 30 | 通过 |

累计 149.273 秒，平均 49.758 秒。每题总计包括图准备、模型调用、算子、校验与逐题写盘。模型加载和释放、批次汇总、报告复核另计。阶段列仅计对应模型调用，横线表示未调用。详见[耗时 CSV](timings.csv)。

**读表说明**　答案值只核对提交字段，不从解释中补填答案。定位和类别用 ID 对应的水平框或类别核对，数值按题目精度核对，计数同时复查具体对象。程序校验通过且答案与证据均符合题意才计为完整通过。逐轮表按实际调用排序，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。中图按原图节点顺序绘制 Board，行是主体，列是参照。绿色为实际开启，蓝灰为自身，浅灰为关闭。SKIPPED 表示仅用节点，NOT EXECUTED 表示未通过规划，均未读取关系单元格。右图为独立复核，绿色标出参考目标。原图、复核图与参考答案均未提供给模型。q0026 橙点为移动前位置，虚线为平移方向。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的 graphs/inputs.jsonl 按题库序号抽取。定向复测 q0004、q0015 和 q0026。核对原题、整行 SHA-256 和运行源码哈希。固定图输入，未调用上游或回放历史输出。沿用 spatial_v2 和 spatial_answers_v2。对实际投影逐项检查完整节点、元数据和原始关系字典。

采用 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考。上下文上限 40,960，选板和 Gate 各 1,024，回答 2,048。规划调用中有 4/4 次启用 XGrammar，最终回答按原协议生成。
run1 完成 q0004、q0015 后在 q0026 执行中中断（退出码 143，原因未确认），未写出该题输出。run2 用同一份代码和配置仅运行 [q0026](inputs2.jsonl)。统计仅包含三份完整记录，未计入中断片段与重新加载。部分算子使用 PyTorch 参考实现，耗时仅代表本次环境。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [修改前代码](before_change.zip) · [复核标准](review_criteria.json) · [复核明细](review.json)

**run1**　后端加载 308.948 秒。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [运行汇总](run1/summary.json) · [原始答案](run1/answers.jsonl)

**run2**　后端加载 350.645 秒。[原始计时](run2_time.jsonl) · [日志](run2.log) · [源码哈希](run2_launch.json) · [设备](run2/runtime/runtime.json) · [运行汇总](run2/sample/summary.json) · [原始答案](run2/sample/answers.jsonl)

</details>

另附 [q0008 船与码头 IoU 核对](q0008_iou.md)。该题只做几何讨论，未计入这三题。

<a id="q0004"></a>

## q0004 · 船头朝向

**原题**　Which ship has its bow pointing approximately toward the right of the image?

**中文译文**　哪艘船的船头大致朝向图像右侧？

| 原图 | Board 已跳过 | 独立复核 |
|---|---|---|
| <a href="images/12169.jpg"><img alt="原图" src="images/12169.jpg" width="316"></a> | <a href="views/q0004_gate.svg"><img alt="Board 已跳过" src="views/q0004_gate.svg" width="316"></a> | <a href="views/q0004_review.svg"><img alt="独立复核" src="views/q0004_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C21.json)**　o004，水平框 [314, 303, 527, 378]
- **[模型提交](run1/samples/0001_dior-spatial-C21/steps.json)**　["o004"]
- **[实际结果](run1/samples/0001_dior-spatial-C21/answer.json)**　`answered`。模型通过 read 读取船头朝向，选中 o004。四条朝向证据均直接写出 attributes.heading，本轮未触发路径补全。

**报告复核**　四艘船均有 heading，前三艘为 left，o004 为 right。长轴本身没有首尾方向。

**模型工具调用**　`{"tool": "read", "category": "ship", "attribute": "attributes.heading", "mode": "values"}`

| 对象 | attributes.heading |
|---|---|
| o001 | left |
| o002 | left |
| o003 | left |
| o004 | right |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0001_dior-spatial-C21/steps.json) | 选板和定位计划 | — | xgrammar | 1480 / 19 | 10.490 | selected |
| [第 2 轮](run1/samples/0001_dior-spatial-C21/steps.json) | 提交答案 | — | — | 7889 / 195 | 27.612 | answered |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0001_dior-spatial-C21/steps.json) · [定位与投影](run1/samples/0001_dior-spatial-C21/prepared.json) · [原始答案](run1/samples/0001_dior-spatial-C21/answer.json) · [运行配置](run1/samples/0001_dior-spatial-C21/config.json)

**模型说明原文**　Among the four ships (o001–o004), only o004 has its heading annotated as &#x27;right&#x27;, meaning its bow points approximately toward the right of the image. The other three ships (o001, o002, o003) all have heading &#x27;left&#x27;.


```json
{
  "tool_call": {
    "tool": "read",
    "category": "ship",
    "attribute": "attributes.heading",
    "mode": "values"
  },
  "semantic_plan": {
    "target": {
      "category": "ship",
      "description": "全部同类候选",
      "operator": "all"
    },
    "references": [],
    "relations": []
  },
  "selected_boards": [],
  "bindings": {},
  "gates": []
}
```


```json
{
  "call": {
    "tool": "read",
    "category": "ship",
    "attribute": "attributes.heading",
    "mode": "values"
  },
  "recomputed": true
}
```

</details>

<a id="q0015"></a>

## q0015 · 飞机长轴极值

**原题**　What is the length of the longest airplane OBB long axis, in pixels? Round to two decimal places.

**中文译文**　图中所有飞机的旋转框（OBB）中，最长的长轴是多少像素？结果保留两位小数。

| 原图 | Board 已跳过 | 独立复核 |
|---|---|---|
| <a href="images/14511.jpg"><img alt="原图" src="images/14511.jpg" width="316"></a> | <a href="views/q0015_gate.svg"><img alt="Board 已跳过" src="views/q0015_gate.svg" width="316"></a> | <a href="views/q0015_review.svg"><img alt="独立复核" src="views/q0015_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C26.json)**　114.18 px
- **[模型提交](run1/samples/0002_dior-spatial-C26/steps.json)**　114.18
- **[实际结果](run1/samples/0002_dior-spatial-C26/answer.json)**　`answered`。模型读取 5 个候选的长轴，选取 o003 为唯一操作数，提交 axis_length_px 和 114.18 pixel。模型引用值保留到两位小数，校验器按图中原始精度核对最大值与舍入。

**报告复核**　依次比较五架飞机的 OBB 长轴（像素）为 o001 90.0000、o002 83.9345、o003 114.1797、o004 95.7549、o005 101.0050。最长为 o003，四舍五入至两位小数得到 114.18 px。

**模型工具调用**　`{"tool": "read", "category": "airplane", "attribute": "attributes.axis_length_px", "mode": "max"}`

| 对象 | attributes.axis_length_px |
|---|---|
| o001 | 90.0 |
| o002 | 83.93449827097318 |
| o003 | 114.17968295629481 |
| o004 | 95.75489543621255 |
| o005 | 101.00495037373169 |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0002_dior-spatial-C26/steps.json) | 选板和定位计划 | — | xgrammar | 1487 / 22 | 3.501 | selected |
| [第 2 轮](run1/samples/0002_dior-spatial-C26/steps.json) | 提交答案 | — | — | 13471 / 242 | 34.663 | answered |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0002_dior-spatial-C26/steps.json) · [定位与投影](run1/samples/0002_dior-spatial-C26/prepared.json) · [原始答案](run1/samples/0002_dior-spatial-C26/answer.json) · [运行配置](run1/samples/0002_dior-spatial-C26/config.json)

**模型说明原文**　Among all five airplanes (o001–o005), o003 has the largest axis_length_px at 114.17968295629481, which rounds to 114.18 pixels.


```json
{
  "tool_call": {
    "tool": "read",
    "category": "airplane",
    "attribute": "attributes.axis_length_px",
    "mode": "max"
  },
  "semantic_plan": {
    "target": {
      "category": "airplane",
      "description": "全部同类候选",
      "operator": "all"
    },
    "references": [],
    "relations": []
  },
  "selected_boards": [],
  "bindings": {},
  "gates": []
}
```


```json
{
  "call": {
    "tool": "read",
    "category": "airplane",
    "attribute": "attributes.axis_length_px",
    "mode": "max"
  },
  "recomputed": true
}
```

</details>

<a id="q0026"></a>

## q0026 · 平移后统计邻近储罐

**原题**　Move only the rightmost storage tank 150 pixels to the left. After the move, how many tanks have at least one other tank within 225 pixels (inclusive)? Use horizontal bounding box centers for position and Euclidean distance. Count each qualifying tank once, including the moved tank if it qualifies.

**中文译文**　仅把最右侧的储罐向左平移 150 像素。平移后，有多少个储罐到至少一个其他储罐的距离不超过 225 像素？位置及欧氏距离均按水平框中心计算。符合条件的移动储罐也计入，每个储罐只计一次。

| 原图 | 实际 Board | 独立复核 |
|---|---|---|
| <a href="images/18935.jpg"><img alt="原图" src="images/18935.jpg" width="316"></a> | <a href="views/q0026_gate.svg"><img alt="实际 Board" src="views/q0026_gate.svg" width="316"></a> | <a href="views/q0026_review.svg"><img alt="独立复核" src="views/q0026_review.svg" width="316"></a> |

- **[参考答案](references/dior-difficult-C2-03.json)**　4 个储罐（o002、o003、o005、o006）
- **[模型提交](run2/sample/steps.json)**　["o002", "o003", "o005", "o006"]
- **[实际结果](run2/sample/answer.json)**　`answered`。模型调用 edit，将最右侧 o006 的 HBB 中心左移 150 px。度量 Board 覆盖全部 6 个储罐和 30 个非自身单元格。模型引用所有候选的原始中心，按临时视图的最近邻距离选择 o002、o003、o005 和 o006。程序核验并计为 4 个。

**报告复核**　按题意只把 o006 的 HBB 中心从 [723.0, 611.5] 移到 [573.0, 611.5]。逐对复核 15 组中心欧氏距离，满足 ≤ 225 px 的有 o002 与 o003（153.76 px）、o005 与 o006（152.87 px）。端点去重后共有 4 个。原图中的距离仅描述移动前的状态。

**模型工具调用**　`{"tool": "edit", "category": "storage_tank", "selector": "rightmost", "direction": "left", "pixels": 150, "radius_px": 225}`

**临时视图**　o006 从 [723.0, 611.5] 移至 [573.0, 611.5]。工具返回每行最近邻距离，阈值列由报告独立复核。

| 对象 | 平移后最近邻距离（px） | ≤ 225 px |
|---|---:|---|
| o001 | 309.0036 | 否 |
| o002 | 153.7596 | 是 |
| o003 | 153.7596 | 是 |
| o004 | 308.2146 | 否 |
| o005 | 152.8733 | 是 |
| o006 | 152.8733 | 是 |

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 状态 |
|---|---|---|---|
| target | all | o001、o002、o003、o004、o005、o006 | 完成 |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/sample/steps.json) | 选板和定位计划 | — | xgrammar | 1529 / 34 | 13.183 | selected |
| [第 2 轮](run2/sample/steps.json) | 制定 Gate | — | xgrammar | 2863 / 33 | 7.069 | planned |
| [第 3 轮](run2/sample/steps.json) | 提交答案 | — | — | 5605 / 405 | 52.529 | answered |

<details><summary>原图投影矩阵，仅用于审计移动前的观测</summary>

### metric / dist_center_px (pixel)

| 主体 / 参照 | o001 | o002 | o003 | o004 | o005 | o006 |
|---|---|---|---|---|---|---|
| o001 | 自身 | 332.545486 | 484.070759 | 309.003641 | 445.545172 | 702.8444 |
| o002 | 332.545486 | 自身 | 153.759553 | 456.58652 | 326.810343 | 450.676436 |
| o003 | 484.070759 | 153.759553 | 自身 | 560.209113 | 344.216502 | 349.968927 |
| o004 | 309.003641 | 456.58652 | 560.209113 | 自身 | 308.214617 | 609.380833 |
| o005 | 445.545172 | 326.810343 | 344.216502 | 308.214617 | 自身 | 301.446927 |
| o006 | 702.8444 | 450.676436 | 349.968927 | 609.380833 | 301.446927 | 自身 |

</details>


<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/sample/steps.json) · [定位与投影](run2/sample/prepared.json) · [原始答案](run2/sample/answer.json) · [运行配置](run2/sample/config.json)

**模型说明原文**　The rightmost tank is o006 (center x=723). After moving it 150 px left, its translated center is (573, 611.5). Using the tool-provided nearest_dist_center_px values: o001=309.0 (&gt;225, fails), o002=153.8 (≤225, qualifies), o003=153.8 (≤225, qualifies), o004=308.2 (&gt;225, fails), o005=152.9 (≤225, qualifies), o006=152.9 (≤225, qualifies). 4 tanks have at least one other tank within 225 pixels.


```json
{
  "tool_call": {
    "tool": "edit",
    "category": "storage_tank",
    "selector": "rightmost",
    "direction": "left",
    "pixels": 150,
    "radius_px": 225
  },
  "semantic_plan": {
    "target": {
      "category": "storage_tank",
      "description": "全部同类候选",
      "operator": "all"
    },
    "references": [],
    "relations": [
      {
        "board": "metric",
        "subject": "target",
        "reference": "target",
        "description": "平移后同类对象两两比较中心距离，含移动对象"
      }
    ]
  },
  "selected_boards": [
    "metric"
  ],
  "revision": null,
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "candidate_pair",
      "rows": "target",
      "columns": [
        "target"
      ]
    }
  ],
  "bindings": {},
  "gates": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "candidate_pair",
      "rows": [
        "o001",
        "o002",
        "o003",
        "o004",
        "o005",
        "o006"
      ],
      "columns": [
        "o001",
        "o002",
        "o003",
        "o004",
        "o005",
        "o006"
      ]
    }
  ],
  "warnings": []
}
```


```json
{
  "call": {
    "tool": "edit",
    "category": "storage_tank",
    "selector": "rightmost",
    "direction": "left",
    "pixels": 150,
    "radius_px": 225
  },
  "recomputed": true
}
```

</details>
