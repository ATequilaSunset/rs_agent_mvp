# RS Agent MVP

## 11/27：HBB 切换为 LAE-DINO

`hbb_detect` 使用本地 LAE-DINO Swin-T LAE-1M 权重与独立 `lae` Python 环境。
OBB 和 Segment 继续使用 YOLO；三种工具统一输出原图像素 observation，沿用既有融合、几何和图导出协议。
`configs/default.yaml` 的 `hbb` 配置绑定解释器、代码仓库、模型配置、checkpoint、BERT 和词表路径。
`weights_dir` 仍为 OBB/Segment 的 YOLO 目录。

HBB 由执行器输入 `configs/lae_dino_dior20.json` 的固定、带版本 DIOR 20 类英文词表，
使用 `custom_entities=True`，类别编号按该次词表顺序解释。仅接受 `conf`、`max_det`，
默认分别为 `0.2`、`300`，max_det 范围 1–300；适配器显式保留 `score > conf` 的预测。
缩放采用 LAE 模型配置，默认保留宽高比的 `(800,1333)`；不接受 YOLO 的 `imgsz` 参数。
模型常驻独立 worker，运行结束或调用失败时清理进程。启动失败不会退回旧 HBB 模型。
服务区和收费站统一为 `expressway-service-area`、`expressway-toll-station`。

无需 Planner 的真实检测/构图检查，以及单样本完整链路（后者需要先启动 Qwen 服务）：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/check_lae_hbb.py \
  --output-dir output/tool_checks/my_lae_hbb

# thinking 下游使用 40960 上下文；仅在目标 GPU 空闲时启动。
python scripts/start_planner.py --gpus 0,1 --max-model-len 40960 \
  --gpu-memory-utilization 0.95 --reasoning-parser deepseek_r1
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/run_end_to_end.py \
  --sample-dir dataset/DIOR_center_relative_50/samples/dior-center-11896 \
  --output-dir results/end_to_end/my_11896
```

完整链路仅从所选目录读取 `question.json` 和 `original.jpg`，重新执行 Planner→真实工具→图→TEXT*→LLM，
不使用样本自带的 TEXT、XML、task 或答案。产物包括来源哈希、两套环境、上游完整轨迹、原始预测、
图校验和下游请求/响应/答案。下游使用独立中心协议 `center_v1`；上游图仍沿用框边界方位协议。
配置词表与图内一致性不证明检测正确或完整。历史 YOLO 实验数据保留其原模型含义。
启用 reasoning parser 的服务通过本地 middleware 按请求的 `enable_thinking` 决定是否拆分思考，
兼容 vLLM 0.8.5 下同一服务的非 thinking Planner 和 thinking 下游；原始模型输出不改写。

## 11/27：独立下游入口（query + TEXT → TEXT* → LLM → answer）

新增下游模块与历史39题、center50实验并存。第3步接收已观察对象与问题，不读取GT答案、task、制作阶段的参照ID，也不调用检测工具。默认使用Qwen3-32B thinking与B固定流程；知识库可选。

输入见 [examples/downstream/query.json](examples/downstream/query.json)：顶层为`query`、`TEXT`及可选`sample_id`。`TEXT.E`每个对象要求唯一`id`、`category`、原图像素`bbox=[xmin,ymin,xmax,ymax]`；可带一致的`center`。`TEXT.V`是关系列表，可以为空。也接受旧graph JSONL的`id/messages`封装，但不会沿用旧system提示或读取额外标签。

本入口明确采用`center_v1`：从E的bbox/一致center确定性生成所需中心方位和中心欧氏距离；原始V保存在输入记录中，不假定其语义。原V的方位或中心距离与E矛盾会阻断；旧框距离及其他关系只记入审计，不转称中心关系。缺失几何事实可以从完整E按该契约推导，检测漏失对象不能补造。

从query+E绑定参照，保留全部E，仅将全部目标类别候选到参照的几何关系送入TEXT*。预处理不按方位或top-k挑答案。当前支持单参照、八种中心方位、“所有”及最近/最远k个、极值参照与同一参照的距离复指。无法唯一绑定、缺失类别、未解析条件及未定义的“之间/附近”等关系返回结构化反馈，不静默删条件。双参照示例见[unsupported_between.json](examples/downstream/unsupported_between.json)，本版本明确阻断，待任务先定义几何口径及输出格式。

无需模型服务的准备，以及连接已启动服务的真实推理：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -m rs_agent.downstream_cli prepare \
  --input examples/downstream/query.json --output-dir output/downstream/demo_prepare

PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python -m rs_agent.downstream_cli run \
  --input examples/downstream/query.json --output-dir output/downstream/demo_run
```

