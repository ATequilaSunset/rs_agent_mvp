# 32 题下游知识库实验：人工复核包

当前阶段仅选题并制作人工核验材料，未运行 LLM，未修改知识库、投影器、原图、XML 或任务 JSON。

入口：[图文复核页面](index.html)、[可填写的 CSV 清单](review_checklist.csv)。总览：[1–8](overview_01.jpg)、[9–16](overview_02.jpg)、[17–24](overview_03.jpg)、[25–32](overview_04.jpg)。页面支持搜索、复核标记和导出 JSON；浏览器本地暂存需下载后保存，CSV 初始结论全部为待核查。

## 选择依据与历史使用

来源为 `gold_category/test` 两个多目标组中全部 39 道有正确标注的题，每题一张不同图片。保留全部 26 道未参加既往专项下游实验的题，再加 6 个已见诊断对照：13993、15114、19503、20702、21994、23416。排除 12995、15776、16924、17147、18001、18609、19996；这些均已参加专项实验，本次不重复简单对照。

全部 39 题曾参与历史 dior39 端到端评估。因此“未做专项下游对照”不等于完全未见。后续报告应分开统计 26 题与 6 个已见对照，并报告全部 32 题；不能将这批样本描述为严格未见测试集。

样本成员在读取答案进行几何自检之前固定，未依据模型正确性、答案匹配结果或投影器是否支持来删题。来源与 ID 清单在 [selection.json](selection.json)，统计在 [statistics.json](statistics.json)。复核后如需替换问题或修正标注，应另存版本并保留变更原因。

## 输入与复核口径

每题保留原始图片字节、完整 XML 的全部对象、原始问题与答案 JSON。23416 使用完整 19 个 XML 对象，没有删除顶部船。19665 保留全部 151 个对象。人工复核图黄色为标注参照物、绿色为标注答案、蓝色为其他对象；这是标注辅助图，不是模型预测。ID 按 XML 顺序生成，可能与旧检测图不同。

`source_task.json`、答案框、参照物标签和 selection_rule 仅用于人工复核与后续离线评分，不应作为 TEXT 的场景标签或提示输入模型。后续输入应从完整 XML 构建 E/V；采用精简 V 时保留全部 E 和全部目标类别候选到参照物的所需关系，不按答案、方位或 top-k 预筛候选。本阶段没有生成推理请求。

逐题检查：原图是否正确且清晰；相关对象是否漏标/错标/框错；问题是否唯一指定参照物；方向是否遵守中心相对参照框边界的定义；距离采用该题规定的口径；答案数量、排序和并列规则是否明确。13993、19031 的无方位题规定中心到中心距离，不能套用有方位题的中心到框距离。16177 含显式并列条件。当前投影器的语法覆盖需独立核查，不能把不支持语法混算成 LLM 推理错误。

每题 `cases/<sample_id>/` 包含 `original.jpg`、`annotation.xml`、`source_task.json`、`all_xml_objects.json`、`review_metadata.json`、`gt_annotations.png`、`review.png`。人工复核阶段不修改这些来源快照。

## 32 道问题

