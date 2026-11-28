# DIOR 中心相对位置数据集：50 题

已构建 50 道题、50 张不同原生 DIOR test 图片。包含 **10 题纯方位筛选、40 题方位加距离筛选（最近 20、最远 20）**，没有包含任务。方位与距离全部使用对象中心点。全部 488 个原 XML 对象保留，没有按答案删对象。

入口：[逐题图文检查](index.html)、[人工复核 CSV](review_checklist.csv)、[统计](statistics.json)、[校验](validation.json)、[AI 视觉初筛记录](curation/ai_visual_review_summary.json)。逐题图位于 `samples/dior-center-<image_id>/review.png`，中心几何与全部候选表位于 `center_geometry.png`，13 张总览位于 `overviews/`。

## 中心点规则

原图左上角为原点，x 向右、y 向下。中心为 `[(xmin+xmax)/2,(ymin+ymax)/2]`。

- 左/右：候选中心 x 小于/大于参照中心 x。
- 上/下：候选中心 y 小于/大于参照中心 y。
- 左上、右上、左下、右下：对应的两个不等式同时成立，不按八个角度扇区划分。
- 单轴方位是半平面，不额外限制另一轴；也不要求候选框整体越过参照框边界。
- 最近/最远统一用中心到中心欧氏距离；先筛方位，再取 top-k。最近按距离升序、最远按距离降序；纯方位“所有”按原 XML/E 顺序输出。参照物自身排除。
- “最上/最下/最左/最右”的参照物按中心极值确定，参照近似并列的候选题在选题阶段排除，不引入样本专属答案提示。

完整协议见 [task_spec.json](task_spec.json) 与 [system_prompt.txt](system_prompt.txt)。框沿用原 HBB 像素坐标，不做归一化、1-based/0-based 转换或重画。

## 12995：与历史截图编号的关系

你的判断成立。历史检测图以 o006 为参照，按新中心口径，最近两架按近到远为 **o005、o002**，距离约 77.125、104.576 像素；因此集合就是你指出的 o002/o005。

本数据集统一使用原 XML 顺序生成对象 ID，原 XML 中参照是 **o003**，对应答案按近到远为 **o004、o002**，距离约 77.435、102.398 像素。历史 o005 对应这里的 XML o004。编号变化不代表目标变化。核验见 [12995 中心几何图](samples/dior-center-12995/center_geometry.png) 与 [编号/数值对照](curation/12995_center_semantics_check.json)。

这是新的判定口径，旧框边界方向规则和旧 gold 不能直接沿用。原有 `knowledge_base/rs_graph_qa/v0.1.0` 含旧几何规则，后续知识库实验需先按本协议对齐通用规则；本次没有修改旧知识库或旧实验。

## 数据来源与筛选

来源为 `/data/lz/DIOR/JPEGImages-test/`、`Annotations/Horizontal Bounding Boxes/`，划分以 `ImageSets/Main/test.txt` 为准。原生 test 共 11738 图，图片/XML 一一对应，train/val/test 编号不重合。源审计排除了 19 个图像/XML 尺寸不一致场景和 3 个零面积框场景，未使用旧检测预测、模型回答或旧生成 gold 来构造新答案。

保留 12995 作为用户举例的已见规则控制，其余 **49 张没有进入前述 samples650/test 的 50 图池**。这仅描述本地实验历史，不宣称模型预训练从未见过 DIOR。

自动筛选要求参照极值间隔至少 20px、相关候选中心对方位分界轴的间隔至少 8px、相关框短边至少 12px；避免参照/目标中心落入对方大框。距离 top-k 边界间隔至少 `max(10px, 5%×边界距离)`，已选答案的相邻距离也留出间隔。这些是选题质量门槛，不改变关系的严格中心不等式。12995 的贴边参照作为用户要求的已见控制保留，已单独记录。

AI 对实际原图、标注和中心几何图进行视觉初筛，已检查 60 个候选，替换了 10 个有漏标/局部框/实例不清疑点的场景；拒收理由和图件在 [替换记录](curation/replacements.json) 与 `curation/rejected_*` 中。最终 50 题 AI 初筛均通过，**人工复核状态仍为待确认**，不把 XML/数学自洽等同于人工确认完全无漏标。原 XML 全部缺少 difficult/truncated/occluded 字段，未据此声称没有遮挡或难例。

目标类别配额为 网球场 6、棒球场 6、船 6、篮球场 6、车 6、风力发电机 6、飞机 6、储罐 6、桥梁 2。初始对象数层配额在视觉替换时允许让位于标注清晰度，最终分布以 statistics.json 为准。没有按 LLM 答题表现选题，本次未调用 LLM。

## 文件与模型输入