输出目录拒绝覆盖已有非空产物。每题保留准备结果、TEXT*、绑定与裁图审计、实际请求/响应、思考和最终原文、有效答案及反馈。准备失败不调用LLM；API失败、非stop、非法/未知/重复ID均不产生有效答案。模型返回后独立核对已观察证据中的方位、完整集合、数量和排序；冲突只报告、保留原输出，不自动改成代码答案或重试。图内一致性不能证明检测完备或真实场景答案正确。

每题主要文件为`TEXT_star.json`、`bindings.json`、`projection_audit.json`、`request.json`、`response.json`、`llm_thinking.txt`、`llm_final_answer.txt`、`generation.json`、`answer.json`、`feedback.json`与`trace.json`。未调用模型的分支不制造response或思考文本。live在调用前用本地tokenizer检查完整输入加输出预算，超限返回`context_error`且不调用、不截断。默认上下文40960、输出4096；可用`--max-model-len`与`--tokenizer-path`显式调整。

上游程序也可直接调用：

```python
from rs_agent.downstream import run_query

result = run_query(query, TEXT, output_dir="output/downstream/request_001")
answer = result["answer"]
# answer["status"] == "answered" 时使用 target_ids 和 objects。
# 其他状态保留反馈；answer_conflict 中有效 target_ids 为 None，
# 原始模型选择保存在 raw_target_ids，服务不会自动修复或重试。
```

状态约定：`ready`为离线准备成功；`answered`为真实调用或明确回放中通过校验的答案；`abstained`为模型null；`needs_evidence`为缺失/歧义；`unsupported_query`为未定义关系或未解析条件；`invalid_input`为图证据冲突或结构错误；`invalid_response`为模型输出不合约；`answer_conflict`为返回选择违反当前证据；`context_error`、`configuration_error`、`api_error`分别记录预算、配置和服务失败。所有结果都声明上游观察完备性未知。反馈包含`stage/code/message/details`，调用方可据此选择核对问题、补充观测或处理服务错误。

`replay`使用`--response`或`--responses-dir`读取保存响应，始终标记`replay_only=true`、模型调用数0。它用于校验已有输出，不代表模型在新提示下重新答题。查看单题TEXT*与反馈可执行：

```bash
python scripts/visualize_downstream.py --run-dir output/downstream/demo_run
# 有原图时附加 --image /absolute/path/to/original.jpg
```

该命令输出`review.html`及`TEXT_star.svg`，不调用模型或修改目标ID。

本步骤提供反馈记录供调用方决定下一动作，不自动调用上游重检。默认B流程文本在[prompts/downstream_workflow.txt](prompts/downstream_workflow.txt)，中心协议在[prompts/downstream_system.txt](prompts/downstream_system.txt)。历史冻结数据与实验不修改。

离线接口回归（仅query/TEXT，不读答案、不调用模型）：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/check_downstream_contract.py \
  --output /tmp/downstream_contract_check.json
