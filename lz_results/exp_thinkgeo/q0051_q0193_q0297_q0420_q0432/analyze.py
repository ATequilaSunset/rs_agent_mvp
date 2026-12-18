"""Post-run audit and visualizations for the five fixed random samples."""
from collections import Counter
from datetime import datetime
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
RUN=BASE/'run_002'
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle, Polygon
import numpy as np
from PIL import Image
from rs_agent.spatial_graph import mask_geometry
from rs_agent.upstream_cli import validate_upstream_run

font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font_manager.fontManager.addfont(font)
plt.rcParams.update({'font.family':[font_manager.FontProperties(fname=font).get_name(),'DejaVu Sans'],
                     'axes.unicode_minus':False,'font.size':10})
TRANSLATIONS={'51': '判断图中所有桥梁各自的车道数量。', '193': '检测跑道上最大的飞机，并估计其相对于正北方向的尾部至机头朝向角，单位为度。', '297': '检测图中的生活垃圾及距其最近的建筑物，并按 0.5 米/像素估计两者质心之间的距离。', '420': '检测水中的所有船只，判断它们相对于图像北向是否朝向相同。', '432': '图中有多少辆汽车正向西北方向行驶？'}


def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def label(obj):
    text=obj['id']+' | '+obj['category']
    attrs=obj['attributes']
    for name in ('color','fuselage_color','material','visible_condition','shape'):
        if name in attrs:text+=' | '+str(attrs[name])
    if 'area_px2' in attrs:text+=f" | {attrs['area_px2']} px²"
    if attrs.get('axis_status')=='valid':text+=f" | axis={attrs['axis_orientation_deg']:.1f}°（无向）"
    return text


def visualize(sid,extraction,status):
    with Image.open(extraction['image']['path']) as im:image=np.asarray(im.convert('RGB'))
    objects=extraction['objects']
    colors={c:plt.get_cmap('tab10')(i%10) for i,c in enumerate(sorted({o['category'] for o in objects}))}
    size={k:extraction['image'][k] for k in ('width','height')}
    masks={}
    for obj in objects:
        m=next((m for m in obj['measurements'] if m['tool']=='segment_objects'),None)
        if m:
            _,attrs,mask=mask_geometry(m['detection'],size,return_mask=True)
            assert attrs['area_px2']==obj['attributes']['area_px2']
            masks[obj['id']]=mask
    fig,ax=plt.subplots(figsize=(12,9),layout='constrained')
    ax.imshow(image)
    for obj in objects:
        x1,y1,x2,y2=obj['bbox'];color=colors[obj['category']]
        if obj['id'] in masks:
            rgba=np.zeros((*image.shape[:2],4));rgba[masks[obj['id']]]=[*color[:3],.25];ax.imshow(rgba)
        ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.3))
        attrs=obj['attributes']
        if attrs.get('axis_status')=='valid':
            corners=attrs.get('obb_corners')
            if corners is not None:ax.add_patch(Polygon(corners,fill=False,edgecolor=color,linewidth=1.4))
            cx,cy=obj['center'];half=attrs['axis_length_px']/2;theta=math.radians(attrs['axis_orientation_deg'])
            dx,dy=half*math.cos(theta),half*math.sin(theta)
            ax.plot([cx-dx,cx+dx],[cy-dy,cy+dy],color=color,linewidth=1.7)

        ax.text(x1,max(0,y1-3),label(obj) if len(objects)<=20 else obj['id'],color='white',fontsize=8 if len(objects)<=20 else 5,
                bbox={'facecolor':'#183041','alpha':.8,'pad':1.5,'edgecolor':'none'})
    title=f"{sid} | {'取证完成' if status=='completed' else '未完成，展示部分证据'} | {len(objects)} 个保留候选"
    if any(o['attributes'].get('axis_status')=='valid' for o in objects):title+='\n旋转框与实线来自 OBB；实线表示无向长轴，不表示首尾或运动方向'
    ax.set_title(title);ax.axis('off')
    if not objects:ax.text(.02,.02,'没有可规范化的对象观测',transform=ax.transAxes,color='white',bbox={'facecolor':'#183041','alpha':.8})
    fig.savefig(BASE/'figures'/(sid+'_objects.png'),dpi=180)
    if len(objects)>30:fig.savefig(BASE/'figures'/(sid+'_objects.svg'))
    plt.close(fig)
    if masks:
        ids=list(masks);cols=min(4,len(ids));rows=math.ceil(len(ids)/cols)
        fig,axes=plt.subplots(rows,cols,figsize=(4*cols,4*rows),squeeze=False,layout='constrained')
        for ax in axes.flat:ax.axis('off')
        lookup={o['id']:o for o in objects}
        for ax,oid in zip(axes.flat,ids):
            obj=lookup[oid];x1,y1,x2,y2=obj['bbox'];dx,dy=max(10,(x2-x1)*.25),max(10,(y2-y1)*.25)
            l,t,r,b=[max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),min(size['width'],math.ceil(x2+dx)),min(size['height'],math.ceil(y2+dy))]
            ax.imshow(image[t:b,l:r]);local=masks[oid][t:b,l:r]
            rgba=np.zeros((*local.shape,4));rgba[local]=[1,.2,.05,.3];ax.imshow(rgba)
            ax.set_title(label(obj),fontsize=9)
        fig.suptitle(sid+' | 实际工具掩码，以下裁剪仅用于事后检查')
        fig.savefig(BASE/'figures'/(sid+'_mask_zooms.png'),dpi=180);plt.close(fig)
    crops={}
    for path in sorted((RUN/'samples'/sid/'upstream').glob('round_*/perception/*/crop.png')):
        crops[path.parent.name]=path
    if crops:
        cols=min(4,len(crops));rows=math.ceil(len(crops)/cols)
        fig,axes=plt.subplots(rows,cols,figsize=(4*cols,4*rows),squeeze=False,layout='constrained')
        for ax in axes.flat:ax.axis('off')
        lookup={o['id']:o for o in objects}
        for ax,(oid,path) in zip(axes.flat,crops.items()):
            with Image.open(path) as im:ax.imshow(im)
            ax.set_title(label(lookup[oid]),fontsize=8,wrap=True)
        fig.suptitle(sid+' | 实际 VLM 裁剪输入；标题为事后添加')
        fig.savefig(BASE/'figures'/(sid+'_attribute_crops.png'),dpi=160);plt.close(fig)


