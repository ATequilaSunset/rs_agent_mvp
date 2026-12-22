# RS Agent MVP

项目使用 **downstream** 统一处理空间图问答。安装项目后使用 `rs-downstream run`，在当前工作区可直接使用 `./rs-downstream run`。默认策略为 `C_optimized`。

[流程图、参数和审计字段](docs/qwen4_architecture.md) · [空间测量与算子](docs/spatial_operator_rules.md) · [上游和下游迭代约束](AGENTS.md)

使用 `--condition D_graph_board` 启用 [Graph-Board](docs/downstream_graph_board.md)。模型先区分主体、参照与对象间关系，程序按序执行分排、长轴和极值等节点定位算子，模型根据结果和按需加载的知识库指定行列集合并可修订角色，最后读取完整节点 JSON 和 Markdown 关系矩阵作答。

## 使用固定图

```bash
./rs-downstream run \
  --input /data/lz/Bench/DIOR_Spatial_each_class/graphs/inputs.jsonl \
  --sample-id dior-center-15624 --sample-id dior-spatial-SR31 \
  --output-dir output/downstream_001
```

使用 `--sample-id` 选取少量代表题。省略该参数会读取文件内全部问题。输入可以是题目的 `query` 和 `TEXT`，或上游导出的 `graph.jsonl`。只接受 `spatial_v2` 图和 `spatial_answers_v2` 答案。需要对照时追加 `--condition A_full --condition B_landmark --condition C_optimized --force-subgraph`。这三项分别比较全图、地标邻接边和按问题筛边的效果。所有路径保留原始完整节点和测量来源。

## 端到端运行

默认端到端入口在一个进程中加载一次 `Qwen4-35B-A3B`。上游完成规划、取证和构图复核后，下游复用该实例做纯文本问答。只传原问题和完整的 `spatial_v2`，最后由现有 `spatial_answers_v2` 校验器检查答案。无需启动 Qwen3 服务。

使用 `sr_harness` 环境，从项目根目录执行。以下两条命令分别适用于从图像开始推理和直接使用已保存的图。

```bash
export PYTHONPATH=src
/data/wrj/sr_harness/bin/python scripts/run_spatial_end_to_end.py \
  --input-jsonl output/upstream_migration/20261211_001/public_inputs/inputs.jsonl \
  --sample-id thinkgeo_q0087 --output-dir output/my_qwen4_run

./rs-downstream run \
  --input output/my_qwen4_run/acquisition/graph.jsonl --output-dir output/my_qwen4_qa
```

两个入口默认选用 [六卡配置](configs/react_extraction_ngram_sharded.yaml)。也可用 `--config configs/react_extraction.yaml` 选择四卡配置。端到端运行中，`--upstream-only` 在构图复核后结束，`--no-thinking` 仅关闭下游思考。下游预留 4,096 个输出 token，上下文预算为 40,960。端到端用 `--downstream-max-tokens` 和 `--downstream-max-model-len` 调整，独立问答用 `--max-tokens` 和 `--max-model-len`。超限会保留完整证据并返回 `context_overflow`。

单题端到端结果见 `downstream/answer.json` 和根目录的 `report.json`。每轮原始请求与响应位于 `downstream/steps.json`。下文保留上游部署和历史配置说明。

## 12/14：六卡 n-gram 行分片部署

`configs/react_extraction_ngram_sharded.yaml` 使用 GPU3/6/2/1 放置视觉编码器和解码器，
GPU7/4 分别存放约 19.07 GiB 的 n-gram 行分片。配置中的 `ngram_gpu_count: 2`
决定最后两张可见卡承载分片；原四卡 profile 保留。
先按原转换流程在 CPU 合并并严格加载 checkpoint，再逐片复制到目标卡，避免单张 GPU
临时放置完整的 38.15 GiB 表。加载前会检查主机 staging 内存和各卡权重/激活余量。
分片保持 BF16 权重、哈希索引、行号与查表值；运行时根据索引路由并恢复原顺序。
原模型文件、工具取证策略、实例关联和下游不变。

```bash
PYTHONPATH=src python -m rs_agent.upstream_cli \
  --config configs/react_extraction_ngram_sharded.yaml \
  --input-jsonl /path/to/inputs.jsonl --output-dir output/upstream_runs/my_six_gpu_run
```

运行审计中的 `ngram_shards` 保存每片的原始行范围、形状、设备及权重大小；
始终从原 checkpoint 加载，分片模块仅用于推理，不导出为另一套训练权重。

