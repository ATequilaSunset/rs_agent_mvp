# Graph-Board · 组合定位与规划输出复测

**运行完成情况**　处理 2/2 题，2 题进入答题，2 题通过程序校验。记录 6 次 Qwen4 真实调用。

**证据复核结论**　答案命中 2/2，保留必要测量 7/7，复核对象定位、原始边和最终答案依据后通过 **2/2**。两题均为定向复测，题库参考答案的人工复核状态仍为 pending。

两题共四次选板与 Gate 调用均启用 XGrammar，最终回答沿用原协议。q0023 验证了分排、长轴筛选、组内极值的组合。q0029 的 Gate 直接生成合规 JSON，本轮没有触发带解释前缀的解析分支。分排以该步候选 HBB 高度中位数的一半作为容差，分列同理使用宽度。倾斜排列和尺寸差异大的场景仍需另行验证。

## 分类索引和端到端耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 回答（秒） | 总计（秒） | 保留边 | 必要测量 | 复核 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| [q0023 · C49](#q0023) | 指定两块网球场的长轴是否垂直 | 23.101 | 28.152 | 61.752 | 113.127 | 1654 → 1 | 1/1 | 通过 |
| [q0029 · SC-E01](#q0029) | 近似等距的棒球场 | 18.861 | 5.577 | 79.467 | 103.930 | 70 → 6 | 6/6 | 通过 |

两题累计 217.057 秒。总计从调用 execute_record 到逐题写盘，包含图准备、算子和校验。阶段列为各次模型调用耗时，包含可能的语法编译。加载与释放、运行汇总和报告复核另计。下载[逐题耗时 CSV](timings.csv)。

**读表说明**　q0023 必须选中题意对应的两块网球场并引用无向夹角。q0029 按原始 HBB 中心距离核对三行两列，定位答案按 ID 对应的水平框核对。正文将报告独立计算与模型提交分开。逐轮表保留真实请求顺序，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。Board 按原图节点顺序排列，主体在行，参照在列。绿色为实际开启，浅灰为关闭，蓝灰为自身。复核图中绿色表示复核目标或主体，蓝色表示参照，圆环表示模型提交的定位对象。网球场的小号数字是 ID 后缀。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的原始图重新抽取两题，按字节核对题号和输入哈希。运行当前 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0、种子 42、关闭思考。上下文 40,960，选板和 Gate 各 1,024，回答 2,048。沿用 spatial_v2 和 spatial_answers_v2，完整保留节点和元数据，按原图索引核对投影边。未调用上游或回放历史结果。

run1 加载权重到 45% 时进程终止（退出码 143，原因未确认），没有进入任何一道题。run2 用[相同输入](inputs2.jsonl)重新启动。日志提示部分算子使用 PyTorch 参考实现，耗时仅代表当前环境。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [改造前代码](before_change.zip) · [复核标准](review_criteria.json) · [明细](review.json)

**run1**　加载中断。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json)

**run2**　后端加载 286.538 秒。[原始计时](run2_time.jsonl) · [日志](run2.log) · [源码哈希](run2_launch.json) · [设备](run2/runtime/runtime.json) · [运行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

</details>

<a id="q0023"></a>

## q0023 · 指定两块网球场的长轴是否垂直

**原题**　Are the OBB long axes of the left horizontal tennis court in the upper row and the rightmost tennis court in the bottom row approximately perpendicular? Use a tolerance of 10 degrees from 90 degrees.

**中文译文**　上排靠左的水平网球场与最下排最右侧网球场的旋转框长轴是否近似垂直？与 90° 相差不超过 10° 即可。

| 原图 | 实际 Board | 几何复核 |
|---|---|---|
| <a href="images/20496.jpg"><img alt="原图" src="images/20496.jpg" width="316"></a> | <a href="views/q0023_gate.svg"><img alt="实际 Board" src="views/q0023_gate.svg" width="316"></a> | <a href="views/q0023_review.svg"><img alt="几何复核" src="views/q0023_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C49.json)**　是（true）
- **[模型提交](run2/samples/0001_dior-spatial-C49/steps.json)**　true
- **[实际结果](run2/samples/0001_dior-spatial-C49/answer.json)**　`answered`。模型先取上排的两块水平网球场，再选最左的 o002。参照先取底排四块，再选最右的 o005。Gate 仅打开一个单元格，模型引用原边 axis_angle_difference = 90°，判断为真。 Gate 修订理由称首轮误选了中心距离，但首轮已写明夹角，且该阶段尚未选测量层。这一句解释与记录不符。修订只规范了类别拼写，未改变定位算子、对象或最终测量。

**报告复核**　上排水平网球场 o002 与 o003 中，靠左的是 o002。最下排四块的中心 y 均为 706.5，其中 o005 的 x 最大，为 464.5。两者 OBB 无向夹角为 90°，落在容差内。全图最右侧网球场还包含 o009，单独对全图使用 rightmost 无法唯一确定参照。

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 分组依据 |
|---|---|---|---|
| target | top_row | o002、o003 | 锚点 555.5 px，容差 28.5 px |
| target | horizontal_axis | o002、o003 | — |
| target | leftmost | o002 | — |
| R1 | bottom_row | o005、o006、o007、o008 | 锚点 706.5 px，容差 28.5 px |
| R1 | rightmost | o005 | — |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-spatial-C49/steps.json) | 选板和定位计划 | — | xgrammar | 1295 / 118 | 23.101 | selected |
| [第 2 轮](run2/samples/0001_dior-spatial-C49/steps.json) | 制定 Gate | — | xgrammar | 8425 / 190 | 28.152 | planned |
| [第 3 轮](run2/samples/0001_dior-spatial-C49/steps.json) | 提交答案 | — | — | 12145 / 473 | 61.752 | answered |

