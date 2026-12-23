# OpenRSD 缓存类别接入验证

本轮已将 `configs/react_extraction.yaml` 的 OBB 后端切换为 OpenRSD，工具名仍为
`obb_detect`。仅支持已有 support 中的 20 个缓存类别，不提供缓存外类别的在线编码。
本轮只改上游工具接入；实例关联、航向处理、共享图校验器和下游保持原实现。

## Planner 调用约定

```json
{"action":"call_tool","name":"obb_detect","arguments":{"categories":["airplane"],"conf":0.3,"max_det":300}}
```

- `categories` 必填、非空，类别须属于工具实际列出的 `supported_categories`，且已在上游 requirements 声明；接受 plane / airplane、storage tank / storagetank 等现有英文别名，同义类别不能重复。
- `conf` 默认 0.3，保留 score > conf；`max_det` 默认 300，范围 1..300。
- Planner 不传 imgsz、head、prompt_type、框坐标或筛选答案的条件。
- 工具能力明确报告 `open_vocabulary=false`、`vocabulary_mode=cached_text_prompts`，避免把模型开放提示能力与当前接口范围混为一谈。
- 固定 text prompts、Align head、8 个 support prompts、尺度 800、seed 42。每次请求重置采样种子、类别顺序映射和 active head 阈值。

实际缓存规范类别：airplane、airport、baseballfield、basketballcourt、bridge、chimney、dam、
expressway-service-area、expressway-toll-station、golffield、groundtrackfield、harbor、overpass、
ship、stadium、storagetank、tenniscourt、trainstation、vehicle、windmill。

## 实现与审计

新增 `src/rs_agent/openrsd.py`、`openrsd_worker.py`，复用既有 JSONL worker 传输。
OpenRSD 的 MMDetection/MMRotate/MMEngine 模块仅在独立解释器中加载，模型常驻并可切换请求类别。
复用用户已验证的 `SimpleRun/inference_single_image.py` 构建及严格加载 checkpoint，未修改外部 OpenRSD 源码或安装依赖。

`tools.py` 负责后端分发，选用 OpenRSD 时不再检查或加载 YOLO OBB 权重；
`cli.py` 解析路径并传递配置；`upstream.py` 校验声明类别；Planner 提示与真实能力说明同步。
没有 `obb` 配置的原 profile 继续采用旧 YOLO 后端。

每次保存实际请求类别和 label 映射、原图尺寸及哈希、原始 cx/cy/w/h/angle_radians 框、
原图四点、置信度、模型与 support 哈希、请求/原始响应、worker 环境及日志。
原始预测文件位于模型 NMS/请求阈值及 max_per_img 之后、适配器过滤之前，不声称保存全部预 NMS 候选。
外接 HBB 裁至图像范围，OBB 四点保持原值。长轴通过现有共享 `axis_attributes` 从四点重算，
不把原始弧度当作北向航向，不补造面积或掩码。

## 验证结果

离线回归 **247/247 通过**，含新增 16 项 OpenRSD 回归。覆盖参数拒绝、别名与类别顺序、
缓存外类别与合法空检测的区别、原始预测保存、worker 复用及失败清理、跨请求状态重置、
上游 requirements 校验和 `extraction_results → spatial_v2` 链路。
详见 [offline_tests.log](offline_tests.log)。

真实检测使用物理 GPU6。烟测进程仅暴露 GPU6，因此逻辑 tool_device 临时为 0；
正式配置仍保持物理 GPU3/6/2/7、逻辑 tool_device=1、物理工具 GPU6。
没有运行 Qwen4 Planner 或下游模型；使用脚本明确发起 OBB 取证并验证 finish。
两题的烟测任务是提取该类别全部候选及无向轴，**不是原题完整作答，也不是检测精度基准**。

| 图片 | 请求类别 | 检出数 | 得分 | 无向长轴（度） | 现有 spatial_v2 校验 |
|---|---|---:|---|---|---|
| q0193 | airplane | 2 | 0.7496、0.5923 | 143.78、143.57 | 通过 |
| q0420 | ship | 3 | 0.6788、0.6570、0.6257 | 4.54、91.80、71.12 | 通过 |

![q0193 OpenRSD 检测](q0193/detections.png)

![q0420 OpenRSD 检测](q0420/detections.png)

常驻 worker 从 airplane 切换到 ship，再返回 airplane，全部规范化检测与首次完全一致。
另验证 ship/airplane 混合词表的动态 label 映射；conf=1 返回合法空检测；
缺少 categories、请求 swimming pool、传入 imgsz 均在模型调用前明确拒绝。
详见 [integration_summary.json](integration_summary.json)、[integration.log](integration.log)、
[rejected_arguments.json](rejected_arguments.json)。

## 保持不变的部分及结论边界

本轮没有调整实例关联阈值/规则，也没有增加机尾到机头的有向证据。
因此本次接入通过不代表 q0193 原题的面积需求、跨工具关联和北向航向已经解决。
尚未验证 Qwen4 是否在真实规划中稳定使用新工具参数，也未进行整题正确率对照。

哈希核对确认：9 个冻结组件、9,289 个历史产物文件和 4 个外部 OpenRSD 关键源码文件均未改变。
本轮改动只涉及 OBB 接入、上游参数路径、当前 ReAct 配置/提示及说明/测试。
仍使用原 `spatial_v2` / `spatial_answers_v2`，没有新增图/答案协议。
详见 [preservation_checks.json](preservation_checks.json)、[upstream_changes.patch](upstream_changes.patch)。

真实检测复现脚本：[verify_integration.py](verify_integration.py)。其结果目录采用固定命名且上游目录拒绝覆盖；
再次运行前应改用新的输出目录，保留本次记录。
