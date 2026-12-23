# DIOR Spatial · 有向掩码覆盖率 · 精度复测

**运行完成情况**　处理 1/1 题，1 题进入答题，1 题通过程序校验。共 3 次 Qwen4 真实调用。

**证据复核结论**　答案值命中 1/1，结合程序校验和原始证据后，完整通过 **1/1**。仅统计本轮定向样本，题库参考答案均待人工复核。

上轮模型提交 0.668，方向和原始边证据正确，但精度损失使换算结果与参考值相差 0.04 个百分点。现在要求模型直接引用完整比例，并在共享证据校验后核对两位百分数。

## 分类索引与逐题耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 复核 |
|---|---|---:|---:|---:|---:|---:|---|
| [q0018 · C42](#q0018) | 棒球场裸土覆盖率 | 11.419 | 8.272 | 47.209 | 67.033 | 1033 → 2 | 通过 |

累计 67.033 秒，平均 67.033 秒。每题总计包括图准备、模型调用、算子、校验与逐题写盘。模型加载和释放、批次汇总、报告复核另计。阶段列仅计对应模型调用，横线表示未调用。详见[耗时 CSV](timings.csv)。

**读表说明**　答案值按提交字段核对。分组、形状、象限按模型提交的对象集合及证据经程序导出的结构化字段评分。定位框按对应 ID 核对，数量核对全部分组，分数与百分数统一换算，数值按题设精度核对。只在解释中出现的数字不计入答案命中。原始边与保留边仅统计图 V，横线表示未生成子图或未调用对应阶段。逐轮表依次记录调用，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。中图按原节点顺序展示 Board，行为主体，列为参照。蓝灰是自身，浅灰为关闭。绿色表示开启。SKIPPED 表示仅使用节点，NOT EXECUTED 表示未生成有效 Gate。soil、water 分别代指 r_bare_soil001、r_water001。右侧复核图取自原始数据或题库参考测量，未提供给模型。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的 graphs/inputs.jsonl 按题库序号抽取。沿用[上一轮四题复测](../q0007_q0010_q0018_q0027/report.md#q0018)的 q0018 原始输入。核对原题、整行 SHA-256 和运行源码哈希。固定图输入，未调用上游或回放历史输出。沿用 spatial_v2 和 spatial_answers_v2。对实际投影逐项检查完整节点、元数据和原始关系字典。

采用 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考。上下文上限 40,960，选板和 Gate 各 1,024，回答 2,048。规划调用中有 2/2 次启用 XGrammar，最终回答按原协议生成。
仅复测覆盖率操作，其他题未在本次修改后重跑。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核标准](review_criteria.json) · [复核明细](review.json)

**run1**　后端加载 222.710 秒。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json) · [运行汇总](run1/sample/summary.json) · [原始答案](run1/sample/answers.jsonl)

</details>

<a id="q0018"></a>

## q0018 · 棒球场裸土覆盖率

**原题**　What percentage of the baseball field instance mask is covered by brown bare soil?

**中文译文**　棕色裸土覆盖了棒球场实例掩码面积的百分之几？

| 原图 | 实际 Board | 独立复核 |
|---|---|---|
| <a href="images/23259.jpg"><img alt="原图" src="images/23259.jpg" width="316"></a> | <a href="views/q0018_gate.svg"><img alt="实际 Board" src="views/q0018_gate.svg" width="316"></a> | <a href="views/q0018_review.svg"><img alt="独立复核" src="views/q0018_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C42.json)**　66.84%
- **[模型提交](run1/sample/steps.json)**　0.6684106815247672
- **[实际结果](run1/sample/answer.json)**　`answered`。模型提交的比例折算为 66.84%。

**报告复核**　以棒球场 o001 为分母。交集 29,511 px² ÷ 棒球场面积 44,151 px² = 0.66841068，即 66.84%。反向覆盖率为 100%。 [参考依据](references/dior-spatial-C42_source.json)

<details><summary>工具结果与结构化校验</summary>


```json
{
  "tool_result": {
    "denominator_id": "o001",
    "covering_id": "r_bare_soil001",
    "mask_coverage_fraction": 0.6684106815247672,
    "unit": "fraction"
  },
  "validation": {
    "percentage": 66.84,
    "tool_audit": {
      "call": {
        "tool": "aggregate",
        "operation": "coverage",
        "category": "baseballfield",
        "other_category": "bare_soil",
        "color": "brown"
      },
      "recomputed": true
    }
  }
}
```

</details>

**节点定位记录**

| 角色 | 算子 | 剩余对象 | 状态 |
|---|---|---|---|
| target | unique | o001 | 完成 |
| R1 | unique | r_bare_soil001 | 完成 |

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run1/sample/steps.json) | 选板和定位计划 | — | xgrammar | 2072 / 27 | 11.419 | selected |
| [第 2 轮](run1/sample/steps.json) | 制定 Gate | — | xgrammar | 6790 / 35 | 8.272 | planned |
| [第 3 轮](run1/sample/steps.json) | 提交答案 | — | — | 10629 / 370 | 47.209 | answered |

<details><summary>投影矩阵及候选记录</summary>

### topology / mask_coverage_fraction (fraction)

| 主体 / 参照 | r_bare_soil001 |
|---|---|
| o001 | 0.6684106815247672 |

### topology / intersection_area_px2 (pixel^2)

| 主体 / 参照 | r_bare_soil001 |
|---|---|
| o001 | 29511 |

</details>


<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run1/sample/steps.json) · [定位与投影](run1/sample/prepared.json) · [原始答案](run1/sample/answer.json) · [运行配置](run1/sample/config.json)

**模型说明原文**　The baseball field (o001) has a mask area of 44151 px². The brown bare soil (r_bare_soil001) is a supplemental reference within the baseball field with a mask area of 29511 px². The directed mask_coverage_fraction edge from o001 to r_bare_soil001 gives 0.6684106815247672, meaning approximately 66.84% of the baseball field instance mask is covered by brown bare soil.


```json
{
  "tool_call": {
    "tool": "aggregate",
    "operation": "coverage",
    "category": "baseballfield",
    "other_category": "bare_soil",
    "color": "brown"
  },
  "semantic_plan": {
    "target": {
      "category": "baseballfield",
      "description": "全部同类候选",
      "operator": "unique"
    },
    "references": [
      {
        "role_id": "R1",
        "category": "bare_soil",
        "description": "覆盖物",
        "operator": "unique",
        "filters": {
          "color": "brown"
        }
      }
    ],
    "relations": [
      {
        "board": "topology",
        "subject": "target",
        "reference": "R1",
        "description": "主体被覆盖的面积比例"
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
        "mask_coverage_fraction"
      ],
      "mode": "single_reference",
      "rows": "target",
      "columns": [
        "R1"
      ]
    }
  ],
  "bindings": {
    "R1": "r_bare_soil001"
  },
  "gates": [
    {
      "board": "topology",
      "layers": [
        "mask_coverage_fraction"
      ],
      "mode": "single_reference",
      "rows": [
        "o001"
      ],
      "columns": [
        "r_bare_soil001"
      ]
    }
  ],
  "warnings": []
}
```

</details>