## 12/13：ReAct 上游 OBB 接入 OpenRSD 缓存类别

`configs/react_extraction.yaml` 的 `obb` 配置现在选择独立常驻 OpenRSD worker，
复用本地 `epoch_24.pth` 和 `Step5_3_Prepare_Visual_Text_DINOv2_support.pkl`。
工具名仍为 `obb_detect`，`categories` 必填；仅检测本次明确请求的缓存类别：

```json
{"action":"call_tool","name":"obb_detect","arguments":{"categories":["airplane"],"conf":0.3,"max_det":300}}
```

实际类别范围由 support 内容生成的 `supported_categories` 决定，接受已有英文别名，
不提供缓存外新类别的在线文本编码。工具能力明确标记 `open_vocabulary=false`、
`vocabulary_mode=cached_text_prompts`，不把模型的开放提示能力等同于当前入口能力。
固定使用 text/align、8 个 support prompts、尺度 800、seed 42；每次请求重置采样种子。
保存每次实际类别顺序、原始 5D 旋转框及四点、得分、权重/support 哈希和 worker 日志；
无向轴继续通过共享几何校验从四点计算。实例关联、航向处理与下游均保持原实现。
没有 `obb` 配置的旧 profile 继续使用 YOLO；本轮未更改历史结果或图/答案协议。

## 12/11：多模态 ReAct 上游与独立构图层

新入口使用 `configs/react_extraction.yaml`：图片和 question → Qwen4 规划 →
最多三次 `call_tool` / `perceive` 取证 → 规范化 extraction results →
独立 Python 过渡层生成完整 `spatial_v2`。`finish` 必须同时通过模型判断和程序证据检查；
第三次取证后仅允许一次只读检查。批量识别多个对象算一个取证动作，实际视觉生成请求分别计数。

取证状态保留全部候选、稳定对象 ID、逐属性来源、未知和冲突；不生成空间关系或最终目标选择。
MLLM 可以补充颜色等外观属性或在有效 HBB 未检出后补充 bbox，不能凭空估计 mask 面积或长轴。
MLLM 补检框不会伪装为 HBB，SAM3 继续检查真实 HBB 来源。图和答案仍使用既有
`spatial_v2` / `spatial_answers_v2`，下游实现与提示词不变。

主脑和视觉取证共用 Qwen4 Transformers BF16 参考后端。默认使用 GPU3/6/2/7；
HBB 和 SAM3 复用既有 worker 环境。依赖见 `requirements-sr-harness-reference.txt`，
设计与验收要求见 [plan.md](plan.md)。旧上游入口保留作为对照；下方早期章节描述旧路径。

```bash
conda activate sr_harness
cd /data/lz/pythonProjects/RS_Agent_MVP
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

# 单张原图；使用新的、非空目录不会被覆盖的 output 路径。
python -m rs_agent.upstream_cli --config configs/react_extraction.yaml \
  --image /data/lz/Bench/ThinkGeo/RGB_non_disaster/image/002.jpg \
  --question 'Detect the plane with blue fuselage.' \
  --sample-id thinkgeo_q0345 --output-dir output/upstream_runs/my_q0345

# 或使用仅含 sample_id、question、相对 image 路径的公开 inputs.jsonl。
python -m rs_agent.upstream_cli --input-jsonl /path/to/inputs.jsonl \
  --output-dir output/upstream_runs/my_batch

# 独立重验原始观测、预算、对象事实与转换后的图，不调用模型。
python -m rs_agent.upstream_cli --validate-dir output/upstream_runs/my_q0345
```

每个样本分别保存 `upstream/` 和 `transition/`：前者包含需求、原始请求/响应、
动作及裁剪绑定、`extraction_results.json`（失败时为 `.partial.json`）；后者仅在成功时保存图。
正常失败不会进入下游。预算与图内一致性检查不保证检测召回或语义预测正确。

完整流程见本文开头的 Qwen4 共享实例运行说明。

## 当前下游：米制中心距离

沿用 `spatial_answers_v2` 的 `answer_type="number"`，支持 `unit="meter"` 和
`calculation={"operation":"dist_center_px","operand_ids":["o001","o002"]}`。
模型须引用该对对象的实际 `dist_center_px` 像素边，并使用题目明确的正值 GSD（米/像素）完成乘法。
可在 calculation 中显式声明 `gsd_m_per_pixel`，校验器会与原问题独立核对；缺失或矛盾的比例、
错误对象对、错误单位及算术冲突不会被自动修复。默认支持两位小数舍入，题目要求最近整数时按整数精度校验。
本轮仅扩展下游提示与共用答案校验，上游不变；历史结果保持原样。