```

以下为既有生产链路及历史实验记录。

遥感图像 agent 的最小实现项目。已实现39样本数据整理、Qwen工具规划循环、三个真实YOLO工具、对象融合、确定性几何构图及轨迹校验。agent阶段以图文本为终点；另提供独立的图文本LLM问答与gold评估。GT独立保存，不进入planner、工具或图问答的模型请求。设计与验收范围见 [plan.md](plan.md)。

## 图文本问答与 gold 比对

已将全量 `dior39_001/graph.jsonl` 的39条原始messages完整输入Qwen3-32B，未裁剪节点或边、未改写system/user内容。5条输入超过8192 tokens，最长28710；本次服务使用30720上下文、单并发、BF16双卡，输出上限512，关闭thinking、temperature=0、seed=42并约束JSON对象输出。

从真实回复严格提取 `target_ids`，映射到该图的节点类别与bbox，得到目标对象集合及数量。GT没有节点ID，因此采用同类别、连续坐标IoU≥0.5的最大一对一匹配，优先匹配数量、再优化总IoU。39题均按无序答案集合评分；null、空答案、解析或请求失败均保留在全量分母中。

结果目录：[output/qa/dior39_qwen3_001](output/qa/dior39_qwen3_001)。

| 指标 | 结果 |
| --- | --- |
| 样本/模型真实回复 | 39 / 39 |
| 返回目标列表 / null | 20 / 19 |
| 非法回复、服务或上下文失败 | 0 |
| 答案集合完全正确 | 5/39，12.82% |
| 数量正确 | 20/39，51.28% |
| 目标级micro Precision / Recall / F1 | 21.88% / 10.45% / 14.14% |
| TP / FP / FN | 7 / 25 / 60 |

这些是端到端结果，不是单独的LLM推理准确率。输入图中只有35/67个gold答案目标具备同类IoU≥0.5匹配，完整答案节点覆盖19/39题；这个覆盖上界也不保证参照物或推理证据齐全。

- `comparisons.csv`：逐题问题、预测ID/类别/框/数量、gold、匹配IoU和正确性，UTF-8 BOM便于表格软件打开。
- `comparisons.jsonl`：完整逐题评分与输入图的答案节点覆盖统计。
- `predictions.jsonl`：模型原始回复文本与提取变量，null与[]区分保存。
- `summary.json`：全39题的准确率、micro/macro指标及覆盖上界。
- `traces/`：每题真实请求和完整API响应；`input_integrity.json`校验39条原消息及prompt token数量一致。

复现推理或只重新计分：

```bash
conda activate rs_agent
python scripts/start_planner.py --gpus 0,1 --max-model-len 30720
bash scripts/evaluate_graph.sh --output-dir output/qa/my_graph_qa

# 不重复请求模型，仅重算已有输出的比对指标。
bash scripts/evaluate_graph.sh --output-dir output/qa/my_graph_qa --score-only
python scripts/stop_planner.py
```

新增的变量提取及匹配评分检查连同既有回归检查，共32项测试通过。

## 已完成的冒烟结果

| 运行 | 完成/执行失败 | 非空图/空图 | 节点 | 边 | 工程校验 |
| --- | --- | --- | --- | --- | --- |
| 固定10样本 `smoke_001` | 10 / 0 | 9 / 1 | 32 | 442 | 通过 |
| 全部39样本 `dior39_001` | 39 / 0 | 31 / 8 | 175 | 5607 | 通过 |

全量运行约122.7秒（不含进程预检与模型首次加载），记录100次planner响应、61次真实工具调用：HBB 15次、OBB 38次、Segment 8次。全量产物为 [graph.jsonl](output/runs/dior39_001/graph.jsonl)、[report.json](output/runs/dior39_001/report.json)、[validation.json](output/runs/dior39_001/validation.json)。完整轨迹与原始观测在同目录的 `traces/`、`observations/`，对象测量在 `measured_nodes.jsonl`。

22项关键回归检查通过。图像与检测框人工抽查及分割mask尺寸/面积检查记录在 `output/runs/smoke_001/`。这些结果确认真实执行链路及图协议通过；8个空图和部分图中的类别缺失仍是实际能力限制，不是准确率评估通过。

## 数据与 agent 运行

数据位于 `dataset/DIOR_650/`：39张原图、`inputs.jsonl`、独立 `ground_truth.jsonl`、`manifest.json` 和固定10条 `smoke_ids.json`。只有带GT的39条test样本参与测试。图片 `15776` 保留真实800×787尺寸。

在项目根目录运行下列命令。包装脚本固定使用 `rs_agent` 解释器及工具物理GPU 3；planner继续使用GPU 0、1。运行会话需要能访问宿主GPU与本机服务。

```bash
bash scripts/run_agent.sh prepare
bash scripts/run_agent.sh preflight
bash scripts/run_agent.sh check-tools --output-dir output/tool_checks
bash scripts/run_agent.sh run --split smoke --run-id my_smoke
bash scripts/run_agent.sh run --split all --run-id my_dior39
bash scripts/run_agent.sh validate --run-dir output/runs/my_dior39
```

每次使用新的run-id；已有非空运行目录不会被覆盖。工具GPU可通过 `CUDA_VISIBLE_DEVICES` 显式设置。`configs/default.yaml` 控制planner地址、调用预算和超时，`skill.md`提供实际运行时工具说明。

输出位于 `output/runs/<run-id>/`：`graph.jsonl`、`report.json`、`validation.json`、逐样本status和trace、完整工具observation及扩展测量。主图严格使用既有 `output/full.jsonl` 的双层JSON协议，参考文件保持不变。节点/边必须追溯到真实模型观测和几何计算；无法支持的类别、空图及未知关系分别报告。

## 能力边界

- HBB与Segment的当前权重可可信映射到DIOR的飞机、船、车辆；OBB覆盖更多DOTA兼容类别。实际类别表与映射保存在每次运行的 `tool_capabilities.json`，不按class ID跨模型对齐。
- 不支持的体育场、水坝、风力发电机等类别不会通过GT或常识补齐。通用预训练权重也可能出现漏检和误分类；工程测试通过不代表检测准确率通过。
- mask与OBB长轴测量另存sidecar。几何包含不产生语义inside；OBB长轴不产生有向same_heading/different_heading。
- 原E/V协议没有完整的逐对unknown表示。因此导出是观测到的部分图，缺少语义边不能解释为关系不存在；当前不做下游问答。
- planner每题按需选择工具，不强制每题调用三种工具；独立tool checks分别验证三种真实权重的推理接口。

关键语义及协议测试：

```bash
conda activate rs_agent
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Planner 运行配置

