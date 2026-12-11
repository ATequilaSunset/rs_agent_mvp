# Exp1：spatial_v2 全量上游实验及产物检查

## 实验设定

- 当前27道有效题目，14张不同原图；样本目录06232无现行题目，未纳入。输入题目来自 questions_modified.jsonl；仅 SR01 与 inputs.jsonl 文案差异，采用最新权威文案。
- 环境：rs_agent 主流程、Planner、SAM3；LAE-DINO 按原适配器在 lae 独立 worker 运行。
- GPU4/5：Qwen3-32B BF16 TP=2；GPU5 同时用于感知工具。Planner 独立端口18004，CPU offload 4 GiB/卡，显存利用率0.75，上下文8192。实验完成已停止该服务、释放GPU4/5，原18000服务未改动。
- 采用 spatial_v2_river.yaml 派生的实验配置（21类）；HBB/SAM3 词表统一扩展河道。其余阈值和工具协议不变；每题最多3次实际工具调用，首次动作/工具错误停止该题，继续下一题。
- 只运行上游真实 Planner/视觉工具/Python 构图；无下游LLM调用。GT XML、私有题目表达式及参考掩码仅用于事后核查，不参与推理。
- 首次会话在24题提交后退出143；中断现场见 interrupted_attempt_01/。保持配置不变，仅续跑SR28–30，不重算前24题。

## 总体结果

- 已全量尝试：27/27；工程完成 23，失败 4。四道失败均保留原始图、观测和错误。
- 27份图均非空、单图结构校验通过；节点合计 211、关系边合计 7722。全量 run validator 返回 false，是因为4题执行失败；23题完成样本的来源/确定性重算校验无额外报错。
- 成功工具调用：HBB 28，OBB 8，SAM3 4；共40次。Planner 响应67次。
- 逐题视觉及证据评审：9题与XML草稿一致，3题近似参考通过，12题明确不通过，2题证据不充分，1题待复核。即12题暂可用、15题存在需修复/复核问题。此处不是最终准确率。
- Offline geometry diagnostic依据私有题目表达式对产物做工程诊断（非下游模型）；其中13题在pilot筛选边际下可计算，但SR12虽可算却使用错误的掩码语义，不能计入通过。

## 逐题结论

