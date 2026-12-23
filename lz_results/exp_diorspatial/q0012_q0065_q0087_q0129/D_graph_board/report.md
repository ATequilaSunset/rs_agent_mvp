# DIOR Spatial77 拓扑与纯属性专项 · D_graph_board

**运行完成情况**　处理 4/4 题。3 题收到正常结束的最终响应，选板、Gate 和回答共调用 Qwen4 10 次。没有自动重试或全图回退。

**证据复核结论**　选板集合吻合 3/4，保留必要测量 7/13。模型提交内容与参考答案相符 3/4，通过现有校验 3/4，两项同时通过 **3/4**。题库中 4 道参考答案待人工复核。

**专项结论**　纯属性、拓扑与度量联合筛选、掩码相交均完成。中心落入题的模型提出了正确的行列组合，但另选的方向板没有对应计划。严格检查在投影前终止，中心落入这条路径尚未通过端到端验证。本组单列，未并入五题主实验。

## 分类索引

| 题号 | 问法 | 模型选板 | 原始边 → 保留边 | 必要测量 | 校验状态 | 复核 |
|---|---|---|---:|---:|---|---|
| [q0012 · SR35](#q0012) | 最大飞机 | 仅属性 | 1,054 → 0 | 不适用 | `answered` | 命中并通过 |
| [q0065 · SR31](#q0065) | 服务区内车辆 | topology、direction | 713 → — | 0/6 | `invalid_gates` | 未完成 |
| [q0087 · SR29](#q0087) | 完全包含与最近距离 | topology、metric | 241 → 8 | 6/6 | `answered` | 命中并通过 |
| [q0129 · C41](#q0129) | 掩码交集面积 | topology | 163 → 2 | 1/1 | `answered` | 命中并通过 |

## 子图和调用成本

共 3 题生成投影，合计 1,458 → 10 条原始边，减少 99.31%。需要关系证据的 3 题中，2 题保留所有必要测量。纯属性题不计入测量保留率。

全流程实际输入 36,808 token，生成 1,919 token。执行 Gate 和答题时各读取一次完整节点，边数缩减比例不能直接换算为输入节省比例。本次只运行 D。

| 题号 | 选板输入 | Gate 输入 | 答题输入 | 总输入 | 总生成 | 调用耗时 |
|---|---:|---:|---:|---:|---:|---:|
| q0012 | 256 | — | 10,242 | 10,498 | 395 | 54.1 秒 |
| q0065 | 265 | 5,501 | — | 5,766 | 116 | 15.9 秒 |
| q0087 | 274 | 3,696 | 7,008 | 10,978 | 989 | 119.2 秒 |
| q0129 | 277 | 2,899 | 6,390 | 9,566 | 419 | 51.7 秒 |

**读表说明**　选板按集合完全相等计分。必要测量按题意与原始图独立列出，距离和对称夹角按无序对象对计数，方向分水平与垂直两项。边数按原始 V 字典计数，同一距离可能有两条有向记录。校验状态来自程序，语义复核以实际提交为准，解释不能替换错误的答案字段。

**专项口径**　完整包含题需要 3 条交集面积及 3 条距离，交集题需要 1 条交集面积。已知两方面积时，可由交集独立核对包含和相交，故额外的正向标签只记入边数。无有效计划时必要测量记零项保留，边数缩减只计实际生成的投影。进程因 1 题未通过而返回退出码 1，四题均已写入记录。

**看图说明**　点击图片放大。Gate 图按原图节点顺序展示，绿色为已开启组合，橙色为未执行的提案，灰蓝对角线为自身。多板自上而下排列。复核图在图像坐标系中标出蓝色参照和绿色复核目标，圆环标记模型提交的对象。模型只接收文本。

<details>
<summary>运行配置、输入与原始记录</summary>

取自 `/data/lz/Bench/DIOR_Spatial77_20261217/graphs/reviewed_hbb_obb_geometry_v4/inputs.jsonl`，按题库顺序补足四位编号。使用 `f56c0e37` 基础上的本地改动，权重 Qwen4-35B-A3B，六张 A100，温度 0、种子 42、关闭思考。上下文上限 40,960，选板和 Gate 每轮最多生成 1,024，最终回答最多生成 2,048 token。权重加载 221.0 秒，模型调用共 240.8 秒。仅运行下游，固定 `spatial_v2` 标注图并使用原 `spatial_answers_v2` 校验器。

已逐项核对原始输入、Markdown 摘要和按需加载的正文、完整节点与元数据、保留边字典及原始顺序。表中 requirements 按真实请求顺序展示，缺少该字段时用横线表示。题库参考记录仅用于报告复核。

[抽样清单](selection.json) · [原始输入](inputs.jsonl) · [启动与源码哈希](launch.json) · [设备](profile.yaml) · [日志](inference.log) · [运行信息](run/runtime/runtime.json) · [执行汇总](run/summary.json) · [原始答案](run/answers.jsonl) · [计分依据](review_criteria.json) · [评分明细](review.json)

</details>

<a id="q0012"></a>

## q0012 · 最大飞机 · SR35

**原题**　Find the largest airplane.

**中文译文**　找出面积最大的飞机。

| 原图 | 提交与复核 |
|---|---|
| <a href="images/12995.jpg"><img src="images/12995.jpg" width="307" alt="q0012 原图"></a> | <a href="views/q0012.svg"><img src="views/q0012.svg" width="307" alt="q0012 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR35.json)**　`[329, 399, 403, 470]`。
- **[模型提交](run/samples/0001_dior-spatial-SR35/steps.json)**　`o011`，对应 `[329, 399, 403, 470]`。
- **[实际结果](run/samples/0001_dior-spatial-SR35/answer.json)**　纯属性路径只调用两次模型，保留全部节点，未发送关系边。返回框与参考框一致。

**报告复核**　按节点属性中的实例掩码面积复核，最大的是 `o011`，面积为 1,983 平方像素。面积第二大的飞机为 `o003`，有 1,094 平方像素。车辆节点不参与飞机面积排序。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0001_dior-spatial-SR35/steps.json) | 选择 Board | — | 256 / 7 | 4.7 秒 | 仅属性 |
| [第 2 轮](run/samples/0001_dior-spatial-SR35/steps.json) | 回答原题 | — | 10,242 / 388 | 49.4 秒 | o011 |

**[投影记录](run/samples/0001_dior-spatial-SR35/prepared.json)**　纯属性路径，跳过 Gate。

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0001_dior-spatial-SR35/prepared.json) · [完整请求与响应](run/samples/0001_dior-spatial-SR35/steps.json) · [答案与状态](run/samples/0001_dior-spatial-SR35/answer.json) · [配置](run/samples/0001_dior-spatial-SR35/config.json)

**模型解释原文**

Among all 11 airplane objects (o001–o011), o011 has the largest area_px2 at 1983, significantly larger than the next largest airplane o003 at 1094. o012 is excluded as it is a vehicle, not an airplane.

</details>

<a id="q0065"></a>

## q0065 · 服务区内车辆 · SR31

**原题**　How many vehicles are in the service area at the lower left?

**中文译文**　左下方服务区内有多少辆车？

| 原图 | 被拒绝的 Gate 提案 | 提交与复核 |
|---|---|---|
| <a href="images/06113.jpg"><img src="images/06113.jpg" width="307" alt="q0065 原图"></a> | <a href="views/q0065_gate.svg"><img src="views/q0065_gate.svg" width="307" alt="q0065 被拒绝的 Gate 提案"></a> | <a href="views/q0065.svg"><img src="views/q0065.svg" width="307" alt="q0065 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR31.json)**　3 辆。
- **[模型提交](run/samples/0002_dior-spatial-SR31/steps.json)**　选中拓扑、方向两块板，实际只提交中心落入计划。
- **[实际结果](run/samples/0002_dior-spatial-SR31/answer.json)**　Gate 的板名集合与选板轮不一致，未送出关系矩阵。

**错误原因概述**　第 1 轮将“左下方”也选为方向板。第 2 轮已用位置属性定位到正确区域，给出的中心落入 Gate 覆盖所有六辆车，但没有提交方向 Gate。因此整份计划被拒绝。区域定位和候选 ID 局部正确，整题没有得到计数结果。

**报告复核**　左下方服务区是 `o002`。六辆车各需一条到该区域的 `center_in_mask` 实测边。落入区域的车辆为 o004、o005、o006。其余三辆的测量结果均为 false。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0002_dior-spatial-SR31/steps.json) | 选择 Board | — | 265 / 11 | 1.8 秒 | topology、direction |
| [第 2 轮](run/samples/0002_dior-spatial-SR31/steps.json) | 制定 Gate | — | 5,501 / 105 | 14.1 秒 | invalid_gates |

**[投影记录](run/samples/0002_dior-spatial-SR31/prepared.json)**　无有效 Gate。

**未执行的 Gate 原文**

```json
{
  "gates": [
    {
      "board": "topology",
      "layers": ["center_in_mask"],
      "mode": "single_reference",
      "rows": ["o004", "o005", "o006", "o007", "o008", "o009"],
      "columns": ["o002"]
    }
  ]
}
```

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0002_dior-spatial-SR31/prepared.json) · [完整请求与响应](run/samples/0002_dior-spatial-SR31/steps.json) · [答案与状态](run/samples/0002_dior-spatial-SR31/answer.json) · [配置](run/samples/0002_dior-spatial-SR31/config.json)

