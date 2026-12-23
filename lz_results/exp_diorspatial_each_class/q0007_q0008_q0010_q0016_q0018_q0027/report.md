# DIOR Spatial · Graph-Board 下游船与码头集合筛选及五道新题

**运行完成情况**　处理 6/6 题，1 题进入答题，0 题通过程序校验。共 8 次 Qwen4 真实调用。

**证据复核结论**　模型提交的答案值命中 1/6，结合程序校验和原始证据后，完整通过 **0/6**。仅统计本轮六题，题库参考答案均待人工复核。

**q0008 专项复测**　15 艘船 × 5 个码头共 75 对，按水平框 IoU 大于零筛至 15 对，减少 80%。无零匹配或多匹配。15 艘船各自的唯一候选与题库草稿一致，o004 有 6 艘候选船。实际停靠观测为 0/75，整题未通过。候选筛选未改变原图边，当前样本不能验证实测停靠关系齐全时的答题表现。

**五道新题**　耗时 78.771 秒，答案值命中 1/5，完整通过 0/5。四题在选板阶段退出，q0016 提交数值后在校验阶段停止。新题覆盖能力边界，不代表整个题库的正确率。

## 分类索引与逐题耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 复核 |
|---|---|---:|---:|---:|---:|---:|---|
| [q0007 · SR43](#q0007) | 连续船组紧凑度 | 16.836 | — | — | 16.888 | 1250 → — | 分组未支持 |
| [q0008 · SR37](#q0008) | 停靠船最多的码头（复测） | 1.603 | 9.455 | — | 11.116 | 3035 → 0 | 筛选通过，停靠缺测 |
| [q0010 · C44](#q0010) | 桥面车道分组计数 | 7.357 | — | — | 7.390 | 1426 → — | 分组未支持 |
| [q0016 · C25](#q0016) | 两船长轴长度差 | 3.142 | — | 37.494 | 40.664 | 336 → 0 | 数值命中，校验失败 |
| [q0018 · C42](#q0018) | 棒球场裸土覆盖率 | 6.473 | — | — | 6.500 | 1033 → — | 规划未选板 |
| [q0027 · D1-02](#q0027) | 水面四连通 | 7.323 | — | — | 7.328 | 7 → — | 连通性未支持 |

累计 89.887 秒，平均 14.981 秒。每题总计包括图准备、模型调用、算子、校验与逐题写盘。模型加载和释放、批次汇总、报告复核另计。阶段列仅计对应模型调用，横线表示未调用。详见[耗时 CSV](timings.csv)。

**读表说明**　答案值按提交字段核对。定位框按对应 ID 核对，数量核对全部分组，分数与百分数统一换算，数值按题设精度核对。只在解释中出现的数字不计入答案命中。原始边与保留边仅统计图 V，横线表示未生成子图或未调用对应阶段。逐轮表依次记录调用，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。中图按原节点顺序展示 Board，行为主体，列为参照。蓝灰是自身，浅灰为关闭。绿色表示开启。q0008 的金色和绿色共同表示集合范围，绿色仅标记 HBB 相交候选，均未确认实际停靠。SKIPPED 表示仅使用节点，NOT EXECUTED 表示未生成有效 Gate。soil、water 分别代指 r_bare_soil001、r_water001。右侧复核图取自原始数据或题库参考测量，未提供给模型。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的 graphs/inputs.jsonl 按题库序号抽取。q0008 是专项复测，其余五题按样本 ID 排除本目录既有批次后选取。改造前快照为 afa09976，运行使用[拓扑改动](topology.patch)。核对原题、整行 SHA-256 和运行源码哈希。固定图输入，未调用上游或回放历史输出。沿用 spatial_v2 和 spatial_answers_v2。对实际投影逐项检查完整节点、元数据和原始关系字典。

采用 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考。上下文上限 40,960，选板和 Gate 各 1,024，回答 2,048。规划调用中有 7/7 次启用 XGrammar，最终回答按原协议生成。
run1 在权重加载约 35% 时进程终止，退出码 143，原因未确认，未进入任何题目。run2 使用相同代码、配置和输入完成六题，逐题时间只计入 run2。日志提示部分算子使用 PyTorch 参考实现。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [重启输入](inputs2.jsonl) · [复核标准](review_criteria.json) · [复核明细](review.json)

**run1**　加载中断。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json)

**run2**　后端加载 232.065 秒。[原始计时](run2_time.jsonl) · [日志](run2.log) · [源码哈希](run2_launch.json) · [设备](run2/runtime/runtime.json) · [运行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

</details>

<a id="q0007"></a>

## q0007 · 连续船组紧凑度

**原题**　Mark the most compact complete group of ships. Each continuous berthing row is a group of at least two objects. Compactness is the union area of the members divided by the convex hull area of the complete group. Return every complete group within one percentage point of the highest compactness.

**中文译文**　标出排列最紧凑的完整船组。每一排连续停靠的至少两艘船为一组，紧凑度为船舶掩码并集面积除以整组凸包面积。返回与最高紧凑度相差不超过 1 个百分点的所有完整组。

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/22841.jpg"><img alt="原图" src="images/22841.jpg" width="316"></a> | <a href="views/q0007_gate.svg"><img alt="Board 未执行" src="views/q0007_gate.svg" width="316"></a> | <a href="views/q0007_review.svg"><img alt="独立复核" src="views/q0007_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-SR43.json)**　两组共七艘船，o004–o005 与 o006–o010
- **[模型提交](run2/samples/0001_dior-spatial-SR43/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0001_dior-spatial-SR43/answer.json)**　`unsupported_query`。模型声明不支持完整组紧凑度，未进入 Gate。

**错误原因概述**　首轮规划识别出了连续停靠行分组、掩码并集和完整组凸包面积三个要求。当前只有对象级定位和关系筛选，无法表示完整船组的凸包紧凑度，模型在选板阶段停止。船与码头的集合归属不能替代船与船的分组。

**报告复核**　按题库完整分组的掩码并集面积和凸包面积复核，三组紧凑度分别为 93.61%、93.21%、85.81%。前两组相差约 0.40 个百分点，均在 1 个百分点容差内。 [参考依据](references/dior-spatial-SR43_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-spatial-SR43/steps.json) | 选板和定位计划 | — | xgrammar | 1590 / 77 | 16.836 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0001_dior-spatial-SR43/steps.json) · [定位与投影](run2/samples/0001_dior-spatial-SR43/prepared.json) · [原始答案](run2/samples/0001_dior-spatial-SR43/answer.json) · [运行配置](run2/samples/0001_dior-spatial-SR43/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "该问题要求先识别所有连续停靠行分组，再对每个完整组计算紧凑度（成员并集面积/凸包面积），最后取最高值并在一个百分点内筛选。这涉及分组识别、面积比计算和多组排名，属于复合聚合分析，无法用 target/references/relations 的节点级定位与关系表达。"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "该问题要求先识别所有连续停靠行分组，再对每个完整组计算紧凑度（成员并集面积/凸包面积），最后取最高值并在一个百分点内筛选。这涉及分组识别、面积比计算和多组排名，属于复合聚合分析，无法用 target/references/relations 的节点级定位与关系表达。",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0008"></a>

## q0008 · 停靠船最多的码头（复测）

**原题**　Which dock has the most berthed ships? Use actual berth assignments and count each ship at only one dock.

**中文译文**　哪个码头停靠的船最多？按实际停靠关系统计，每艘船只计入一个码头。

| 原图 | 实际 Board | 独立复核 |
|---|---|---|
| <a href="images/14431.jpg"><img alt="原图" src="images/14431.jpg" width="316"></a> | <a href="views/q0008_gate.svg"><img alt="实际 Board" src="views/q0008_gate.svg" width="316"></a> | <a href="views/q0008_review.svg"><img alt="独立复核" src="views/q0008_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-SR37.json)**　o004，水平框 [98, 632, 784, 763]
- **[模型提交](run2/samples/0002_dior-spatial-SR37/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0002_dior-spatial-SR37/answer.json)**　`needs_evidence`。模型选择 berth_rank 和集合 Gate，R1 一次绑定全部 5 个码头。按框相交筛出 15 对，未把候选作为正式答案。

**错误原因概述**　集合定位已修复。Gate 的行列覆盖全部船和码头。投影时发现 75 对都没有原始 berthed_at 观测，下游无法确认实际停靠归属，因此未调用最终答题。几何筛选成功，整题仍缺证据。

**报告复核**　题库的独立停靠关系草稿中，o001 至 o005 分别对应 1、3、1、6、4 艘船。草稿只供报告复核。固定图没有任何 berthed_at 实测边，不能据此图确认停靠。 [参考依据](references/dior-spatial-SR37_source.json)

**集合核对**　[逐船候选与参考归属](q0008_candidates.csv)。观察范围为 75 对船和码头。下表只统计唯一几何候选。缺测不计为无停靠。

| 码头 | 唯一几何候选数 | 题库草稿船数 | 实测停靠边 |
|---|---:|---:|---:|
| o001 | 1 | 1 | 0 |
| o002 | 3 | 3 | 0 |
| o003 | 1 | 1 | 0 |
| o004 | 6 | 6 | 0 |
| o005 | 4 | 4 | 0 |

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 状态 |
|---|---|---|---|
| target | all | o006、o007、o008、o009、o010、o011、o012、o013、o014、o015、o016、o017、o018、o019、o020 | 完成 |
| R1 | all | o001、o002、o003、o004、o005 | 完成 |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-spatial-SR37/steps.json) | 选板和定位计划 | — | xgrammar | 1555 / 8 | 1.603 | selected |
| [第 2 轮](run2/samples/0002_dior-spatial-SR37/steps.json) | 制定 Gate | — | xgrammar | 11047 / 35 | 9.455 | planned |

<details><summary>投影矩阵及候选记录</summary>

### HBB 相交候选（仅供核查，不代表停靠）

| 船 | 候选码头 |
|---|---|
| o006 | o001 |
| o007 | o005 |
| o008 | o005 |
| o009 | o005 |
| o010 | o005 |
| o011 | o002 |
| o012 | o002 |
| o013 | o002 |
| o014 | o003 |
| o015 | o004 |
| o016 | o004 |
| o017 | o004 |
| o018 | o004 |
| o019 | o004 |
| o020 | o004 |

### topology / berthed_at

| 主体 / 参照 | o001 | o002 | o003 | o004 | o005 |
|---|---|---|---|---|---|
| o006 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o007 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o008 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o009 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o010 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o011 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o012 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o013 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o014 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o015 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o016 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o017 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o018 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o019 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |
| o020 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |

</details>


<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0002_dior-spatial-SR37/steps.json) · [定位与投影](run2/samples/0002_dior-spatial-SR37/prepared.json) · [原始答案](run2/samples/0002_dior-spatial-SR37/answer.json) · [运行配置](run2/samples/0002_dior-spatial-SR37/config.json)


```json
{
  "operator": {
    "operation": "berth_rank",
    "answer_kind": "bboxes",
    "cat": "ship",
    "region": "harbor"
  },
  "semantic_plan": {
    "target": {
      "category": "ship",
      "description": "全部船",
      "operator": "all"
    },
    "references": [
      {
        "role_id": "R1",
        "category": "harbor",
        "description": "全部码头",
        "operator": "all"
      }
    ],
    "relations": [
      {
        "board": "topology",
        "subject": "target",
        "reference": "R1",
        "description": "berth_rank"
      }
    ]
  },
  "selected_boards": [
    "topology"
  ],
  "revision": null,
  "gate_expressions": [
    {
      "board": "topology",
      "layers": [
        "berthed_at"
      ],
      "mode": "set_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "bindings": {},
  "gates": [
    {
      "board": "topology",
      "mode": "set_reference",
      "rows": [
        "o006",
        "o007",
        "o008",
        "o009",
        "o010",
        "o011",
        "o012",
        "o013",
        "o014",
        "o015",
        "o016",
        "o017",
        "o018",
        "o019",
        "o020"
      ],
      "columns": [
        "o001",
        "o002",
        "o003",
        "o004",
        "o005"
      ],
      "layers": [
        "berthed_at"
      ]
    }
  ],
  "warnings": [],
  "set_bindings": {
    "R1": [
      "o001",
      "o002",
      "o003",
      "o004",
      "o005"
    ]
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "needs_evidence",
    "message": "Missing visual berthed_at observations; HBB overlap is candidate-only",
    "details": {
      "stage_name": "projection",
      "missing": [
        {
          "row": "o006",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o006",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o006",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o006",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o006",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o007",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o007",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o007",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o007",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o007",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o008",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o008",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o008",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o008",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o008",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o009",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o009",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o009",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o009",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o009",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o010",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o010",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o010",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o010",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o010",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o011",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o011",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o011",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o011",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o011",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o012",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o012",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o012",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o012",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o012",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o013",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o013",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o013",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o013",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o013",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o014",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o014",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o014",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o014",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o014",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o015",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o015",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o015",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o015",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o015",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o016",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o016",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o016",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o016",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o016",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o017",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o017",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o017",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o017",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o017",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o018",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o018",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o018",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o018",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o018",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o019",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o019",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o019",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o019",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o019",
          "column": "o005",
          "layer": "berthed_at"
        },
        {
          "row": "o020",
          "column": "o001",
          "layer": "berthed_at"
        },
        {
          "row": "o020",
          "column": "o002",
          "layer": "berthed_at"
        },
        {
          "row": "o020",
          "column": "o003",
          "layer": "berthed_at"
        },
        {
          "row": "o020",
          "column": "o004",
          "layer": "berthed_at"
        },
        {
          "row": "o020",
          "column": "o005",
          "layer": "berthed_at"
        }
      ]
    }
  }
]
```

</details>

<a id="q0010"></a>

## q0010 · 桥面车道分组计数

**原题**　How many motor-vehicle lanes are there on each side of the bridge, and how many in total?

**中文译文**　桥梁两侧各有几条机动车道？合计几条？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/18351.jpg"><img alt="原图" src="images/18351.jpg" width="316"></a> | <a href="views/q0010_gate.svg"><img alt="Board 未执行" src="views/q0010_gate.svg" width="316"></a> | <a href="views/q0010_review.svg"><img alt="独立复核" src="views/q0010_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C44.json)**　东北侧 2 条，西南侧 2 条，合计 4 条
- **[模型提交](run2/samples/0003_dior-spatial-C44/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0003_dior-spatial-C44/answer.json)**　`unsupported_query`。模型在选板阶段停止，未输出分侧计数。

**错误原因概述**　模型在选板阶段将问题判为无法支持的车道计数，未读取节点。固定图已有四个车道节点及桥侧属性，但当前 read 白名单未包含 attributes.bridge_side，规划也缺少按属性分组并返回各组和总数的操作。

**报告复核**　按 traffic_lane 节点的 attributes.bridge_side 分组。东北侧为 l001、l002，西南侧为 l003、l004。 [参考依据](references/dior-spatial-C44_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0003_dior-spatial-C44/steps.json) | 选板和定位计划 | — | xgrammar | 1555 / 57 | 7.357 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0003_dior-spatial-C44/steps.json) · [定位与投影](run2/samples/0003_dior-spatial-C44/prepared.json) · [原始答案](run2/samples/0003_dior-spatial-C44/answer.json) · [运行配置](run2/samples/0003_dior-spatial-C44/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "The query asks for a count of motor-vehicle lanes on each side of the bridge and a total. Lane counting is a fine-grained attribute enumeration task that is not supported by the available boards (metric, direction, topology) or the standard operator set."
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "The query asks for a count of motor-vehicle lanes on each side of the bridge and a total. Lane counting is a fine-grained attribute enumeration task that is not supported by the available boards (metric, direction, topology) or the standard operator set.",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0016"></a>

## q0016 · 两船长轴长度差

**原题**　What is the difference between the OBB long-axis lengths of the two ships, in pixels? Round to two decimal places.

**中文译文**　两艘船的旋转框（OBB）长轴长度相差多少像素？结果保留两位小数。

| 原图 | Board 已跳过 | 独立复核 |
|---|---|---|
| <a href="images/17162.jpg"><img alt="原图" src="images/17162.jpg" width="316"></a> | <a href="views/q0016_gate.svg"><img alt="Board 已跳过" src="views/q0016_gate.svg" width="316"></a> | <a href="views/q0016_review.svg"><img alt="独立复核" src="views/q0016_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C25.json)**　207.02 px
- **[模型提交](run2/samples/0004_dior-spatial-C25/steps.json)**　207.02
- **[实际结果](run2/samples/0004_dior-spatial-C25/answer.json)**　`answer_conflict`。模型提交的数值正确，计算操作和操作数校验未通过。

**错误原因概述**　首轮将两船长轴长度差规划为 read 的 max。答题时模型正确做了减法，却用仅含 o001 的单对象 axis_length_px 声明计算依据。程序按该声明核对的是 o001 的长度 400.68 px，因而拒收 207.02 px。当前长轴长度操作尚不能提交双对象差值。

**报告复核**　两船的原始 OBB 长轴分别为 400.679423 和 193.662077 px。用未舍入的长度相减再取绝对值，保留两位小数为 207.02 px。 [参考依据](references/dior-spatial-C25_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0004_dior-spatial-C25/steps.json) | 选板和定位计划 | — | xgrammar | 1558 / 21 | 3.142 | selected |
| [第 2 轮](run2/samples/0004_dior-spatial-C25/steps.json) | 提交答案 | — | — | 7854 / 300 | 37.494 | answer_conflict |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0004_dior-spatial-C25/steps.json) · [定位与投影](run2/samples/0004_dior-spatial-C25/prepared.json) · [原始答案](run2/samples/0004_dior-spatial-C25/answer.json) · [运行配置](run2/samples/0004_dior-spatial-C25/config.json)

**模型说明原文**　There are two ships: o001 with axis_length_px 400.6794229805169 and o002 with axis_length_px 193.6620768245554. The difference is 400.6794229805169 - 193.6620768245554 = 207.0173461559615, rounded to two decimal places is 207.02.


```json
{
  "tool_call": {
    "tool": "read",
    "category": "ship",
    "attribute": "attributes.axis_length_px",
    "mode": "max"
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
[
  {
    "stage": "spatial_evidence",
    "code": "axis_length_conflict",
    "message": "提交的长度与指定对象的 OBB 测量不符。"
  }
]
```

</details>

<a id="q0018"></a>

## q0018 · 棒球场裸土覆盖率

**原题**　What percentage of the baseball field instance mask is covered by brown bare soil?

**中文译文**　棕色裸土覆盖了棒球场实例掩码面积的百分之几？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/23259.jpg"><img alt="原图" src="images/23259.jpg" width="316"></a> | <a href="views/q0018_gate.svg"><img alt="Board 未执行" src="views/q0018_gate.svg" width="316"></a> | <a href="views/q0018_review.svg"><img alt="独立复核" src="views/q0018_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C42.json)**　66.84%
- **[模型提交](run2/samples/0005_dior-spatial-C42/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0005_dior-spatial-C42/answer.json)**　`unsupported_query`。首轮返回不支持，未生成覆盖率。

