# Step2 fixed-evidence ablation comparison

Fixed historical predicted landmarks, 29 real new Step2 requests per new condition; 21 unchanged direct and 29 Step1 measurements reused for composed 50-case costs/accuracy. One run per condition, historical cross-time controls; no independent test generalization.

|Condition|Complex correct /29|Composed correct /50|Category violations|Direction violations|Step2 input|Step2 output|Step2 total|Step2 API seconds|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|historical_v3|25|46|3|1|73116|24914|98030|1052.281|
|historical_exp4|27|48|0|2|59668|28759|88427|1208.039|
|prompt_v3|27|48|0|1|75639|25027|100666|1050.678|
|prompt_exp4|26|47|0|0|62191|25846|88037|1080.964|
|direction|28|49|0|0|50842|17041|67883|711.766|
|relation_types|29|50|0|0|49037|15867|64904|646.411|
|compression|29|50|0|0|45355|13731|59086|565.0|

## Paired changes

- historical_v3 → prompt_v3: improved ['dior-center-14511', 'dior-center-14515', 'dior-center-18673', 'dior-center-22225']; regressed ['dior-center-14171', 'dior-center-22795']; exploratory p=0.6875
- historical_exp4 → prompt_exp4: improved ['dior-center-14431']; regressed ['dior-center-14511', 'dior-center-20496']; exploratory p=1
- prompt_exp4 → direction: improved ['dior-center-14511', 'dior-center-20496']; regressed []; exploratory p=0.5
- direction → relation_types: improved ['dior-center-23241']; regressed []; exploratory p=1
- relation_types → compression: improved []; regressed []; exploratory p=1