```json
[
  {
    "stage": "downstream",
    "code": "invalid_gates",
    "message": "Every selected board must have a gate",
    "details": {
      "stage_name": "board_gating"
    }
  }
]
```

</details>

<a id="q0087"></a>

## q0087 · 完全包含与最近距离 · SR29

**原题**　Among the vehicles completely inside the upper service area, which has the shortest center distance to the lower service area?

**中文译文**　在完全位于上方服务区内的车辆中，哪一辆到下方服务区的中心距离最短？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/18404.jpg"><img src="images/18404.jpg" width="307" alt="q0087 原图"></a> | <a href="views/q0087_gate.svg"><img src="views/q0087_gate.svg" width="307" alt="q0087 Gate 行列"></a> | <a href="views/q0087.svg"><img src="views/q0087.svg" width="307" alt="q0087 提交与复核"></a> |

- **[参考答案](references/dior-spatial-SR29.json)**　`[522, 278, 536, 290]`。
- **[模型提交](run/samples/0003_dior-spatial-SR29/steps.json)**　`o002`，对应 `[522, 278, 536, 290]`。
- **[实际结果](run/samples/0003_dior-spatial-SR29/answer.json)**　一次 Gate 调用提交两组行列。拓扑板和度量板各保留同样的三辆车，分别指向上方与下方服务区。合并后的 8 条原边包括 3 条交集测量、2 条完整包含记录和 3 条中心距离。模型选中 o002，参考框完全一致。