**错误原因概述**　首轮只见题目和知识库摘要，模型把它当作需要重新识别颜色的像素统计，直接退出。固定图已有裸土节点、交集与覆盖率。现有拓扑层未直接列出 mask_coverage_fraction，这次也未选择相交层读取交集及节点面积。

**报告复核**　以棒球场 o001 为分母。交集 29,511 px² ÷ 棒球场面积 44,151 px² = 0.66841068，即 66.84%。反向覆盖率为 100%。 [参考依据](references/dior-spatial-C42_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0005_dior-spatial-C42/steps.json) | 选板和定位计划 | — | xgrammar | 1549 / 50 | 6.473 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0005_dior-spatial-C42/steps.json) · [定位与投影](run2/samples/0005_dior-spatial-C42/prepared.json) · [原始答案](run2/samples/0005_dior-spatial-C42/answer.json) · [运行配置](run2/samples/0005_dior-spatial-C42/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "该问题要求计算同一目标（棒球场）内部不同材质区域（棕色裸土）占其掩码总面积的百分比，属于像素级颜色/材质统计，不属于度量、方向或拓扑关系中的任何一种。"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "该问题要求计算同一目标（棒球场）内部不同材质区域（棕色裸土）占其掩码总面积的百分比，属于像素级颜色/材质统计，不属于度量、方向或拓扑关系中的任何一种。",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0027"></a>

## q0027 · 水面四连通

**原题**　Can you reach B (510, 490) from A (180, 712) by moving only through visible water pixels? Move only up, down, left or right. Exclude land, vegetation, bridge decks, boats and posts. Do not infer water under occlusions. Coordinates are zero-based (x, y) from the top left, with x increasing rightward and y downward.

**中文译文**　从 A (180, 712) 出发，能否仅沿可见水面到达 B (510, 490)？只能上下左右移动，排除陆地、植被、桥面、船体和挡桩，不补全遮挡下的水面。坐标 (x, y) 从左上角 (0, 0) 起，向右、向下递增。

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/15741.jpg"><img alt="原图" src="images/15741.jpg" width="316"></a> | <a href="views/q0027_gate.svg"><img alt="Board 未执行" src="views/q0027_gate.svg" width="316"></a> | <a href="views/q0027_review.svg"><img alt="独立复核" src="views/q0027_review.svg" width="316"></a> |

- **[参考答案](references/dior-difficult-D1-02.json)**　能（true）
- **[模型提交](run2/samples/0006_dior-difficult-D1-02/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0006_dior-difficult-D1-02/answer.json)**　`unsupported_query`。首轮返回不支持，未计算可达性。

**错误原因概述**　首轮模型识别出四邻域路径搜索要求。拓扑 Board 只处理对象间关系，未调用水面像素连通性计算，因此没有产生布尔答案。仅有水面面积或两点均在水面上的信息不足以证明连通。

**报告复核**　题库的水面掩码四连通分量记录显示，A 和 B 都位于分量 2，该分量面积为 170,555 px²。原始节点只提供掩码路径及摘要，答题输入不直接提供逐像素连通结果。 [参考依据](references/dior-difficult-D1-02_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0006_dior-difficult-D1-02/steps.json) | 选板和定位计划 | — | xgrammar | 1620 / 57 | 7.323 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0006_dior-difficult-D1-02/steps.json) · [定位与投影](run2/samples/0006_dior-difficult-D1-02/prepared.json) · [原始答案](run2/samples/0006_dior-difficult-D1-02/answer.json) · [运行配置](run2/samples/0006_dior-difficult-D1-02/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "This is a pixel-level pathfinding/connectivity query on the image. It requires flood-fill or BFS over visible water pixels between two coordinate points, which is not expressible as object-level spatial relations (direction, metric, topology) among detected boards/objects."
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "This is a pixel-level pathfinding/connectivity query on the image. It requires flood-fill or BFS over visible water pixels between two coordinate points, which is not expressible as object-level spatial relations (direction, metric, topology) among detected boards/objects.",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>
