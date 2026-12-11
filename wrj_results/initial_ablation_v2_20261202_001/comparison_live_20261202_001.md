# Exp1–Exp3（v2） 对照：live_20261202_001

**状态：已完成，三组可比**

统计仅使用已存在的真实运行产物，不访问 Gold 源文件或调用模型。
准确率只对离线评分可复核的终止样本计数。终止失败/null 答案计错误；未运行样本不参与临时计分。
Token 来自 API usage；每项注明覆盖请求数，latency 为一个样本所有已尝试 API 请求耗时之和（不含请求外处理）。


|实验|终止/计划|答案正确/已评分|地标正确/已评分（实际定位样本）|实际请求|严格失败|均每题 API 耗时(s)|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text_v2|50/50|44/50 (88.0%)|未评分（0）|50|1|38.534|
|exp2_landmark_v2|50/50|29/50 (58.0%)|28/50 (56.0%)（50）|81|19|47.892|
|exp3_adaptive_threshold_v2|50/50|34/50 (68.0%)|13/29 (44.8%)（29）|64|15|40.026|

|实验|输入 tokens（覆盖请求）|输出 tokens（覆盖请求）|输入+输出 tokens（覆盖请求）|请求累计耗时(s)（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text_v2|357920 (50/50)|43341 (50/50)|401261 (50/50)|1926.707 (50/50)|
|exp2_landmark_v2|108218 (81/81)|58457 (81/81)|166675 (81/81)|2394.611 (81/81)|
|exp3_adaptive_threshold_v2|119690 (64/64)|48588 (64/64)|168278 (64/64)|2001.307 (64/64)|

### 同题配对结果

|左组 → 右组|共同评分样本|均正确|均错误|右组改善|右组退步|
|---|---:|---:|---:|---:|---:|
|exp1_full_text_v2 → exp2_landmark_v2|50|26|3|3|18|
|exp1_full_text_v2 → exp3_adaptive_threshold_v2|50|31|3|3|13|
|exp2_landmark_v2 → exp3_adaptive_threshold_v2|50|29|16|5|0|

### 状态与失败归因

- exp1_full_text_v2：路由 {'direct': 50}；严格失败 {'invalid_answer_response': 1}；地标/答案联合结果 {}。
- exp2_landmark_v2：路由 {'landmark': 50}；严格失败 {'invalid_landmark_response': 9, 'deferred_ambiguous_landmark': 10}；地标/答案联合结果 {'landmark_correct_target_correct': 26, 'landmark_wrong_target_wrong': 19, 'landmark_correct_target_wrong': 2, 'landmark_wrong_target_correct': 3}。
- exp3_adaptive_threshold_v2：路由 {'landmark': 29, 'direct': 21}；严格失败 {'invalid_landmark_response': 6, 'deferred_ambiguous_landmark': 9}；地标/答案联合结果 {'landmark_correct_target_correct': 12, 'landmark_wrong_target_wrong': 15, 'landmark_correct_target_wrong': 1, 'landmark_wrong_target_correct': 1}。