状态记录（2026-11-21）：图文本问答评估完成后已再次停止本次临时服务。既有验证结果和模型文件保留；再次运行agent或图问答前需重新启动对应上下文配置的服务。

| 项目 | 配置 |
| --- | --- |
| Python | `/data/wgq/anaconda3/envs/rs_agent/bin/python` |
| 本地模型 | `/data/lz/models/Qwen3-32B` |
| 服务地址 | `http://127.0.0.1:18000/v1` |
| API 模型名 | `qwen3-32b` |
| GPU | 默认物理卡 `0,1`，TP=2 |
| 精度与容量 | BF16、8192 token 上下文、单并发、eager 执行 |
| 依赖 | PyTorch 2.6.0+cu124、vLLM 0.8.5.post1、Transformers 4.51.3 |

执行 GPU 命令的会话需要能访问宿主 GPU。端口 8000 已被其他服务使用，本项目默认使用 18000。启动前重新检查 GPU 是否空闲。

## 复现验证与启动

在项目根目录执行：

```bash
conda activate rs_agent

CUDA_VISIBLE_DEVICES=0,1 python scripts/check_cuda.py \
  --port 18000 --output output/planner/cuda_check.json

python scripts/start_planner.py --gpus 0,1 --port 18000

python scripts/verify_planner.py --wait-seconds 600 \
  --output output/planner/service_check.json
```

`start_planner.py` 后台启动服务并记录 PID。若上次启动的进程仍存在或端口已占用，脚本会停止，避免重复启动。需要直接在前台观察启动过程时，可单独运行 `bash scripts/serve_planner.sh`。

`verify_planner.py` 检查模型列表并发送一次非 thinking 的 JSON 动作格式请求，保存请求、原始响应与解析结果。这项测试不调用 YOLO 工具，也不等价于 39 样本的 agent 冒烟测试。

当前两卡 CUDA 实算与服务生成验证均已通过。工具动作请求应设置 `response_format={"type":"json_object"}`，以保证可直接解析 JSON，避免返回 Markdown 代码围栏。

