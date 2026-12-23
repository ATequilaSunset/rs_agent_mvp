# DIOR Spatial · Graph-Board 下游五题测试

**运行完成情况**　处理 5/5 题，3 题进入答题，1 题通过程序校验。共 9 次 Qwen4 真实调用。

**证据复核结论**　模型提交的答案值命中 3/5，结合程序校验和原始证据后，完整通过 **1/5**。仅统计本轮五题，题库参考答案均待人工复核。

q0019 的对象、类别和证据均正确。q0004 和 q0015 的答案值正确，分别因属性引用路径和数值答案结构未获程序接收。q0008、q0026 在规划时停止。本轮有三题只读节点，两题在生成有效 Gate 前停止，因此没有可用于评价关系筛选质量的已执行 Board。

## 分类索引与逐题耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 复核 |
|---|---|---:|---:|---:|---:|---:|---|
| [q0004 · C21](#q0004) | 船头朝向 | 11.853 | — | 26.953 | 38.849 | 336 → 0 | 命中，证据路径错误 |
| [q0008 · SR37](#q0008) | 按停靠数量选码头 | 8.448 | 37.962 | — | 46.500 | 3035 → — | 参照歧义，未作答 |
| [q0015 · C26](#q0015) | 飞机长轴极值 | 4.215 | — | 50.898 | 55.164 | 1918 → 0 | 命中，数值协议失败 |
| [q0019 · SR32](#q0019) | 按位置判断类别 | 10.144 | — | 21.187 | 31.410 | 47 → 0 | 通过 |
| [q0026 · C2-03](#q0026) | 平移后统计邻近储罐 | 12.111 | — | — | 12.123 | 105 → — | 计划被拒，未作答 |

累计 184.047 秒，平均 36.809 秒。每题总计包括图准备、模型调用、算子、校验与逐题写盘。模型加载和释放、批次汇总、报告复核另计。阶段列仅计对应模型调用，横线表示未调用。详见[耗时 CSV](timings.csv)。

**读表说明**　答案值只核对提交字段，不从解释中补填答案。定位和类别用 ID 对应的水平框或类别核对，数值按题目精度核对，计数同时复查具体对象。程序校验通过且答案与证据均符合题意才计为完整通过。逐轮表按实际调用排序，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。中图按原图节点顺序绘制 Board，行是主体，列是参照。绿色为实际开启，蓝灰为自身，浅灰为关闭。SKIPPED 表示仅用节点，NOT EXECUTED 表示未通过规划，均未读取关系单元格。q0008 橙色虚线标出提案涉及的 5 个码头与 15 艘候选船，未实际开启。图中 water 代表水面节点 r_water001。右图为独立复核，绿色标出参考目标。原图、复核图与参考答案均未提供给模型。q0026 橙点为移动前位置，虚线为平移方向。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的 graphs/inputs.jsonl 按题库序号抽取。按样本 ID 排除本目录此前批次，根据题型选取五题。核对原题、整行 SHA-256 和运行源码哈希。固定图输入，未调用上游或回放历史输出。沿用 spatial_v2 和 spatial_answers_v2。对实际投影逐项检查完整节点、元数据和原始关系字典。

采用 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考。上下文上限 40,960，选板和 Gate 各 1,024，回答 2,048。规划调用中有 6/6 次启用 XGrammar，最终回答按原协议生成。
run1 完成前三题后，刚开始 q0019 时进程终止（退出码 143，原因未确认），未留下该题的模型输出。run2 仅续跑 q0019、q0026。两次运行的源码和配置哈希一致，计时与调用统计仅纳入五条完成写盘的记录，排除中断片段。日志提示部分算子采用 PyTorch 参考实现，耗时仅代表本次环境。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [续跑输入](inputs2.jsonl) · [复核标准](review_criteria.json) · [复核明细](review.json)

**run1**　后端加载 312.457 秒。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [运行汇总](run1/summary.json) · [原始答案](run1/answers.jsonl)

**run2**　后端加载 256.912 秒。[原始计时](run2_time.jsonl) · [日志](run2.log) · [源码哈希](run2_launch.json) · [设备](run2/runtime/runtime.json) · [运行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

</details>

<a id="q0004"></a>

## q0004 · 船头朝向

**原题**　Which ship has its bow pointing approximately toward the right of the image?

**中文译文**　哪艘船的船头大致朝向图像右侧？

| 原图 | Board 已跳过 | 独立复核 |
|---|---|---|
| <a href="images/12169.jpg"><img alt="原图" src="images/12169.jpg" width="316"></a> | <a href="views/q0004_gate.svg"><img alt="Board 已跳过" src="views/q0004_gate.svg" width="316"></a> | <a href="views/q0004_review.svg"><img alt="独立复核" src="views/q0004_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C21.json)**　o004，水平框 [314, 303, 527, 378]
- **[模型提交](run1/samples/0001_dior-spatial-C21/steps.json)**　["o004"]
- **[实际结果](run1/samples/0001_dior-spatial-C21/answer.json)**　`needs_evidence`。模型仅使用节点属性，选中了与参考框一致的 o004，证据校验未通过。

**错误原因概述**　下游答题时把四艘船的朝向证据均写成节点根路径 heading。校验器从节点根逐级查找，实际路径为 attributes.heading，因而拒收了正确 ID。图中四个朝向均有值。

**报告复核**　四艘船均有 heading，前三艘为 left，o004 为 right。长轴本身没有首尾方向。

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0001_dior-spatial-C21/steps.json) | 选板和定位计划 | — | xgrammar | 1267 / 27 | 11.853 | selected |
| [第 2 轮](run1/samples/0001_dior-spatial-C21/steps.json) | 提交答案 | — | — | 7786 / 190 | 26.953 | needs_evidence |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0001_dior-spatial-C21/steps.json) · [定位与投影](run1/samples/0001_dior-spatial-C21/prepared.json) · [原始答案](run1/samples/0001_dior-spatial-C21/answer.json) · [运行配置](run1/samples/0001_dior-spatial-C21/config.json)

**模型说明原文**　Among the four ships (o001, o002, o003, o004), only o004 has its heading attribute annotated as &#x27;right&#x27;, meaning its bow points approximately toward the right of the image. The other three ships all have heading &#x27;left&#x27;.


```json
{
  "semantic_plan": {
    "target": {
      "category": "ship",
      "description": "全部船",
      "operators": [
        {
          "op": "all"
        }
      ]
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
[
  {
    "stage": "spatial_evidence",
    "code": "attribute_missing",
    "message": "图中缺少模型引用的实体属性。"
  }
]
```

</details>

<a id="q0008"></a>

## q0008 · 按停靠数量选码头

**原题**　Which dock has the most berthed ships? Use actual berth assignments and count each ship at only one dock.

**中文译文**　哪个码头停靠的船最多？按实际停靠关系统计，每艘船只计入一个码头。

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/14431.jpg"><img alt="原图" src="images/14431.jpg" width="316"></a> | <a href="views/q0008_gate.svg"><img alt="Board 未执行" src="views/q0008_gate.svg" width="316"></a> | <a href="views/q0008_review.svg"><img alt="独立复核" src="views/q0008_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-SR37.json)**　o004，水平框 [98, 632, 784, 763]
- **[模型提交](run1/samples/0002_dior-spatial-SR37/steps.json)**　未提交可解析的答案字段
- **[实际结果](run1/samples/0002_dior-spatial-SR37/answer.json)**　`needs_evidence`。Gate 提案被拒，未进入答题。图中 5 个码头均已列为候选。

**错误原因概述**　下游首轮选了度量板。Gate 将码头类别改为 harbor 后，把 15 艘船放在同一参照 R1 并使用 unique，无法解析为唯一对象，未生成子图。模型提出用中心距离推断实际停靠，这也不符合题意。固定图另缺少停靠观测，即使消除参照歧义也不足以完成本题。

**报告复核**　[题库停靠归属草稿](references/berth_source.json)将 15 艘船各分配一次。o001 至 o005 的船数依次为 1、3、1、6、4。固定图未包含 berthed_at 观测，距离和重叠都不能证明归属。该草稿仅供复核，未发给模型。

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 状态 |
|---|---|---|---|
| target | all | o001、o002、o003、o004、o005 | 完成 |
| R1 | unique | o006、o007、o008、o009、o010、o011、o012、o013、o014、o015、o016、o017、o018、o019、o020 | ambiguous_selection |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0002_dior-spatial-SR37/steps.json) | 选板和定位计划 | — | xgrammar | 1274 / 60 | 8.448 | selected |
| [第 2 轮](run1/samples/0002_dior-spatial-SR37/steps.json) | 制定 Gate | — | xgrammar | 10510 / 265 | 37.962 | needs_evidence |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0002_dior-spatial-SR37/steps.json) · [定位与投影](run1/samples/0002_dior-spatial-SR37/prepared.json) · [原始答案](run1/samples/0002_dior-spatial-SR37/answer.json) · [运行配置](run1/samples/0002_dior-spatial-SR37/config.json)


```json
{
  "semantic_plan": {
    "target": {
      "category": "dock",
      "description": "全部码头",
      "operators": [
        {
          "op": "all"
        }
      ]
    },
    "references": [],
    "relations": [
      {
        "board": "metric",
        "subject": "target",
        "reference": "target",
        "description": "每个码头与停泊于其内的船只数量比较，取停泊数最多的码头"
      }
    ]
  },
  "selected_boards": [
    "metric"
  ],
  "revision": {
    "reason": "The original plan used 'dock' category which doesn't exist; the correct category is 'harbor'. The question asks to count ships berthed at each dock (harbor) and find the one with the most. This requires a containment/assignment relationship (which ships are inside which harbor), not a metric distance. However, since only the metric board is available and the question is about counting berthed ships per dock, we need to determine which ships are inside each harbor. The metric board with dist_center_px can help determine containment by checking if ship centers fall within harbor bounds. We need all harbors as targets and all ships as references to compute distances, then the answer phase determines containment and counts.",
    "plan": {
      "target": {
        "category": "harbor",
        "description": "All docks/harbors",
        "operators": [
          {
            "op": "all"
          }
        ]
      },
      "references": [
        {
          "role_id": "R1",
          "category": "ship",
          "description": "All ships",
          "operators": [
            {
              "op": "unique"
            }
          ]
        }
      ],
      "relations": [
        {
          "board": "metric",
          "subject": "target",
          "reference": "R1",
          "description": "Distance from each harbor center to each ship center to determine berth assignments and count ships per dock"
        }
      ]
    }
  },
  "gate_expressions": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "multi_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "error": {
    "stage": "board_gating",
    "reason": "{\"R1\":\"ambiguous_selection\"}"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "needs_evidence",
    "message": "{\"R1\":\"ambiguous_selection\"}",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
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
- **[模型提交](run1/samples/0003_dior-spatial-C26/steps.json)**　114.18
- **[实际结果](run1/samples/0003_dior-spatial-C26/answer.json)**　`invalid_response`。模型比较了五架飞机，提交 114.18，单位为 pixel。答案数值命中，未通过协议校验。

**错误原因概述**　下游已找到最长的 o003 并正确保留两位小数，但 number 回答缺少必填的 calculation，程序在答案结构校验时拒收。当前允许的像素数值运算只覆盖中心距离，未定义直接读取或求最大 OBB 长轴长度的运算。

**报告复核**　依次比较五架飞机的 OBB 长轴（像素）为 o001 90.0000、o002 83.9345、o003 114.1797、o004 95.7549、o005 101.0050。最长为 o003，四舍五入至两位小数得到 114.18 px。

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/samples/0003_dior-spatial-C26/steps.json) | 选板和定位计划 | — | xgrammar | 1274 / 28 | 4.215 | selected |
| [第 2 轮](run1/samples/0003_dior-spatial-C26/steps.json) | 提交答案 | — | — | 13232 / 369 | 50.898 | invalid_response |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/samples/0003_dior-spatial-C26/steps.json) · [定位与投影](run1/samples/0003_dior-spatial-C26/prepared.json) · [原始答案](run1/samples/0003_dior-spatial-C26/answer.json) · [运行配置](run1/samples/0003_dior-spatial-C26/config.json)

**模型说明原文**　There are 5 airplanes (o001–o005). Their axis_length_px values are 90.0, 83.93, 114.18, 95.75, and 101.00 respectively. The longest is o003 with axis_length_px = 114.17968295629481, rounded to 114.18.


```json
{
  "semantic_plan": {
    "target": {
      "category": "airplane",
      "description": "全部飞机",
      "operators": [
        {
          "op": "all"
        }
      ]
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
[
  {
    "stage": "spatial_evidence",
    "code": "invalid_final_JSON",
    "message": "模型输出未通过答案协议校验。",
    "details": {
      "error": "Expected answer_type/answer/evidence/reason, optional reference_ids/relation"
    }
  }
]
```

</details>

<a id="q0019"></a>

## q0019 · 按位置判断类别

**原题**　Is the upper object a bridge or a dam?

**中文译文**　上方的物体是桥梁还是大坝？

| 原图 | Board 已跳过 | 独立复核 |
|---|---|---|
| <a href="images/06967.jpg"><img alt="原图" src="images/06967.jpg" width="316"></a> | <a href="views/q0019_gate.svg"><img alt="Board 已跳过" src="views/q0019_gate.svg" width="316"></a> | <a href="views/q0019_review.svg"><img alt="独立复核" src="views/q0019_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-SR32.json)**　桥梁（bridge，o002）
- **[模型提交](run2/samples/0001_dior-spatial-SR32/steps.json)**　["o002"]
- **[实际结果](run2/samples/0001_dior-spatial-SR32/answer.json)**　`answered`。模型直接读取桥梁和大坝的类别、中心位置，提交 o002，证据及类别均符合题意。

**报告复核**　只比较桥梁和大坝。o002 的 HBB 中心 y 为 343，o001 的 y 为 470。图像坐标向下增大，上方的是桥梁。水面不在选项内。

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-spatial-SR32/steps.json) | 选板和定位计划 | — | xgrammar | 1263 / 28 | 10.144 | selected |
| [第 2 轮](run2/samples/0001_dior-spatial-SR32/steps.json) | 提交答案 | — | — | 5036 / 178 | 21.187 | answered |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0001_dior-spatial-SR32/steps.json) · [定位与投影](run2/samples/0001_dior-spatial-SR32/prepared.json) · [原始答案](run2/samples/0001_dior-spatial-SR32/answer.json) · [运行配置](run2/samples/0001_dior-spatial-SR32/config.json)

**模型说明原文**　Comparing the center y-coordinates of the two objects, o002 (center y=343.0) is positioned above o001 (center y=470.0). The object o002 is categorized as a bridge.


```json
{
  "semantic_plan": {
    "target": {
      "category": "object",
      "description": "上方物体",
      "operators": [
        {
          "op": "topmost"
        }
      ]
    },
    "references": [],
    "relations": []
  },
  "selected_boards": [],
  "bindings": {},
  "gates": []
}
```

</details>

<a id="q0026"></a>

## q0026 · 平移后统计邻近储罐

**原题**　Move only the rightmost storage tank 150 pixels to the left. After the move, how many tanks have at least one other tank within 225 pixels (inclusive)? Use horizontal bounding box centers for position and Euclidean distance. Count each qualifying tank once, including the moved tank if it qualifies.

**中文译文**　仅把最右侧的储罐向左平移 150 像素。平移后，有多少个储罐到至少一个其他储罐的距离不超过 225 像素？位置及欧氏距离均按水平框中心计算。符合条件的移动储罐也计入，每个储罐只计一次。

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/18935.jpg"><img alt="原图" src="images/18935.jpg" width="316"></a> | <a href="views/q0026_gate.svg"><img alt="Board 未执行" src="views/q0026_gate.svg" width="316"></a> | <a href="views/q0026_review.svg"><img alt="独立复核" src="views/q0026_review.svg" width="316"></a> |

- **[参考答案](references/dior-difficult-C2-03.json)**　4 个储罐（o002、o003、o005、o006）
- **[模型提交](run2/samples/0002_dior-difficult-C2-03/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0002_dior-difficult-C2-03/answer.json)**　`invalid_semantic_plan`。模型选择度量板，首轮计划未通过。没有生成有效矩阵和计数答案。

**错误原因概述**　首轮语义计划将最右侧储罐声明为 R1，但唯一的关系是 target 与 target 配对，未使用 R1。校验器要求每个参照都参与关系，因而在选板阶段拒绝计划。被平移的对象与最终比较的对象集合承担不同角色。模型未进入 Gate 或答题，也未实际计算移动后的距离。

**报告复核**　按题意只把 o006 的 HBB 中心从 [723.0, 611.5] 移到 [573.0, 611.5]。逐对复核 15 组中心欧氏距离，满足 ≤ 225 px 的有 o002 与 o003（153.76 px）、o005 与 o006（152.87 px）。端点去重后共有 4 个。原图中的距离仅描述移动前的状态。

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-difficult-C2-03/steps.json) | 选板和定位计划 | — | xgrammar | 1316 / 97 | 12.111 | invalid_semantic_plan |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0002_dior-difficult-C2-03/steps.json) · [定位与投影](run2/samples/0002_dior-difficult-C2-03/prepared.json) · [原始答案](run2/samples/0002_dior-difficult-C2-03/answer.json) · [运行配置](run2/samples/0002_dior-difficult-C2-03/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "Every reference must participate in a relation"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "invalid_semantic_plan",
    "message": "Every reference must participate in a relation",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>
