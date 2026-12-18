"""Offline q0393 diagnosis. No model calls and no changes to native experiment files."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import math
import os
from pathlib import Path
import shutil

BASE=Path(__file__).resolve().parent
BATCH=BASE.parent
ROOT=BASE.parents[3]
RUN=BATCH/'run_001/samples/thinkgeo_q0393/upstream'
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
from rs_agent.extraction import APPEARANCE, REQUIRED_ATTRIBUTES, category_name, normalize_requirements
from rs_agent.sam3_backend import resolve_planner_sam3_arguments


def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')


def main():
    protected=[p for p in RUN.rglob('*') if p.is_file()]
    source=[*sorted((ROOT/'src/rs_agent').glob('*.py')),*sorted((ROOT/'prompts').glob('*.txt')),*sorted((ROOT/'configs').glob('*'))]
    source=[p for p in source if p.is_file()]
    hashes={str(p):sha(p) for p in protected+source}
    status=read(RUN/'status.json');trace=read(RUN/'trace.json');request=read(RUN/'request.json')
    obs=read(RUN/'round_01/observation.json');caps=read(RUN/'tool_capabilities.json')
    historical=read(BATCH/'provenance/source_after.json')
    code_matches_history=all(sha(ROOT/p)==h for p,h in historical.items() if p.startswith(('src/','prompts/')))
    assert code_matches_history
    category=category_name('above-ground swimming pool')
    binding={}
    for label,cat in [('original','above-ground swimming pool'),('canonical_only_counterfactual',category)]:
        try:
            x=resolve_planner_sam3_arguments({'categories':[cat]},[obs])
            binding[label]={'passed':True,'bound_boxes':len(x['box_prompts'])}
        except ValueError as e:
            binding[label]={'passed':False,'error':str(e)}
    try:
        normalize_requirements([{'category':category,'attributes':['bbox','shape']}])
        shape_error=None
    except ValueError as e:shape_error=str(e)
    decision_generations=[]
    for f in sorted(RUN.glob('round_*/decision/response.json')):
        a=read(f);q=read(f.with_name('request.json'))
        decision_generations.append({'round':f.parent.parent.name,'complete':a['complete'],
            'actual_output_tokens':len(a['output_token_ids']),'max_new_tokens':q['max_new_tokens']})
    image_path=Path(request['image']['path']);assert sha(image_path)==request['image']['sha256']
    shutil.copy2(image_path,BASE/'original_q0393.png')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.patches import Rectangle
    import numpy as np
    from PIL import Image
    font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if Path(font).exists():
        font_manager.fontManager.addfont(font)
        plt.rcParams['font.family']=[font_manager.FontProperties(fname=font).get_name(),'DejaVu Sans']
    im=np.asarray(Image.open(image_path).convert('RGB'))
    box=obs['detections'][0]['bbox'];x1,y1,x2,y2=box;dx=(x2-x1)*.25;dy=(y2-y1)*.25
    l,t,r,b=max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),min(im.shape[1],math.ceil(x2+dx)),min(im.shape[0],math.ceil(y2+dy))
    fig,axes=plt.subplots(1,2,figsize=(12,6),layout='constrained')
    axes[0].imshow(im);axes[0].add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor='#ff793b',lw=2))
    axes[0].set_title('首轮 HBB 已正确定位蓝色泳池\n1 个候选，置信度 0.5198')
    axes[1].imshow(im[t:b,l:r],interpolation='nearest')
    axes[1].set_title('事后诊断裁剪：每侧增加 25% 上下文\n目视判断在三类选项中更符合 oval')
    for ax in axes:ax.axis('off')
    fig.suptitle('q0393：定位成功，分割/属性取证在执行前被拒绝\n此裁剪仅用于离线分析，原运行没有 VLM 属性取证请求',fontsize=13)
    fig.savefig(BASE/'01_localization_and_shape.png',dpi=180);plt.close(fig)
    assert all(sha(p)==h for p,h in hashes.items())
    audit={'scope':'offline analysis and CPU-only category binding/attribute validation replay; no model calls',
        'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'question':request['question'],
        'question_zh':'检测图中所有地上式游泳池，并判断各自的形状：矩形、椭圆形或圆形。',
        'native_status':status,'native_trace':trace,'category_binding_replay':binding,
        'canonical_category':category,'canonical_category_in_saved_sam3_capabilities':category in caps['segment_objects']['supported_categories'],
        'shape_requirement_validation_error':shape_error,'appearance_attributes':sorted(APPEARANCE),
        'allowed_required_attributes':sorted(REQUIRED_ATTRIBUTES),'decision_generations':decision_generations,
        'native_vlm_perception_calls':status['counters']['vision_generation_requests'],
        'native_sam3_calls':sum(1 for o in read(RUN/'extraction_results.partial.json')['observations'].values() if o['source']=='segment_objects'),
        'transition_exists':(RUN.parent/'transition').exists(),'downstream_called':False,
        'manual_visual_assessment':{'clearly_visible_pool_count':1,'shape_among_question_options':'oval',
            'basis':'elongated blue pool with rounded ends; manual post-run inspection, not a Qwen4 observation',
            'diagnostic_crop_xyxy':[l,t,r,b]},
        'source_matches_historical_run':code_matches_history,'source_and_historical_artifacts_unchanged':True,
        'protected_hashes':hashes}
    save(BASE/'audit.json',audit)
    report='''# q0393 独立诊断

**结论：HBB 已定位泳池，流程失败在分割调用前的类别匹配，以及后续无效的属性回退。当前配置还存在分割类别覆盖与 shape 取证入口的限制。原运行从未执行泳池分割，也未执行 VLM 属性取证。**

原题：Detect every above-ground swimming pool, infer its shape (rectangular, oval, or circular).

中文：检测图中所有地上式游泳池，并判断各自的形状：矩形、椭圆形或圆形。

![定位与事后裁剪分析](01_localization_and_shape.png)

目视原图，明显可见一个蓝色地上泳池；在题目给出的三类中，其长条且两端圆弧的轮廓更符合 oval。此判断是事后图像检查，不能记为 Qwen4 在原实验中已识别形状。诊断图中的裁剪也未送给原运行。

| 轮次 | Planner 动作 | 实际结果及原因 |
|---|---|---|
| 1 | HBB 检测 above-ground swimming pool | 成功：1 个候选 o001，置信度约 0.5198，框住蓝色泳池；需求声明 bbox、mask、area_px2。 |
| 2 | segment_objects 同一原始英文类别 | 执行前失败：HBB 观测类别已规范化为 above_ground_swimming_pool，绑定函数按字符串精确匹配，找不到原始英文类别对应框。没有调用 SAM3。 |
| 3 | perceive:attributes，o001，color | 执行前失败：需求中只有 bbox/mask/area_px2，没有 color；校验报 Perception must address declared evidence requirements。没有生成裁剪或调用属性 VLM。颜色也不能补齐形状/掩码证据。 |
| 4 | 预算已耗尽；finish 且 evidence_sufficient=false | 上游 failed，mask 与 area_px2 仍 unknown；只保存 partial extraction，没有进入图转换及下游。 |

**第二轮的直接问题是类别名称边界不一致。** HBB 收到 `above-ground swimming pool`，返回对象类别 `above_ground_swimming_pool`；SAM3 绑定侧未对请求做同样规范化。错误 “HBB has no boxes” 不能解读为 HBB 没有检测到泳池。CPU 离线重放原参数可复现拒绝；只将参数换为规范名后能绑定 1 个真实框。

**仅修正类别名称还不足以跑通。** 原运行给 Planner 的 SAM3 supported_categories 列表不包含 `above_ground_swimming_pool`；适配器还会要求类别必须属于配置词表。因此规范名能通过框绑定，但当前配置仍不允许泳池类别进入分割。这里描述的是项目配置/适配层限制，不能据此断言 SAM3 模型本身无法分割泳池。

代码位置：`src/rs_agent/sam3_backend.py:60` 按类别精确选框；`:125` 检查配置词表；`configs/sam3_dior20_river.json` 保存当前分割类别。

**第三轮存在 Planner 的回退规划错误，以及当前取证范围的限制。** Planner 想用自身视觉能力辅助判断形状，却实际请求了 color，且未在 requirements 声明 color。当前属性白名单只有 color、fuselage_color、material、visible_condition，没有 shape；即使把本轮 color 改成 shape，也会被现有需求/属性校验拒绝。当前提示词对轮廓问题要求真实 mask，Planner 又在首轮锁定 mask 和 area_px2，后续不允许删除缺失需求；因此无法用颜色补齐这条证据链。面积标量和 bbox 本身也不能可靠区分椭圆/圆形/矩形。

代码位置：`src/rs_agent/extraction.py:13` 定义允许属性；`:81` 保持 requirements 只增不减；`src/rs_agent/upstream.py:59` 校验视觉取证；`prompts/planner_extraction.txt` 声明轮廓证据策略。

**最终错误文案不是实际根因。** “finish must only declare evidence sufficiency, not supply new facts” 来自共用条件分支。本次 finish 没有补写事实，而是 evidence_sufficient=false，所以被该分支拒绝。真实终局是预算用尽、mask/area_px2 缺失。失败出口保持了证据约束，但错误文案缺少区分。

所有 4 次 Planner 决策都正常结束，分别输出 90、77、108、96 tokens，预算均为 1024。视觉取证请求数为 **0**。本题没有发生输出 token 截断，增大 perception_tokens 无法解决此次失败，也不能从此轨迹判断 Qwen4 是否具备形状识别能力。

后续若单独迭代上游，建议先统一类别规范化，并让 Planner 在规划时核对工具对该类别的真实支持。然后按研究目标选择证据策略：保持真实 mask 要求时，补齐并验证泳池的分割调用路径；若希望 MLLM 对形状做直接取证，则在现有协议可扩展字段、共用校验器及提示词内增加有来源的对象 shape 属性，并从初始需求阶段支持这一路径。不得把颜色当作形状、伪造 mask/area，或仅为 finish 删除缺失需求。下游与现有 spatial_v2 / spatial_answers_v2 协议保持独立。

本次仅诊断，未改代码、提示词、配置，也未重跑模型；原运行保持原样。

可复核材料：[原生轨迹](../run_001/samples/thinkgeo_q0393/upstream/trace.json)、[原生部分交付](../run_001/samples/thinkgeo_q0393/upstream/extraction_results.partial.json)、[原生工具能力](../run_001/samples/thinkgeo_q0393/upstream/tool_capabilities.json)、[离线重放与完整审计](audit.json)。

![原图](original_q0393.png)
'''
    (BASE/'report.md').write_text(report)
    print(json.dumps({k:v for k,v in audit.items() if k in ('category_binding_replay','canonical_category_in_saved_sam3_capabilities','shape_requirement_validation_error','native_vlm_perception_calls','native_sam3_calls','source_and_historical_artifacts_unchanged')},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