|题号|图像|执行|工具|结论|说明|
|---|---|---|---|---|---|
|[SR01](visuals/SR01.jpg)|03308|completed|HBB→SAM3|参考通过|储罐两个独立实例完整且匹配；HBB→SAM3 正确。面积5038/16944 px²，差11906；相对近似合并参考 IoU=0.9764，参考连通区域面积差11618，差值偏高288 px²（2.48%）。|
|[SR02](visuals/SR02.jpg)|03308|completed|HBB→SAM3|参考通过|两储罐实例、面积和位置齐全，面积大者在右下方。参考合并掩码 IoU=0.9764。|
|[SR03](visuals/SR03.jpg)|06113|completed|HBB|不通过|HBB 将同一立交桥的桥体与含桥端整体分别检测成 o003/o004；两服务区定位正常，但单一参照物不唯一。|
|[SR07](visuals/SR07.jpg)|06967|failed|HBB→HBB|不通过|河道和桥梁均未正确检测，桥梁被另标为 dam，HBB 只有3个 dam 框；SAM3 被拒绝，无河道/桥梁掩码及可靠长轴。|
|[SR08](visuals/SR08.jpg)|06967|failed|HBB→HBB|不通过|与SR07同图；HBB 无 bridge/river_corridor 引导框，SAM3 未执行，不具备真实交集面积。|
|[SR09](visuals/SR09.jpg)|07674|failed|HBB→OBB|不通过|HBB未检测出河道，两座桥梁仅局部框，水坝多框，OBB也未提供桥梁长轴；SAM3 被拒绝。|
|[SR10](visuals/SR10.jpg)|07674|completed|OBB→HBB|不通过|OBB无 bridge 检测，HBB仅提供两个桥梁局部框，均缺可靠长轴和桥梁夹角；虽 finish，不能判断平行。|
|[SR11](visuals/SR11.jpg)|12011|completed|HBB|草稿一致|4棒球场及1田径场全部匹配；按XML中心规则，左上方最近棒球场结果与草稿一致。|
|[SR12](visuals/SR12.jpg)|12011|completed|HBB→SAM3|不通过|4棒球场均有掩码，但SAM3分割的是裸土内场，缺外场草地。合并参考IoU=0.2119，最大面积排序发生变化；上缘裁切及概略参考边界也需人工复核。|
|[SR13](visuals/SR13.jpg)|12091|completed|HBB|草稿一致|篮球场1个、车辆3辆均匹配，最近车与草稿一致。|
|[SR14](visuals/SR14.jpg)|12091|completed|HBB→OBB|草稿一致|6网球场、3辆车全部关联，9个相关对象长轴可用；与草稿一致，匹配可比较角误差0.086–4.264°。|
|[SR15](visuals/SR15.jpg)|12129|completed|HBB|不通过|Planner仅调用HBB，未获取实例掩码；不能用框面积解释“最小”。另有左缘小型船只候选，须区分任务是否包含所有可见船只。|
|[SR16](visuals/SR16.jpg)|12129|completed|OBB|待复核|4艘XML大型船均有可靠长轴且误差0.175–1.849°；OBB额外检出左缘2个小船候选，其中一项长轴不可靠，按严格左上参照绑定规则不唯一。需复核小船标注范围。|
|[SR17](visuals/SR17.jpg)|12301|completed|HBB→OBB|不充分|4球场、3车辆均匹配，球场轴角54.10–55.55°，但3个球场长宽比1.463–1.492低于当前1.5阈值。数据集共同长轴规则允许>=1.4，框架未提供可靠组共识，不能把全部角度当作可靠关系。|
|[SR18](visuals/SR18.jpg)|12301|completed|HBB|草稿一致|4球场和3车辆均匹配，相对中心计数为4，与草稿一致。|
|[SR19](visuals/SR19.jpg)|12996|completed|HBB|草稿一致|5个储罐均匹配，最右储罐左上方最远者与草稿一致。|
|[SR20](visuals/SR20.jpg)|12996|completed|HBB→SAM3|参考通过|5储罐HBB/SAM3完整关联，合并参考IoU=0.9457，左下较大储罐定位合理；按预测中心距离593.85 px。独立掩码最终真值尚缺，数值非最终认证。|
|[SR21](visuals/SR21.jpg)|13775|completed|HBB|草稿一致|4架飞机HBB定位完整，右上方最近者与草稿一致。|
|[SR22](visuals/SR22.jpg)|13775|completed|HBB|草稿一致|4架飞机定位完整，最近对象方向为右下方，与草稿一致。|
|[SR23](visuals/SR23.jpg)|13930|completed|HBB|不通过|6网球场定位正常；同一篮球场被检测为整场和两个半场，共3个篮球场节点，参照语义不唯一。|
|[SR24](visuals/SR24.jpg)|13930|completed|HBB→OBB|不通过|6网球场均有可靠长轴；篮球场整场与两半场重复仍保留，参照不唯一；不是几何夹角计算错误。|
|[SR25](visuals/SR25.jpg)|14762|completed|HBB|草稿一致|6个风力发电机均匹配，按近到远有序目标与草稿一致。|
|[SR26](visuals/SR26.jpg)|14762|completed|HBB|草稿一致|6个风力发电机定位完整，复合相对方向左上方与草稿一致。|
|[SR27](visuals/SR27.jpg)|17162|completed|HBB→OBB|不通过|HBB已经找到2艘主船；Planner额外调用OBB，新增顶边裁切/误检船候选o007及另一辆车，最上方参照被错误绑定到顶边候选，候选排序不足。|
|[SR28](visuals/SR28.jpg)|17162|completed|HBB→OBB|不充分|与SR27同图，顶边额外ship导致参照异常，且底部XML车辆对应o011仅HBB，缺长轴；不能完成完整平行计数。额外车辆可能真实未标注，需复核。|
|[SR29](visuals/SR29.jpg)|18404|completed|HBB|不通过|Planner仅HBB并finish，虽找到2服务区及3标注车辆（另有高速路上额外车辆），无独立掩码，不能判断完整包含。|
|[SR30](visuals/SR30.jpg)|18404|failed|HBB|不通过|Planner选择了正确分割类别，但自行填写的box_prompts仅两位小数，与保存HBB全精度坐标不一致；执行器按契约拒绝分割。保留失败，不手工代替Planner动作。|

## 优先改进建议（本实验未对代码或结果进行事后修正）

1. 河道与桥梁的真实感知能力先单独验收：仅扩展词表不保证检测；SR07–09 缺少真实掩码，不能使用框或标注代替。
2. Planner加强测量充分性：最小/最大面积题必须Segment；完整包含/相离必须两个独立掩码；不允许仅用HBB完整结束这些题。SR30尽量只传categories，由执行器绑定完整精度框。
3. 场景内实例粒度一致性：SR03桥体/整体、SR23/24整场/半场会破坏唯一参照；跨工具未匹配节点保留是设计约定，不应直接删除，需另定义同类重复/部分整体关联机制。
4. 分割语义对齐：棒球场需要完整比赛区域，不是内场；相关GT为裁切场景的近似参考，需重新检查样本是否适合面积任务。
5. 明确共同长轴的可靠性契约（SR17）并核查船只/车辆额外候选的标注范围（SR16/27/28）。不能将XML未匹配自动等同于FP；对可能实际存在的目标需人工核查。

## 文件索引

- [完整上游图](../upstream/graph.jsonl)、[样本执行状态](../upstream/sample_status.jsonl)、[工程校验](../upstream/validation.json)、[运行报告](../upstream/report.json)。
- [逐题评审CSV](review_decisions.csv)、[可计算性及定位/掩码比对详细结果](audit.jsonl)、[结构化总览](summary.json)、[连通域近似参考对比](reference_component_metrics.json)。
- visuals/ 每题一张左右对比图（左XML标注及近似合并参考，右预测Graph框、OBB与掩码；不相关类别未绘制，全部节点仍在原图文件中）。
- 所有XML和草稿标注均未人工终审；已有mask_gt.png是近似合并参考，不能当作重叠实例的独立GT。此处为上游证据可用性审查，不是下游QA准确率。