| 序号 | 图号与标注图 | 历史使用 | 全部对象数 | 原始问题 |
|---|---|---|---:|---|
| 1 | [12746](cases/dior-12746-distance_top_k/review.png) | 未做专项下游对照 | 5 | 找到那辆车左上方最远的一块棒球场。 |
| 2 | [13993](cases/dior-13993-distance_top_k/review.png) | 已见诊断对照 | 3 | 找到距离最上方那辆车最远的一辆车。 |
| 3 | [14229](cases/dior-14229-distance_top_k/review.png) | 未做专项下游对照 | 3 | 找到最下方那辆车的上方最远的一辆车。 |
| 4 | [14333](cases/dior-14333-distance_top_k/review.png) | 未做专项下游对照 | 7 | 找到最上方那台风力发电机的左侧最近的三台风力发电机。 |
| 5 | [15114](cases/dior-15114-distance_top_k/review.png) | 已见诊断对照 | 22 | 找到最左侧那个港口右上方最远的两艘船。 |
| 6 | [15231](cases/dior-15231-distance_top_k/review.png) | 未做专项下游对照 | 19 | 找到最上方那个网球场右下方最近的两辆车。 |
| 7 | [15514](cases/dior-15514-distance_top_k/review.png) | 未做专项下游对照 | 15 | 找到立交桥右上方最近的三块棒球场。 |
| 8 | [15567](cases/dior-15567-distance_top_k/review.png) | 未做专项下游对照 | 4 | 找到最上方那块棒球场右侧最远的一块棒球场。 |
| 9 | [15972](cases/dior-15972-distance_top_k/review.png) | 未做专项下游对照 | 6 | 找到体育场上方最远的三块网球场。 |
| 10 | [16177](cases/dior-16177-distance_top_k/review.png) | 未做专项下游对照 | 11 | 找到最上方那个篮球场（并列时选最左侧的）左侧最远的三块网球场。 |
| 11 | [16269](cases/dior-16269-distance_top_k/review.png) | 未做专项下游对照 | 8 | 找到最上方那个高速公路收费站右侧最远的两辆车。 |
| 12 | [16407](cases/dior-16407-distance_top_k/review.png) | 未做专项下游对照 | 4 | 找到田径场下方最远的一座立交桥。 |
| 13 | [16964](cases/dior-16964-distance_top_k/review.png) | 未做专项下游对照 | 3 | 找到最上方那艘船右侧最近的一艘船。 |
| 14 | [18404](cases/dior-18404-distance_top_k/review.png) | 未做专项下游对照 | 5 | 找到最下方那个高速公路服务区上方最近的一辆车。 |
| 15 | [18523](cases/dior-18523-distance_top_k/review.png) | 未做专项下游对照 | 5 | 找到最上方那台风力发电机的左侧最远的两台风力发电机。 |
| 16 | [18717](cases/dior-18717-distance_top_k/review.png) | 未做专项下游对照 | 6 | 找到田径场右侧最近的一块棒球场。 |
| 17 | [18932](cases/dior-18932-distance_top_k/review.png) | 未做专项下游对照 | 3 | 找到体育场左侧最近的一块田径场。 |
| 18 | [18977](cases/dior-18977-distance_top_k/review.png) | 未做专项下游对照 | 5 | 找到田径场右上方最近的一块网球场。 |
| 19 | [19031](cases/dior-19031-distance_top_k/review.png) | 未做专项下游对照 | 4 | 找到距水坝最近的两座桥梁。 |
| 20 | [19099](cases/dior-19099-distance_top_k/review.png) | 未做专项下游对照 | 9 | 找到最上方那辆车的右下方最远的三辆车。 |
| 21 | [19359](cases/dior-19359-distance_top_k/review.png) | 未做专项下游对照 | 14 | 找到最下方那辆车的左上方最远的三艘船。 |
| 22 | [19503](cases/dior-19503-distance_top_k/review.png) | 已见诊断对照 | 20 | 找到最下方那艘船的左上方最近的三艘船。 |
| 23 | [19665](cases/dior-19665-distance_top_k/review.png) | 未做专项下游对照 | 151 | 找到最下方那艘船的左下方最近的三辆车。 |
| 24 | [20266](cases/dior-20266-distance_top_k/review.png) | 未做专项下游对照 | 6 | 找到最上方那艘船右下方最近的一艘船。 |
| 25 | [20702](cases/dior-20702-distance_top_k/review.png) | 已见诊断对照 | 3 | 找到最上方那辆车左下方最远的一辆车。 |
| 26 | [21481](cases/dior-21481-distance_top_k/review.png) | 未做专项下游对照 | 32 | 找到立交桥的左上方最近的两块网球场。 |
| 27 | [21763](cases/dior-21763-distance_top_k/review.png) | 未做专项下游对照 | 7 | 找到最上方那个港口的左下方最远的两处港口。 |
| 28 | [21994](cases/dior-21994-distance_top_k/review.png) | 已见诊断对照 | 7 | 找到最上方那艘船的下方最远的一艘船。 |
| 29 | [22173](cases/dior-22173-distance_top_k/review.png) | 未做专项下游对照 | 5 | 找到立交桥下方最远的一辆车。 |
| 30 | [23095](cases/dior-23095-distance_top_k/review.png) | 未做专项下游对照 | 6 | 找到最下方那艘船的下方最近的两座储罐。 |
| 31 | [23299](cases/dior-23299-distance_top_k/review.png) | 未做专项下游对照 | 2 | 找到最下方那座水坝上方最近的一座水坝。 |
| 32 | [23416](cases/dior-23416-distance_top_k/review.png) | 已见诊断对照 | 19 | 找到那辆车的左下方最近的三艘船。 |

## 离线自检与正式运行前待办

32 题的参照物和答案框均精确存在原 XML；逐题依 selection_rule 计算的目标集合、顺序均与 gold 匹配。这是标注一致性检查，不是 LLM 实验结果，也不替代人工确认漏标或图像语义。详见 [geometry_audit.json](geometry_audit.json)。

现有精简 V 解析器支持 27/32 题。13993、19031 的参照前缀，16177 的括号并列条款，以及 16269、18404 的高速公路 XML 类别映射需要适配后才能正式运行；本次未修改这些实现。保留全部 32 题，不把输入适配失败当作 LLM 错误。19665 的第 3/4 名距离差仅约 0.0263 像素，应重点人工核查。