### metric / axis_angle_difference (degree)

| 主体 / 参照 | o005 |
|---|---|
| o002 | 90.0 |


<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0001_dior-spatial-C49/steps.json) · [定位与投影](run2/samples/0001_dior-spatial-C49/prepared.json) · [原始答案](run2/samples/0001_dior-spatial-C49/answer.json) · [运行配置](run2/samples/0001_dior-spatial-C49/config.json)

**模型说明原文**　o002 is the leftmost horizontal tennis court in the upper row (center y=555.5, leftmost x=352.5 among the two horizontal courts o002 and o003). o005 is the rightmost tennis court in the bottom row (center y=706.5, rightmost x=464.5 among the four bottom-row courts). Their OBB long axes are 0° and 90° respectively, giving an axis_angle_difference of 90.0°. With a perpendicular tolerance of 10° from 90°, the condition 90-90=0 ≤ 10 is satisfied, so the axes are approximately perpendicular.


```json
{
  "semantic_plan": {
    "target": {
      "category": "tennis_court",
      "description": "上排中最靠左的水平网球场地",
      "operators": [
        {
          "op": "top_row"
        },
        {
          "op": "horizontal_axis"
        },
        {
          "op": "leftmost"
        }
      ]
    },
    "references": [
      {
        "role_id": "R1",
        "category": "tennis_court",
        "description": "下排中最靠右的网球场地",
        "operators": [
          {
            "op": "bottom_row"
          },
          {
            "op": "rightmost"
          }
        ]
      }
    ],
    "relations": [
      {
        "board": "metric",
        "subject": "target",
        "reference": "R1",
        "description": "两对象OBB长轴无向夹角是否近似垂直（容差10度）"
      }
    ]
  },
  "selected_boards": [
    "metric"
  ],
  "revision": {
    "reason": "The question asks about OBB long axis angle (perpendicularity), not center distance. The original plan incorrectly used dist_center_px. Need to use axis_angle_difference layer instead.",
    "plan": {
      "target": {
        "category": "tenniscourt",
        "description": "上排中最靠左的水平网球场地",
        "operators": [
          {
            "op": "top_row"
          },
          {
            "op": "horizontal_axis"
          },
          {
            "op": "leftmost"
          }
        ]
      },
      "references": [
        {
          "role_id": "R1",
          "category": "tenniscourt",
          "description": "下排中最靠右的网球场地",
          "operators": [
            {
              "op": "bottom_row"
            },
            {
              "op": "rightmost"
            }
          ]
        }
      ],
      "relations": [
        {
          "board": "metric",
          "subject": "target",
          "reference": "R1",
          "description": "两对象OBB长轴无向夹角是否近似垂直（容差10度）"
        }
      ]
    }
  },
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
  "bindings": {
    "R1": "o005"
  },
  "gates": [
    {
      "board": "metric",
      "layers": [
        "axis_angle_difference"
      ],
      "mode": "single_reference",
      "rows": [
        "o002"
      ],
      "columns": [
        "o005"
      ]
    }
  ],
  "warnings": []
}
```

</details>

<a id="q0029"></a>

## q0029 · 近似等距的棒球场

**原题**　Which other baseball field is approximately equidistant from the topmost baseball field and the rightmost baseball field? The absolute difference between the two distances must be at most 25 pixels. Use horizontal bounding box centers to determine positions and Euclidean distances. Return the target’s horizontal bounding box as [xmin, ymin, xmax, ymax].