## 当前上游：HBB 必填开放词汇 categories

Planner 根据问题选择工具；选择 LAE-DINO HBB 时，必须显式传入本次需要检测的目标与参照类别：

```json
{"action":"call_tool","name":"hbb_detect","arguments":{"categories":["storage tank"],"conf":0.2,"max_det":300}}
```

`categories` 为非空英文名称/名词短语列表，支持已知类别及 `parking lot`、`swimming pool` 等新类别。
配置的 DIOR 类别目录用于已知别名和规范名称映射，不再默认整表检测。缺少类别会在执行前报错；
每次调用按其独立词表解释原始 label ID，保存实际文本、映射、词表哈希及原始预测。
模型常驻时可逐次更换词表；再次调用 HBB 会替换此前的 HBB 观测，应包含仍需保留的全部类别。
开放词汇不保证检测准确或完整，也不扩大 OBB/SAM3 的类别支持范围。

本轮只调整上游工具接口、Planner 提示和审计；下游及 `spatial_v2` / `spatial_answers_v2` 保持不变。
以下按日期记录的固定词表说明描述历史实现，历史数据和实验产物保持原样。

## 11/27：HBB 切换为 LAE-DINO

`hbb_detect` 使用本地 LAE-DINO Swin-T LAE-1M 权重与独立 `lae` Python 环境。
OBB 使用 YOLO；当前 Segment 使用 SAM3，并强制先调用 HBB，将类别文本和真实检测框一起送入 SAM3。三种工具统一输出原图像素 observation。
`configs/default.yaml` 的 `hbb` 配置绑定解释器、代码仓库、模型配置、checkpoint、BERT 和词表路径。
`weights_dir` 为 OBB 及历史 YOLO Segment 的权重目录；当前 SAM3 路径由 `segmentation` 配置绑定。

HBB 由执行器输入 `configs/lae_dino_dior20.json` 的固定、带版本 DIOR 20 类英文词表，
使用 `custom_entities=True`，类别编号按该次词表顺序解释。仅接受 `conf`、`max_det`，
默认分别为 `0.2`、`300`，max_det 范围 1–300；适配器显式保留 `score > conf` 的预测。
缩放采用 LAE 模型配置，默认保留宽高比的 `(800,1333)`；不接受 YOLO 的 `imgsz` 参数。
模型常驻独立 worker，运行结束或调用失败时清理进程。启动失败不会退回旧 HBB 模型。
服务区和收费站统一为 `expressway-service-area`、`expressway-toll-station`。

单样本链路使用本文开头的端到端命令。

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
- 原E/V协议没有完整的逐对unknown表示。因此导出是观测到的部分图，缺少语义边不能解释为关系不存在。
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

## 可扩展完整空间图与问答（spatial_v2）

下游按问题与图规模决定是否筛选关系，参见[运行说明](docs/qwen4_architecture.md)。

`configs/spatial_v2.yaml` 启用原始问题/原图 → LLM Planner → 真实感知工具 → Python 完整空间图 → 下游 LLM 的链路。Planner 自主选择工具，程序不按问题关键词代替它选择。最多三次工具调用：纯中心位置/方位/距离用 HBB；长轴题用 OBB；面积/掩码拓扑题先 HBB 再 SAM3；联合面积与长轴题调用 HBB、SAM3、OBB（SAM3 必须在 HBB 之后）。只有取得题意所需证据才 finish；不自动补检。

新版图在 `TEXT.schema_version` 标记为 `spatial_v2`，并在 metadata.graph_revision 标记为 multi_measurement_center_v1。保留每个已调用工具最新成功观测的全部对象，不按 Planner 的 scope 裁剪。相同类别检测基于原图 xyxy bbox IoU（`fusion_iou_threshold`，默认 0.5）按降序一对一关联，依 HBB → OBB → Segment 的顺序处理；每个节点最多保留每种工具一个测量，未匹配检测保留独立节点，不伪造缺失属性。多工具关联是几何估计，未匹配不意味着确定是不同真实对象。定位优先采用 HBB，缺失时取 OBB 外接框或已观测水平框。center 为定位框中点。掩码范围单独保存在 attributes.mask_bbox。`provenance.measurements` 记录每个原始 source ID、bbox、confidence 和工具名，`metadata.measurement_sources` 记录全部工具。原始观测不修改，验证器按同一阈值重算关联、全部节点与关系。