def action_label(entry):
    d=entry.get('decision',{})
    action=d.get('action') or ('context_limit' if 'Full multimodal context exceeds budget' in entry.get('error','') else 'invalid_output')
    if action=='call_tool':action=d.get('name','unknown_tool')
    elif action=='perceive':action+=':'+d.get('arguments',{}).get('mode','unknown')
    if entry.get('error'):action+='（拒绝/异常）'
    return action


def main():
    selection=read(BASE/'selection.json')
    assert random.Random(selection['seed']).sample(selection['pool_question_ids'],5)==selection['draw_order']
    snapshot=BASE/selection['source_snapshot']
    assert sha(snapshot)==selection['source_sha256']
    report=read(RUN/'report.json')
    assert len(report['cases'])==5
    validation=validate_upstream_run(RUN)
    save(BASE/'independent_validation.json',validation)
    before=read(BASE/'provenance/source_before.json')
    changed=[name for name,h in before.items() if sha(ROOT/name)!=h]
    assert not changed,changed
    (BASE/'figures').mkdir(exist_ok=True)
    # Reference annotations are loaded for this review only after the batch.
    references=read(snapshot)
    selected={s['sample_id']:s for s in selection['samples']}
    cases=[];object_rows=[];offline={}
    for state in report['cases']:
        sid=state['sample_id'];sample=selected[sid];folder=RUN/'samples'/sid
        status=read(folder/'upstream/status.json')
        trace=read(folder/'upstream/trace.json')
        extraction_file=folder/'upstream'/('extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json')
        extraction=read(extraction_file)
        assert status['downstream_called'] is False
        assert extraction['image']['sha256']==sample['image_sha256']
        graph=read(folder/'transition/graph.json') if (folder/'transition/graph.json').is_file() else None
        if graph:assert len(graph['E'])==len(extraction['objects'])
        requests=sorted((folder/'upstream').glob('round_*/decision/request.json'))+sorted((folder/'upstream').glob('round_*/perception/**/generation/request.json'))
        responses=[p.with_name('response.json') for p in requests]
        reference=references[sample['source_key']]
        assert reference['dialogs'][0]['content']==sample['question']
        record={**status,'question':sample['question'],'question_zh':TRANSLATIONS[sample['source_key']],
            'transition_passed':graph is not None,'graph_entities':len(graph['E']) if graph else None,
            'graph_relations':len(graph['V']) if graph else None,
            'category_counts':dict(Counter(o['category'] for o in extraction['objects'])),
            'successful_tool_observations':sum(o['source'] in {'hbb_detect','obb_detect','segment_objects'} for o in extraction['observations'].values()),
            'actions':trace['rounds'],'trajectory':' → '.join(action_label(r) for r in trace['rounds']),
            'saved_generation_requests':len(requests),'complete_generation_responses':sum(p.is_file() and read(p).get('complete') is True for p in responses),
            'reference_gt_answer':reference.get('gt_answer'),'reference_evaluation':reference.get('evaluation')}
        cases.append(record)
        offline[sid]={'question_id':sample['source_key'],'gt_answer':reference.get('gt_answer'),'evaluation':reference.get('evaluation'),
            'reference_tool_calls':[{'role':d['role'],'tool_calls':d.get('tool_calls'),'name':d.get('name'),'content':d.get('content')} for d in reference['dialogs'] if d.get('role') in ('tool','assistant')]}
        for obj in extraction['objects']:
            object_rows.append({'sample_id':sid,'object_id':obj['id'],'category':obj['category'],'bbox':json.dumps(obj['bbox']),
                'attributes':json.dumps(obj['attributes'],ensure_ascii=False),'attribute_status':json.dumps(obj['attribute_status'],ensure_ascii=False)})
        visualize(sid,extraction,status['status'])
    save(BASE/'offline_reference.json',{'scope':'Post-run reference review only; never used for inference','source_snapshot':selection['source_snapshot'],'samples':offline})
    totals={key:sum(c['counters'].get(key,0) for c in cases) for key in ('acquisition_slots_used','main_decision_requests','vision_generation_requests','external_tool_calls','backend_generation_requests','input_tokens','output_tokens')}
    summary={'scope':'five fixed random upstream tests and deterministic spatial_v2 transition; no final QA accuracy claim',
        'updated_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'samples':5,'completed':sum(c['status']=='completed' for c in cases),
        'failed':sum(c['status']!='completed' for c in cases),'selection_seed':selection['seed'],'selection_seed_decimal':str(selection['seed']),
        'cases':cases,'counters_total':totals,'validation':validation,'runtime_source_prompts_configs_unchanged':True,
        'source_changed_files':changed,'downstream_model_calls':0,'graph_protocol':'spatial_v2','answer_protocol':'spatial_answers_v2',
        'original_dataset_sha256':selection['source_sha256'],'source_dataset_unchanged':sha(selection['source_dataset'])==selection['source_sha256']}
    save(BASE/'summary.json',summary)
    with (BASE/'objects.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['sample_id','object_id','category','bbox','attributes','attribute_status'])
        writer.writeheader();writer.writerows(object_rows)
    fig,axes=plt.subplots(1,2,figsize=(13,4.5),layout='constrained')
    xs=np.arange(5)
    for offset,key,name,color in [(-.25,'main_decision_requests','主脑决策请求','#3475a6'),(0,'vision_generation_requests','视觉取证生成','#2ca58d'),(.25,'external_tool_calls','工具提交次数','#e8a041')]:
        axes[0].bar(xs+offset,[c['counters'].get(key,0) for c in cases],width=.24,label=name,color=color)
    axes[0].set_xticks(xs,[c['sample_id'].replace('thinkgeo_','') for c in cases]);axes[0].legend();axes[0].set_title('生成请求与工具提交次数')
    axes[1].bar(xs,[c['objects'] for c in cases],color=['#2ca58d' if c['status']=='completed' else '#d97559' for c in cases])
    axes[1].set_xticks(xs,[c['sample_id'].replace('thinkgeo_','') for c in cases]);axes[1].set_title('保留候选数；橙色为失败时部分结果')
    for i,c in enumerate(cases):axes[1].text(i,c['objects']+.05,str(c['objects']),ha='center')
    fig.savefig(BASE/'figures/summary.png',dpi=180);plt.close(fig)
    lines=['# ThinkGeo 随机五题上游测试','',
        f"抽样时间：{selection['created_at']}。从与 vis 对齐的 {selection['dataset_question_count']} 道题中先排除此前已测题，剩余 {selection['pool_size']} 道，再无放回随机抽取五道；种子为 `{selection['seed']}`，完整候选池与抽取顺序见 selection.json。抽样后未更换题目。",'',
        f"当前批次：{summary['completed']}/5 上游完成，{summary['failed']}/5 未完成。完成表示声明的取证需求及来源检查通过，不等价于需求规划、检测召回或最终答案正确。下游模型调用数为 0。",'',
        '沿用 configs/react_extraction.yaml、GPU3/6/2/7、同一 Qwen4 Transformers BF16 实例及既有 HBB/OBB/SAM3 工具。源码、提示词、运行配置及默认阈值未人工修改；具体调用参数由 Planner 按现有协议选择并保存。失败结果保留部分证据，不补造图或强制成功。','',
        '首次加载在未开始任何题目前收到 SIGTERM（退出码 143），记录保留于 run_001；相同抽样、输入和配置在 run_002 重新执行。工具提交次数按原生计数器展示，参数被 Registry 拒绝的提交也可能计入，不能等同于成功的工具模型推理次数。每题成功保存的工具观测数另见 summary.json。','',
        '| 题号 | 中文题意 | 上游状态 | 保留候选 | 取证机会 | 主脑决策请求 | 视觉生成 | 工具提交 |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for c in cases:
        k=c['counters'];lines.append(f"| {c['sample_id'].replace('thinkgeo_','')} | {c['question_zh']} | {c['status']} | {c['objects']} | {k['acquisition_slots_used']} | {k['main_decision_requests']} | {k['vision_generation_requests']} | {k['external_tool_calls']} |")
    lines+=['','![运行汇总](figures/summary.png)','',
        '主脑决策请求次数包含被上下文上限拒绝、未进入生成的请求；真实后端生成次数另见 `backend_generation_requests`。工具提交次数也包含参数校验拒绝的提交；成功保存的工具观测另见 `successful_tool_observations`。','',
        '独立校验覆盖预算、原始观测与图像/裁剪来源、内在测量、声明需求完成及确定性 spatial_v2 转换；失败样本的合法失败轨迹也属于校验范围。此项校验不代表问答准确率。','']
    for c in cases:
        sid=c['sample_id'];sample=selected[sid]
        lines += ['## '+sid.replace('thinkgeo_',''),'', '**原问题：** '+c['question'],'','**中文翻译：** '+c['question_zh'],'',
            f"![完整原图]({('inputs/'+sample['image'])})",'',
            '**实际轨迹：** '+c['trajectory'],'',
            '**声明的取证需求：**','', '```json',json.dumps(c['requirements'],ensure_ascii=False,indent=2),'```','',
            f"状态：`{c['status']}`；类别计数：`{json.dumps(c['category_counts'],ensure_ascii=False)}`；构图：{c['transition_passed']}。",'']
        lines += ['| 轮次 | 动作 | 实际结果 | Planner 理由 |', '|---|---|---|---|']
        for entry in c['actions']:
            d=entry.get('decision',{})
            outcome=entry.get('error', 'finish accepted' if entry.get('finish_accepted') else entry.get('execution',''))
            lines.append('| '+str(entry['round'])+' | '+action_label(entry)+' | '+str(outcome).replace('|','&#124;')+' | '+d.get('reason','').replace('|','&#124;')+' |')
        lines += ['']
        if c['failure']:lines+=['**失败记录：** '+str(c['failure']),'']
        if c['missing_evidence']:lines+=['**缺失证据：**','', '```json',json.dumps(c['missing_evidence'],ensure_ascii=False,indent=2),'```','']
        lines += [f'![全部已规范化候选](figures/{sid}_objects.png)','']
        for suffix,title in (('mask_zooms','真实掩码事后放大'),('attribute_crops','实际视觉属性取证裁剪')):
            if (BASE/'figures'/(sid+'_'+suffix+'.png')).is_file():lines += [f'![{title}](figures/{sid}_{suffix}.png)','']
        lines+=['**参考答案（仅推理结束后离线查看）：**','']
        answers=c['reference_gt_answer']
        if answers is None:lines+=['该记录未提供 gt_answer。','']
        else:lines += ['```text', '\n'.join(answers) if isinstance(answers,list) else str(answers),'```','']
        lines += [f"原始记录：`run_002/samples/{sid}/upstream/`；只有 completed 样本有 `transition/graph.json`。",'']
    lines += ['## 文件与解释范围','',
        '- `selection.json`：随机种子、全部候选题号、抽样顺序、问题和图片哈希。',
        '- `inputs/`：仅含公开 question、图像和 ID 的推理输入；`provenance/ThinkGeoBench.snapshot.json` 为不进入模型的标注归档。',
        '- `run_002/`、`inference_run_002.log`：原始运行配置、请求/响应、工具观测、裁剪、完整轨迹、结果和失败记录。',
        '- `summary.json`、`independent_validation.json`、`objects.csv`：机器可读汇总、来源与预算校验、全部对象属性。',
        '- `figures/`：每题完整候选图及适用的掩码/属性裁剪；不只展示正确候选。',
        '- `offline_reference.json`：推理结束后读出的参考信息，不用于规划或格式修正。','',
        '本轮只运行上游及独立过渡层，未进行下游作答。问题是否得到充分且准确的取证，需要结合真实图像、声明需求及工具能力另行审查；程序不能独立保证 MLLM 没有遗漏某个必要属性。', '']
    (BASE/'report.md').write_text('\n'.join(lines))
    print(json.dumps({'completed':summary['completed'],'failed':summary['failed'],'validation':validation,
        'cases':[{k:c[k] for k in ('sample_id','status','objects','trajectory','failure','requirements','missing_evidence')} for c in cases]},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
