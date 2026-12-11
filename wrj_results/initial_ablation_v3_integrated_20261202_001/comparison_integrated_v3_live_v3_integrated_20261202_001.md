# 集成 v3 对照：live_v3_integrated_20261202_001

**状态：已完成，同题可比**
同题数：50；完整50题：True

固定使用历史 v1 直接组；只对 v3 两组重新生成。历史跨时段、单次采样的结果不能证明提示改动的独立因果效应。未读取独立 Step1 诊断结果。
失败/null 计错误；实际 API usage/耗时包含失败请求。历史基线不是本次新请求。


|实验（固定/新生成/历史修订对照）|终止/计划|答案正确/评分|地标正确/评分|实际请求|严格失败|均每题API秒|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text (固定历史)|50/50|48/50 (96.0%)|未评分|50|1|42.705|
|exp2_landmark_v3 (v3新生成)|50/50|45/50 (90.0%)|50/50 (100.0%)|100|0|45.082|
|exp3_adaptive_threshold_v3 (v3新生成)|50/50|46/50 (92.0%)|29/29 (100.0%)|79|0|41.592|
|exp2_landmark (v1历史修订对照)|50/50|46/50 (92.0%)|48/50 (96.0%)|99|1|54.138|
|exp3_adaptive_threshold (v1历史修订对照)|50/50|47/50 (94.0%)|27/29 (93.1%)|78|1|48.013|

|实验|输入tokens（覆盖请求）|输出tokens（覆盖请求）|总tokens（覆盖请求）|累计API秒（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text|344820 (50/50)|47930 (50/50)|392750 (50/50)|2135.241 (50/50)|
|exp2_landmark_v3|138726 (100/100)|53445 (100/100)|192171 (100/100)|2254.111 (100/100)|
|exp3_adaptive_threshold_v3|146210 (79/79)|49330 (79/79)|195540 (79/79)|2079.603 (79/79)|
|exp2_landmark|143769 (99/99)|63408 (99/99)|207177 (99/99)|2706.896 (99/99)|
|exp3_adaptive_threshold|148320 (78/78)|56409 (78/78)|204729 (78/78)|2400.631 (78/78)|

### 同题比较

|左→右|共同评分|均正确|均错误|改善|退步|McNemar p（探索性）|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text → exp2_landmark_v3|50|43|0|2|5|0.453125|
|exp1_full_text → exp3_adaptive_threshold_v3|50|45|1|1|3|0.625|
|exp2_landmark_v3 → exp3_adaptive_threshold_v3|50|43|2|3|2|1|
|exp2_landmark → exp2_landmark_v3|50|42|1|3|4|1|
|exp3_adaptive_threshold → exp3_adaptive_threshold_v3|50|44|1|2|3|1|

### 路由、请求和失败校验

- exp1_full_text：实际路线 {'direct': 50}，严格失败 {'completed_null': 1}，地标/答案联合结果 {}；请求验证 {'source_records_match': 50, 'v1_direct_exact': 50, 'requests_verified': 50}。
- exp2_landmark_v3：实际路线 {'landmark': 50}，严格失败 {}，地标/答案联合结果 {'landmark_correct_target_correct': 45, 'landmark_correct_target_wrong': 5}；请求验证 {'source_records_match': 50, 'v3_reference_scope_exact': 50, 'step1_e_only': 50, 'v3_request_hash_match': 100, 'requests_verified': 100, 'v1_step2_exact': 50}。
- exp3_adaptive_threshold_v3：实际路线 {'landmark': 29, 'direct': 21}，严格失败 {}，地标/答案联合结果 {'landmark_correct_target_correct': 25, 'landmark_correct_target_wrong': 4}；请求验证 {'source_records_match': 50, 'v3_reference_scope_exact': 29, 'step1_e_only': 29, 'v3_request_hash_match': 79, 'requests_verified': 79, 'v1_step2_exact': 29, 'v1_direct_exact': 21}。
- exp2_landmark：实际路线 {'landmark': 50}，严格失败 {'deferred_ambiguous_landmark': 1}，地标/答案联合结果 {'landmark_wrong_target_wrong': 2, 'landmark_correct_target_correct': 46, 'landmark_correct_target_wrong': 2}；请求验证 {'source_records_match': 50, 'step1_e_only': 50, 'requests_verified': 99, 'v1_step2_exact': 49}。
- exp3_adaptive_threshold：实际路线 {'landmark': 29, 'direct': 21}，严格失败 {'deferred_ambiguous_landmark': 1}，地标/答案联合结果 {'landmark_wrong_target_wrong': 2, 'landmark_correct_target_correct': 26, 'landmark_correct_target_wrong': 1}；请求验证 {'source_records_match': 50, 'step1_e_only': 29, 'requests_verified': 78, 'v1_step2_exact': 28, 'v1_direct_exact': 21}。
- exp1_full_text → exp3_adaptive_threshold_v3 的相同路线 answer 请求内容：21/21 完全相同。
- exp2_landmark_v3 → exp3_adaptive_threshold_v3 的相同路线 landmark 请求内容：29/29 完全相同。

### 解释限制

- 历史和 v3 分时运行；模型生成与 API 延时有波动。实际误错或提前拒答会影响总 token/耗时。
- v3 仅改变参照定位阶段，直接回答和有地标时的 Step2 使用原版消息协议；报告逐请求验证。
