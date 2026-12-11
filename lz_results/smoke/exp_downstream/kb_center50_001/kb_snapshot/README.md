# 中心图问答知识库 v0.2.0_center

25条通用规则；中心方向与中心欧氏距离。没有读取或归纳场景样例、答案、预测或实验结果。
通用来源只含任务规范、指定通用函数和用户中心定义；数据集目录规范作为明确例外，详见sources.jsonl和manifest。
retrieve.py与retrieval_config.json逐字复用旧版，query-only、seed_top_k=6、依赖展开、无硬截断；TEXT不用于排序或规则命中。
B固定文本在fixed_workflow.txt，与旧通用流程逐字相同。

校验：python validate.py。冻结：python freeze.py；冻结后不可覆盖，变更需新版本。
两条自拟检索自检在selfcheck_cases.jsonl及selfcheck_results.json；一条证据完整，一条缺少会改变最近集合的中心/框/距离证据。
注入只使用knowledge_context，不注入来源快照、检索理由或自检答案。
