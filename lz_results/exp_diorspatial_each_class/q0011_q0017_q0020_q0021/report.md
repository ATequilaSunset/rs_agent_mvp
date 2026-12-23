# DIOR Spatial · 余下四题 · 修改前基线

**运行完成情况**　处理 4/4 题，0 题进入答题，0 题通过程序校验。共 4 次 Qwen4 真实调用。

**证据复核结论**　模型提交的答案值命中 0/4，结合程序校验和原始证据后，完整通过 **0/4**。仅统计本轮定向样本，题库参考答案均待人工复核。

四题均在首轮规划时返回 unsupported_query，未生成关系矩阵或提交答案。至此题库 30 个样本 ID 都有模型响应记录。覆盖统计跨越多个版本，不能用于推算某一版的准确率。

## 分类索引与逐题耗时

| 题号 | 任务 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 复核 |
|---|---|---:|---:|---:|---:|---:|---|
| [q0011 · C35](#q0011) | 两类数量差 | 17.769 | — | — | 17.908 | 2415 → — | 选板退出 |
| [q0017 · C37](#q0017) | 车辆右半图占比 | 11.874 | — | — | 11.919 | 880 → — | 选板退出 |
| [q0020 · C50](#q0020) | 绿色内场形状 | 6.852 | — | — | 6.887 | 1248 → — | 选板退出 |
| [q0021 · C36](#q0021) | 车辆最多的象限 | 12.406 | — | — | 12.462 | 1918 → — | 选板退出 |

累计 49.176 秒，平均 12.294 秒。每题总计包括图准备、模型调用、算子、校验与逐题写盘。模型加载和释放、批次汇总、报告复核另计。阶段列仅计对应模型调用，横线表示未调用。详见[耗时 CSV](timings.csv)。

**读表说明**　答案值按提交字段核对。定位框按对应 ID 核对，数量核对全部分组，分数与百分数统一换算，数值按题设精度核对。只在解释中出现的数字不计入答案命中。原始边与保留边仅统计图 V，横线表示未生成子图或未调用对应阶段。逐轮表依次记录调用，未提供 requirements 时标为横线。

**看图说明**　点击图片放大。中图按原节点顺序展示 Board，行为主体，列为参照。蓝灰是自身，浅灰为关闭。绿色表示开启。SKIPPED 表示仅使用节点，NOT EXECUTED 表示未生成有效 Gate。soil、water 分别代指 r_bare_soil001、r_water001。右侧复核图取自原始数据或题库参考测量，未提供给模型。

<details>
<summary>运行配置与原始记录</summary>

从 DIOR_Spatial_each_class 的 graphs/inputs.jsonl 按题库序号抽取。下游版本 cf5e992f。按样本 ID 对照[测试前覆盖记录](coverage_before.json)，原题库 30 题中有 26 题已产生模型响应，本轮只抽取余下四题。核对原题、整行 SHA-256 和运行源码哈希。固定图输入，未调用上游或回放历史输出。沿用 spatial_v2 和 spatial_answers_v2。对实际投影逐项检查完整节点、元数据和原始关系字典。

采用 D_graph_board，Qwen4-35B-A3B，六张 A100，温度 0，种子 42，关闭思考。上下文上限 40,960，选板和 Gate 各 1,024，回答 2,048。规划调用中有 4/4 次启用 XGrammar，最终回答按原协议生成。
run1 在权重加载约 33% 时退出，退出码 143，原因未确认，未开始答题。run2 使用相同代码、配置和字节一致的[重启输入](inputs2.jsonl)完成四题。

[题目](selection.json) · [输入](inputs.jsonl) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核标准](review_criteria.json) · [复核明细](review.json)

**run1**　加载中断。[原始计时](run1_time.jsonl) · [日志](run1.log) · [源码哈希](run1_launch.json) · [设备](run1/runtime/runtime.json)

**run2**　后端加载 278.442 秒。[原始计时](run2_time.jsonl) · [日志](run2.log) · [源码哈希](run2_launch.json) · [设备](run2/runtime/runtime.json) · [运行汇总](run2/summary.json) · [原始答案](run2/answers.jsonl)

</details>

<a id="q0011"></a>

## q0011 · 两类数量差

**原题**　How many more storage tanks than baseball fields are there in the image?

**中文译文**　图中的储罐比棒球场多多少个？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/12938.jpg"><img alt="原图" src="images/12938.jpg" width="316"></a> | <a href="views/q0011_gate.svg"><img alt="Board 未执行" src="views/q0011_gate.svg" width="316"></a> | <a href="views/q0011_review.svg"><img alt="独立复核" src="views/q0011_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C35.json)**　10 个
- **[模型提交](run2/samples/0001_dior-spatial-C35/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0001_dior-spatial-C35/answer.json)**　`unsupported_query`。模型声明不支持，未进入答题。

**错误原因概述**　模型把跨类别计数差判为无法表达的全局运算，未读取储罐和棒球场节点。当前工具不能同时统计两个类别并验证差值。

**报告复核**　储罐 o001–o013 共 13 个，棒球场 o016–o018 共 3 个。按类别去重后相减得到 10，排除 2 辆车。 [参考依据](references/dior-spatial-C35_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0001_dior-spatial-C35/steps.json) | 选板和定位计划 | — | xgrammar | 1548 / 54 | 17.769 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0001_dior-spatial-C35/steps.json) · [定位与投影](run2/samples/0001_dior-spatial-C35/prepared.json) · [原始答案](run2/samples/0001_dior-spatial-C35/answer.json) · [运行配置](run2/samples/0001_dior-spatial-C35/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "Counting objects of two categories and computing their difference is a global counting/arithmetic operation, not a spatial relation between identified objects. None of the available boards (metric, direction, topology) can express 'how many more A than B'."
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "Counting objects of two categories and computing their difference is a global counting/arithmetic operation, not a spatial relation between identified objects. None of the available boards (metric, direction, topology) can express 'how many more A than B'.",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0017"></a>

## q0017 · 车辆右半图占比

**原题**　Using the vertical image midline, what percentage of all vehicle centers lie in the right half?

**中文译文**　以图像竖直中线为界，右半部分的车辆中心占全部车辆中心的百分之几？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/19963.jpg"><img alt="原图" src="images/19963.jpg" width="316"></a> | <a href="views/q0017_gate.svg"><img alt="Board 未执行" src="views/q0017_gate.svg" width="316"></a> | <a href="views/q0017_review.svg"><img alt="独立复核" src="views/q0017_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C37.json)**　80%
- **[模型提交](run2/samples/0002_dior-spatial-C37/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0002_dior-spatial-C37/answer.json)**　`unsupported_query`。模型声明不支持，未进入答题。

**错误原因概述**　模型识别出应按竖直中线统计车辆，却因为没有对象参照而在选板时退出，未利用图像宽度和车辆中心。

**报告复核**　图像宽度 800 px，按 HBB 中心 x ≥ 400 划入右侧。5 辆车中有 4 辆在右半图，仅 o007 在左半图，4 ÷ 5 = 80%。 [参考依据](references/dior-spatial-C37_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0002_dior-spatial-C37/steps.json) | 选板和定位计划 | — | xgrammar | 1553 / 91 | 11.874 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0002_dior-spatial-C37/steps.json) · [定位与投影](run2/samples/0002_dior-spatial-C37/prepared.json) · [原始答案](run2/samples/0002_dior-spatial-C37/answer.json) · [运行配置](run2/samples/0002_dior-spatial-C37/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "The question asks for a global statistic (percentage of all vehicle centers in the right half of the image) based on a fixed image coordinate (vertical midline). This is a simple counting/ratio computation over all vehicles with no inter-object comparison, no reference object, and no relational board (metric, direction, or topology) needed. It can be answered directly by comparing each vehicle's center x-coordinate to the image width midpoint."
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "The question asks for a global statistic (percentage of all vehicle centers in the right half of the image) based on a fixed image coordinate (vertical midline). This is a simple counting/ratio computation over all vehicles with no inter-object comparison, no reference object, and no relational board (metric, direction, or topology) needed. It can be answered directly by comparing each vehicle's center x-coordinate to the image width midpoint.",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0020"></a>

## q0020 · 绿色内场形状

**原题**　Is the green infield of the baseball field closer to a square or a circle in shape?

**中文译文**　棒球场的绿色内场形状更接近正方形还是圆形？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/12011.jpg"><img alt="原图" src="images/12011.jpg" width="316"></a> | <a href="views/q0020_gate.svg"><img alt="Board 未执行" src="views/q0020_gate.svg" width="316"></a> | <a href="views/q0020_review.svg"><img alt="独立复核" src="views/q0020_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C50.json)**　正方形（square）
- **[模型提交](run2/samples/0003_dior-spatial-C50/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0003_dior-spatial-C50/answer.json)**　`unsupported_query`。模型声明不支持，未进入答题。