| 文件 | 用途 |
|---|---|
| `inputs.jsonl` | 50 道问题及图片/TEXT 路径，不含答案 |
| `graph.jsonl` | 下游直接输入：新中心协议 system + query + TEXT；E 保留全部对象，V 保留全部目标类别候选→参照物的方向与中心距离，不按方位或 top-k 预筛 |
| `full_graphs.jsonl` | 同一 query/E 的全部有向对象对中心关系，可做全量 V 对照 |
| `ground_truth.jsonl` | 离线答案、参照和选择规则；不送入模型 |
| `tasks.jsonl` | 离线任务分层、候选和质量间隔；不送入模型 |
| `samples/*/original.jpg`, `annotation.xml` | 原图与完整 XML 的逐字节副本 |
| `samples/*/all_xml_objects.json` | 全对象、原类别/规范类别、bbox、中心和 XML 顺序 |
| `samples/*/TEXT.json`, `full_TEXT.json` | 两种 TEXT，与 JSONL 实际输入一致 |
| `samples/*/question.json`, `answer.json`, `task.json` | 题目、离线答案、任务配置 |
| `samples/*/review_metadata.json` | 来源哈希、全部候选证据、初筛状态 |
| `review.png`, `gt_annotations.png`, `center_geometry.png` | 人工核验图，不是模型预测，也不作为下游模型输入 |
| `manifest.json`, `validation.json`, `token_counts.json` | 版本、哈希、独立 query/XML/图/答案一致性校验与输入长度 |

主输入 graph.jsonl 的最大输入长度为 **2220 tokens**（本地 Qwen3-32B thinking 模板，仅分词未推理），加 4096 输出预算可放入 40960 上下文。其他提示或知识条目加入后需重新计数。

主图的参照投影已由程序完成，并通过 query+E 独立核验；它用于检查候选的方位筛选和排序，不能单独代表 LLM 自行寻找参照物的能力。评估建议以全部 50 题的目标集合完全正确率为主，将严格 JSON、对象选择和距离顺序分别报告，见 [evaluation_spec.json](evaluation_spec.json)。