实体 E 保留 `id/category/bbox/center`，属性可同时拥有 OBB 四角、无向长轴角、长短轴长度、长宽比、可靠性与 SAM3 面积。仅 HBB 时长轴和面积均未知，不用框宽高推断旋转或面积。可靠长轴间 `axis_angle_difference = min(|a-b|,180-|a-b|)`，在 0° 至 90°；不预写平行、垂直结论。

方位边比较 HBB 中心坐标。距离计算统一使用原图中心欧氏距离 `dist_center_px`。

面积从 Segment 每个独立 NPZ 二值掩码重数前景像素（bool 或 uint8 0/1，原图尺寸）；保留孔洞及不连通部分，不补全遮挡、也不拆实例。`area_px2`、`area_unit="pixel^2"`、`mask_path` 和文件哈希保存在节点，最大 bbox 边界 exclusive。面积不等的节点（含跨类别）生成 `area_greater_than` 和反向 `area_less_than`，相等不连面积比较边；不使用检测框面积替代缺失掩码。

对每对实际实例掩码 A、B 计算 I=|A∩B|：

| 关系/测量 | 定义 |
| --- | --- |
| `intersection_area_px2` | I，含 0，对称 |
| `mask_iou` | I/(|A|+|B|-I)，对称 |
| `mask_coverage_fraction` | I/|A|，有向 |
| `mask_inside` / `mask_contains` | I=|A| / I=|B| |
| `mask_intersects` / `mask_disjoint` | I>0 / I=0 |
| `mask_partial_overlap` | I>0 且 I 严格小于两个掩码面积 |
| `bridge_spans_corridor` | 有可靠 OBB 长轴及两个独立桥梁/河道掩码时，检查桥轴连续穿过河道、两端在岸外，拒绝不可可靠测量的边界情况；不是一般连通性判断 |

拓扑只代表预测掩码的像素集合几何，不自动恢复完整语义区域、遮挡水面、触边近邻或实际道路网络连通性。新版统一使用 `configs/spatial_v2.yaml`，HBB/SAM3 词表包含 DIOR20 和额外的河道类别 `river_corridor`（river channel），不再需要单独的河道运行配置。词表可请求不代表正确检测；exp1 的 SR07/08/09 仍因缺少河道框未能完成分割，不能把检测框当完整河道。SR29/30 需要车辆和完整服务区的独立掩码。GT 仅用于评测，合并的 mask_gt.png 不可替代重叠实例的独立掩码。

下游使用 `spatial_answers_v2`，LLM 返回 answer_type/answer/evidence/reason，可选 reference_ids/relation。objects 返回目标 ID 列表，boolean 支持长轴及已测量掩码拓扑，null 表示证据不足，[] 表示当前图内没有符合条件目标。参照物和候选由 LLM 自主确定。数值用 number：面积差（subtract）和交集（intersection）为整数 pixel^2，IoU（iou）和覆盖比例（coverage）为 fraction 0–1；calculation 提供 operation 与两个有序 operand_ids，evidence 引用实际属性/关系边（减法须分别引用两面积）。Python 仅验证声明的测量和答案，不修正模型答案；这不代表所有其他数值/语义题型已实现。

`default.yaml` 和 `spatial_v2.yaml` 的分割后端均设为 SAM3，并声明 `requires_hbb: true`。主流程、Planner 和 SAM3 worker 统一使用 `/data/wgq/anaconda3/envs/rs_agent/bin/python`；SAM3 worker 采用独立进程，不另切换虚拟环境。使用 `/data/lz/models/sam3/sam3.pt` 原生权重，严格核对 detector 权重键。Planner 必须先显式调用同图 HBB，再调用 Segment 并传 `categories`，例如 SR01 传 `["storagetank"]`。执行器从最近一次成功 HBB 的完整观测中自动绑定该类别的全部框，保留原始精度、类别和源 ID，与版本化映射得到的 `storage tank` 文本一起输入 SAM3；上下方绑定留给下游。置信度和掩码阈值固定为 `0.5`，内部处理分辨率为 `1008`，种子为 `0`；Planner 无权逐题改变这些参数。阈值均采用严格大于比较，掩码概率恢复到原图尺寸后再二值化，不自动填孔或补全。每个实例保存二值 PNG、NPZ 和来源记录。GT 使用每个对象一张、原图尺寸的独立二值 PNG，只用于评测。没有 `segmentation` 配置的历史调用仍可使用 YOLO 后端。

