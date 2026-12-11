# 集成 v3 对照：smoke_v3_integrated_20261202_001

**状态：已完成，同题可比**
同题数：2；完整50题：False

固定使用历史 v1 直接组；只对 v3 两组重新生成。历史跨时段、单次采样的结果不能证明提示改动的独立因果效应。未读取独立 Step1 诊断结果。
失败/null 计错误；实际 API usage/耗时包含失败请求。历史基线不是本次新请求。


|实验（固定/新生成/历史修订对照）|终止/计划|答案正确/评分|地标正确/评分|实际请求|严格失败|均每题API秒|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text (固定历史)|2/2|2/2 (100.0%)|未评分|2|0|28.206|
|exp2_landmark_v3 (v3新生成)|2/2|2/2 (100.0%)|2/2 (100.0%)|4|0|46.23|
|exp3_adaptive_threshold_v3 (v3新生成)|2/2|2/2 (100.0%)|1/1 (100.0%)|3|0|26.439|
|exp2_landmark (v1历史修订对照)|2/2|1/2 (50.0%)|1/2 (50.0%)|4|0|57.373|
|exp3_adaptive_threshold (v1历史修订对照)|2/2|1/2 (50.0%)|0/1 (0.0%)|3|0|49.069|

|实验|输入tokens（覆盖请求）|输出tokens（覆盖请求）|总tokens（覆盖请求）|累计API秒（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text|6919 (2/2)|1340 (2/2)|8259 (2/2)|56.413 (2/2)|
|exp2_landmark_v3|4337 (4/4)|2236 (4/4)|6573 (4/4)|92.46 (4/4)|
|exp3_adaptive_threshold_v3|4108 (3/3)|1251 (3/3)|5359 (3/3)|52.879 (3/3)|
|exp2_landmark|4568 (4/4)|2638 (4/4)|7206 (4/4)|114.747 (4/4)|
|exp3_adaptive_threshold|4200 (3/3)|2352 (3/3)|6552 (3/3)|98.138 (3/3)|

### 同题比较

|左→右|共同评分|均正确|均错误|改善|退步|McNemar p（探索性）|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text → exp2_landmark_v3|2|2|0|0|0|1|
|exp1_full_text → exp3_adaptive_threshold_v3|2|2|0|0|0|1|
|exp2_landmark_v3 → exp3_adaptive_threshold_v3|2|2|0|0|0|1|
|exp2_landmark → exp2_landmark_v3|2|1|0|1|0|1|
|exp3_adaptive_threshold → exp3_adaptive_threshold_v3|2|1|0|1|0|1|

### 路由、请求和失败校验

- exp1_full_text：实际路线 {'direct': 2}，严格失败 {}，地标/答案联合结果 {}；请求验证 {'source_records_match': 2, 'v1_direct_exact': 2, 'requests_verified': 2}。
- exp2_landmark_v3：实际路线 {'landmark': 2}，严格失败 {}，地标/答案联合结果 {'landmark_correct_target_correct': 2}；请求验证 {'source_records_match': 2, 'v3_reference_scope_exact': 2, 'step1_e_only': 2, 'v3_request_hash_match': 4, 'requests_verified': 4, 'v1_step2_exact': 2}。
- exp3_adaptive_threshold_v3：实际路线 {'landmark': 1, 'direct': 1}，严格失败 {}，地标/答案联合结果 {'landmark_correct_target_correct': 1}；请求验证 {'source_records_match': 2, 'v3_reference_scope_exact': 1, 'step1_e_only': 1, 'v3_request_hash_match': 3, 'requests_verified': 3, 'v1_step2_exact': 1, 'v1_direct_exact': 1}。
- exp2_landmark：实际路线 {'landmark': 2}，严格失败 {}，地标/答案联合结果 {'landmark_wrong_target_wrong': 1, 'landmark_correct_target_correct': 1}；请求验证 {'source_records_match': 2, 'step1_e_only': 2, 'requests_verified': 4, 'v1_step2_exact': 2}。
- exp3_adaptive_threshold：实际路线 {'landmark': 1, 'direct': 1}，严格失败 {}，地标/答案联合结果 {'landmark_wrong_target_wrong': 1}；请求验证 {'source_records_match': 2, 'step1_e_only': 1, 'requests_verified': 3, 'v1_step2_exact': 1, 'v1_direct_exact': 1}。
- exp1_full_text → exp3_adaptive_threshold_v3 的相同路线 answer 请求内容：1/1 完全相同。
- exp2_landmark_v3 → exp3_adaptive_threshold_v3 的相同路线 landmark 请求内容：1/1 完全相同。

### 解释限制

- 历史和 v3 分时运行；模型生成与 API 延时有波动。实际误错或提前拒答会影响总 token/耗时。
- v3 仅改变参照定位阶段，直接回答和有地标时的 Step2 使用原版消息协议；报告逐请求验证。
