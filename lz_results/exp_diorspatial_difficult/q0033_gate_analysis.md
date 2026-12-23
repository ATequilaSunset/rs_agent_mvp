# q0033 的 Gate 为什么停止了

**直接原因**　[指定报告中的 q0033](q0004_q0019_q0028_q0033_gate/report.md#q0033) 已定位两个参照，模型却把正确的关闭动作写进了 `needs_evidence` 说明。程序只收到了停止信号，没有收到可执行的 `gates`。未投影，未调用答题模型。[原始响应](q0004_q0019_q0028_q0033_gate/run1/originals/samples/0004_dior-difficult-SC-X05/steps.json) · [定位及错误记录](q0004_q0019_q0028_q0033_gate/run1/originals/samples/0004_dior-difficult-SC-X05/prepared.json)

**相同故障共 0 题**　[首轮 33 题](report_before_answer_xgrammar.md)中，6 题走节点工具，27 题调用 Gate，27 次均提交了 `gates`。其中 2 题在定位校验时停止。逐项核对[合并报告](report.md)中被替换的 9 题，所提交的 Gate JSON 与首轮一致。这些记录来自不同版本，不能据此估算新 Gate 的误报率。

## 一道题的两个排除条件

1. “From the other tennis courts” 限制谁能成为答案。7 个球场中，最上方 o007 和最左侧 o002 只能作为参照。先关闭这两行，保留这两列，矩阵为 5 × 2。
2. 对剩下的 5 个候选，保留到 o007 的中心距 **≤ 325 px** 的对象，再排除到 o002 的中心距 **≤ 275 px** 的对象。两步合起来要求第一列 ≤ 325、第二列 > 275。距离过滤属于答题阶段。
3. 首轮两条关系描述写对了，主体描述却把第一个条件也写成了排除。Gate 的解释关注初始候选中仍有两个参照。此时的 7 行是待筛选全集，定位记录 `errors={}`。模型在解释末尾正确指出应关闭两条参照行，但输出分支仍是 `needs_evidence`。

| 候选 | 至 o007（px） | 至 o002（px） | 核对 |
|---|---:|---:|---|
| o001 | 256.63 | 413.40 | **保留** |
| o003 | 583.41 | 552.59 | 第一步未入选 |
| o004 | 497.30 | 412.44 | 第一步未入选 |
| o005 | 398.25 | 552.77 | 第一步未入选 |
| o006 | 268.27 | 149.01 | 第二步排除 |

以上为[参考测量](references/dior-difficult-SC-X05_source.json)复核。首次 Gate 没有输出这张表。正确目标是 **o001**，水平框 [460, 161, 551, 357]。

[单题补测](q0004_q0019_q0028_q0033_gate/q0033_gate_constraint/report.md)的原题、固定图、首轮选板输出、Gate 用户输入均未变，错误的主体描述也仍在。补测调整了 Gate 提示及 XGrammar 可选分支，定位成功时必须交付 Gate，实际提交 `close_rows=explicit_other_references`、`close_columns=non_references`，保留 10/10 条必要距离并答对。[补测原文](q0004_q0019_q0028_q0033_gate/q0033_gate_constraint/run1/sample/steps.json)。这支持输出分支误选是直接原因。仅凭这一对结果，无法确定主体描述是否触发了犹豫，也不能分离提示和语法约束各自的贡献。

## 33 题中哪些最接近

- **同题型且出现候选选择错误**　q0031、q0032。两题均为先保留第一半径内的候选，再排除第二半径内的候选。首轮均已提交 Gate，但在排除参照后对其余对象再次取极值，分别只保留 o002 和 o004，漏掉了正确的 o003 和 o005。q0031 与 q0033 的问法和几何风险都最接近。
- **同一停止状态**　q0022 和 q0023。前者未把 wind_turbine 映射到 windmill，后者修订时引入无关的 largest_area，缺少面积属性。两题均提交了 gates，由程序报告定位错误。限制模型的拒答分支不能直接解决这两题。
- **同一候选范围问题**　首轮的 q0004、q0005、q0019、q0021、q0028、q0031、q0032、q0033 都错误地把候选缩成了一行。除 q0033 自身外还有 7 题。首轮的 q0033 也曾将目标剔除，和指定报告中投影前停止是两次不同的运行。
- **对照**　q0026 虽然询问其他飞机，首轮仍保留全部 7 行，最终命中。q0029、q0030 也使用同样的两段筛选语义，均成功保留 6/6 条必要距离。q0030 首轮因最终 JSON 前有说明而失败，答题约束复测已通过。

## 为什么不能靠距离阈值自动排除参照

若把 R1 当作候选，按几何定义到自身距离为零，它会满足第一条件。若两参照间距又大于第二阈值，R1 也会满足第二条件。下表仅说明这种潜在风险，实际 Board 不需要生成自身距离边，也没有证据表明首轮模型真的提交了 R1。

| 题号 | 两参照中心距（px） | 第二阈值（px） | 只看两条不等式，R1 会留下吗 |
|---|---:|---:|---|
| q0029 | 452.13 | 275 | 会 |
| q0030 | 453.29 | 375 | 会 |
| q0031 | 530.93 | 375 | 会 |
| q0032 | 91.55 | 175 | 不会 |
| q0033 | 302.77 | 275 | 会 |

## 逐题核对表

以首轮原始输出为准。最后一列提供首轮记录。答题约束复测列仅反映被替换的 9 题，未合入后续默认保留候选的四题复测。距离覆盖只统计对象定位题，分母为应保留的全部候选到各参照的距离对数。

| 题号 | 首轮 Gate 情况 | 必要距离 | 首轮完整通过 | 答题约束复测 | 原始记录 |
|---|---|---:|---|---|---|
| [q0001](report_before_answer_xgrammar.md#q0001) · A2 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0001_dior-difficult-A2/steps.json) · [定位](run1/samples/0001_dior-difficult-A2/prepared.json) |
| [q0002](report_before_answer_xgrammar.md#q0002) · A2-01 | 必要距离齐全 | 10/10 | 通过 | 同首轮 | [响应](run1/samples/0002_dior-difficult-A2-01/steps.json) · [定位](run1/samples/0002_dior-difficult-A2-01/prepared.json) |
| [q0003](report_before_answer_xgrammar.md#q0003) · A2-02 | 必要距离齐全 | 8/8 | 未通过 | 通过 | [响应](run1/samples/0003_dior-difficult-A2-02/steps.json) · [定位](run1/samples/0003_dior-difficult-A2-02/prepared.json) |
| [q0004](report_before_answer_xgrammar.md#q0004) · A2-03 | 主体仅余一行，漏掉目标 | 2/10 | 未通过 | 未通过 | [响应](run1/samples/0004_dior-difficult-A2-03/steps.json) · [定位](run1/samples/0004_dior-difficult-A2-03/prepared.json) |
| [q0005](report_before_answer_xgrammar.md#q0005) · A2-04 | 主体仅余一行，漏掉目标 | 2/6 | 未通过 | 同首轮 | [响应](run1/samples/0005_dior-difficult-A2-04/steps.json) · [定位](run1/samples/0005_dior-difficult-A2-04/prepared.json) |
| [q0006](report_before_answer_xgrammar.md#q0006) · A2-05 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0006_dior-difficult-A2-05/steps.json) · [定位](run1/samples/0006_dior-difficult-A2-05/prepared.json) |
| [q0007](report_before_answer_xgrammar.md#q0007) · C2 | 平移工具，已投影 | — | 未通过 | 同首轮 | [响应](run1/samples/0007_dior-difficult-C2/steps.json) · [定位](run1/samples/0007_dior-difficult-C2/prepared.json) |
| [q0008](report_before_answer_xgrammar.md#q0008) · C2-01 | 平移工具，已投影 | — | 通过 | 同首轮 | [响应](run1/samples/0008_dior-difficult-C2-01/steps.json) · [定位](run1/samples/0008_dior-difficult-C2-01/prepared.json) |
| [q0009](report_before_answer_xgrammar.md#q0009) · C2-02 | 平移工具，已投影 | — | 未通过 | 未通过 | [响应](run1/samples/0009_dior-difficult-C2-02/steps.json) · [定位](run1/samples/0009_dior-difficult-C2-02/prepared.json) |
| [q0010](report_before_answer_xgrammar.md#q0010) · C2-03 | 平移工具，已投影 | — | 通过 | 同首轮 | [响应](run1/samples/0010_dior-difficult-C2-03/steps.json) · [定位](run1/samples/0010_dior-difficult-C2-03/prepared.json) |
| [q0011](report_before_answer_xgrammar.md#q0011) · C2-04 | 平移工具，已投影 | — | 通过 | 同首轮 | [响应](run1/samples/0011_dior-difficult-C2-04/steps.json) · [定位](run1/samples/0011_dior-difficult-C2-04/prepared.json) |
| [q0012](report_before_answer_xgrammar.md#q0012) · C2-05 | 平移工具，已投影 | — | 通过 | 同首轮 | [响应](run1/samples/0012_dior-difficult-C2-05/steps.json) · [定位](run1/samples/0012_dior-difficult-C2-05/prepared.json) |
| [q0013](report_before_answer_xgrammar.md#q0013) · D1 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0013_dior-difficult-D1/steps.json) · [定位](run1/samples/0013_dior-difficult-D1/prepared.json) |
| [q0014](report_before_answer_xgrammar.md#q0014) · D1-01 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0014_dior-difficult-D1-01/steps.json) · [定位](run1/samples/0014_dior-difficult-D1-01/prepared.json) |
| [q0015](report_before_answer_xgrammar.md#q0015) · D1-02 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0015_dior-difficult-D1-02/steps.json) · [定位](run1/samples/0015_dior-difficult-D1-02/prepared.json) |
| [q0016](report_before_answer_xgrammar.md#q0016) · D1-03 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0016_dior-difficult-D1-03/steps.json) · [定位](run1/samples/0016_dior-difficult-D1-03/prepared.json) |
| [q0017](report_before_answer_xgrammar.md#q0017) · D1-04 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0017_dior-difficult-D1-04/steps.json) · [定位](run1/samples/0017_dior-difficult-D1-04/prepared.json) |
| [q0018](report_before_answer_xgrammar.md#q0018) · D1-05 | 节点工具，跳过 Gate | — | 通过 | 同首轮 | [响应](run1/samples/0018_dior-difficult-D1-05/steps.json) · [定位](run1/samples/0018_dior-difficult-D1-05/prepared.json) |
| [q0019](report_before_answer_xgrammar.md#q0019) · SC-M01 | 主体仅余一行，漏掉目标 | 3/15 | 未通过 | 未通过 | [响应](run1/samples/0019_dior-difficult-SC-M01/steps.json) · [定位](run1/samples/0019_dior-difficult-SC-M01/prepared.json) |
| [q0020](report_before_answer_xgrammar.md#q0020) · SC-M02 | 必要距离齐全 | 12/12 | 通过 | 同首轮 | [响应](run1/samples/0020_dior-difficult-SC-M02/steps.json) · [定位](run1/samples/0020_dior-difficult-SC-M02/prepared.json) |
| [q0021](report_before_answer_xgrammar.md#q0021) · SC-M03 | 主体仅余一行，漏掉目标 | 3/12 | 未通过 | 未通过 | [响应](run1/samples/0021_dior-difficult-SC-M03/steps.json) · [定位](run1/samples/0021_dior-difficult-SC-M03/prepared.json) |
| [q0022](report_before_answer_xgrammar.md#q0022) · SC-M04 | 定位校验失败 | 0/15 | 未通过 | 同首轮 | [响应](run1/samples/0022_dior-difficult-SC-M04/steps.json) · [定位](run1/samples/0022_dior-difficult-SC-M04/prepared.json) |
| [q0023](report_before_answer_xgrammar.md#q0023) · SC-M05 | 定位校验失败 | 0/21 | 未通过 | 同首轮 | [响应](run1/samples/0023_dior-difficult-SC-M05/steps.json) · [定位](run1/samples/0023_dior-difficult-SC-M05/prepared.json) |
| [q0024](report_before_answer_xgrammar.md#q0024) · SC-E01 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0024_dior-difficult-SC-E01/steps.json) · [定位](run1/samples/0024_dior-difficult-SC-E01/prepared.json) |
| [q0025](report_before_answer_xgrammar.md#q0025) · SC-E02 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0025_dior-difficult-SC-E02/steps.json) · [定位](run1/samples/0025_dior-difficult-SC-E02/prepared.json) |
| [q0026](report_before_answer_xgrammar.md#q0026) · SC-E03 | 保留参照行，证据齐全 | 10/10 | 通过 | 同首轮 | [响应](run1/samples/0026_dior-difficult-SC-E03/steps.json) · [定位](run1/samples/0026_dior-difficult-SC-E03/prepared.json) |
| [q0027](report_before_answer_xgrammar.md#q0027) · SC-E04 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0027_dior-difficult-SC-E04/steps.json) · [定位](run1/samples/0027_dior-difficult-SC-E04/prepared.json) |
| [q0028](report_before_answer_xgrammar.md#q0028) · SC-E05 | 主体仅余一行，漏掉目标 | 2/8 | 未通过 | 未通过 | [响应](run1/samples/0028_dior-difficult-SC-E05/steps.json) · [定位](run1/samples/0028_dior-difficult-SC-E05/prepared.json) |
| [q0029](report_before_answer_xgrammar.md#q0029) · SC-X01 | 必要距离齐全 | 6/6 | 通过 | 同首轮 | [响应](run1/samples/0029_dior-difficult-SC-X01/steps.json) · [定位](run1/samples/0029_dior-difficult-SC-X01/prepared.json) |
| [q0030](report_before_answer_xgrammar.md#q0030) · SC-X02 | 必要距离齐全 | 6/6 | 未通过 | 通过 | [响应](run1/samples/0030_dior-difficult-SC-X02/steps.json) · [定位](run1/samples/0030_dior-difficult-SC-X02/prepared.json) |
| [q0031](report_before_answer_xgrammar.md#q0031) · SC-X03 | 主体仅余一行，漏掉目标 | 2/6 | 未通过 | 未通过 | [响应](run1/samples/0031_dior-difficult-SC-X03/steps.json) · [定位](run1/samples/0031_dior-difficult-SC-X03/prepared.json) |
| [q0032](report_before_answer_xgrammar.md#q0032) · SC-X04 | 主体仅余一行，漏掉目标 | 2/12 | 未通过 | 同首轮 | [响应](run1/samples/0032_dior-difficult-SC-X04/steps.json) · [定位](run1/samples/0032_dior-difficult-SC-X04/prepared.json) |
| [q0033](report_before_answer_xgrammar.md#q0033) · SC-X05 | 主体仅余一行，漏掉目标 | 2/10 | 未通过 | 未通过 | [响应](run1/samples/0033_dior-difficult-SC-X05/steps.json) · [定位](run1/samples/0033_dior-difficult-SC-X05/prepared.json) |