SAM3 不支持绕过 HBB 的纯文本调用。HBB 尚未成功、图像路径或内容不匹配、任一请求类别没有框时，执行器拒绝启动分割。Planner 仅允许指定 `categories`，不得传检测框；若仍输出冗余 `box_prompts`，执行器忽略并记录该字段，独立绑定全部真实 HBB 候选。执行侧的框必须与 HBB 原始坐标、类别和源 ID 精确一致，禁止漏框、top-k、改坐标或伪造来源。摘要只展示前八个框，参数绑定仍读取完整观测。轨迹分别保存 Planner 原始 `action`、执行器 `resolved_arguments` 和 `hbb_observation_file`，如有忽略字段另记 `ignored_planner_arguments`。验证器依据 `sam3_planner_contract` 核对 HBB 与 SAM3 调用及框来源，兼容历史严格校验协议。

SR01 的 Planner 动作示例（每轮一个 JSON）：

```json
{"action":"call_tool","name":"hbb_detect","arguments":{"conf":0.2,"max_det":300}}
{"action":"call_tool","name":"segment_objects","arguments":{"categories":["storagetank"]}}
{"action":"finish","scope":{"categories":["storagetank"]}}
```

文本分割模式关闭实例交互分支。完整原生 checkpoint 中仅有 `backbone.vision_backbone.sam2_convs.*` 且不属于当前模型的参数会被排除；实际使用的全部参数继续以 `strict=True` 校验，缺失键、其他额外键和形状不匹配均失败。运行时 `checkpoint_audit` 保存排除名单、加载数量及匹配结果，便于追溯；原 SAM3 源码与权重文件保持原样。

SAM3 的本地源码和推理导入依赖已接入 `rs_agent`：`scripts/install_sam3_deps.sh` 按 `requirements-sam3.txt` 安装七个锁定依赖，用 `rs_agent_sam3_source.pth` 注册 `/data/lz/pythonProjects/sam3`，新进程可直接 `import sam3`。这里注册的是源码路径，不安装带有 `numpy==1.26` 限制的 SAM3 发行版元数据；现有 NumPy `2.2.6`、PyTorch、vLLM 和 Transformers 版本均保留。SAM3 构建器/处理器导入、torch/NumPy 数据交换、pycocotools 编解码、decord 数据交换和原有 Qwen tokenizer 均已验证，`pip check` 通过；这不包含模型权重加载或真实分割验收。

decord `0.6.0` 发布的 `py3-none` wheel 内部误标为 `cp36-cp36m`，另有一个过期的非代码元数据 RECORD 条目。安装脚本通过 `scripts/repair_decord_wheel.py` 在工作区修正 WHEEL/RECORD，逐字节确认 Python 代码与 `libdecord.so` 均原样保留，保存原始和修正后的哈希，再安装本地 wheel。环境安装与验证记录位于 `output/environment_setup/sam3_rs_agent_20261201_001/`。

```bash
bash scripts/install_sam3_deps.sh
PYTHONDONTWRITEBYTECODE=1 /data/wgq/anaconda3/envs/rs_agent/bin/python \
  scripts/check_sam3_environment.py --output output/sam3_environment_check.json
```

LAE 框与文本联合提示的工具检查使用 `scripts/check_lae_sam3_segmentation.py`；`scripts/check_sam3_segmentation.py` 也遵循先 HBB 再 SAM3 的必需流程。主程序和 SAM3 使用 `rs_agent`，LAE 沿用已配置的独立 `lae` worker。LAE 请求配置定义的固定词表（spatial_v2 使用 DIOR20 + 河道，legacy 默认 DIOR20），保存完整观测后只按类别选框；原图 xyxy 框及源 ID 原样传给 SAM3，适配器转换成归一化 cxcywh 正框，与类别文本一起完成每类别一次 grounding。所有输出实例均保留，未按输入框裁剪或事后筛除。这与当前 Planner 的分割调用约束一致；工具检查不调用 Planner 或下游，不读 GT，阈值保持全局固定。

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/check_lae_sam3_segmentation.py \
  --image dataset/DIOR_spatial_reasoning_pilot/samples/03308/original.jpg \
  --category storagetank \
  --output-dir results/spatial_pipeline/sr01_lae_sam3_boxtext_20261201_001
