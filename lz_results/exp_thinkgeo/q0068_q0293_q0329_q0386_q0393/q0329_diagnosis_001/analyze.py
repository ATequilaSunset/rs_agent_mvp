"""Post-run q0329 diagnosis; no repair or injection of truncated detections."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent
BATCH=BASE.parent
ROOT=BASE.parents[3]
RUN=BATCH/'run_001/samples/thinkgeo_q0329/upstream'
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image
from rs_agent.geometry import _iou

font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font_manager.fontManager.addfont(font)
plt.rcParams.update({'font.family':[font_manager.FontProperties(fname=font).get_name(),'DejaVu Sans'],
                    'axes.unicode_minus':False,'font.size':10})


def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,value):Path(p).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def main():
    trace=read(RUN/'trace.json');status=read(RUN/'status.json')
    request=read(RUN/'request.json')
    response_path=RUN/'round_02/perception/generation/response.json'
    response=read(response_path)
    vision_request=read(response_path.with_name('request.json'))
    image_path=Path(request['image']['path'])
    image=np.asarray(Image.open(image_path).convert('RGB'))
    height,width=image.shape[:2]
    assert (width,height)==(1372,941)
    assert sha(image_path)==request['image']['sha256']
    input_paths=[*sorted(RUN.rglob('*.json')),image_path,BATCH/'provenance/ThinkGeoBench.snapshot.json']
    original_hashes={str(p):sha(p) for p in input_paths}
    source_before=read(BATCH/'provenance/source_before.json')
    assert all(sha(ROOT/name)==h for name,h in source_before.items())

    reference=read(BATCH/'provenance/ThinkGeoBench.snapshot.json')['329']
    ref_content=next(d['content']['content'] for d in reference['dialogs'] if d.get('role')=='tool' and d.get('name')=='TextToBbox')
    ref_boxes=[[float(v) for v in group.split(',')] for group in re.findall(r'\(([^()]*)\)',ref_content)]
    targets=[{'id':'A','description':'上方中部红车：位于道路','bbox':ref_boxes[0]},
             {'id':'B','description':'下方深色车：位于弯道路段','bbox':ref_boxes[-1]},
             {'id':'P','description':'左侧停车区域车辆：本次 HBB 唯一保留','bbox':ref_boxes[1]}]
    comparisons={};raws={}
    for tag,threshold in [('round_01',.2),('round_03',.1)]:
        raw=read(RUN/tag/'tool/raw_predictions.json');raws[tag]=raw
        p=raw['predictions'];rows=[]
        for target in targets:
            eligible=[i for i,box in enumerate(p['bboxes']) if _iou(box,target['bbox'])>=.5]
            best=max(eligible,key=lambda i:p['scores'][i]) if eligible else None
            rows.append({'target_id':target['id'],'reference_bbox':target['bbox'],
                'highest_score_iou_ge_05':p['scores'][best] if best is not None else None,
                'bbox':p['bboxes'][best] if best is not None else None,
                'iou':_iou(p['bboxes'][best],target['bbox']) if best is not None else None,
                'raw_label':raw['classes'][p['labels'][best]] if best is not None else None,
                'retained_at_actual_threshold':best is not None and p['scores'][best]>threshold})
        comparisons[tag]={'actual_threshold':threshold,'max_raw_score':max(p['scores']),
            'raw_count':len(p['scores']),'retained_count':sum(s>threshold for s in p['scores']),
            'reference_region_matches':rows,
            'offline_threshold_counts':{str(t):sum(s>t for s in p['scores']) for t in (.2,.1,.05,.03)}}

    # Diagnostic extraction of standalone complete fragments, NOT a JSON repair
    # and NOT canonical observations. The actual response remains rejected.
    fragment_pattern=r'\{\s*"category"\s*:\s*"vehicle"\s*,\s*"bbox_1000"\s*:\s*\[([^\]]+)\]\s*\}'
    fragments=[]
    for i,group in enumerate(re.findall(fragment_pattern,response['content'])):
        normalized=json.loads('['+group+']')
        box=[v*(width if j%2==0 else height)/1000 for j,v in enumerate(normalized)]
        fragments.append({'diagnostic_id':f'D{i+1}','bbox_1000':normalized,'original_bbox':box,
            'canonical_observation':False,'iou_reference_A':_iou(box,targets[0]['bbox']),
            'iou_reference_B':_iou(box,targets[1]['bbox'])})
    assert len(fragments)==8 and response['complete'] is False
    assert len(response['output_token_ids'])==vision_request['max_new_tokens']==384
    assert not (RUN/'round_02/perception/observation.json').exists()
    final=trace['rounds'][-1]['decision']
    assert final['action']=='finish' and final['evidence_sufficient'] is False
    assert not final.get('name') and not final.get('arguments')

    fig,axes=plt.subplots(1,2,figsize=(17,8),layout='constrained')
    for ax in axes:
        ax.imshow(image);ax.axis('off')
    for target in targets:
        x1,y1,x2,y2=target['bbox'];color='#2dcc70' if target['id']!='P' else '#ff9b34'
        axes[0].add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,lw=2))
        axes[0].text(x1,max(0,y1-8),target['id']+' '+target['description'],fontsize=9,color='white',
            bbox={'facecolor':'#163047','alpha':.9,'pad':2,'edgecolor':'none'})
    axes[0].set_title('我对原图的判断：道路上 2 辆；P 位于停车区\n标框坐标引用参考检测框，仅用于事后图像检查')
    for fragment in fragments:
        x1,y1,x2,y2=fragment['original_bbox'];color='#2dcc70' if fragment['diagnostic_id'] in ('D1','D2') else '#b15bdb'
        axes[1].add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,lw=1.7,ls='--'))
        axes[1].text(x1,max(0,y1-6),fragment['diagnostic_id'],fontsize=9,color='white',bbox={'facecolor':'#163047','pad':1,'alpha':.9})
    axes[1].set_title('截断文本中的 8 个完整框片段（诊断，不是交付结果）\nD1、D2 已位于两辆道路车附近；其他片段有重复/误检风险')
    fig.suptitle('q0329：视觉能看到关键目标，但标准证据交付链未完成',fontsize=17)
    fig.savefig(BASE/'01_image_and_fragments.png',dpi=180);plt.close(fig)

    fig,axes=plt.subplots(2,3,figsize=(14,8),layout='constrained')
    for col,target in enumerate(targets):
        x1,y1,x2,y2=target['bbox'];pad=30
        l,t,r,b=max(0,int(x1-pad)),max(0,int(y1-pad)),min(width,int(x2+pad)),min(height,int(y2+pad))
        axes[0,col].imshow(image[t:b,l:r],interpolation='nearest');axes[0,col].axis('off')
        axes[0,col].set_title(target['id']+' '+target['description'],fontsize=10)
        values=[comparisons[tag]['reference_region_matches'][col]['highest_score_iou_ge_05'] for tag in ('round_01','round_03')]
        axes[1,col].bar([0,1],values,color=['#4b91c1','#e58d3b'])
        for j,v in enumerate(values):axes[1,col].text(j,v+.005,f'{v:.4f}',ha='center')
        axes[1,col].axhline(.2,color='#456889',ls='--',lw=1,label='首轮阈值 0.2')
        axes[1,col].axhline(.1,color='#ba572c',ls=':',lw=1.4,label='第三轮阈值 0.1')
        axes[1,col].set_xticks([0,1],['首轮 car','第三轮 vehicle/car']);axes[1,col].set_ylim(0,.235)
        axes[1,col].set_ylabel('原始候选分数');axes[1,col].legend(fontsize=8)
    fig.suptitle('HBB 已生成接近目标位置的框，但两辆道路车均被实际阈值过滤\n候选与参考框 IoU≥0.5 时取最高分；参考框只用于事后核对',fontsize=14)
    fig.savefig(BASE/'02_hbb_scores.png',dpi=180);plt.close(fig)

    request_tokens=vision_request['tensor_shapes']['input_ids'][-1]
    audit={'scope':'read-only post-run diagnosis; no model calls, source edits, or canonical detection repair',
        'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'question':request['question'],
        'question_zh':'图中当前道路上有多少辆汽车？','visual_assessment_count_on_road':2,
        'visual_assessment_basis':'Red car on upper central road and dark car on lower bend; location judgment, not inference of motion from one frame.',
        'inspection_roi_coordinates_from':'benchmark reference boxes, matched to visible targets for post-run review',
        'hbb_comparison':comparisons,'uncommitted_vlm_fragments':fragments,
        'vlm_tokens':{'input':request_tokens,'max_new_tokens':384,'actual_output':len(response['output_token_ids']),
                      'complete':False,'context_limit':16384,'input_plus_output_budget':request_tokens+384},
        'normalized_vlm_observation_created':False,'final_extraction_objects':status['objects'],
        'program_missing_evidence':status['missing_evidence'],'last_decision':final,
        'last_error_is_misleading':True,'last_error_actual_branch':'evidence_sufficient=false, not new facts supplied',
        'requirements_coverage_issue':'vehicle bbox only; no road-region geometry for downstream spatial membership',
        'reference_tool_road_membership_is_relation_not_object_intrinsic_attribute':True,
        'downstream_calls':0,'source_and_raw_artifacts_unchanged':True,'input_hashes':original_hashes}
    assert original_hashes=={str(p):sha(p) for p in input_paths}
    assert all(sha(ROOT/name)==h for name,h in source_before.items())
    save(BASE/'audit.json',audit)
    save(BASE/'diagnostic_fragments.json',{'warning':'Only complete object fragments from an invalid truncated string; NOT observations, NOT a repaired agent output, NOT GT','fragments':fragments})
    print(json.dumps({k:v for k,v in audit.items() if k not in ('input_hashes','uncommitted_vlm_fragments')},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
