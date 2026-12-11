# Exp7 原版与 Pilot 多地标测试

原版Exp7全量重跑；合成夹具与pilot独立报告，不混合准确率。
本次三个数据组新调用次数合计：96

## 一、Center50（同一开发集）

|实验|正确数|总Token|累计API耗时（秒）|说明|
|---|---:|---:|---:|---|
|历史Exp4|48/50|186614|2270.778|历史真实50题|
|Exp6组合|50/50|157273|1627.739|29道Step2回放 + 历史其他阶段|
|原版Exp7|47/50 (94.0%)|174963|1967.494|本轮新50题，实际79次请求|

地标角色准确率：29/29 (100.0%)

各路径正确数：
- direct: 21/21 (100.0%)
- single_landmark: 26/29 (89.7%)

各历史结果的同题变化（新旧预测独立；非统计显著证明）：
- exp4: 新正确旧错误 1；新错误旧正确 2；共同错误 1
- exp6_composed: 新正确旧错误 0；新错误旧正确 3；共同错误 0

## 二、合成结构夹具（9题）

两道不支持的反例仅评分路由，不评分目标答案。
- 最终答案（7道有标签正例）：5/7 (71.4%)
- 地标角色（实际定位请求）：5/6 (83.3%)
- 路由及反例：9/9 (100.0%)
- 实际请求：13；{'completed': 7, 'unsupported_query': 2}

- direct: 1/1 (100.0%)
- multi_landmark: 3/5 (60.0%)
- single_landmark: 1/1 (100.0%)
- unsupported: —

## 三、DIOR_spatial_reasoning_pilot（独立适配测试）

使用源XML的HBB中心及可靠OBB属性，问题保持数据集原文；原版目标ID协议无法直接覆盖方向/计数答案。
同一pilot问题可有默认路由与显式强制多地标条件，两次执行不是两道独立题。原草稿真值未经人工最终验收，不能与Center50或合成夹具合并准确率。
- 终止用例：3；实际请求：4
- 路由：{'multi_landmark': 2, 'direct': 1}

草稿评分与逐题明细（适配器原始记录）：
```json
{
  "draft_source": "source_XML / computed_draft_pending_review",
  "gold_sha256": "5ea182c15c44b2fa68ef28f7edbb81e44ac9706c443979be74b5829d0371adbf",
  "draft_read_after_all_terminal": true,
  "conditions": [
    {
      "id": "SR24_adaptive",
      "task_id": "SR24",
      "route": "multi_landmark",
      "forced_multi": false,
      "dependent_locator": true,
      "predicted_answer": null,
      "draft_answer": {
        "count": 3
      },
      "draft_answer_exact": false,
      "draft_human_review_status": "pending",
      "predicted_landmarks": {},
      "offline_geometry_landmarks": {
        "L1": "o007",
        "L2": "o006"
      },
      "landmark_role_exact": false
    },
    {
      "id": "SR26_adaptive",
      "task_id": "SR26",
      "route": "direct",
      "forced_multi": false,
      "dependent_locator": false,
      "predicted_answer": {
        "direction": "左下方"
      },
      "draft_answer": {
        "direction": "左上方"
      },
      "draft_answer_exact": false,
      "draft_human_review_status": "pending",
      "predicted_landmarks": {},
      "offline_geometry_landmarks": null,
      "landmark_role_exact": null
    },
    {
      "id": "SR26_forced_multi",
      "task_id": "SR26",
      "route": "multi_landmark",
      "forced_multi": true,
      "dependent_locator": false,
      "predicted_answer": {
        "direction": "左上方"
      },
      "draft_answer": {
        "direction": "左上方"
      },
      "draft_answer_exact": true,
      "draft_human_review_status": "pending",
      "predicted_landmarks": {
        "L1": "o001",
        "L2": "o006"
      },
      "offline_geometry_landmarks": {
        "L1": "o001",
        "L2": "o006"
      },
      "landmark_role_exact": true
    }
  ],
  "unique_original_questions": 2,
  "condition_count": 3,
  "note": "SR26 adaptive and forced are two conditions on the same question, not independent samples. No benchmark-generalization claim."
}
```

## 局限
同一开发集重复实验仅说明该次运行；Pilot为少量XML草稿题，合成夹具是功能验证而非泛化数据。
