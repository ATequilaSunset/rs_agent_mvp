# README.md:3-3 :: architecture_intro
遥感图像 agent 的最小实现项目。已实现39样本数据整理、Qwen工具规划循环、三个真实YOLO工具、对象融合、确定性几何构图及轨迹校验。agent阶段以图文本为终点；另提供独立的图文本LLM问答与gold评估。GT独立保存，不进入planner、工具或图问答的模型请求。设计与验收范围见 [plan.md](plan.md)。

# README.md:80-80 :: partial_graph_limitation
- 原E/V协议没有完整的逐对unknown表示。因此导出是观测到的部分图，缺少语义边不能解释为关系不存在；当前不做下游问答。

