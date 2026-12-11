# Exp1–Exp3（v2） 对照：smoke_20261202_001

**状态：已完成，三组可比**

统计仅使用已存在的真实运行产物，不访问 Gold 源文件或调用模型。
准确率只对离线评分可复核的终止样本计数。终止失败/null 答案计错误；未运行样本不参与临时计分。
Token 来自 API usage；每项注明覆盖请求数，latency 为一个样本所有已尝试 API 请求耗时之和（不含请求外处理）。


|实验|终止/计划|答案正确/已评分|地标正确/已评分（实际定位样本）|实际请求|严格失败|均每题 API 耗时(s)|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text_v2|2/2|2/2 (100.0%)|未评分（0）|2|0|34.541|
|exp2_landmark_v2|2/2|2/2 (100.0%)|2/2 (100.0%)（2）|4|0|61.858|
|exp3_adaptive_threshold_v2|2/2|2/2 (100.0%)|0/1 (0.0%)（1）|3|0|39.093|

|实验|输入 tokens（覆盖请求）|输出 tokens（覆盖请求）|输入+输出 tokens（覆盖请求）|请求累计耗时(s)（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text_v2|7443 (2/2)|1644 (2/2)|9087 (2/2)|69.082 (2/2)|
|exp2_landmark_v2|5140 (4/4)|3009 (4/4)|8149 (4/4)|123.717 (4/4)|
|exp3_adaptive_threshold_v2|4725 (3/3)|1926 (3/3)|6651 (3/3)|78.187 (3/3)|

### 同题配对结果

|左组 → 右组|共同评分样本|均正确|均错误|右组改善|右组退步|
|---|---:|---:|---:|---:|---:|
|exp1_full_text_v2 → exp2_landmark_v2|2|2|0|0|0|
|exp1_full_text_v2 → exp3_adaptive_threshold_v2|2|2|0|0|0|
|exp2_landmark_v2 → exp3_adaptive_threshold_v2|2|2|0|0|0|

### 状态与失败归因

- exp1_full_text_v2：路由 {'direct': 2}；严格失败 {}；地标/答案联合结果 {}。
- exp2_landmark_v2：路由 {'landmark': 2}；严格失败 {}；地标/答案联合结果 {'landmark_correct_target_correct': 2}。
- exp3_adaptive_threshold_v2：路由 {'landmark': 1, 'direct': 1}；严格失败 {}；地标/答案联合结果 {'landmark_wrong_target_correct': 1}。
