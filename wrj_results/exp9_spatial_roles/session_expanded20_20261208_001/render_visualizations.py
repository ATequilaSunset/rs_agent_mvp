#!/usr/bin/env python3
"""Offline plotting of completed Exp9 expanded20 outputs with measured geometry.

No inference or answer correction. Source images, masks, graph and output rows
are the existing read-only artifacts. Center50 GT boxes and Pilot27 eligible drafts are drawn only from the
completed benchmark evaluation; unavailable labels are never invented. Raw model claims are explicitly
separated from accepted answers. Numeric participant IDs are citations, not
silently converted into object answers.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
from pathlib import Path
import re
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[3]
RUN_ID = 'expanded20_20261208_001'
RUN = ROOT / 'wrj_results' / 'exp9_spatial_roles' / RUN_ID
DATA = ROOT / 'dataset' / 'DIOR_unified_spatial' / RUN_ID
OUT = RUN / 'visualizations'
CONDITIONS = ('A_full', 'B_landmark', 'C_optimized')
SIDES = {'A_full': 'A · 完整图', 'B_landmark': 'B · 地标筛选', 'C_optimized': 'C · 优化筛选'}
SIDE, GAP, MARGIN, HEADER = 635, 14, 22, 165
BOARD_TOP = 154
PANEL_H = SIDE + HEADER
WIDTH = 3 * SIDE + 2 * GAP + 2 * MARGIN
HEIGHT = BOARD_TOP + 2 * PANEL_H + GAP + MARGIN
COLORS = {'normal': '#b7c3d1', 'draft': '#f05ef3', 'gt': '#f05ef3', 'ref': '#f7d43c',
          'accepted': '#42e578', 'raw': '#ff9838', 'candidate': '#37d8f9'}
PALETTE = ['#ffd643','#7beeea','#ff9294','#b3a2f6','#53f08f','#ffac6c','#61adfa','#f28ee5','#f4eaaa','#49d7c8']
FONT_PATH = Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
BOLD_PATH = Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')


def font(size, bold=False):
    p = BOLD_PATH if bold else FONT_PATH
    if p.is_file():
        return ImageFont.truetype(str(p), size, index=2)
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', size)


F_TITLE, F_HEAD, F, FS, FLABEL = font(34, True), font(27, True), font(22), font(18), font(15, True)


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def rows(path: Path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def sha(path: Path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def small(v: Any):
    if v is None:
        return 'null'
    if isinstance(v, float):
        return f'{v:.3f}'.rstrip('0').rstrip('.')
    if isinstance(v, list):
        return '[' + ', '.join(small(x) for x in v) + ']'
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, separators=(',', ':'))


def answer_text(value, kind):
    unit = {'count':' 个','distance_px':' px','area_px2':' px²','area_difference_px2':' px²'}.get(kind, '')
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return small(value) + unit
    return small(value)


def wrap(draw, text, f, width, nmax=3):
    """CJK-safe width wrapping with bounded line count."""
    lines, line = [], ''
    for c in str(text).replace('\n', ' '):
        if line and draw.textlength(line+c, font=f) > width:
            lines.append(line)
            line = c
        else:
            line += c
    if line:
        lines.append(line)
    if len(lines) > nmax:
        lines = lines[:nmax]
        tail = lines[-1]
        while tail and draw.textlength(tail+'…', font=f)>width:
            tail=tail[:-1]
        lines[-1]=tail+'…'
    return lines


def lines_at(d, xy, text, f, fill, width, nmax, spacing):
    x,y=xy
    for k,line in enumerate(wrap(d,text,f,width,nmax)):
        d.text((x,y+k*spacing),line,font=f,fill=fill)


def idset(value):
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return {x for x in value.values() if isinstance(x,str)}
    if isinstance(value, list):
        return {x for x in value if isinstance(x,str)}
    return set()


def raw_payload(result):
    step=next((s for s in reversed(result.get('steps',[])) if s.get('stage')=='answer'),None)
    if not step:
        return None, None, None
    response=step.get('response') or {}
    choices=response.get('choices') or []
    content=(((choices[0].get('message') or {}).get('content')) if choices else None)
    if not isinstance(content,str):
        return None, content, step.get('parsed')
    txt=content.strip()
    fenced=re.fullmatch(r'```(?:json)?\s*\n?(.*?)\n?```',txt,re.DOTALL|re.IGNORECASE)
    if fenced:
        txt=fenced.group(1)
    try:
        obj=json.loads(txt)
    except ValueError:
        obj=None
    return obj if isinstance(obj,dict) else None, content, step.get('parsed')


def participants(payload, kind):
    if not isinstance(payload,dict):
        return set(),set()
    refs=idset(payload.get('reference_ids')) | idset(payload.get('reference_id'))
    if kind in {'bboxes','ordered_bboxes'}:
        chosen=idset(payload.get('answer'))
    else:
        calc=payload.get('calculation')
        chosen=idset(payload.get('witness_ids')) | idset(payload.get('subject_id'))
        if isinstance(calc,dict):
            chosen|=idset(calc.get('operand_ids'))
        # Display only actual cited IDs; this does not assert target selection.
        if not chosen and not refs:
            for ev in payload.get('evidence',[]) if isinstance(payload.get('evidence'),list) else []:
                if isinstance(ev,dict):
                    chosen|=idset(ev.get('object_id'))|idset(ev.get('source'))|idset(ev.get('target'))
    return chosen,refs


def details(result, graph_ids, score):
    kind=result['answer_kind']; raw, content, parsed=raw_payload(result)
    accepted=result.get('status')=='completed'
    chosen, model_refs=participants(parsed,kind) if accepted else (set(),set())
    raw_ids, raw_refs=participants(raw,kind)
    # Preserve invalid IDs in text diagnostics; never draw an invented entity.
    valid_landmark=idset(result.get('landmarks'))
    lv=result.get('locator_validation') or {}
    raw_landmark=idset(lv.get('raw_landmarks'))-valid_landmark
    candidates=set(); target_candidates=set()
    for s in result.get('steps',[]):
        if s.get('stage')=='landmark':
            for msg in s.get('messages',[]):
                if msg.get('role')!='user':
                    continue
                try:
                    data=json.loads(msg['content'])
                except (TypeError,ValueError,KeyError):
                    continue
                if isinstance(data,dict) and isinstance(data.get('role_candidates'),dict):
                    for group in data['role_candidates'].values():
                        if isinstance(group,list):
                            candidates|={n['id'] for n in group if isinstance(n,dict) and isinstance(n.get('id'),str)}
    audit=result.get('projection_audit') or {}
    target_candidates|=idset(audit.get('candidate_ids'))
    markers={}
    def mark(ids,key,role):
        for nid in ids & graph_ids:
            entry=markers.setdefault(nid,{'key':key,'roles':[]})
            entry['key']=key
            if role not in entry['roles']:
                entry['roles'].append(role)
    mark(candidates,'candidate','定位候选')
    mark(target_candidates,'candidate','推理候选')
    if not accepted:
        mark(raw_ids,'raw','原始目标' if kind in {'bboxes','ordered_bboxes'} else '原始引用')
        mark(raw_refs,'raw','原始参照')
    mark(raw_landmark,'raw','未核验地标')
    mark(chosen,'accepted','输出目标' if kind in {'bboxes','ordered_bboxes'} else '输出引用')
    mark(model_refs,'ref','输出参照')
    mark(valid_landmark,'ref','已核验地标')
    states={
        'route':result.get('route'),'status':result.get('status'),'error':result.get('error'),
        'answer_kind':kind,'accepted_answer':result.get('answer') if accepted else None,
        'raw_answer':raw.get('answer') if raw is not None else None,'raw_json_parsed':raw is not None,
        'raw_final_content':content,'landmarks':result.get('landmarks') or {},'raw_landmarks':lv.get('raw_landmarks'),
        'locator_candidate_ids':sorted(candidates),'target_candidate_ids':sorted(target_candidates),
        'accepted_participants':sorted(chosen),'accepted_declared_refs':sorted(model_refs),
        'raw_participants':sorted(raw_ids),'raw_declared_refs':sorted(raw_refs),
        'undrawable_claimed_ids':sorted((raw_ids|raw_refs|chosen|model_refs|raw_landmark|valid_landmark)-graph_ids),
        'score_status':score.get('score_status'),'benchmark_match':score.get('correct'),
        'draft_answer':score.get('draft_answer'),'gold_objects':score.get('gold_objects'),
        'kept_edges':audit.get('kept_edges'),'verified_evidence_count':len(result.get('evidence') or []),
    }
    return markers, states


def image_canvas(source):
    sx=SIDE/source.width;sy=SIDE/source.height;s=min(sx,sy)
    w=max(1,round(source.width*s));h=max(1,round(source.height*s))
    offset=((SIDE-w)//2,(SIDE-h)//2)
    base=Image.new('RGB',(SIDE,SIDE),'#171c24')
    base.paste(source.resize((w,h),Image.Resampling.LANCZOS),offset)
    def point(x,y):return (round(x*w/source.width+offset[0]),round(y*h/source.height+offset[1]))
    return base,point,(w,h),offset


def load_masks(g, size):
    masks={}
    for n in g['E']:
        a=n.get('attributes') or {}; maskpath=a.get('mask_path')
        if not maskpath:
            continue
        path=Path(maskpath)
        if sha(path)!=a['mask_sha256']:
            raise ValueError('Mask artifact hash changed: '+str(path))
        with np.load(path,allow_pickle=False) as ar:
            m=ar['mask']
        if m.shape!=(size[1],size[0]) or m.ndim!=2 or not np.all((m==0)|(m==1)) or int(np.count_nonzero(m))!=a['area_px2']:
            raise ValueError('Mask shape/area differs from saved native graph: '+n['id'])
        masks[n['id']]=Image.fromarray(m.astype(np.uint8)*255)
    return masks


def scaled_mask(mask, fit, off):
    result=Image.new('L',(SIDE,SIDE),0)
    result.paste(mask.resize(fit,Image.Resampling.NEAREST),off)
    return result


def dashed_line(d,p,q,col,width,dashed):
    if not dashed:
        d.line((p,q),fill=col,width=width);return
    x,y=p;dx=q[0]-x;dy=q[1]-y;length=math.hypot(dx,dy)
    if length==0:return
    for a in range(0,math.ceil(length),13):
        b=min(length,a+7);a=min(length,a)
        d.line([(x+dx*a/length,y+dy*a/length),(x+dx*b/length,y+dy*b/length)],fill=col,width=width)


def stroke(d, points, col, width, dashed):
    for p,q in zip(points,points[1:]+points[:1]):
        dashed_line(d,p,q,col,width,dashed)


def box_points(b,point):
    x1,y1,x2,y2=b
    return [point(x1,y1),point(x2,y1),point(x2,y2),point(x1,y2)]


def draw_labels(base, labels):
    d=ImageDraw.Draw(base);placed=[]
    for anchor,label,col in labels:
        ax,ay=anchor;label=label[:130]
        bb=d.textbbox((0,0),label,font=FLABEL); tw=min(SIDE-6,bb[2]+8); th=24
        x=max(2,min(SIDE-tw-2,ax));y=max(2,min(SIDE-th-2,ay-th))
        choices=[y-i*(th+3) for i in range(9)]+[ay+i*(th+3) for i in range(9)]
        for yy in choices:
            if not 2<=yy<=SIDE-th-2:
                continue
            if all(x+tw+2<a or x>b+2 or yy+th+2<c or yy>e+2 for a,b,c,e in placed):
                y=yy;break
        placed.append((x,x+tw,y,y+th))
        d.line((anchor,(x,y+th)),fill=col,width=1)
        d.rounded_rectangle((x,y,x+tw,y+th),radius=3,fill='#111722')
        d.text((x+4,y+1),label,font=FLABEL,fill=col)
    return base


def geometry_overlay(source,g,masks,markers=None,full=False):
    base,point,fit,off=image_canvas(source);nodes=g['E'];markers=markers or {};labels=[]
    # True SAM3 masks are alpha-filled only at saved foreground pixels.
    # Small masks remain on top of broad service-area masks.
    for index,n in sorted(enumerate(nodes),key=lambda item:-(item[1].get('attributes') or {}).get('area_px2',0)):
        nid=n['id']
        if nid not in masks: continue
        marker=markers.get(nid);key=marker['key'] if marker else 'normal'
        col=PALETTE[index%len(PALETTE)] if full else COLORS[key]
        mask=scaled_mask(masks[nid],fit,off)
        alpha=68 if full else (78 if marker else 20)
        base.paste(ImageColor.getrgb(col),(0,0,SIDE,SIDE),mask.point(lambda v:round(v*alpha/255)))
        # Pixel boundary (morphological outline for display only, not measurement).
        boundary=ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(3)),mask.filter(ImageFilter.MinFilter(3)))
        base.paste(ImageColor.getrgb(col),(0,0,SIDE,SIDE),boundary.point(lambda v:round(v*(220 if full or marker else 105)/255)))
    d=ImageDraw.Draw(base)
    for index,n in enumerate(nodes):
        nid=n['id'];a=n.get('attributes') or {};marker=markers.get(nid);key=marker['key'] if marker else 'normal'
        col=PALETTE[index%len(PALETTE)] if full else COLORS[key];width=3 if full or marker else 1
        dashed=key in {'raw','candidate'}
        corners=a.get('obb_corners')
        if isinstance(corners,list) and len(corners)==4:
            pts=[point(float(x),float(y)) for x,y in corners];stroke(d,pts,col,width,dashed)
            if a.get('axis_status')=='valid' and isinstance(a.get('axis_orientation_deg'),(int,float)) and isinstance(a.get('axis_length_px'),(int,float)):
                theta=math.radians(a['axis_orientation_deg']);length=a['axis_length_px']/2
                cx,cy=n['center'];dx,dy=length*math.cos(theta),length*math.sin(theta)
                # Undirected longest axis, not a heading/arrow.
                dashed_line(d,point(cx-dx,cy-dy),point(cx+dx,cy+dy),col,width+1,dashed)
        elif nid not in masks:
            stroke(d,box_points(n['bbox'],point),col,width,dashed)
        if full or marker:
            anchor=point(n['bbox'][0],n['bbox'][1]);text=f"{nid} {n['category']}"
            if full:
                if a.get('axis_status')=='valid':text+=f" θ={a['axis_orientation_deg']:.1f}°"
                elif 'area_px2' in a:text+=f" {a['area_px2']}px²"
            elif marker and marker['roles']:
                text+=' · '+marker['roles'][-1]
            labels.append((anchor,text,col))
    return draw_labels(base,labels)


def reference_panel(source, score, kind, source_dataset):
    base,point,_,_=image_canvas(source);d=ImageDraw.Draw(base)
    if source_dataset == 'center50':
        gold=score.get('gold_objects') if score.get('score_status')=='center50_scored' else None
        if not isinstance(gold,list):
            d.rounded_rectangle((42,SIDE//2-65,SIDE-42,SIDE//2+65),radius=10,fill='#1d2733')
            lines_at(d,(60,SIDE//2-37),'无可评分 Center50 正式标注；不绘制 Ground Truth。',F,'#ffffff',SIDE-125,3,30)
            return base,'无可评分 Center50 标注（不计准确率分母）'
        labels=[]
        for i,obj in enumerate(gold):
            box=obj.get('bbox') if isinstance(obj,dict) else None
            if isinstance(box,list) and len(box)==4:
                stroke(d,box_points(box,point),COLORS['gt'],4,False)
                name='GT '+str(i+1)+' '+str(obj.get('category',''))
                labels.append((point(box[0],box[1]),name,COLORS['gt']))
        return draw_labels(base,labels),f'{len(gold)} 个正式标注目标框（Center50）'
    draft=score.get('draft_answer') if score.get('score_status')=='draft_scored_pending_human_review' else None
    if not isinstance(draft,dict):
        d.rounded_rectangle((42,SIDE//2-65,SIDE-42,SIDE//2+65),radius=10,fill='#1d2733')
        lines_at(d,(60,SIDE//2-37),'无可评分人工待审草稿；不绘制 Ground Truth。',F,'#ffffff',SIDE-125,3,30)
        return base,'无可评分草稿（不计准确率分母）'
    if kind in {'bboxes','ordered_bboxes'}:
        boxes=draft.get('bboxes') or [];labels=[]
        for i,box in enumerate(boxes):
            if isinstance(box,list) and len(box)==4:
                stroke(d,box_points(box,point),COLORS['draft'],4,False)
                labels.append((point(box[0],box[1]),f'草稿框 {i+1}',COLORS['draft']))
        return draw_labels(base,labels),f'{len(boxes)} 个草稿框（待人工复核）'
    v=draft.get('value' if kind=='boolean' else kind)
    d.rounded_rectangle((42,SIDE//2-65,SIDE-42,SIDE//2+65),radius=10,fill='#1d2733')
    lines_at(d,(62,SIDE//2-35),'待审草稿：'+answer_text(v,kind),F,'#f6a7fc',SIDE-125,3,30)
    return base,'数值/类型化草稿（待人工复核）'


def panel(board,col,row,picture,title,sub):
    x=MARGIN+col*(SIDE+GAP);y=BOARD_TOP+row*(PANEL_H+GAP);d=ImageDraw.Draw(board)
    d.rounded_rectangle((x,y,x+SIDE,y+PANEL_H),radius=9,outline='#c6d1dc',fill='#f0f4f8',width=2)
    d.text((x+14,y+8),title,font=F_HEAD,fill='#142335')
    lines_at(d,(x+14,y+44),sub,FS,'#3e4b59',SIDE-28,5,22)
    board.paste(picture,(x,y+HEADER))


def main():
    summary=read(RUN/'summary.json')
    if (summary.get('status')!='live_completed' or not summary.get('model_inference_performed')
            or not summary.get('gold_read') or summary.get('selected_questions')!=20
            or summary.get('selected_images')!=20):
        raise RuntimeError('Visualization is allowed only after the complete 20-image/20-question live run and evaluation')
    scoring=read(RUN/'benchmark_evaluation.json')
    manifest=read(DATA/'manifest.json')
    for file,field in [('graphs.jsonl','graphs_sha256'),('images.jsonl','images_sha256'),('queries.jsonl','queries_sha256')]:
        if sha(DATA/file)!=manifest[field]:raise ValueError('Saved expanded20 dataset hash changed: '+file)
    queries=rows(DATA/'queries.jsonl');images={r['image_id']:r for r in rows(DATA/'images.jsonl')};graphs={r['image_id']:r['TEXT'] for r in rows(DATA/'graphs.jsonl')}
    scores={c:{r['sample_id']:r for r in scoring['groups'][c]['rows']} for c in CONDITIONS}
    if (len(queries)!=20 or len(images)!=20 or len(graphs)!=20 or len({q['sample_id'] for q in queries})!=20
            or any(set(scores[c])!={q['sample_id'] for q in queries} for c in CONDITIONS)):
        raise ValueError('Incomplete or mismatched expanded20 scores')
    if OUT.exists():raise FileExistsError('Refuse to overwrite existing visualization output: '+str(OUT))
    staging=RUN/'visualizations_staging'
    if staging.exists():raise FileExistsError('Staging output exists; refusing to overwrite '+str(staging))
    staging.mkdir(parents=True)
    review=[]
    for q in queries:
        sid=q['sample_id'];iid=q['image_id'];task=q['task_id'];query=q['query'];kind=q['answer_kind'];g=graphs[iid];node_ids={n['id'] for n in g['E']}
        image_path=ROOT/images[iid]['image_path']
        if sha(image_path)!=images[iid]['image_sha256']:raise ValueError('Source image hash changed: '+iid)
        source=Image.open(image_path).convert('RGB');masks=load_masks(g,source.size)
        tools=g['metadata']['measurement_sources']
        family=manifest['task_families'][iid]
        names={'hbb_detect':'HBB','obb_detect':'OBB','segment_objects':'SAM3'}
        graph_name='+'.join(names[t] for t in tools)
        geom_parts=[]
        if any(len((n.get('attributes') or {}).get('obb_corners') or [])==4 for n in g['E']):
            geom_parts.append('真实 OBB 四角点/有效时显示无向长轴')
        if masks:
            geom_parts.append('真实 SAM3 二值掩码像素填充')
        if any(n['id'] not in masks and len((n.get('attributes') or {}).get('obb_corners') or [])!=4 for n in g['E']):
            geom_parts.append('无旋转/掩码测量的对象仅绘制原生轴对齐边界框')
        geom='；'.join(geom_parts) or '当前 Graph 无可绘制对象'
        missing=manifest.get('requested_unavailable',{}).get(iid)
        if missing:geom+='；所需测量缺失，不制造证据'
        projection=manifest.get('source_segmentation_category_projection',{}).get(iid)
        if projection:geom+='；仅使用缓存的棒球场 SAM3 掩码，其余保留原始 HBB'
        board=Image.new('RGB',(WIDTH,HEIGHT),'#ffffff');d=ImageDraw.Draw(board)
        lines_at(d,(MARGIN,9),task+' · '+iid+'  |  '+query,F_TITLE,'#132235',WIDTH-2*MARGIN,2,43)
        x=MARGIN
        for key,text in [('candidate','定位/推理候选'),('ref','核验地标/已接受参照'),('accepted','已接受目标/数值引用'),('raw','未接受的原始引用'),('draft','正式标注/待审草稿')]:
            d.rectangle((x,112,x+22,134),fill=COLORS[key],outline='#5c6872');d.text((x+29,107),text,font=F,fill='#243749');x+=39+int(d.textlength(text,font=F))+32
        original,_,_,_=image_canvas(source)
        panel(board,0,0,original,'原始遥感图像',f'{source.width} × {source.height} 像素；{task}；{kind}')
        panel(board,1,0,geometry_overlay(source,g,masks,full=True),'观测 Graph：'+graph_name,f'E={len(g["E"])}  V={len(g["V"])}；{geom}。标签为原始 Graph ID、角度或面积。')
        refpic,refnote=reference_panel(source,scores['A_full'][sid],kind,q['source_dataset'])
        panel(board,2,0,refpic,'正式 GT 标注' if q['source_dataset']=='center50' else '评估参考（非正式 GT）',refnote)
        case={'sample_id':sid,'task_id':task,'image_id':iid,'query':query,'source_dataset':q['source_dataset'],
              'task_family':family,'tools':tools,'geometry':geom,'requested_unavailable':missing,
              'category_projection':projection,'conditions':{}}
        for col,c in enumerate(CONDITIONS):
            folder=RUN/c/'samples'/sid
            inp=read(folder/'input_record.json');r=read(folder/'result.json')
            if inp['TEXT']!=g or inp['query']!=q or r['image_id']!=iid or r['sample_id']!=sid or r['condition']!=c:
                raise ValueError('Result identity/graph differs from frozen selected input: '+c+'/'+sid)
            mark,state=details(r,node_ids,scores[c][sid]);case['conditions'][c]=state
            if state['status']=='completed':answer='已接受：'+answer_text(state['accepted_answer'],kind)
            elif state['raw_json_parsed']:answer='原始（未接受）：'+answer_text(state['raw_answer'],kind)
            else:answer='无可解析的最终模型答案'
            reference_name='正式标注' if q['source_dataset']=='center50' else '待审草稿'
            score_note=reference_name+'匹配：'+('正确' if state['benchmark_match'] else '不匹配') if state['benchmark_match'] is not None else '无可评分'+reference_name
            view='V*='+str(state['kept_edges']) if state['kept_edges'] is not None else ('V='+str(len(g['V'])) if state['route']=='direct' else '未产生子图')
            sub=f"{state['route']} / {state['status']}；{answer}；{score_note}；{view}。数值题的标框是引用对象，不是额外目标。"
            panel(board,col,1,geometry_overlay(source,g,masks,mark),SIDES[c],sub)
        fname=task+'_'+iid+'_comparison.png'; board.save(staging/fname,optimize=True);case['image']=fname;review.append(case);print(fname,board.size,flush=True)
    markup='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exp9 20 图扩大验证</title><style>body{font-family:system-ui,sans-serif;max-width:1800px;margin:auto;padding:24px;background:#f0f4f8;color:#162335}article{background:white;padding:18px;margin:20px 0;border-radius:12px}img{width:100%;height:auto}a{color:#245cb0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f4f7;padding:12px}details{margin:12px 0}p{line-height:1.6}</style><h1>Exp9 — 20 图 HBB / OBB / SAM3 扩大验证</h1><p>20 题（13 HBB、3 OBB、4 SAM3 相关）。图示来自固定缓存原始观测与已保存推理结果，不重跑检测、Planner 或推理模型。HBB 对象显示真实轴对齐框，OBB 绘制原始四角点和有效无向轴，SAM3 只填充真实二值掩码前景。缺失的测量不制作替代图形。显示候选、地标、原始模型引用及经过原协议校验的输出。数值题的参与对象仅用于解释保存的引用，不代表另行生成的目标。正式 Center50 标注和 Pilot27 待审草稿来自完成后的评分记录；无可评分草稿时不绘制标注框，也不补造答案。绿色代表原 Exp9 图内校验通过，不等于匹配外部参考；紫色为正式标注或可评分待审草稿。</p>'''
    for case in review:
        title=case['task_id']+'：'+case['query'];fname=case['image']
        markup+=f'<article><h2>{html.escape(title)}</h2><p>{html.escape(case["task_family"].upper())} · {html.escape(case["geometry"])}</p><a href="{fname}"><img loading="lazy" src="{fname}" alt="{html.escape(title)}"></a>'
        if case.get('requested_unavailable'):
            markup+=f'<p>缺测审计: {html.escape(case["requested_unavailable"]["reason"])}</p>'
        for c,state in case['conditions'].items():
            display={k:v for k,v in state.items() if k!='raw_final_content'}
            markup+=f'<details><summary>{html.escape(SIDES[c])} — {html.escape(str(state["status"]))}</summary><pre>{html.escape(json.dumps(display,ensure_ascii=False,indent=2))}</pre><h4>实际原始最终响应（未修改）</h4><pre>{html.escape(str(state["raw_final_content"]))}</pre></details>'
        markup+='</article>'
    (staging/'index.html').write_text(markup+'</html>',encoding='utf-8')
    (staging/'visualization_audit.json').write_text(json.dumps({'run_id':RUN_ID,'scope':'offline visualization of saved result and native observation; no model calls or corrected predictions','rows':review},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    staging.rename(OUT)
    print('Visualizations:',OUT,flush=True)


if __name__=='__main__':
    main()
