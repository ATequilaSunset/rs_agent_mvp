"""Materialize the selected 50 center-relative tasks and offline review figures."""
import argparse
import csv
import hashlib
import html
import itertools
import json
import math
import os
import shutil
import sys
import textwrap
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR','/tmp/dior-center50-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FP=FontProperties(fname=FONT)
NAMES={'airplane':('飞机','架'),'airport':('机场','座'),'baseballfield':('棒球场','块'),
 'basketballcourt':('篮球场','个'),'bridge':('桥梁','座'),'chimney':('烟囱','座'),'dam':('水坝','座'),
 'expressway-service-area':('高速公路服务区','处'),'expressway-toll-station':('高速公路收费站','个'),
 'golffield':('高尔夫球场','块'),'groundtrackfield':('田径场','块'),'harbor':('港口','处'),
 'overpass':('立交桥','座'),'ship':('船','艘'),'stadium':('体育场','座'),
 'storagetank':('储罐','座'),'tenniscourt':('网球场','块'),'trainstation':('火车站','座'),
 'vehicle':('车','辆'),'windmill':('风力发电机','台')}
DIR_ZH={'left':'左侧','right':'右侧','above':'上方','below':'下方','left_above':'左上方',
 'right_above':'右上方','left_below':'左下方','right_below':'右下方'}
SIGNS={'left':(-1,0),'right':(1,0),'above':(0,-1),'below':(0,1),'left_above':(-1,-1),
 'right_above':(1,-1),'left_below':(-1,1),'right_below':(1,1)}
