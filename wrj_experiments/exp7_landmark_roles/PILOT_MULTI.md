# Exp7 独立真实 pilot 多地标适配验证

本组使用 `dataset/DIOR_spatial_reasoning_pilot` 的原始问题与真实标注对象，**不改写问题、不覆盖原数据、不读取 private_plan 作为推理输入**。Pilot 的题目不是 Center50 的统一 `target_ids` 类型，因此保留 Exp7 原入口，增加独立适配器 `wrj_scripts/exp7_pilot_multi.py`。其构图为 GT HBB 中心/OBB 长轴证据，不是对原始遥感图像真实检测或分割所得的上游预测图；当前评估仍为 pilot 的 XML 计算草稿、待人工复核。两个问题的图片都在历史 Center50 图像范围内，本轮主要验证新问题结构而非独立图像泛化。

## 原题筛选与三个测试条件

| 原题/图像 | 原始问题 | 条件及意义 |
|---|---|---|
| SR24 / 13930 | 篮球场上方的网球场中，与篮球场左下方最近那块网球场长轴平行的有几块？ | 9节点、272边，自适应复杂图多地标；**依赖式地标扩展**（L2依赖L1），原始 `count` 答案 |
| SR26 / 14762 | 中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个方向？ | 6节点、90边；自适应为小图直接推理，另设**强制两阶段对照**验证独立定位左/右两个地标；原始 `direction` 答案 |

两道题在 `questions_modified.jsonl` 与公开 `inputs.jsonl` 中的问句逐字一致，均无掩码依赖且已有 `computed_draft_pending_review` 草稿答案。SR01（上下储罐面积差）、SR29（上方服务区内且距下方服务区最近）虽涉及两个参照，但草稿依然等待人工审核的**逐实例分割掩码**，不能用 HBB 或未确认的合并 `mask_gt.png` 替代，未纳入本轮评分。SR07/SR08/SR09 的河道拓扑任务同样不属于此适配范围。

## 两步流程

1. Step1 仅接收角色描述和完整 E，不接收原始任务问题、V 或最终目标要求。SR26 两个角色分别为最左、最右风力发电机。SR24 L1 为唯一篮球场，L2 为其左下方最近网球场；允许完成定位 L2 所需的 E 中心距离计算，不执行最终统计。该依赖定位 Prompt 是本 pilot 扩展专用，不代表 Center50 原版 Exp7 已支持任意依赖地标。
2. Step2 接收原 Query、实际模型返回角色绑定、完整 E、地标与任务目标类别间所有原始关联边和地标间关系。保持双向边、数值与顺序，不进行 Python 方向、距离、答案筛选，不修补错误答案。SR26 nearest-other 排除 L1 自身而不是排除全部地标；保留 L1/L2 之间原始关系。SR24 以 `axis_parallel` 处理长轴条件，并以 L1 的上方约束计数。

HBB center 与 pilot 语义严格一致：左上原点、x右y下，方向为严格中心半平面，距离为未取整的欧氏中心距离。SR24 的 OBB 长轴是无向模180度，匹配且长宽比至少1.5的长轴才可用；平行阈值10度，距阈值不足5度视为不确定，不添加虚假的肯定或否定关系。该策略来自 pilot `reasoning.py::Evaluator.axis_relation`。原始 E/V 中无边不代表关系一定不成立。

## 运行与验证

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP
PY=/data/wgq/anaconda3/envs/rs_agent/bin/python
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest wrj_scripts.test_exp7_pilot_multi
"$PY" wrj_scripts/exp7_pilot_multi.py --dry-run --run-id preflight_pilot_new
# 真实运行依赖已启动的同配置本地模型服务；不自行占用/释放 GPU。
"$PY" wrj_scripts/exp7_pilot_multi.py --run-id live_pilot_new
```

离线预检 `wrj_results/exp7_landmark_roles/preflight_pilot_multi_001/`：SR24 自适应复杂图、SR26 自适应直答及显式强制复杂图，共3个条件、计划5次请求；全部第一阶段及117种假设第二阶段角色绑定均无上下文溢出。Gold/Draft 不读取，未产生真实模型预测。真实运行每题保留原输入、计划、实际请求响应、角色绑定及投影图，所有条件产生终止记录后才读取原 XML draft 评分。SR26的两个条件是**同一问题的对照**，不得把3个条件当成3道独立试题的泛化准确率。
