# Exp4 目标类别筛选对照：live_exp4_20261202_001

**状态：已完成，同题可比**
同题数：50；完整50题：True

以实际历史 Exp3-v3 为直接消融对照，Exp1-v1 是固定完整图参考。仅比较同题单次结果；历史跨时段和生成波动影响估计。Gold 只使用推理结束后已有评分产物。
失败/null 答案计错误，API token 和耗时统计全部已尝试的请求。


|实验|终止/计划|答案正确/评分|地标正确/评分|实际请求|严格失败|累计API秒|均每题API秒|
|---|---:|---:|---:|---:|---:|---:|---:|
|exp1_full_text|50/50|48/50 (96.00%)|未评分|50|1|2135.241|42.705|
|exp3_adaptive_threshold_v3|50/50|46/50 (92.00%)|29/29 (100.00%)|79|0|2079.603|41.592|
|exp4_target_category|50/50|48/50 (96.00%)|29/29 (100.00%)|79|0|2270.778|45.416|

|实验|输入tokens（覆盖请求）|输出tokens（覆盖请求）|总tokens（覆盖请求）|
|---|---:|---:|---:|
|exp1_full_text|344820 (50/50)|47930 (50/50)|392750 (50/50)|
|exp3_adaptive_threshold_v3|146210 (79/79)|49330 (79/79)|195540 (79/79)|
|exp4_target_category|132762 (79/79)|53852 (79/79)|186614 (79/79)|

### 同题配对答案结果

|左组 → Exp4|共同评分|均正确|均错误|改善|退步|McNemar p（探索性）|
|---|---:|---:|---:|---:|---:|---:|
|exp3_adaptive_threshold_v3|50|44|0|4|2|0.6875|
|exp1_full_text|50|46|0|2|2|1|

### 类别筛选及错误审计

- 子图投影 29 题，类别处理 {'applied': 29}，回退原因 {}。
- 所有投影的原始地标邻接边 2056 → 1240，额外压缩率 39.69%。
- 已应用类别筛选的邻接边 2056 → 1240，额外压缩率 39.69%。
- 已应用筛选的类别 {'tenniscourt': 6, 'baseballfield': 6, 'vehicle': 4, 'airplane': 2, 'storagetank': 3, 'ship': 4, 'basketballcourt': 2, 'bridge': 2}。
- 有离线真值覆盖的筛选样本 29，候选集合缺少真值样本 []。
- 地标正确但候选集合缺少真值 []，输出包含候选集合外 ID []。
- 已应用筛选但最终错误 ['dior-center-14431', 'dior-center-23241']。

### 逐请求完整性校验

- exp1_full_text：路线 {'direct': 50}，失败 {'completed_null': 1}，验证计数 {'source_records_match': 50, 'v1_direct_exact': 50, 'requests_verified': 50}。
- exp3_adaptive_threshold_v3：路线 {'landmark': 29, 'direct': 21}，失败 {}，验证计数 {'source_records_match': 50, 'v3_reference_scope_exact': 29, 'step1_e_only': 29, 'v3_request_hash_match': 79, 'requests_verified': 79, 'v1_step2_exact': 29, 'v1_direct_exact': 21}。
- exp4_target_category：路线 {'landmark': 29, 'direct': 21}，失败 {}，验证计数 {'source_records_match': 50, 'category_applied': 29, 'exact_projected_e_and_v': 29, 'exact_v3_step1': 29, 'request_hash_match': 79, 'requests_verified': 79, 'exact_category_step2': 29, 'exact_direct': 21}。
- exp3_adaptive_threshold_v3 → Exp4 landmark/landmark 相同原始请求文件 29/29。
- exp3_adaptive_threshold_v3 → Exp4 direct/answer 相同原始请求文件 21/21。
- exp1_full_text → Exp4 direct/answer 相同原始请求文件 21/21。
- 类别候选覆盖使用已保存的最终离线评分记录复核。它与模型的真实答案错误率分别统计。