**错误原因概述**　模型将内场形状判为额外的视觉识别任务，首轮停止。图内已有绿色内场可见标记和形状，但 read 白名单缺少这些属性，无法先筛选可见对象再读取形状。

**报告复核**　四个棒球场中仅 o002 的 green_infield_visible 为真。该节点的 infield_shape 是 square，另外三个场地未见绿色内场。 [参考依据](references/dior-spatial-C50_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0003_dior-spatial-C50/steps.json) | 选板和定位计划 | — | xgrammar | 1552 / 44 | 6.852 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0003_dior-spatial-C50/steps.json) · [定位与投影](run2/samples/0003_dior-spatial-C50/prepared.json) · [原始答案](run2/samples/0003_dior-spatial-C50/answer.json) · [运行配置](run2/samples/0003_dior-spatial-C50/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "The question asks about the shape similarity (square vs circle) of the green infield, which is a categorical shape classification task not supported by the available spatial relation boards (metric, direction, topology)."
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "The question asks about the shape similarity (square vs circle) of the green infield, which is a categorical shape classification task not supported by the available spatial relation boards (metric, direction, topology).",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>

<a id="q0021"></a>

## q0021 · 车辆最多的象限

**原题**　Divide the image into four quadrants at (400, 400). Which quadrant contains the most vehicle HBB centers?

**中文译文**　以（400，400）为分界点把图像分成四个象限。哪个象限内的车辆水平框中心最多？

| 原图 | Board 未执行 | 独立复核 |
|---|---|---|
| <a href="images/14511.jpg"><img alt="原图" src="images/14511.jpg" width="316"></a> | <a href="views/q0021_gate.svg"><img alt="Board 未执行" src="views/q0021_gate.svg" width="316"></a> | <a href="views/q0021_review.svg"><img alt="独立复核" src="views/q0021_review.svg" width="316"></a> |

- **[参考答案](references/dior-spatial-C36.json)**　左下象限（lower_left）
- **[模型提交](run2/samples/0004_dior-spatial-C36/steps.json)**　未提交可解析的答案字段
- **[实际结果](run2/samples/0004_dior-spatial-C36/answer.json)**　`unsupported_query`。模型声明不支持，未进入答题。

**错误原因概述**　模型尝试将象限表达为场景对象，因无法指定类别和定位算子而退出。实际只需按固定坐标将车辆中心分组并比较数量。

**报告复核**　按原图 HBB 中心和 (400, 400) 分区，左上、右上、左下、右下分别为 0、4、5、2 辆，左下最多。 [参考依据](references/dior-spatial-C36_source.json)

| 轮次 | 动作 | requirements | 生成约束 | 输入 / 生成 token | 秒 | 结果 |
|---|---|---|---|---:|---:|---|
| [第 1 轮](run2/samples/0004_dior-spatial-C36/steps.json) | 选板和定位计划 | — | xgrammar | 1563 / 86 | 12.406 | unsupported_query |

<details>
<summary>模型原文、规划与校验记录</summary>

[请求与响应](run2/samples/0004_dior-spatial-C36/steps.json) · [定位与投影](run2/samples/0004_dior-spatial-C36/prepared.json) · [原始答案](run2/samples/0004_dior-spatial-C36/answer.json) · [运行配置](run2/samples/0004_dior-spatial-C36/config.json)


```json
{
  "error": {
    "stage": "board_selection",
    "reason": "该问题要求将图像按坐标划分为四个象限，统计每个象限内 vehicle 的 HBB 中心数量并比较大小。象限是基于固定坐标 (400,400) 的空间划分，不属于任何对象类别，无法用 target/references/relations 结构表达；且象限不是场景中的可识别对象，无法为其分配 category 和 operators。"
  }
}
```


```json
[
  {
    "stage": "downstream",
    "code": "unsupported_query",
    "message": "该问题要求将图像按坐标划分为四个象限，统计每个象限内 vehicle 的 HBB 中心数量并比较大小。象限是基于固定坐标 (400,400) 的空间划分，不属于任何对象类别，无法用 target/references/relations 结构表达；且象限不是场景中的可识别对象，无法为其分配 category 和 operators。",
    "details": {
      "stage_name": "board_selection"
    }
  }
]
```

</details>