用当前服务器解释器校验：

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP/dataset/DIOR_center_relative_50
/data/wgq/anaconda3/envs/rs_agent/bin/python validate_dataset.py
```

固定 50 题的来源/选题计划在 `curation/sample_plan.json`；`materialize.py` 从该计划重建产物，`curate.py` 仅用于重新选题，默认不会覆盖已有计划。源审计可由 `scan_sources.py` 复现。后续调整直接在本目录修改并同步清单、图件和 manifest。

## 50 道问题

| 序号 | 图号与核验图 | 题型 | 问题 |
|---|---|---|---|
| 1 | [11896](samples/dior-center-11896/review.png) | 纯方位 | 标出最上方那块棒球场左下方的所有网球场。 |
| 2 | [12011](samples/dior-center-12011/review.png) | 纯方位 | 标出那块田径场上方的所有棒球场。 |
| 3 | [12091](samples/dior-center-12091/review.png) | 方位+距离 | 找到那个篮球场右侧最远的三块网球场。 |
| 4 | [12129](samples/dior-center-12129/review.png) | 方位+距离 | 找到最下方那艘船左侧最远的一艘船。 |
| 5 | [12301](samples/dior-center-12301/review.png) | 纯方位 | 标出最左侧那个篮球场下方的所有篮球场。 |
| 6 | [19963](samples/dior-center-19963/review.png) | 方位+距离 | 找到最左侧那座储罐下方最远的三辆车。 |
| 7 | [15624](samples/dior-center-15624/review.png) | 方位+距离 | 找到最左侧那个篮球场右下方最近的两个篮球场。 |
| 8 | [12758](samples/dior-center-12758/review.png) | 方位+距离 | 找到最左侧那台风力发电机上方最远的两台风力发电机。 |
| 9 | [12938](samples/dior-center-12938/review.png) | 纯方位 | 标出最上方那座储罐右下方的所有棒球场。 |
| 10 | [12995](samples/dior-center-12995/review.png) | 方位+距离 | 找到最上方那架飞机左下方最近的两架飞机。 |
| 11 | [12996](samples/dior-center-12996/review.png) | 方位+距离 | 找到最右侧那座储罐左上方最远的一座储罐。 |
| 12 | [13775](samples/dior-center-13775/review.png) | 方位+距离 | 找到最下方那架飞机右上方最近的一架飞机。 |
| 13 | [13930](samples/dior-center-13930/review.png) | 方位+距离 | 找到那个篮球场左下方最远的两块网球场。 |
| 14 | [14171](samples/dior-center-14171/review.png) | 方位+距离 | 找到最左侧那座储罐上方最远的一座储罐。 |
| 15 | [14431](samples/dior-center-14431/review.png) | 方位+距离 | 找到最上方那艘船左下方最远的三艘船。 |
| 16 | [14511](samples/dior-center-14511/review.png) | 方位+距离 | 找到最上方那架飞机下方最近的两辆车。 |
| 17 | [14515](samples/dior-center-14515/review.png) | 方位+距离 | 找到那个篮球场右上方最近的三块网球场。 |
| 18 | [14525](samples/dior-center-14525/review.png) | 方位+距离 | 找到那个篮球场左侧最远的三块网球场。 |
| 19 | [14762](samples/dior-center-14762/review.png) | 方位+距离 | 找到最左侧那台风力发电机右上方最近的三台风力发电机。 |
| 20 | [15347](samples/dior-center-15347/review.png) | 方位+距离 | 找到最右侧那辆车左上方最近的一艘船。 |
| 21 | [15481](samples/dior-center-15481/review.png) | 方位+距离 | 找到最右侧那架飞机左上方最近的两架飞机。 |
| 22 | [16236](samples/dior-center-16236/review.png) | 纯方位 | 标出最右侧那块网球场右侧的所有篮球场。 |
| 23 | [16718](samples/dior-center-16718/review.png) | 方位+距离 | 找到最下方那台风力发电机左侧最近的三台风力发电机。 |
| 24 | [16842](samples/dior-center-16842/review.png) | 方位+距离 | 找到最上方那台风力发电机右下方最远的三台风力发电机。 |
| 25 | [12169](samples/dior-center-12169/review.png) | 纯方位 | 标出最左侧那辆车右上方的所有船。 |
| 26 | [17162](samples/dior-center-17162/review.png) | 方位+距离 | 找到最上方那艘船上方最近的两辆车。 |
| 27 | [17390](samples/dior-center-17390/review.png) | 方位+距离 | 找到最下方那架飞机右侧最近的两辆车。 |
| 28 | [17448](samples/dior-center-17448/review.png) | 纯方位 | 标出最上方那个篮球场右侧的所有篮球场。 |
| 29 | [17617](samples/dior-center-17617/review.png) | 方位+距离 | 找到最左侧那台风力发电机右上方最远的三台风力发电机。 |
| 30 | [12223](samples/dior-center-12223/review.png) | 方位+距离 | 找到最下方那块网球场上方最近的两个篮球场。 |
| 31 | [18351](samples/dior-center-18351/review.png) | 方位+距离 | 找到图中最上方那艘船右下方、距离这艘船最远的两辆车。 |
| 32 | [18655](samples/dior-center-18655/review.png) | 方位+距离 | 找到那座立交桥右下方最远的一辆车。 |
| 33 | [18673](samples/dior-center-18673/review.png) | 纯方位 | 标出那块田径场下方的所有棒球场。 |
| 34 | [18715](samples/dior-center-18715/review.png) | 方位+距离 | 找到那座立交桥右侧最近的三台风力发电机。 |
| 35 | [19387](samples/dior-center-19387/review.png) | 方位+距离 | 找到最左侧那架飞机右下方最近的两架飞机。 |
| 36 | [19783](samples/dior-center-19783/review.png) | 方位+距离 | 找到最右侧那座储罐左上方最远的一座储罐。 |
| 37 | [23241](samples/dior-center-23241/review.png) | 方位+距离 | 找到那座体育场左侧最近的三座桥梁。 |
| 38 | [20223](samples/dior-center-20223/review.png) | 方位+距离 | 找到最右侧那座储罐左下方最远的一座储罐。 |
| 39 | [19748](samples/dior-center-19748/review.png) | 方位+距离 | 找到最下方那座储罐左上方最近的两座储罐。 |
| 40 | [20496](samples/dior-center-20496/review.png) | 方位+距离 | 找到那块田径场左侧最近的两块棒球场。 |
| 41 | [15897](samples/dior-center-15897/review.png) | 方位+距离 | 找到最下方那辆车左侧最远的两座桥梁。 |
| 42 | [20899](samples/dior-center-20899/review.png) | 方位+距离 | 找到最左侧那架飞机下方最远的一架飞机。 |
| 43 | [21589](samples/dior-center-21589/review.png) | 方位+距离 | 找到最上方那架飞机右下方最近的一架飞机。 |
| 44 | [22071](samples/dior-center-22071/review.png) | 纯方位 | 标出最右侧那个篮球场左下方的所有篮球场。 |
| 45 | [22225](samples/dior-center-22225/review.png) | 方位+距离 | 找到那个篮球场右侧最远的三艘船。 |
| 46 | [22570](samples/dior-center-22570/review.png) | 方位+距离 | 找到最右侧那块棒球场左上方最近的一块棒球场。 |
| 47 | [22795](samples/dior-center-22795/review.png) | 方位+距离 | 找到最左侧那块棒球场右上方最远的一块棒球场。 |
| 48 | [22841](samples/dior-center-22841/review.png) | 方位+距离 | 找到那个篮球场上方最近的一艘船。 |
| 49 | [22915](samples/dior-center-22915/review.png) | 方位+距离 | 找到最上方那座储罐右下方最远的一座储罐。 |
| 50 | [23259](samples/dior-center-23259/review.png) | 纯方位 | 标出那块棒球场左下方的所有网球场。 |

## 本目录内人工反馈修订

本目录原地修订为数据版本1.0.1：21628因半场/整场计数粒度混用移出，补入15624（8个完整双篮球场）；18351明确为“找到图中最上方那艘船右下方、距离这艘船最远的两辆车。”并同步below→right_below，答案仍为o006、o005。方向分布更新为下方5、右下方8，其他方向不变；其余48题保留。18351全候选绝对轴差为0（上方被排除车o003与船同x），合格集合及完整判定最小间隔均39px，作为人工指定问法修订记录，而不隐瞒原初筛门槛例外。

详细变更见 [user_revisions.json](curation/user_revisions.json)。修订只更新当前目录，没有新建数据集版本目录。
