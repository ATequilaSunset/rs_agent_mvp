# Exp4 目标类别筛选对照：smoke_exp4_20261202_001

**状态：已完成，同题可比**
同题数：2；完整50题：False

以实际历史 Exp3-v3 为直接消融对照，Exp1-v1 是固定完整图参考。仅比较同题单次结果；历史跨时段和生成波动影响估计。Gold 只使用推理结束后已有评分产物。
失败/null 答案计错误，API token 和耗时统计全部已尝试的请求。


|实验|终止/计划|答案正确/评分|地标正确/评分|实际请求|严格失败|累计API秒|均每题API秒|
|---|---:|---:|---:|---:|---:|---:|---:|
|exp1_full_text|2/2|2/2 (100.00%)|未评分|2|0|48.822|24.411|
|exp3_adaptive_threshold_v3|2/2|1/2 (50.00%)|1/1 (100.00%)|3|0|55.808|27.904|
|exp4_target_category|2/2|2/2 (100.00%)|1/1 (100.00%)|3|0|61.525|30.762|

|实验|输入tokens（覆盖请求）|输出tokens（覆盖请求）|总tokens（覆盖请求）|
|---|---:|---:|---:|
|exp1_full_text|7352 (2/2)|1114 (2/2)|8466 (2/2)|
|exp3_adaptive_threshold_v3|4109 (3/3)|1335 (3/3)|5444 (3/3)|
|exp4_target_category|3960 (3/3)|1405 (3/3)|5365 (3/3)|

### 同题配对答案结果

|左组 → Exp4|共同评分|均正确|均错误|改善|退步|McNemar p（探索性）|
|---|---:|---:|---:|---:|---:|---:|
|exp3_adaptive_threshold_v3|2|1|0|1|0|1|
|exp1_full_text|2|2|0|0|0|1|

### 类别筛选及错误审计

- 子图投影 1 题，类别处理 {'applied': 1}，回退原因 {}。
- 所有投影的原始地标邻接边 54 → 42，额外压缩率 22.22%。
- 已应用类别筛选的邻接边 54 → 42，额外压缩率 22.22%。
- 已应用筛选的类别 {'tenniscourt': 1}。
- 有离线真值覆盖的筛选样本 1，候选集合缺少真值样本 []。
- 地标正确但候选集合缺少真值 []，输出包含候选集合外 ID []。
- 已应用筛选但最终错误 []。

### 逐请求完整性校验

- exp1_full_text：路线 {'direct': 2}，失败 {}，验证计数 {'source_records_match': 2, 'v1_direct_exact': 2, 'requests_verified': 2}。
- exp3_adaptive_threshold_v3：路线 {'direct': 1, 'landmark': 1}，失败 {}，验证计数 {'source_records_match': 2, 'v1_direct_exact': 1, 'v3_request_hash_match': 3, 'requests_verified': 3, 'v3_reference_scope_exact': 1, 'step1_e_only': 1, 'v1_step2_exact': 1}。
- exp4_target_category：路线 {'direct': 1, 'landmark': 1}，失败 {}，验证计数 {'source_records_match': 2, 'exact_direct': 1, 'request_hash_match': 3, 'requests_verified': 3, 'category_applied': 1, 'exact_projected_e_and_v': 1, 'exact_v3_step1': 1, 'exact_category_step2': 1}。
- exp3_adaptive_threshold_v3 → Exp4 landmark/landmark 相同原始请求文件 1/1。
- exp3_adaptive_threshold_v3 → Exp4 direct/answer 相同原始请求文件 1/1。
- exp1_full_text → Exp4 direct/answer 相同原始请求文件 1/1。
- 类别候选覆盖使用已保存的最终离线评分记录复核。它与模型的真实答案错误率分别统计。