**中文译文**　以最上方和最右侧的棒球场为参照。其余棒球场中，哪个到两者的距离近似相等，即两段距离之差的绝对值不超过 25 像素？按水平框中心判断位置并计算欧氏距离，返回目标水平框 [xmin, ymin, xmax, ymax]。

| 原图 | 实际 Board | 几何复核 |
|---|---|---|
| <a href="images/09864.jpg"><img alt="原图" src="images/09864.jpg" width="316"></a> | <a href="views/q0029_gate.svg"><img alt="实际 Board" src="views/q0029_gate.svg" width="316"></a> | <a href="views/q0029_review.svg"><img alt="几何复核" src="views/q0029_review.svg" width="316"></a> |

- **[参考答案](references/dior-difficult-SC-E01.json)**　o003，水平框 [135, 490, 316, 686]
- **[模型提交](run2/samples/0002_dior-difficult-SC-E01/steps.json)**　["o003"]
- **[实际结果](run2/samples/0002_dior-difficult-SC-E01/answer.json)**　`answered`。模型以 o002 和 o005 为参照，排除二者后打开 3 行 × 2 列。逐个比较中心距离差，只有 o003 满足条件。对应水平框为 [135, 490, 316, 686]。

**报告复核**　参照依次为 o002（最上）和 o005（最右）。o001、o003、o004 到两者的中心距离绝对差依次为 194.9537、1.3785、165.3286 px。仅 o003 满足不超过 25 px。

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 分组依据 |
|---|---|---|---|
| target | all | o001、o002、o003、o004、o005 | — |
| target | exclude | o001、o003、o004 | — |
| R1 | topmost | o002 | — |
| R2 | rightmost | o005 | — |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-difficult-SC-E01/steps.json) | 选板和定位计划 | — | xgrammar | 1321 / 149 | 18.861 | selected |
| [第 2 轮](run2/samples/0002_dior-difficult-SC-E01/steps.json) | 制定 Gate | — | xgrammar | 3015 / 37 | 5.577 | planned |
| [第 3 轮](run2/samples/0002_dior-difficult-SC-E01/steps.json) | 提交答案 | — | — | 5317 / 672 | 79.467 | answered |

### metric / dist_center_px (pixel)

| 主体 / 参照 | o002 | o005 |
|---|---|---|
| o001 | 271.22039 | 466.174055 |
| o003 | 463.061551 | 461.683062 |
| o004 | 451.599934 | 286.271287 |


<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0002_dior-difficult-SC-E01/steps.json) · [定位与投影](run2/samples/0002_dior-difficult-SC-E01/prepared.json) · [原始答案](run2/samples/0002_dior-difficult-SC-E01/answer.json) · [运行配置](run2/samples/0002_dior-difficult-SC-E01/config.json)

**模型说明原文**　Topmost baseball field is o002 (center y=189.0, smallest y). Rightmost baseball field is o005 (center x=646.5, largest x). For each candidate: o001 has |271.22−466.17|=194.95 px diff; o003 has |463.06−461.68|=1.38 px diff; o004 has |451.60−286.27|=165.33 px diff. Only o003 has an absolute difference ≤25 pixels, making it approximately equidistant from both references.


```json
{
  "semantic_plan": {
    "target": {
      "category": "baseball_field",
      "description": "除最上方和最右方之外的其他棒球场",
      "operators": [
        {
          "op": "all"
        },
        {
          "op": "exclude"
        }
      ]
    },
    "references": [
      {
        "role_id": "R1",
        "category": "baseball_field",
        "description": "最上方的棒球场",
        "operators": [
          {
            "op": "topmost"
          }
        ]
      },
      {
        "role_id": "R2",
        "category": "baseball_field",
        "description": "最右方的棒球场",
        "operators": [
          {
            "op": "rightmost"
          }
        ]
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
        "description": "中心欧氏距离，与到R1的距离之差不超过25像素"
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
      "mode": "multi_reference",
      "rows": "target",
      "columns": [
        "R1",
        "R2"
      ]
    }
  ],
  "bindings": {
    "R1": "o002",
    "R2": "o005"
  },
  "gates": [
    {
      "board": "metric",
      "layers": [
        "dist_center_px"
      ],
      "mode": "multi_reference",
      "rows": [
        "o001",
        "o003",
        "o004"
      ],
      "columns": [
        "o002",
        "o005"
      ]
    }
  ],
  "warnings": []
}
```

</details>