**报告复核**　按 HBB 中心纵坐标，上方服务区为 `o004`，下方为 `o005`。交集面积等于车辆自身掩码面积时满足完全包含。上方区域包含 `o001` 和 `o002`，两者到下方区域的距离分别为 317.89、301.97 像素。`o003` 距离更短但与上方区域交集为 0，不能入选。

| 车辆 | 自身面积 px² | 与上方区域交集 px² | 到下方区域中心 px |
|---|---:|---:|---:|
| o001 | 233 | 233 | 317.89 |
| o002 | 112 | 112 | 301.97 |
| o003 | 218 | 0 | 82.47 |

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0003_dior-spatial-SR29/steps.json) | 选择 Board | — | 274 / 11 | 1.7 秒 | topology、metric |
| [第 2 轮](run/samples/0003_dior-spatial-SR29/steps.json) | 制定 Gate | — | 3,696 / 90 | 11.6 秒 | topology 3 × 1，metric 3 × 1 |
| [第 3 轮](run/samples/0003_dior-spatial-SR29/steps.json) | 回答原题 | — | 7,008 / 888 | 105.8 秒 | o002 |

**[投影记录](run/samples/0003_dior-spatial-SR29/prepared.json)**　topology · single_reference · mask_inside，行 o001, o002, o003，列 o004。metric · single_reference · dist_center_px，行 o001, o002, o003，列 o005。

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
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0003_dior-spatial-SR29/prepared.json) · [完整请求与响应](run/samples/0003_dior-spatial-SR29/steps.json) · [答案与状态](run/samples/0003_dior-spatial-SR29/answer.json) · [配置](run/samples/0003_dior-spatial-SR29/config.json)

