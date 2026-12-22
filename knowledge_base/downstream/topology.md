拓扑关系包括中心落入、掩码包含、掩码相交、掩码覆盖率和船与码头集合之间的实际停靠归属（berthed_at）。单对象掩码面积比较无需此板。

## 选择拓扑层

- center_in_mask 用于按中心判断区域归属，例如统计某区域内的交通工具。行是待判断对象，列是具有掩码的区域。
- mask_inside 用于整个掩码被包含。行是内部对象，列是容器。问某对象包含哪些目标时同样遵循此顺序。
- mask_intersects 用于两个掩码是否有共同像素。交集面积证据由投影阶段随原边保留，无需另选层。
- mask_coverage_fraction 为有向覆盖比例，分母对象放在行，覆盖物放在列。按原始边的 fraction 值提交。
- 真实停靠归属不能用掩码或中心落入替代。不得用边框交叠猜测掩码关系。

## 停靠归属

berth_rank 和 berth_count 都用船集合为行，码头集合 R1 为列。集合角色可以绑定多个 ID。只提交以下 Gate，不改写角色。程序根据 HBB 正面积交集列出几何候选，逐项检查原图 V 中的真实停靠观测。零候选或多个候选不能强行分配。

```json
{"revision":null,"gates":[{"board":"topology","layers":["berthed_at"],"mode":"set_reference","rows":"target","columns":["R1"]}]}
```

## 选择行列

单个区域用 single_reference。不同板各自引用所需角色，多个区域用 multi_reference，按题目顺序列出区域。候选集合内两两比较用 candidate_pair，行列集合相同。全部相关对象间比较用 global。
保留全部候选，不能按猜测的包含、相交或计数结果关闭候选行。
