# GT 图的 V 投影：同八题 A/B/C 历史配对

本轮只改变 TEXT.V：保留全部 E/原顺序、query、每组原 system/知识区块和生成参数。参照与目标类别只由 query+E 及现有类别别名确定，不读取 gold 参照或答案用于投影。
保留所有目标类别候选（排除参照自身）→参照物的所有已有关系类型及原 V 相对顺序；没有按方位、距离或 top-k 预筛候选，也没有只保留正确目标。

全部65个GT对象不变，V 总数 3497 → 187。

## 集合正确题数

| 条件 | 历史全V（完整8题） | 投影V（完整8题） | 有效历史配对：全V→投影V |
|---|---:|---:|---|
| A 原输入 | 5/8 | 8/8 | 5/7 → 7/7 |
| B 固定流程 | 6/8 | 6/8 | 6/8 → 6/8 |
| C 检索规则 | 6/8 | 8/8 | 6/8 → 8/8 |

表中为统一去唯一外层 Markdown 围栏后的辅助集合评分；严格原始 JSON 另存 summary.json 和各条件 aggregate。评分保留失败在完整八题分母中，不修复 ID。
全V使用上一轮历史响应，没有重新采样全V。两轮同模型配置、seed和4096输出预算，但并非同一服务内的新鲜全V/投影V随机交错试验。
历史19503-A客户端中断，无可评分响应；该项保留在完整八题结果，但不能把投影输出当作相对历史模型错误的改进。历史15114-A输出预算耗尽，保留为同预算下的生成失败并单列。
三组共同有历史配对的子集为 7 题，见 common_historical_pair_sample_ids；不依据正确性删题。

## 逐题结构与结果

| 图 | 参照/候选数 | V全量→投影 | A | B | C |
|---|---|---|---|---|---|
| [15114](samples/dior-15114-distance_top_k/projection_structure.png) | o002 / 19 | 1683 → 60 | 长度上限 → 正确 | 错 → 错 | 错 → 正确 |
| [16924](samples/dior-16924-distance_top_k/projection_structure.png) | o002 / 4 | 119 → 16 | 正确 → 正确 | 正确 → 正确 | 正确 → 正确 |
| [17147](samples/dior-17147-distance_top_k/projection_structure.png) | o004 / 2 | 48 → 8 | 正确 → 正确 | 正确 → 正确 | 正确 → 正确 |
| [18001](samples/dior-18001-distance_top_k/projection_structure.png) | o005 / 4 | 102 → 14 | 正确 → 正确 | 正确 → 正确 | 正确 → 正确 |
| [15776](samples/dior-15776-distance_top_k/projection_structure.png) | o001 / 1 | 6 → 3 | 正确 → 正确 | 正确 → 正确 | 正确 → 正确 |
| [18609](samples/dior-18609-distance_top_k/projection_structure.png) | o001 / 2 | 24 → 8 | 错 → 正确 | 正确 → 正确 | 正确 → 正确 |
| [19503](samples/dior-19503-distance_top_k/projection_structure.png) | o006 / 19 | 1507 → 74 | 中断 → 正确 | 错 → 错 | 错 → 正确 |
| [19996](samples/dior-19996-distance_top_k/projection_structure.png) | o001 / 1 | 8 → 4 | 正确 → 正确 | 正确 → 正确 | 正确 → 正确 |

## 输入开销

| 条件 | 全V总输入tokens | 投影V总输入tokens | 投影输出tokens |
|---|---:|---:|---:|
| A 原输入 | 71138 | 8301 | 5878 |
| B 固定流程 | 71914 | 9077 | 5745 |
| C 检索规则 | 96892 | 34055 | 5261 |

## 适用范围和解释

Qwen3-32B、BF16/TP=2、deepseek_r1、think=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=4096。每条件一次采样、无自动重试，不根据正确性重采样。
程序已从 query+E 完成参照物定位和候选类别限定，再做 V 投影。这是问题相关输入组织的整体效果，不再单独衡量 LLM 是否自行定位了参照物。参照选择在生成后与标注离线核验，不能把 gold 当作前处理。
只支持当前已验证的单参照直接几何距离题。未知语法、参照不唯一或并列会拒绝投影，不任取第一个；多参照、嵌套关系、候选间朝向比较需要单独保留相关路径。
当前保留所有 E，因此参照极值选择仍可由模型复核；程序没有替模型计算方位合格集合或距离top-k。删除的边为不参与这道直接几何问题的其他对象对关系，所需候选→参照事实全部保留。
这是一批已见样本、单seed的诊断，知识库仍为冻结v0.1.0，无检索修复。不能把结果当作未见测试泛化保证。

## 文件入口

- [全V与投影V结果矩阵](full_vs_star_matrix.png)
- [本轮8题框总览](all_samples_overview.png)
- [全部投影输入](star_graphs.jsonl)
- [各题参照、全部候选及保留边索引](projection_summary.json)
- [请求计划与参数](plan.json)
- [结果汇总](summary.json)
- [校验](validation.json)
每题目录保留原XML、E到XML映射、完整标注图、投影结构图、实际检索内容，以及A/B/C的请求、响应、思考文本、最终答案和严格/辅助评分。
准备：`python scripts/run_kb_gt_star_test8.py --prepare-only`；后台执行：`python scripts/run_kb_gt_star_test8.py --detach`；离线重绘：`python scripts/run_kb_gt_star_test8.py --render-only`。

## 本轮观察

精简V后A、C均8/8，B为6/8；24个新回复全部stop且为合法JSON。A的有效历史7对从5/7到7/7；B为6/8到6/8；C为6/8到8/8。A的历史中断不计为模型错误改善，15114历史输出上限单列。详见 [结果分析](analysis.md)。

原65个GT对象不变，边从3497减到187。A组总输入tokens减少88.33%，C组减少64.85%。程序预先定位参照是本次预处理的一部分；该结果不代表LLM独立参照定位的能力。