MODE_ZH={'top':'最上方','bottom':'最下方','leftmost':'最左侧','rightmost':'最右侧'}
SYSTEM='''你根据自然语言 query 和 TEXT 中的对象及关系回答问题。TEXT.E 是对象列表，含 id、category、原图像素 bbox=[xmin,ymin,xmax,ymax] 和 center=[cx,cy]；TEXT.V 每项为 [主体ID,关系,参照ID] 或 [主体ID,dist_center_px,参照ID,像素距离]。
图像左上角为原点，x 向右、y 向下。中心为 cx=(xmin+xmax)/2、cy=(ymin+ymax)/2。左侧要求主体 cx<参照 cx，右侧要求 cx>参照 cx，上方要求 cy<参照 cy，下方要求 cy>参照 cy；左上/右上/左下/右下同时满足对应的两个中心不等式。单轴方位不限制另一轴，且不要求对象框整体越过参照框边界。
“最上方/最下方/最左侧/最右侧”的参照物按该类对象的中心 y 最小/最大、中心 x 最小/最大确定。候选为问题指定类别的全部已标注对象，排除参照物自身。距离统一为两个中心点的欧氏距离，即 dist_center_px。
先按方位筛选，再按问题要求选择最近或最远的 k 个；最近按距离升序输出，最远按距离降序输出。“所有”返回全部满足方位的对象，按 E 中的顺序输出。必要证据缺失或参照不能唯一确定时，输出 {"target_ids":null}。
最终只输出严格 JSON：{"target_ids":["o001","o002"]}。ID 必须来自当前 TEXT，不附加解释。'''


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def compact(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def question(task):
    if task.get('question_override'):return task['question_override']
    refname,refunit=NAMES[task['reference_category']];targetname,targetunit=NAMES[task['target_category']]
    reference=('那'+refunit+refname) if task['reference_mode']=='unique' else MODE_ZH[task['reference_mode']]+'那'+refunit+refname
    if task['task_type']=='relative_position':return f"标出{reference}{DIR_ZH[task['direction']]}的所有{targetname}。"
    rank='最近' if task['rank']=='nearest' else '最远';amount={1:'一',2:'两',3:'三'}[task['top_k']]
    return f"找到{reference}{DIR_ZH[task['direction']]}{rank}的{amount}{targetunit}{targetname}。"


def edges(nodes):
    result=[]
    for a,b in itertools.permutations(nodes,2):
        dx=a['center'][0]-b['center'][0];dy=a['center'][1]-b['center'][1]
        if dx<0:result.append([a['id'],'left',b['id']])
        if dx>0:result.append([a['id'],'right',b['id']])
        if dy<0:result.append([a['id'],'above',b['id']])
        if dy>0:result.append([a['id'],'below',b['id']])
        result.append([a['id'],'dist_center_px',b['id'],math.hypot(dx,dy)])
    return result


def annotation_image(image,nodes,task):
    scale=2;out=image.resize((image.width*scale,image.height*scale));draw=ImageDraw.Draw(out);font=ImageFont.truetype(FONT,21)
    reference=next(n for n in nodes if n['id']==task['reference_id']);rx,ry=[v*scale for v in reference['center']]
    # Center axes are the decision boundaries, never the bbox edges.
    draw.line((rx,0,rx,out.height),fill='#f7b500',width=2)
    draw.line((0,ry,out.width,ry),fill='#f7b500',width=2)
    order=sorted(nodes,key=lambda n:(n['id'] in task['candidate_ids'],n['id'] in task['answer_ids'],n['id']==task['reference_id']))
    for n in order:
        selected=n['id'] in task['answer_ids'];ref=n['id']==task['reference_id'];candidate=n['id'] in task['candidate_ids']
        color='#ffd43b' if ref else '#21f58a' if selected else '#4bd6ff' if candidate else '#c7ced8'
        box=[v*scale for v in n['bbox']];draw.rectangle(box,outline=color,width=5 if ref or selected else 2)
        cx,cy=[v*scale for v in n['center']];draw.line((cx-6,cy,cx+6,cy),fill=color,width=2);draw.line((cx,cy-6,cx,cy+6),fill=color,width=2)
        label=n['id']+' '+NAMES[n['category_key']][0]
        bb=draw.textbbox((0,0),label,font=font);w,h=bb[2]+8,bb[3]-bb[1]+7
        x=max(0,min(box[0],out.width-w));y=max(0,box[1]-h)
        draw.rectangle((x,y,x+w,y+h),fill='#11202b');draw.text((x+4,y-bb[1]+3),label,font=font,fill=color)
    return out


def review_image(image,annotated,task,q,sequence,path):
    w=1000;h=round(image.height/image.width*w);font=ImageFont.truetype(FONT,24);small=ImageFont.truetype(FONT,19)
    lines=textwrap.wrap(q,width=65);header=116+33*len(lines)
    canvas=Image.new('RGB',(2000,header+h+48),'#f4f7fa');draw=ImageDraw.Draw(canvas)
    label='纯方位筛选' if task['task_type']=='relative_position' else '方位 + '+('最近' if task['rank']=='nearest' else '最远')+str(task['top_k'])
    draw.text((18,12),f"{sequence:02d} | DIOR {task['image_id']} | {label} | 方位、距离统一用中心点",font=font,fill='#162331')
    for j,line in enumerate(lines):draw.text((18,48+j*33),line,font=font,fill='#162331')
    draw.text((18,header-35),'左：原图；右：全部 XML 对象。黄=参照，绿=标注答案，蓝=其他候选，灰=其他类别；十字=中心。',font=small,fill='#33485b')
    canvas.paste(image.resize((w,h)),(0,header));canvas.paste(annotated.resize((w,h)),(w,header))
    draw.text((18,header+h+9),'仅供数据核验：图中虚线位于参照中心；图片、框和对象数量未按答案裁剪。',font=small,fill='#33485b')
    canvas.save(path)


def geometry_figure(image,nodes,task,q,path):
    by_id={n['id']:n for n in nodes};ref=by_id[task['reference_id']];rx,ry=ref['center'];W,H=image.size
    fig,(ax,tab)=plt.subplots(1,2,figsize=(15,7),gridspec_kw={'width_ratios':[1.18,1]})
    ax.imshow(image);sx,sy=SIGNS[task['direction']]
    x0,x1=(0,rx) if sx<0 else (rx,W) if sx>0 else (0,W)
    y0,y1=(0,ry) if sy<0 else (ry,H) if sy>0 else (0,H)
    ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor='#74c9f5',alpha=.17))
    ax.axvline(rx,color='#e6a000',ls='--',lw=1);ax.axhline(ry,color='#e6a000',ls='--',lw=1)
    for n in nodes:
        is_ref=n['id']==task['reference_id'];is_candidate=n['id'] in task['candidate_ids'];selected=n['id'] in task['answer_ids']
        if not is_ref and not is_candidate:continue
        color='#df8a00' if is_ref else '#16a458' if selected else '#567084';a,b,c,d=n['bbox']
        ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor=color,lw=2 if is_ref or selected else 1))
        ax.plot(*n['center'],'o',color=color,ms=4);ax.text(a,b-3,n['id']+(' ref' if is_ref else ''),color=color,fontsize=8,weight='bold',bbox={'facecolor':'white','alpha':.72,'edgecolor':'none','pad':.3})
        if selected:ax.annotate('',xy=ref['center'],xytext=n['center'],arrowprops={'arrowstyle':'->','color':color,'alpha':.6,'lw':1})
    ax.set_xlim(0,W);ax.set_ylim(H,0);ax.set_title(f"参照 {ref['id']} 中心=({rx:g}, {ry:g})",fontproperties=FP,fontsize=11)
    ax.set_xlabel('x / px');ax.set_ylabel('y / px');tab.axis('off')
    table_rows=[];colors=[]
    for nid in task['candidate_ids']:
        n=by_id[nid];dx=n['center'][0]-rx;dy=n['center'][1]-ry;distance=math.hypot(dx,dy)
        table_rows.append([nid,f'{dx:.1f}',f'{dy:.1f}',f'{distance:.3f}','yes' if nid in task['eligible_ids'] else 'no','yes' if nid in task['answer_ids'] else 'no'])
        colors.append(['#d8f8e5' if nid in task['answer_ids'] else '#e8f3fd' if nid in task['eligible_ids'] else '#f5f6f7']*6)
    table=tab.table(cellText=table_rows,colLabels=['ID','dx','dy','center d','eligible','answer'],cellColours=colors,loc='upper center',cellLoc='center',bbox=[0,.21,1,.74])
    table.auto_set_font_size(False);table.set_fontsize(8)
    for cell in table.get_celld().values():cell.set_edgecolor('#d2dce7')
    note='答案按 XML 顺序列出' if task['task_type']=='relative_position' else '答案按中心距离'+('升序' if task['rank']=='nearest' else '降序')+'列出'
    tab.text(0,.13,'Answer: '+', '.join(task['answer_ids']),fontsize=12,transform=tab.transAxes)
    tab.text(0,.07,note,fontproperties=FP,fontsize=10,transform=tab.transAxes)
    fig.suptitle('\n'.join(textwrap.wrap(q,width=55)),fontproperties=FP,fontsize=14,y=.98)
    fig.subplots_adjust(top=.86,bottom=.10,left=.05,right=.98,wspace=.2)
    fig.savefig(path,dpi=140,facecolor='white');plt.close(fig)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--render-images',default=None,help='Comma-separated changed image IDs; keep existing figures of other cases.')
    args=parser.parse_args()
    render_ids=None if args.render_images is None else set(args.render_images.split(','))
    plan=read(OUT/'curation/sample_plan.json');assert len(plan)==50
    revision_path=OUT/'curation/user_revisions.json'
    revision=read(revision_path) if revision_path.exists() else {}
    dataset_version=revision.get('dataset_version','1.0.0')
    previous_checklist={}
    if (OUT/'review_checklist.csv').exists():
        with (OUT/'review_checklist.csv').open(encoding='utf-8-sig',newline='') as f:
            previous_checklist={r['图号']:r for r in csv.DictReader(f)}
    (OUT/'samples').mkdir(exist_ok=True);(OUT/'overviews').mkdir(exist_ok=True)
    records=[];full_records=[];inputs=[];golds=[];tasks=[];metadata=[]
    for sequence,item in enumerate(plan,1):
        task=item['task'];scene=item['scene'];nodes=scene['nodes'];byid={n['id']:n for n in nodes}
        q=question(task);sid='dior-center-'+task['image_id'];sample=OUT/'samples'/sid;sample.mkdir(exist_ok=True)
        original=Path(scene['source_image']);xml=Path(scene['source_xml'])
        shutil.copy2(original,sample/'original.jpg');shutil.copy2(xml,sample/'annotation.xml')
        save(sample/'all_xml_objects.json',nodes)
        image=Image.open(original).convert('RGB');assert scene['image_size']=={'width':image.width,'height':image.height}
        E=[{'id':n['id'],'category':NAMES[n['category_key']][0],'bbox':n['bbox'],'center':n['center']} for n in nodes]
        V=edges(nodes);candidate_ids=set(task['candidate_ids'])
        relevant=[edge for edge in V if edge[0] in candidate_ids and edge[2]==task['reference_id']]
        text={'E':E,'V':relevant};full_text={'E':E,'V':V}
        save(sample/'TEXT.json',text);save(sample/'full_TEXT.json',full_text)
        record={'id':sid,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':compact({'query':q,'TEXT':text})}]}
        full_record={'id':sid,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':compact({'query':q,'TEXT':full_text})}]}
        records.append(record);full_records.append(full_record)
        input_row={'sample_id':sid,'image':f'samples/{sid}/original.jpg','image_size':scene['image_size'],'question':q,'TEXT':f'samples/{sid}/TEXT.json','task_type':task['task_type']}
        inputs.append(input_row);save(sample/'question.json',input_row)
        answer_objects=[{'id':nid,'category':byid[nid]['category_key'],'bbox':byid[nid]['bbox'],'center':byid[nid]['center']} for nid in task['answer_ids']]
        boxes='、'.join(str(o['bbox']).replace('.0','').replace(' ','') for o in answer_objects)
        answer_text=('边界框为'+boxes+'。') if task['task_type']=='relative_position' or len(answer_objects)==1 else ('按距离从'+('近到远' if task['rank']=='nearest' else '远到近')+'，边界框为'+boxes+'。')
        gold={'sample_id':sid,'image_id':task['image_id'],'question':q,'task_type':task['task_type'],
              'answer':{'target_ids':task['answer_ids'],'count':len(answer_objects),'objects':answer_objects,'text':answer_text},
              'reference':{'id':task['reference_id'],'category':task['reference_category'],'bbox':byid[task['reference_id']]['bbox'],'center':byid[task['reference_id']]['center'],'query_description':task['reference_mode']},
              'selection_rule':{'geometry_semantics':'center_v1','direction':task['direction'],'candidate_category':task['target_category'],'distance_metric':'center_to_center_euclidean_px','rank':task['rank'],'top_k':task['top_k'],'exclude_reference_itself':True},
              'sources':{'image':scene['source_image'],'annotation':scene['source_xml'],'split':'DIOR native test'}}
        golds.append(gold);save(sample/'answer.json',gold)
        task_row={'sample_id':sid,'image_id':task['image_id'],'question':q,**task,'source_split':'test','historical_exposure':scene['historical_exposure']}
        tasks.append(task_row);save(sample/'task.json',task_row)
        evidence=[];rx,ry=byid[task['reference_id']]['center']
        for nid in task['candidate_ids']:
            node=byid[nid];dx=node['center'][0]-rx;dy=node['center'][1]-ry
            evidence.append({'id':nid,'center':node['center'],'dx':dx,'dy':dy,'dist_center_px':math.hypot(dx,dy),'eligible':nid in task['eligible_ids'],'selected':nid in task['answer_ids']})
        meta={'sequence':sequence,'sample_id':sid,'image_id':task['image_id'],'question':q,'task_type':task['task_type'],
              'target_category':task['target_category'],'reference_id':task['reference_id'],'direction':task['direction'],
              'object_count':len(nodes),'candidate_count':task['candidate_count'],'eligible_count':task['eligible_count'],
              'answer_ids':task['answer_ids'],'quality_checks':{k:task[k] for k in ['minimum_axis_margin_px','reference_extremum_gap_px','cutoff_gap_px','minimum_answer_distance_gap_px']},
              'candidate_evidence':evidence,'historical_exposure':scene['historical_exposure'],
              'source_image':scene['source_image'],'source_xml':scene['source_xml'],
              'source_sha256':{'image':sha(original),'xml':sha(xml)},
              'all_XML_objects_preserved':True,'annotation_object_ids':'1-based XML object order, no historical detector IDs reused',
              'ai_visual_review_status':'pending','human_review_status':'pending','inference_performed':False}
        for key in ['all_candidate_axis_margin_px','eligible_axis_margin_px','minimum_decision_margin_px']:
            if key in task:meta['quality_checks'][key]=task[key]
        if task.get('quality_gate_exception'):meta['quality_gate_exception']=task['quality_gate_exception']
        if task.get('user_revision'):meta['user_revision']=task['user_revision']
        if (sample/'review_metadata.json').exists():
            prior=read(sample/'review_metadata.json')
            for key,value in prior.items():
                if key.startswith('human_'):meta[key]=value
            if prior.get('question')!=q:meta['human_review_status']='pending_after_question_revision'
        metadata.append(meta);save(sample/'review_metadata.json',meta)
        if render_ids is None or task['image_id'] in render_ids or not (sample/'center_geometry.png').exists():
            annotated=annotation_image(image,nodes,task);annotated.save(sample/'gt_annotations.png')
            review_image(image,annotated,task,q,sequence,sample/'review.png')
            geometry_figure(image,nodes,task,q,sample/'center_geometry.png')
        print('materialized',sequence,task['image_id'],flush=True)
    for name,data in [('graph.jsonl',records),('full_graphs.jsonl',full_records),('inputs.jsonl',inputs),('ground_truth.jsonl',golds),('tasks.jsonl',tasks),('review_records.jsonl',metadata)]:
        (OUT/name).write_text(''.join(compact(r)+'\n' for r in data),encoding='utf-8')
    (OUT/'system_prompt.txt').write_text(SYSTEM+'\n',encoding='utf-8')
    stats={'sample_count':50,'unique_image_count':len({t['image_id'] for t in tasks}),
           'task_type_counts':dict(Counter(t['task_type'] for t in tasks)),
           'rank_counts':dict(Counter(t['rank'] or 'all_matching' for t in tasks)),
           'direction_counts':dict(Counter(t['direction'] for t in tasks)),
           'target_category_counts':dict(Counter(t['target_category'] for t in tasks)),
           'top_k_counts':dict(Counter(str(t['top_k']) for t in tasks)),
           'reference_same_category_counts':dict(Counter(str(t['same_category']) for t in tasks)),
           'object_count_range':[min(m['object_count'] for m in metadata),max(m['object_count'] for m in metadata)],
           'all_XML_object_count':sum(m['object_count'] for m in metadata),
           'prior_samples650_image_count':sum(m['historical_exposure']['prior_samples650_test_image'] for m in metadata),
           'unseen_relative_to_prior_samples650_image_count':sum(not m['historical_exposure']['prior_samples650_test_image'] for m in metadata),
           'full_edge_count':sum(len(json.loads(r['messages'][1]['content'])['TEXT']['V']) for r in full_records),
           'query_relevant_edge_count':sum(len(json.loads(r['messages'][1]['content'])['TEXT']['V']) for r in records),
           'containment_task_count':0,'LLM_calls':0}
    save(OUT/'statistics.json',stats)
    with (OUT/'review_checklist.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['序号','图号','问题','任务类型','目标类别','方向','参照ID','答案ID_按输出顺序','全部对象数','候选数','方位合格数','方位最小轴差_px','topk边界距离差_px','已见对照','AI视觉初筛','人工结论','备注','对照图','中心几何图'])
        for t,m in zip(tasks,metadata):
            prior=previous_checklist.get(t['image_id'],{})
            writer.writerow([m['sequence'],t['image_id'],t['question'],t['task_type'],NAMES[t['target_category']][0],DIR_ZH[t['direction']],t['reference_id'],','.join(t['answer_ids']),m['object_count'],m['candidate_count'],m['eligible_count'],t['minimum_axis_margin_px'],t['cutoff_gap_px'],str(m['historical_exposure']['prior_samples650_test_image']),'待检查',prior.get('人工结论','待复核'),prior.get('备注',''),f"samples/{t['sample_id']}/review.png",f"samples/{t['sample_id']}/center_geometry.png"])
    for offset in range(0,50,4):
        subset=metadata[offset:offset+4];sheet=Image.new('RGB',(1640,1980),'#f2f6fa');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype(FONT,20)
        draw.text((20,12),f'中心相对位置数据集 · {offset+1}–{offset+len(subset)} / 50 · 黄参照 / 绿答案 / 蓝其他候选',font=font,fill='#172531')
        for j,m in enumerate(subset):
            x,y=20+(j%2)*810,65+(j//2)*955
            im=Image.open(OUT/'samples'/m['sample_id']/'gt_annotations.png').convert('RGB');im.thumbnail((790,790));sheet.paste(im,(x,y))
            draw.text((x,y+796),f"{m['sequence']:02d} | {m['image_id']} | {NAMES[m['target_category']][0]} | {m['object_count']} 对象",font=font,fill='#172531')
            for k,line in enumerate(textwrap.wrap(m['question'],width=37)):draw.text((x,y+827+k*29),line,font=font,fill='#172531')
            draw.text((x,y+915),f"ref={m['reference_id']}  answer={','.join(m['answer_ids'])}",font=font,fill='#172531')
        sheet.save(OUT/'overviews'/f'overview_{offset//4+1:02d}.jpg',quality=95)
    cards=[]
    for t,m in zip(tasks,metadata):
        sid=t['sample_id'];seen=m['historical_exposure']['prior_samples650_test_image']
        cards.append(f'''<article data-id="{sid}" data-type="{t['task_type']}"><h2>{m['sequence']:02d} · {t['image_id']} {'（已见规则核验）' if seen else ''}</h2><p class="question">{html.escape(t['question'])}</p><p>全部 XML 对象 {m['object_count']}；候选 {m['candidate_count']}；合格 {m['eligible_count']}；中心轴差最小 {t['minimum_axis_margin_px']:.1f}px</p><a target="_blank" href="samples/{sid}/review.png"><img loading="lazy" src="samples/{sid}/review.png"></a><p><a href="samples/{sid}/original.jpg">原图</a> · <a href="samples/{sid}/annotation.xml">XML</a> · <a href="samples/{sid}/center_geometry.png">中心几何与候选表</a> · <a href="samples/{sid}/TEXT.json">实际 TEXT</a> · <a href="samples/{sid}/answer.json">标注答案</a> · <a href="samples/{sid}/review_metadata.json">核验记录</a></p><label>人工复核 <select class="decision"><option value="pending">待复核</option><option value="pass">通过</option><option value="needs_fix">需修改</option><option value="exclude">不适合</option></select></label><textarea placeholder="记录漏标、框不准、参照或问题语义等意见"></textarea></article>''')
    template='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DIOR 中心相对位置 50 题</title><style>body{font:16px/1.65 system-ui,sans-serif;background:#edf3f8;color:#182836;margin:0}header,main{max-width:1500px;margin:auto;padding:20px}article{background:white;padding:22px;margin:24px 0;border:1px solid #ccd8e5;border-radius:10px}img{width:100%;height:auto}.question{font-size:21px;font-weight:600}a{color:#1765a7}nav{position:sticky;top:0;background:#dfeaf6;padding:12px;z-index:2}select,button,input{font:inherit;padding:6px;margin:4px}textarea{box-sizing:border-box;width:100%;min-height:70px;margin-top:12px}</style><header><h1>DIOR 中心相对位置数据集 · 50 题</h1><p>50 张不同原生 test 图片，10 题纯方位、40 题方位加距离，无包含任务。方位与距离统一比较对象中心，原图及全部 XML 对象保留。</p><p>图中黄色为参照物，绿色为标注答案，蓝色为其他同类候选，十字为中心。标注图与答案仅供离线核验，模型输入使用 query + TEXT；本包未运行 LLM。</p><p>12995 是已见规则核验，其余49张未入先前 samples650/test 图片池。请逐题排查对象完整性、框和类别、参照与问题描述；浏览器暂存需下载后保存。</p></header><nav><input id="search" placeholder="搜索图号或问题"><select id="type"><option value="all">全部题型</option><option value="relative_position">纯方位筛选</option><option value="directional_distance_top_k">方位加距离</option></select><button id="export">下载人工复核记录</button><span id="status"></span></nav><main>__CARDS__</main><script>const KEY='dior-center-relative-50-v1';let old={};try{old=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}const cases=[...document.querySelectorAll('article')];function data(){return cases.map(el=>({sample_id:el.dataset.id,decision:el.querySelector('select').value,notes:el.querySelector('textarea').value}))}function update(){const q=document.querySelector('#search').value.toLowerCase(),type=document.querySelector('#type').value;for(const el of cases)el.hidden=!(el.textContent.toLowerCase().includes(q)&&(type==='all'||el.dataset.type===type));document.querySelector('#status').textContent=`已处理 ${data().filter(x=>x.decision!=='pending').length}/50`}function persist(){try{localStorage.setItem(KEY,JSON.stringify(Object.fromEntries(data().map(x=>[x.sample_id,x]))))}catch(e){}update()}for(const el of cases){if(old[el.dataset.id]){el.querySelector('select').value=old[el.dataset.id].decision||'pending';el.querySelector('textarea').value=old[el.dataset.id].notes||''}el.querySelector('select').onchange=persist;el.querySelector('textarea').oninput=persist}document.querySelector('#search').oninput=update;document.querySelector('#type').onchange=update;document.querySelector('#export').onclick=()=>{const blob=new Blob([JSON.stringify({dataset:'DIOR_center_relative_50',version:'1.0.0',exported_at:new Date().toISOString(),records:data()},null,2)],{type:'application/json;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='center50_manual_review.json';a.click()};update();</script></html>'''
    page=template.replace('__CARDS__','\n'.join(cards)).replace("version:'1.0.0'",f"version:'{dataset_version}'")
    for task in tasks:
        if task.get('question_revision'):
            page=page.replace(f'data-id="{task["sample_id"]}"',f'data-id="{task["sample_id"]}" data-qrevision="{task["question_revision"]}"')
    page=page.replace('decision:el.querySelector(\'select\').value,notes:',"decision:el.querySelector('select').value,question_revision:Number(el.dataset.qrevision||0),notes:")
    page=page.replace("el.querySelector('select').value=old[el.dataset.id].decision||'pending'","el.querySelector('select').value=(Number(old[el.dataset.id].question_revision||0)===Number(el.dataset.qrevision||0)?old[el.dataset.id].decision:'pending')||'pending'")
    (OUT/'index.html').write_text(page,encoding='utf-8')
    save(OUT/'task_spec.json',{'task_id':'dior_center_relative_50','version':'1.0.0','geometry_semantics':'center_v1','coordinates':'original HBB pixels, x right/y down; no index conversion','center_formula':'[(xmin+xmax)/2,(ymin+ymax)/2]','direction_inequalities':{'left':'cx<ref_cx','right':'cx>ref_cx','above':'cy<ref_cy','below':'cy>ref_cy','diagonals':'logical AND of both center comparisons'},'distance_metric':'Euclidean center-to-center, unrounded for sorting','cardinal_semantics':'half-plane; other axis unrestricted','reference_extrema':'center min/max; near ties rejected during curation','containment_tasks':False,'distance_task_order':'nearest ascending; farthest descending','all_matching_task_order':'XML/E order','missing_or_ambiguous':'target_ids:null; never invent objects','quality_thresholds_are_selection_filters_not_relation_definition':True,'input_variants':{'graph.jsonl':'all E; all candidate-category -> query-resolved reference relations, no direction or distance/topk prescreening','full_graphs.jsonl':'all E and all ordered-pair center relationships'},'prompt_excluded':['answer labels','reference_id labels','eligibility flags','selection task metadata','curation margins','source XML and images','old generated gold or detector predictions'],'legacy_geometry_warning':'Prior center-to-reference-box direction and dist_box_px rules are incompatible. Do not attach legacy KB unchanged.'})
    spec=read(OUT/'task_spec.json');spec['protocol_version']=spec['version'];spec['dataset_version']=dataset_version
    save(OUT/'task_spec.json',spec)
    save(OUT/'manifest.json',{'dataset_id':'DIOR_center_relative_50','dataset_version':dataset_version,'data_revision':revision.get('data_revision',0),'created_at_utc':datetime.now(timezone.utc).isoformat(),'release_status':'curation_in_progress','source_split':'DIOR native test','sample_count':50,'geometry_semantics':'center_v1','human_review_status':'pending','AI_visual_review_status':'pending','statistics':stats,'inference_performed':False,'upstream_predictions_used_for_labels':False,'old_gold_used_for_labels':False,'old_datasets_modified':False,'artifact_sha256':{str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}})
    print(json.dumps(stats,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