**模型解释原文**

o004 is the upper service area (center y=263.5) and o005 is the lower service area (center y=579.0). Vehicles completely inside o004 are o001 (mask_inside, intersection=233=area) and o002 (mask_inside, intersection=112=area). o003 has intersection=0 with o004, so it is not inside. Among o001 and o002, o002 has the shorter center distance to o005 (301.97 px vs 317.89 px).

</details>

<a id="q0129"></a>

## q0129 · 掩码交集面积 · C41

**原题**　What is the intersection area of the overpass instance mask and the road-region mask in the image plane, in square pixels?

**中文译文**　在图像平面上，立交桥实例掩码与道路区域掩码的交集面积是多少平方像素？

| 原图 | Gate 行列 | 提交与复核 |
|---|---|---|
| <a href="images/18655.jpg"><img src="images/18655.jpg" width="307" alt="q0129 原图"></a> | <a href="views/q0129_gate.svg"><img src="views/q0129_gate.svg" width="307" alt="q0129 Gate 行列"></a> | <a href="views/q0129.svg"><img src="views/q0129.svg" width="307" alt="q0129 提交与复核"></a> |

- **[参考答案](references/dior-spatial-C41.json)**　61,647 平方像素。
- **[模型提交](run/samples/0004_dior-spatial-C41/steps.json)**　61,647 平方像素，操作为 `intersection`。
- **[实际结果](run/samples/0004_dior-spatial-C41/answer.json)**　立交桥和道路区域的相交标签与交集面积同时保留。模型按实测交集值作答，通过校验。

**报告复核**　立交桥 `o004` 的掩码面积是 61,659 平方像素，道路区域 `r_road001` 是 307,132 平方像素。原始 `intersection_area_px2` 对称测量值为 61,647 平方像素，较立交桥自身面积小 12 平方像素。

| 轮次 | 动作 | requirements | 输入 / 生成 token | 耗时 | 输出 |
|---|---|---|---:|---:|---|
| [第 1 轮](run/samples/0004_dior-spatial-C41/steps.json) | 选择 Board | — | 277 / 9 | 1.4 秒 | topology |
| [第 2 轮](run/samples/0004_dior-spatial-C41/steps.json) | 制定 Gate | — | 2,899 / 43 | 5.9 秒 | topology 1 × 1 |
| [第 3 轮](run/samples/0004_dior-spatial-C41/steps.json) | 回答原题 | — | 6,390 / 367 | 44.4 秒 | 61,647 平方像素 |

**[投影记录](run/samples/0004_dior-spatial-C41/prepared.json)**　topology · single_reference · mask_intersects，行 o004，列 r_road001。

### topology / mask_intersects

| 主体 / 参照 | r_road001 |
|---|---|
| o004 | mask_intersects |

### topology / intersection_area_px2 (pixel^2)

| 主体 / 参照 | r_road001 |
|---|---|
| o004 | 61647 |

<details>
<summary>原始记录、模型解释和校验反馈</summary>

[选板与投影](run/samples/0004_dior-spatial-C41/prepared.json) · [完整请求与响应](run/samples/0004_dior-spatial-C41/steps.json) · [答案与状态](run/samples/0004_dior-spatial-C41/answer.json) · [配置](run/samples/0004_dior-spatial-C41/config.json)

**模型解释原文**

The overpass instance mask (o004) and the road-region mask (r_road001) have a measured intersection of 61647 pixel^2, as recorded in the intersection_area_px2 edge. The overpass area is 61659 px², so nearly all of the overpass mask overlaps with the road region.

</details>
