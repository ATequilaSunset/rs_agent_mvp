# Exp1–Exp3 对照：smoke_20261201_001

**状态：已完成，三组可比**

统计仅使用已存在的真实运行产物，不访问 Gold 源文件或调用模型。
准确率只对离线评分可复核的终止样本计数。终止失败/null 答案计错误；未运行样本不参与临时计分。
Token 来自 API usage；每项注明覆盖请求数，latency 为一个样本所有已尝试 API 请求耗时之和（不含请求外处理）。


|实验|终止/计划|答案正确/已评分|地标正确/已评分（实际定位样本）|实际请求|严格失败|均每题 API 耗时(s)|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text|2/2|2/2 (100.0%)|未评分（0）|2|0|34.7|
|exp2_landmark|2/2|1/2 (50.0%)|1/2 (50.0%)（2）|4|0|56.841|
|exp3_adaptive_threshold|2/2|1/2 (50.0%)|0/1 (0.0%)（1）|3|1|50.52|

|实验|输入 tokens（覆盖请求）|输出 tokens（覆盖请求）|输入+输出 tokens（覆盖请求）|请求累计耗时(s)（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text|6919 (2/2)|1570 (2/2)|8489 (2/2)|69.4 (2/2)|
|exp2_landmark|4568 (4/4)|2638 (4/4)|7206 (4/4)|113.682 (4/4)|
|exp3_adaptive_threshold|4200 (3/3)|2373 (3/3)|6573 (3/3)|101.039 (3/3)|

### 同题配对结果

|左组 → 右组|共同评分样本|均正确|均错误|右组改善|右组退步|
|---|---:|---:|---:|---:|---:|
|exp1_full_text → exp2_landmark|2|1|0|0|1|
|exp1_full_text → exp3_adaptive_threshold|2|1|0|0|1|
|exp2_landmark → exp3_adaptive_threshold|2|1|1|0|0|

### 状态与失败归因

- exp1_full_text：路由 {'direct': 2}；严格失败 {}；地标/答案联合结果 {}。
- exp2_landmark：路由 {'landmark': 2}；严格失败 {}；地标/答案联合结果 {'landmark_wrong_target_wrong': 1, 'landmark_correct_target_correct': 1}。
- exp3_adaptive_threshold：路由 {'landmark': 1, 'direct': 1}；严格失败 {'completed_null': 1}；地标/答案联合结果 {'landmark_wrong_target_wrong': 1}。
