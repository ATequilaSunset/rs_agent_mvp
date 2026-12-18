"""Evidence-backed replacement assessment; no changes to either source repository."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import os
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
PAPER='https://openaccess.thecvf.com/content/ICCV2025/papers/Huang_OpenRSD_Towards_Open-prompts_for_Object_Detection_in_Remote_Sensing_Images_ICCV_2025_paper.pdf'


def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')


def main():
    probes=read(BASE/'probe_summary.json');assoc=read(BASE/'association_review.json');replay=read(BASE/'association_replay_summary.json');environment=read(BASE/'environment.json')
    harness=read(BASE/'provenance/harness_source_before.json');external=read(BASE/'provenance/openrsd_source_before.json')
    assert all(sha(ROOT/p)==h for p,h in harness.items())
    assert all(sha(p)==h for p,h in external.items())
    assert all(c['spatial_v2_validation_passed'] and not c['missing_evidence'] for c in probes['cases'])
    assert [c['detections'] for c in probes['cases']]==[2,3]
    assert all(o['objects']==3 and o['missing_evidence'] for o in replay['orders'])
    from rs_agent.spatial_downstream import prepare_full_graph
    downstream_input_checks=[]
    for c in probes['cases']:
        graph=read(BASE/c['qid']/'graph.json')
        prepared=prepare_full_graph('Synthetic compatibility check; no answer generation',graph)
        assert prepared['status']=='ready' and prepared['audit']['answer_schema_version']=='spatial_answers_v2'
        downstream_input_checks.append({'qid':c['qid'],'status':prepared['status'],'answer_schema_version':prepared['audit']['answer_schema_version']})
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.patches import Rectangle
    from PIL import Image
    import numpy as np
    font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if Path(font).exists():
        font_manager.fontManager.addfont(font)
        plt.rcParams['font.family']=[font_manager.FontProperties(fname=font).get_name(),'DejaVu Sans']
    image_path=read(BASE/'q0193/extraction_results.json')['image']['path']
    image=np.asarray(Image.open(image_path).convert('RGB'))
    fig,axes=plt.subplots(1,2,figsize=(13,6),layout='constrained')
    items=[('OpenRSD OBB 外接框',assoc['new_obbs'][0],'#ef8c32'),('HBB 框',assoc['hbb_boxes'][1],'#2a8ac5'),('SAM3 掩码外接框',assoc['sam3_boxes'][0],'#24aa74')]
    for ax in axes:
        ax.imshow(image)
        for name,box,color in items:
            x1,y1,x2,y2=box;ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,lw=2,label=name))
        ax.axis('off')
    axes[0].set_title('q0193：下方同一架飞机的三种包围范围')
    axes[1].set_xlim(295,410);axes[1].set_ylim(765,650);axes[1].legend(loc='upper left',fontsize=9)
    axes[1].set_title('OpenRSD ↔ SAM3 IoU=0.4847 < 0.5\n当前关联会拆成两个对象')
    fig.suptitle('独立检测可用，但跨工具实例关联需要适配\n此图仅做事后对照，不作为已完成的原生上游结果',fontsize=14)
    fig.savefig(BASE/'association_diagnosis.png',dpi=180);plt.close(fig)
    rows=[]
    for c in probes['cases']:
        rows.append(f"| {c['qid']} | {c['categories'][0]} | {c['detections']} | {c['inference_seconds']:.3f} s | {c['build_load_inference_seconds']:.3f} s | {c['peak_gpu_memory']['allocated_gib']:.3f} GiB | 通过 |")
    report=f'''# OpenRSD 替换当前 OBB 工具的可行性评估

评估时间：{datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()}。

**结论：有条件可行。已确认本地模型和已缓存类别的 OBB 推理可运行，输出能转换到现有 spatial_v2，并被冻结的 spatial_answers_v2 下游输入校验接受。当前尚不能把本地入口称为支持任意英文类别的完整服务；q0193 的多工具实例关联也存在实际阻塞。建议保留原 YOLO 后端作为对照，先完成可选 OpenRSD 后端及关联验证，再考虑默认切换。**

本次仅做源码/环境检查、两张图的单工具实测和离线关联重放。主架构源码、提示词、配置及 OpenRSD 被检查的关键文件哈希均未改变。没有运行 Planner 或下游模型，没有将离线关联重放冒充原生实验。

## 已验证的本地条件

- 仓库：`/data/lz/pythonProjects/OpenRSD`，已有新增的 `inference_only` 与单图入口。
- 检测权重：`/data/lz/models/OpenRSD/epoch_24.pth`，约 1.1 GB。两次加载均报告全部模型参数严格匹配。
- Support：`/data/lz/models/OpenRSD/Step5_3_Prepare_Visual_Text_DINOv2_support.pkl`，20 类，包含 airplane、ship、vehicle、bridge 等。
- 解释器：`/data/wrj/sr_harness/bin/python`；已验证 Torch 2.6、MMCV 2.1 及仓库本地 MMRotate/MMDetection/MMEngine 可以导入，旋转框算子可以执行。原始 environment.yml 的旧版本依赖不应作为当前已验证环境的版本依据。
- 当前本地单图脚本显式支持 `--classes`，默认文本提示、Align head、8 个 support prompts、输入长边尺度 800、阈值 0.3。本次沿用这些设置和 seed=42，使用物理 GPU6。

## 单工具实测

| 图片 | 请求类别 | 检出候选 | 模型 test_step 时间 | 构建/加载/推理时间 | PyTorch 分配峰值 | spatial_v2 校验 |
|---|---|---:|---:|---:|---:|---|
'''+ '\n'.join(rows)+f'''

两个时间值都不含 Python 模块首次导入；test_step 不含加载，第二张图还受进程内算子预热影响。这是功能烟测，不是稳态 FPS 或精度基准。显存值为本次缓存提示模式的 PyTorch 分配峰值，不包含 CUDA 上下文、其他进程、在线文本编码器或整套 Qwen4/工具链；缓存保留峰值约 0.471 GiB。

![OpenRSD q0193 检测](q0193/q0193.png)

![OpenRSD q0420 检测](q0420/q0420.png)

q0420 原 YOLO 运行保留 26 个对象（3 ship、19 storagetank、4 harbor）；本次按 ship 请求只返回 3 个船舶候选。这验证了按类调用可以减少无关输出，有望缓解该题的上下文膨胀。两次运行的模型、尺度和阈值不同，不据此宣称 OpenRSD 精度优于 YOLO。按已知类别筛选也可在固定词表 YOLO 上实现，开放新类别才是 OpenRSD 更主要的扩展价值。

## 关键条件一：真正的新类别入口尚未完备

[论文]({PAPER})采用 SkyCLIP 文本编码器和 DINOv2 图像提示编码器，提示特征主要离线缓存。模型支持开放提示，不代表当前单图脚本已经提供任意英文类别的在线文本编码服务。

本地 `SimpleRun/inference_single_image.py` 会检查请求类是否位于 support 字典中，不存在即报 `Classes missing from support`。本地缓存不含 `above-ground swimming pool`、`domestic garbage`、`building structure`。因此，目前直接接入只能标记为“缓存文本类别可请求”，不能宣称与 HBB 一样允许任意新英文类别。

完整开放词汇需要补充：匹配训练空间的 SkyCLIP-ViT-L/14 权重与 tokenizer、稳定的类别文本模板、768 维且按原方法归一化的文本特征、动态类别/标签映射、可审计的编码缓存，以及固定 support 采样策略。当前提供的模型目录中只有检测权重与 support 文件，尚未验证可用的匹配 SkyCLIP 权重。

文本模式理论上不需要每个新类别的 GT 图像或重新训练检测器。现有 loader/构造器仍无条件读取 visual_embeds，需让文本路径能够直接注入所需文本特征；不应伪造视觉样本或把不存在的缓存类报告成有效空检测。更换另一个离线 support 文件可以扩充预置类别，但不等于完成任意英文类别接口。

## 关键条件二：q0193 会触发跨工具关联失败

OpenRSD 输出的旋转框较松，下方飞机的 OBB 外接框与 SAM3 掩码外接框 IoU 为 **{assoc['openrsd_sam3_iou'][0][0]:.6f}**，低于当前固定阈值 0.5；它与 HBB 框的 IoU 约为 **{assoc['openrsd_hbb_iou'][0][1]:.6f}**。

离线重放以下三种合法顺序，均得到 **3 个对象，而图中是 2 架飞机**：

- OpenRSD → HBB → SAM3；
- HBB → SAM3 → OpenRSD；
- HBB → OpenRSD → SAM3。

结果是同一架飞机被拆开：一个对象有角度但缺面积，另一个有面积但缺角度。当前关联主要比较当前主框，未利用已有 HBB 测量形成跨工具关联桥梁。由此可见，仅替换检测后端后，q0193 仍可能无法满足原声明需求。

建议先评估多测量框关联/来源约束的匹配方式，保留一对一及歧义拒绝规则，再做独立上游验证；不针对单题直接手工降低阈值。这一调整属于上游实例关联，不需要改下游或新增图协议。

![跨工具包围框差异](association_diagnosis.png)

## 关键条件三：OBB 不提供机尾到机头的航向

本次两架飞机的共享校验器无向长轴约为 143.78°、143.57°。OpenRSD 的原始格式是 `cx, cy, width, height, angle_radians`，本地模型使用 le90 旋转框约定，不能把原始 angle 直接解释为相对北向的机尾→机头 360° 航向。

适配时应使用 rbox2qbox 得到有序四点，再用现有 axis_attributes 从最长边重算 0..180° 的无向轴；不能只把原始弧度乘 180/π 就当作长轴或北向航向。q0193 仍需机头/机尾等有向证据，最大目标的真实面积也仍由实际掩码提供。OpenRSD 不直接提供车道数、形状掩码、运动方向或真实面积。

## 建议的接入边界

保留工具名 obb_detect，只替换上游可选 backend，配置保留旧 YOLO 对照。建议使用独立常驻 worker，复用现有 JSONL worker 传输方式；即使沿用 sr_harness 解释器，也让 OpenRSD 的本地 MM* 模块与 Planner/其他工具分别加载。

拟议调用：`obb_detect(categories=["airplane"], conf=0.3)`。categories 由 Planner 根据 question 提出；检测头、支持特征采样数量、分辨率等先固定为实验配置。工具描述、allowed/required arguments、执行器白名单和生成约束必须同步更新。当前参数错误不会因换权重自动消失。

涉及的主要工程位置：

| 位置 | 改动范围 |
|---|---|
| 新 OpenRSD backend/worker | 模型常驻、按请求类构造特征和标签映射、原始预测及耗时记录 |
| tools.py / cli.py | OBB 后端选择、路径配置、真实 capabilities、调用分发，跳过不再需要的 YOLO 权重检查 |
| upstream.py | 开放类别参数校验，解除当前仅与固定 supported_categories 取交集的调用假设 |
| extraction.py 等上游关联层 | 验证跨测量关联，避免同实例被 OBB/掩码边界差异拆开 |
| planner_extraction.txt | 依据真实能力填写 categories，并保留“无向轴不等于有向航向”的界限 |
| 现有转换及共用校验器 | 继续复用 spatial_v2 / spatial_answers_v2；保留完整节点、测量、单位和来源，不新增协议 |

观测应继续使用 tool=obb_detect，backend 单独记录 openrsd；必须保存原始 5D 框、四点、原图尺寸、类别/标签映射、得分、模型与提示特征哈希。类别筛选应在检测请求中明确指定，保留该请求的所有有效候选，不按“最大/最近”等答案条件筛选。

建议先完成“缓存类别后端 + 关联适配”的可控对照，再单独完成任意类别文本编码路径，并用池塘/垃圾/建筑等缓存外类别验证请求链路。全程只改上游，HBB、SAM3 与下游按该轮实验目标保持固定。

## 资源与结论边界

OpenRSD 单工具在现有余量下已可运行。检查时原四卡均有其他任务占用，其中 GPU7 可用显存低于 Qwen4 既定 n-gram 表约 38.4 GiB 的加载需求，因此本轮没有启动四卡 Qwen4 全链路。额外文本编码器的资源消耗也未包含在本次测试内。

本轮没有证明未见类别的准确率、完整任务作答正确率或默认后端切换后的稳定性。已证明的是：已有缓存类别可独立推理，原图旋转框可以进入现有协议，且发现了需要先处理的实际关联问题。

## 可复核材料

- [两图工具实测摘要](probe_summary.json)、[运行日志](probe.log)、[环境与缓存类别](environment.json)。
- [q0193 原始预测](q0193/q0193.json)、[q0193 兼容图](q0193/graph.json)。
- [q0420 原始预测](q0420/q0420.json)、[q0420 兼容图](q0420/graph.json)。
- [包围框 IoU 对照](association_review.json)、[三种顺序的离线关联重放](association_replay_summary.json)。
- [实际探测脚本](probe.py)、[模型和 support 哈希](provenance/model_files.json)。

首次评估辅助脚本在 CUDA 初始化前采集显存峰值，未开始模型推理即报错；仅修正辅助脚本初始化顺序后完成两图实测，原记录保留于 attempts.json。主架构及外部仓库未切换或安装依赖。
'''
    (BASE/'report.md').write_text(report)
    result={'assessment':'conditionally_feasible','known_class_tool_probes_passed':2,'native_planner_runs':0,'downstream_model_calls':0,
        'spatial_v2_geometry_passed':True,'frozen_downstream_input_checks':downstream_input_checks,
        'arbitrary_new_category_encoding_ready':False,'cross_tool_association_issue_reproduced':True,
        'association_replay_objects':[r['objects'] for r in replay['orders']],
        'harness_sources_prompts_configs_unchanged':True,'checked_openrsd_sources_unchanged':True}
    save(BASE/'assessment_summary.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
