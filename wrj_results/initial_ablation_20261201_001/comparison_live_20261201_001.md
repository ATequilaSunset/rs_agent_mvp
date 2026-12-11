# Exp1–Exp3 对照：live_20261201_001

**状态：已完成，三组可比**

统计仅使用已存在的真实运行产物，不访问 Gold 源文件或调用模型。
准确率只对离线评分可复核的终止样本计数。终止失败/null 答案计错误；未运行样本不参与临时计分。
Token 来自 API usage；每项注明覆盖请求数，latency 为一个样本所有已尝试 API 请求耗时之和（不含请求外处理）。


|实验|终止/计划|答案正确/已评分|地标正确/已评分（实际定位样本）|实际请求|严格失败|均每题 API 耗时(s)|
|---|---:|---:|---:|---:|---:|---:|
|exp1_full_text|50/50|48/50 (96.0%)|未评分（0）|50|1|42.705|
|exp2_landmark|50/50|46/50 (92.0%)|48/50 (96.0%)（50）|99|1|54.138|
|exp3_adaptive_threshold|50/50|47/50 (94.0%)|27/29 (93.1%)（29）|78|1|48.013|

|实验|输入 tokens（覆盖请求）|输出 tokens（覆盖请求）|输入+输出 tokens（覆盖请求）|请求累计耗时(s)（覆盖请求）|
|---|---:|---:|---:|---:|
|exp1_full_text|344820 (50/50)|47930 (50/50)|392750 (50/50)|2135.241 (50/50)|
|exp2_landmark|143769 (99/99)|63408 (99/99)|207177 (99/99)|2706.896 (99/99)|
|exp3_adaptive_threshold|148320 (78/78)|56409 (78/78)|204729 (78/78)|2400.631 (78/78)|

### 同题配对结果

|左组 → 右组|共同评分样本|均正确|均错误|右组改善|右组退步|
|---|---:|---:|---:|---:|---:|
|exp1_full_text → exp2_landmark|50|44|0|2|4|
|exp1_full_text → exp3_adaptive_threshold|50|45|0|2|3|
|exp2_landmark → exp3_adaptive_threshold|50|46|3|1|0|

### 状态与失败归因

- exp1_full_text：路由 {'direct': 50}；严格失败 {'completed_null': 1}；地标/答案联合结果 {}。
- exp2_landmark：路由 {'landmark': 50}；严格失败 {'deferred_ambiguous_landmark': 1}；地标/答案联合结果 {'landmark_wrong_target_wrong': 2, 'landmark_correct_target_correct': 46, 'landmark_correct_target_wrong': 2}。
- exp3_adaptive_threshold：路由 {'landmark': 29, 'direct': 21}；严格失败 {'deferred_ambiguous_landmark': 1}；地标/答案联合结果 {'landmark_wrong_target_wrong': 2, 'landmark_correct_target_correct': 26, 'landmark_correct_target_wrong': 1}。