## 连接服务

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:18000/v1", api_key="EMPTY")
response = client.chat.completions.create(
    model="qwen3-32b",
    messages=[{"role": "user", "content": "请简述你的工具规划职责。"}],
    temperature=0.7,
    top_p=0.8,
    max_tokens=256,
    seed=42,
    extra_body={"top_k": 20, "chat_template_kwargs": {"enable_thinking": False}},
)
print(response.choices[0].message.content)
```

API key 为本地客户端占位值；服务只绑定本机回环地址。

## 日志与验证记录

- `output/planner/server.log`：vLLM 服务日志。
- `output/planner/launch.json`：实际 PID、GPU、端口、模型及解释器。
- `output/planner/cuda_check.json`：两卡 FP32/BF16 矩阵计算与端口检查。
- `output/planner/service_check.json`：模型列表与实际生成请求的验证结果。

查看日志：`tail -f output/planner/server.log`。

停止本项目服务：`python scripts/stop_planner.py`。脚本核对解释器、项目目录、模型路径、端口及独立进程组身份后发送SIGTERM，等待工作进程退出并记录 `output/planner/shutdown.json`。模型权重、虚拟环境与测试产物保留。

## OBB 完整图与长轴关系问答（spatial_v2）

`configs/spatial_v2.yaml` 启用新版链路：原始问题和原图 → LLM Planner 选择工具 → Python 执行器调用真实工具 → Python 规则计算完整 OBB 图 → 下游 LLM 判断关系。Planner 仍能看到全部工具能力，程序不使用关键词替它选择工具。初期配置仅允许一次工具调用，检测缺失时报告证据不足，不自动补检。

新版图在 `TEXT.schema_version` 标记为 `spatial_v2`。实体 `E` 保留 `id/category/bbox/center`，可扩展的 `attributes` 记录 OBB 四角、无向长轴角、长短轴长度、长宽比和长轴可靠性，`provenance` 指向原始检测。关系 `V` 使用 `source/relation/target/value/unit` 等字段，可追加新的关系类型。现阶段包含原有方位、像素距离，以及可靠长轴之间的 `axis_angle_difference`。夹角取 `min(|a-b|,180-|a-b|)`，范围为 0° 至 90°；生产器不写入平行或垂直的判断标签。

图保留最新一次 OBB 检测的全部对象，不按 Planner 的类别范围裁剪，不与 HBB 或分割结果融合。原始问题和完整图直接进入下游，不经过旧版角色正则解析和 `TEXT*` 候选边投影。旧版方位、距离题继续使用默认配置和原有协议。

下游采用 `spatial_answers_v2` 答案协议，支持对象筛选和长轴关系判断。LLM 返回 `answer_type/answer/evidence/reason`，可选 `reference_ids/relation`。`answer_type=objects` 时，`answer` 为目标 ID 列表；`answer_type=boolean` 时为布尔值。`null` 表示证据不足，空目标列表表示模型认为当前图中没有匹配对象。参照物由 LLM 按题意定位，没有参照物时 `reference_ids` 可省略或为空。程序不按问题关键词限制入口，也不要求同类检测恰好有两个；可从多个对象中定位一对对象，或从同类、跨类别候选中筛选多个目标。

`evidence` 引用节点属性（`kind=node, object_id, attribute, value`）或关系边（`kind=edge, source, relation, target, value/unit`）。程序核对 ID、实际属性和关系值，并按配置容差检查声明的平行/垂直结论。涉及比较的对象长轴不明确时记为 `excluded_ambiguous_axis`，缺少必要证据时为 `needs_evidence`；无关对象不会触发整题剔除。原始模型答案、选择和错误均保留，程序不会修正目标列表。旧版 SR10 五字段答案仍可显式解析，以便回放历史响应。

证据检查通过只证明所引用图内事实和声明的长轴关系一致，不证明 LLM 对题意、参照物定位或目标集合完整性的理解正确。输出中的 `question_semantics_certified=false` 和 `selection_completeness=not_certified` 标明这一边界；这些方面仍需独立评测或人工复核。框架尚未实现所有空间题型的数值校验器。模型仍被要求输出严格 JSON；若整段回复仅为一个 JSON 代码围栏，解析器允许去掉这一格式包装，并记录 `transport_format/transport_wrapper_removed`。混合解释文字、多段回复、重复字段或无效值仍会拒绝，原始响应始终保留。

配置中长宽比下限暂设为 `1.5`，平行及垂直容差均为 `10°`，均可在 `spatial_policy` 调整。节点和关系可扩展，不代表其他问答类型已实现。新版当前使用 `baseline` 或 `workflow` 提示词，不接入只支持 `center_v1` 的旧知识库。

启动本地服务后，用公共输入文件运行 SR10（输出目录须为新目录）：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/run_spatial_end_to_end.py \
  --input-jsonl dataset/DIOR_spatial_reasoning_pilot/inputs.jsonl \
  --sample-id dior-spatial-SR10 \
  --output-dir results/spatial_pipeline/sr10_spatial_v2_001
```

该命令仅读取公共 `inputs.jsonl` 中的题目和原图；不读取对象标注、准备好的图或参考答案。`upstream/` 保存 Planner 请求与响应、原始检测、测量来源、完整图及重算验证；`downstream/` 保存完整输入、实际请求与响应、思考文本、答案和检查反馈。`report.json` 同时返回目标、参照物和夹角证据，区分工程执行完成、证据不足和取得有效回答；它不宣称检测准确率已通过。单独测试新版图的下游时，可直接使用 `python -m rs_agent.downstream_cli run --input <graph.json> --output-dir <new-dir> --max-model-len <服务实际上下文长度>`。服务长度必须足够容纳完整图与输出预算；框架不自动删减图以适应上下文。端到端入口默认预算为 16,384 token；更大的图需启动并显式配置更长上下文服务。