```

SR01 按“上游 → 下游 → 完整端到端”的顺序分阶段验收。先给下方命令增加 `--upstream-only`，只运行真实 Planner、HBB → SAM3 感知及构图验证，不发下游请求。检查掩码、面积、完整候选和图来源无误后，再用 `./rs-downstream run --input <upstream/graph.jsonl> --output-dir <新目录>` 单独测试下游；两阶段通过后，再运行不带 `--upstream-only` 的完整入口。spatial 配置启用 `stop_on_error: true`，首次动作或工具错误即停止，保留请求、观测和错误；不得用重试调参掩盖问题。

`evidence` 引用节点属性（`kind=node, object_id, attribute, value`）或关系边（`kind=edge, source, relation, target, value/unit`）。程序核对 ID、实际属性和关系值，并按配置容差检查声明的平行/垂直结论。涉及比较的对象长轴不明确时记为 `excluded_ambiguous_axis`，缺少必要证据时为 `needs_evidence`；无关对象不会触发整题剔除。原始模型答案、选择和错误均保留，程序不会修正目标列表。旧版 SR10 五字段答案仍可显式解析，以便回放历史响应。

证据检查通过只证明所引用图内事实和声明的长轴/掩码关系一致，不证明 LLM 对题意、参照物定位或目标集合完整性的理解正确。输出中的 `question_semantics_certified=false` 和 `selection_completeness=not_certified` 标明这一边界；这些方面仍需独立评测或人工复核。框架尚未实现所有空间题型的数值校验器。模型仍被要求输出严格 JSON；若整段回复仅为一个 JSON 代码围栏，解析器允许去掉这一格式包装，并记录 `transport_format/transport_wrapper_removed`。混合解释文字、多段回复、重复字段或无效值仍会拒绝，原始响应始终保留。

配置中长宽比下限设为 `0`：有效 OBB 均采用实测最长边方向，不因近方形或原始 tool ambiguity flag 排除；原始标志与长宽比仍保留以便追溯。若将下限恢复为大于 1 的数值，则恢复长宽比和工具标志的保守判定。缺失或非法 OBB 几何不产生长轴。平行及垂直容差仍为 `10°`，均可在 `spatial_policy` 调整。节点和关系可扩展，不代表其他问答类型已实现。新版当前使用 `baseline` 或 `workflow` 提示词，不接入只支持 `center_v1` 的旧知识库。

启动本地服务后，用公共输入文件运行 SR10（输出目录须为新目录）：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/run_spatial_end_to_end.py \
  --input-jsonl dataset/DIOR_spatial_reasoning_pilot/inputs.jsonl \
  --sample-id dior-spatial-SR10 \
  --output-dir results/spatial_pipeline/sr10_spatial_v2_001
```

同一入口可以直接运行 center50（输入表中的 TEXT 路径和 task_type 不进入推理、不打开预建 TEXT）：

```bash
PYTHONPATH=src /data/wgq/anaconda3/envs/rs_agent/bin/python scripts/run_spatial_end_to_end.py \
  --input-jsonl dataset/DIOR_center_relative_50/inputs.jsonl \
  --sample-id dior-center-11896 \
  --output-dir results/spatial_pipeline/center11896_spatial_v2_001
```

仅批量构图可使用 `python -m rs_agent.cli run --config configs/spatial_v2.yaml --dataset-dir dataset/DIOR_center_relative_50 --split all --run-id <新目录名>`（不执行下游问答）。SR07–09 同样使用统一的 spatial_v2 配置；缺少真实 HBB 河道框时 SAM3 依然拒绝分割，不回退。旧的 `default.yaml` 保留 legacy 链路和原始 DIOR20 词表。

该命令仅读取公共 `inputs.jsonl` 中的题目和原图；不读取对象标注、准备好的图或参考答案。`upstream/` 保存 Planner 请求与响应、原始检测、测量来源、完整图及重算验证；`downstream/` 保存完整输入、实际请求与响应、思考文本、答案和检查反馈。`report.json` 同时返回目标、参照物和夹角证据，区分工程执行完成、证据不足和取得有效回答；它不宣称检测准确率已通过。单独测试新版图的下游时，可直接使用 `./rs-downstream run --input <graph.json> --output-dir <new-dir> --max-model-len <服务实际上下文长度>`。服务长度必须足够容纳完整图与输出预算；超限时按策略选择证据，仍超限则记录失败。端到端入口默认预算为 16,384 token；更大的图需启动并显式配置更长上下文服务。
