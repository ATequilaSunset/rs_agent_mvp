# Step2 Prompt 独立消融结果

本目录保存 [exp_step2_prompt](../../wrj_experiments/exp_step2_prompt/) 两组固定图 Step2 重放的独立 run ID 产物。

- 每组 29 次新 Step2 请求；第一步使用对应历史运行中真实模型输出的地标 ID，不重新生成，也不读取 Gold 绑定。
- 原历史用户消息逐字保留；仅替换 Step2 的追加提示说明。
- 50 题组合指标如出现，仅由历史简单图／Step1 与本轮新 Step2 合成，不视为完整重跑。

离线测试或预检不代表真实推理准确率；实际结果以各 run 的评分与请求记录为准。
