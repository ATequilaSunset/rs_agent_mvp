"""Assemble a review of live downstream artifacts only. Never run a model or replay responses."""
from pathlib import Path
import json, csv, re, hashlib, shutil, sys, math
from itertools import combinations
from collections import Counter
from html import escape
import xml.etree.ElementTree as XML

out=Path(__file__).resolve().parent
repo=out.parents[2]
def read(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(s) for s in p.read_bytes().splitlines() if s]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def enc(x):return json.dumps(x,ensure_ascii=False)
def copy(p,d):
    dest=out/d
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():shutil.copyfile(p,dest)
    assert sha(dest)==sha(p)
    return str(d)
def ids(a):return '、'.join(a) if a else '无'
sel=read(out/'selection.json')
src=Path(sel['source'])
bench=src.parents[2]
qs=lines(bench/'questions.jsonl')
rawlines=(out/'inputs.jsonl').read_bytes().splitlines(keepends=True)
original=src.read_bytes().splitlines(keepends=True)
assert len(qs)==len(original)==33
assert len(rawlines)==len(sel['samples'])==4
assert rawlines==[original[q['seq']-1] for q in sel['samples']]
qs=[qs[q['seq']-1] for q in sel['samples']]
variant=(out/'variant.jsonl').read_bytes()
assert variant==(out.parent/'q0019_reworded/inputs.jsonl').read_bytes()
assert json.loads(variant)==dict(json.loads(rawlines[1]),query=json.loads(variant)['query'])
zh=(out.parent/'q0019_reworded/question.md').read_text().split('## 中文对照')[1].split('## 使用说明')[0].strip()
qs.append(dict(qs[1],query=json.loads(variant)['query'],query_zh=zh))
sel['samples'].append(sel['variant'])
rawlines.append(variant)
titles={'dual_reference_constraint':'双参照距离约束','counterfactual_translation':'平移后计数','visible_water_connectivity':'可见水面四连通','multi_reference_constraint':'三参照距离约束','equidistance_constraint':'近似等距约束','exclusion_constraint':'距离排除约束'}
(out/'views').mkdir(exist_ok=True)

def reference(q,g):
    sid=q['sample_id']
    image=copy(bench/q['image'],q['image'])
    assert sha(out/image)==q['image_sha256']
    picture=copy(bench/q['visualization'],'views/'+sid+'.png')
    a=copy(bench/q['answer'],'references/'+sid+'.json')
    source=copy(bench/q['source_record'],'references/'+sid+'_source.json')
    gold=read(out/a)['answer']
    e=read(out/source)['evidence']
    expr=e['expression'];c=e['calculation']
    assert c['answer']==gold
    kind=q['answer_kind']
    ns={n['id']:n for n in g['E']}
    ref=c['reference_ids']; selected=c['selected_ids']
    centers={n['id']:n['center'] for n in g['E']}
    for key,n in ns.items():
        x,y,u,v=n['bbox']
        assert centers[key]==[(x+u)/2,(y+v)/2]
    def dist(i,j):return math.dist(centers[i],centers[j])
    pairs=[]
    if kind=='bboxes':
        assert [ns[k]['bbox'] for k in selected]==gold['bboxes']
        for name,k in zip(expr['references'],ref):
            group=[i for i,n in ns.items() if n['category']==ns[k]['category']]
            if 'center.y < 400' in name:group=[i for i in group if centers[i][1]<400]
            pos=name.split(' ')[0]
            axis=int(pos in ('topmost','bottommost'))
            extreme=min if pos in ('leftmost','topmost') else max
            assert centers[k][axis]==extreme(centers[i][axis] for i in group)
        expected=[]
        for i,measures in c['dist_center_px'].items():
            row=[dist(i,j) for j in ref]
            for j,d in zip(ref,row):
                assert math.isclose(measures[j],d,abs_tol=1e-6)
                pairs.append((i,j))
            if 'threshold_px' in expr:ok=max(row)<=expr['threshold_px']
            elif 'thresholds_px' in expr:ok=all(d<=r for d,r in zip(row,expr['thresholds_px']))
            elif 'tolerance_px' in expr:ok=abs(row[0]-row[1])<=expr['tolerance_px']
            else:ok=row[0]<=expr['include_radius_px'] and row[1]>expr['exclude_radius_px']
            if ok:expected.append(i)
        assert sorted(expected)==sorted(selected)
        label=ids(selected)+'，HBB '+enc([int(x) for x in gold['bboxes'][0]])
        note='参照顺序为 '+ids(ref)+'。目标 '+ids(selected)+' 到各参照的中心距为 '+'、'.join(f'{dist(selected[0],k):.2f}' for k in ref)+' px。'
        if 'tolerance_px' in expr:note+=f"两距离相差 {abs(dist(selected[0],ref[0])-dist(selected[0],ref[1])):.2f} px。"
        if 'removed_ids' in c:note+='排除了 '+ids(c['removed_ids'])+'。'
        if 'upper_half_candidates' in c:note+='上半图的候选为 '+ids(c['upper_half_candidates'])+'。'
    elif kind=='count':
        k=c['moved'];assert centers[k]==c['old_center']
        centers[k]=[a+b for a,b in zip(centers[k],expr['delta_xy'])]
        assert centers[k]==c['new_center']
        pairs=list(combinations([i for i,n in ns.items() if n['category']==ns[k]['category']],2))
        matches=[(i,j) for i,j in pairs if dist(i,j)<=expr['threshold_px']]
        assert sorted({i for pair in matches for i in pair})==sorted(selected) and len(selected)==gold['count']
        label=str(gold['count'])+' 个，'+ids(selected)
        note=f"{k} 的中心由 {enc(c['old_center'])} 移至 {enc(c['new_center'])}。符合阈值的配对为 "+'、'.join(f'{i} 与 {j}（{dist(i,j):.2f} px）' for i,j in matches)+'。'
    else:
        vals=[c['component_at_point'][k] for k in ('A','B')]
        assert sha(bench/e['mask'])==e['mask_sha256']
        assert gold['value'] is (vals[0]==vals[1] and vals[0]!=0)
        label='可达（true）' if gold['value'] else '不可达（false）'
        note=f"题库水面记录中 A 属于分量 {vals[0]}，B 属于分量 {vals[1]}。只比较上下左右四邻域的可见水面。"
    return dict(label=label,gold=gold,selected=selected,ref=ref,need=pairs,expr=expr,c=c,note=note,
                a=a,source=source,image=image,picture=picture)

def plot(num,g,p):
    keys=[n['id'] for n in g['E']]
    plan=p.get('board_plan',{})
    gates=plan.get('gates') or []
    active=bool(gates and p.get('projection_audit'))
    tool=p.get('tool_result') or {}
    skip=p.get('route')=='attribute_only' and bool(p.get('projection_audit'))
    w=800;cell=625/len(keys); h=815
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h*max(1,len(gates))}" font-family="DejaVu Sans, sans-serif">']
    def text(x,y,t,size=21,color='#23415c'):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" fill="{color}">{escape(str(t))}</text>')
    for idx,gate in enumerate(gates or [{}]):
        parts.append(f'<g transform="translate(0 {idx*h})"><rect width="{w}" height="{h}" fill="#f7fafc"/>')
        rows=gate.get('rows',[]);cols=gate.get('columns',[])
        label=' + '.join(gate.get('layers',[])) if active else 'Node tool / no relation gate' if skip else 'No projected gate'
        text(400,36,num+'   /   '+label,25)
        text(400,68,('Subject rows   x   reference columns' if active else 'Mask points checked by tool' if 'components' in tool else 'Relation matrix not used'),18,'#516781')
        for i,k in enumerate(keys):
            title='water' if k=='r_water001' else k
            text(136+cell*(i+.5),111,title,min(22,cell*.36),'#00796c' if k in cols else '#596d84')
            text(78,128+cell*(i+.5)+6,title,min(22,cell*.45),'#00796c' if k in rows else '#596d84')
            for j,l in enumerate(keys):
                opened=active and k in rows and l in cols and i!=j
                fill='#becfdf' if i==j else '#128776' if opened else '#e5edf3'
                x=136+j*cell;y=128+i*cell
                parts.append(f'<rect x="{x}" y="{y}" width="{cell-3}" height="{cell-3}" rx="4" fill="{fill}"><title>{k} / {l}</title></rect>')
                if opened and cell>53 and 'dist_center_px' in gate['layers']:
                    d=next((e['value'] for e in p['TEXT_star']['V'] if e['relation']=='dist_center_px' and {e['source'],e['target']}=={k,l}),None)
                    text(x+cell/2-2,y+cell/2+5,f'{d:.1f}' if d is not None else '?',min(20,cell*.22),'white')
        caption=f"{len(rows)} rows x {len(cols)} columns  /  {gate.get('mode','')}" if active else 'No opened cells'
        if 'components' in tool:caption='4-connected component IDs in query order  /  '+' , '.join(map(str,tool['components']))
        if 'translated_center' in tool:caption='Original centers   /   before temporary translation'
        text(400,791,caption,20)
        parts.append('</g>')
    f=out/'views'/(num+'_board.svg');f.write_text(''.join(parts)+'</svg>');XML.parse(f)
    return str(f.relative_to(out))


def check(i,tm):
    line=rawlines[i];d=json.loads(line);q=qs[i];s=sel['samples'][i]
    assert q['sequence']==s['seq'] and q['query']==d['query'] and hashlib.sha256(line).hexdigest()==s['line_sha256']
    sid=d['sample_id'];no=s['number'];g=d['TEXT'];kind=q['answer_kind']
    assert g['schema_version']=='spatial_v2' and q['sample_id']==s['sample_id']==tm['sample_id']==sid
    r=reference(q,g)
    folder=out/tm['folder']
    a,p,steps=[read(folder/(key+'.json')) for key in ('answer','prepared','steps')]
    assert a['sample_id']==sid and a['status']==tm['status'] and a['condition']=='D_graph_board'
    assert a['answer_schema_version']=='spatial_answers_v2'
    audit=p.get('projection_audit') or {}
    plan=p.get('board_plan') or {}
    tool=p.get('tool_result') or {}
    ind=audit.get('retained_edge_indices',[])
    edges=[g['V'][j] for j in ind]
    if audit:
        assert ind==sorted(set(ind)) and p['TEXT_star']==dict(g,V=edges)
    stages=[]
    for step in steps:
        stage=step['stage']
        response=step.get('response') or {}
        reply=response.get('choices',[{}])[0].get('message',{}).get('content','')
        if step['model_called']:
            body=step['request']['messages'][-1]['content']
            if stage=='answer':
                head,md=body.split('\n\n',1)
                assert json.loads(head.split('\n定位提示 ')[0])==dict(query=q['query'],**{k:v for k,v in g.items() if k!='V'})
                if 'tool_call' in plan:assert json.loads(md)==dict(tool_call=plan['tool_call'],tool_result=p['tool_result'])
                else:assert md==(p['board_markdown'] or '仅使用节点属性。')
            else:
                arg=json.loads(body);assert arg['query']==q['query']
                if stage=='board_gating':assert arg['E']==g['E'] and arg['semantic_plan']==plan['semantic_plan']
        stages.append(dict(stage=stage,called=step['model_called'],reply=reply,decoder=response.get('answer_decoder',response.get('planning_decoder')),status=step['status'],requirements=step.get('requirements'),elapsed=step.get('elapsed_seconds',0),prompt=step.get('prompt_tokens'),tokens=response.get('usage',{}).get('completion_tokens',0)))
    assert math.isclose(sum(st['elapsed'] for st in stages if st['called']),tm['model_s'],abs_tol=.002)
    raw=a.get('raw_answer')
    if not isinstance(raw,dict):
        raw={}
        if stages[-1]['stage']=='answer':
            try:
                obj=json.loads(stages[-1]['reply'])
                if isinstance(obj,dict):raw=obj
            except (ValueError,TypeError):pass
    val=raw.get('answer');names={n['id']:n for n in g['E']}
    values=val if isinstance(val,list) and all(isinstance(k,str) and k in names for k in val) else []
    expected=sorted(r['selected'])
    accepted=a['status']=='answered'
    eq=sorted(values)==expected
    need=r['need'];distkeys={frozenset((e['source'],e['target'])) for e in edges if e['relation']=='dist_center_px'}
    missing=[pair for pair in need if frozenset(pair) not in distkeys]
    gated=bool(audit and plan.get('gates'))
    if kind=='bboxes':
        got=ids(values)+'，HBB '+enc([names[k]['bbox'] for k in values]) if values else '空集合' if val==[] else None
        matched=eq and sorted(names[k]['bbox'] for k in values)==sorted(r['gold']['bboxes'])
        bound=list((plan.get('bindings') or {}).values())
        scope=not missing and gated and sorted(bound)==sorted(r['ref'])
        extra='所需候选与参照中心距离保留 '+str(len(need)-len(missing))+'/'+str(len(need))+' 对。'
    elif kind=='count':
        size=len(set(values)) if isinstance(val,list) and len(values)==len(val) else val if type(val)==int else None
        got=(str(size)+' 个，'+ids(values)) if size is not None else None
        matched=size==r['gold']['count']
        scope=eq and tool.get('moved_id')==r['c']['moved'] and tool.get('translated_center')==r['c']['new_center'] and plan.get('tool_call',{}).get('radius_px')==r['expr']['threshold_px']
        extra='实际临时视图 '+str(tool.get('moved_id'))+' → '+enc(tool.get('translated_center'))+'。' if tool.get('moved_id') else '未取得平移工具结果。'
    else:
        got=enc(val) if type(val)==bool else None
        matched=val is r['gold']['value']
        expect={tuple(v):r['c']['component_at_point'][k] for k,v in r['c']['points_xy'].items()}
        found={tuple(p):v for p,v in zip(tool.get('points_xy',[]),tool.get('components',[]))}
        scope=found==expect and tool.get('connectivity')==4
        extra='工具返回的坐标与分量为 '+enc([[list(k),v] for k,v in found.items()])+'。' if found else '未取得四连通工具结果。'
    hint_ids=[]
    if steps[-1]['stage']=='answer' and plan.get('gates'):
        body=steps[-1]['request']['messages'][-1]['content']
        hints=json.loads(body.split('定位提示 ')[1].split('\n\n')[0])
        hint_ids=hints['target_candidates']
        assert hint_ids==list(dict.fromkeys(i for gate in plan["gates"] for i in gate["rows"]))
    req={a for a,b in need}
    visible={(a,b) for gate in plan.get('gates',[]) if 'dist_center_px' in gate['layers']
             for a in gate['rows'] for b in gate['columns'] if a!=b}
    missing=[pair for pair in need if pair not in visible or frozenset(pair) not in distkeys]
    scope=not missing and gated and bound==r['ref'] and req.issubset(hint_ids)
    redundant=len(visible-set(need))
    extra=f"必要中心距 {len(need)-len(missing)}/{len(need)} 对。答题提示覆盖 {len(req.intersection(hint_ids))}/{len(req)} 个必要候选。除自身外，矩阵有 {len(visible)} 个距离格，其中 {redundant} 个不在解题必需范围内。"
    last=steps[-1]
    content=stages[-1]['reply']
    response=last.get('response') or {}
    is_answer=last['stage']=='answer'
    decoder=response.get('answer_decoder')
    if is_answer:assert 'answer_schema' in last['request']['extra_body']
    try: wire=json.loads(content)
    except (TypeError,ValueError):wire={}
    ordered=(is_answer and isinstance(wire,dict) and list(wire)[:3]==['answer_type','reason','answer']
             and isinstance(wire.get('reason'),str) and bool(wire['reason'].strip()))
    if accepted:assert decoder=='xgrammar' and ordered and a['reason_before_answer'] and wire==raw
    full=accepted and matched and scope
    grammar=dict(ordered=ordered,decoder=decoder,fields=list(wire) if isinstance(wire,dict) else [],
                 finish=a.get('finish_reason'),candidate_count=len(req),hint_coverage=len(req.intersection(hint_ids)))
    detail=dict(visible=len(visible),redundant=redundant,grammar=grammar,number=no,tid=q['task_id'],kind=kind,group=titles[q['task_type']],time=tm,
                source_edges=len(g['V']),kept=len(ind) if audit else None,needed=len(need),missing=missing,raw=raw,
                stages=stages,got=got,matched=matched,accepted=accepted,scope=scope,full=full,
                board=plot(no,g,p),plan=plan,matrix=p.get('board_markdown'),tool=tool,feedback=a.get('feedback'),
                ref=r,extra=extra,query=q['query'],zh=q['query_zh'],status=a['status'])
    print(grammar['decoder'],grammar['ordered'],no,q['task_id'],a['status'],round(tm['elapsed_s'],1),str(got)[:80],full, '' if full else str(a.get('feedback'))[:150])
    if not gated:detail["extra"]="未生成投影矩阵，没有可供答题阶段读取的必要距离。"
    if no.endswith('reworded'):detail['group']='改写对照'
    original_pairs={frozenset((e['source'],e['target'])) for e in g['V'] if e['relation']=='dist_center_px'}
    assert all(frozenset(pair) in original_pairs for pair in need)
    return detail

def collect():
    runs=[];cases=[]
    for f in sorted(out.glob('run*_time.jsonl'),key=lambda x:int(x.name.split('_')[0][3:])):
        name=f.name.split('_')[0];meta=read(out/(name+'_launch.json'))
        assert all(sha(out/'run1_source'/k if (out/'run1_source'/k).exists() else repo/k)==h for k,h in meta['source_sha256'].items())
        assert sha(out/meta['input'])==meta['sha256']
        assert sha(out/'variant.jsonl')==meta['variant_sha256']
        if meta['input']!='variant.jsonl':
            assert (out/meta['input']).read_bytes()==b''.join(rawlines[len(cases):-1])
        events=lines(f);runs.append((name,events))
        for tm in events:
            if tm['event']=='finish':cases.append(check(len(cases),tm))
    dump(out/'review.json',cases)
    return runs,cases

runs,cases=collect()


def total(key,group):return sum(x[key] for x in group)
def sec(v):return f'{v:.3f}' if v is not None else '—'
def rate(k,g):return f'{total(k,g)}/{len(g)}（{total(k,g)/len(g):.1%}）'
def col(x):return str(x).replace('|','&#124;').replace('\n','<br>')
def pic(label,url):return f'<a href="{url}"><img src="{url}" alt="{label}" width="300"></a>'
def block(x):return '\n'+chr(96)*3+'json\n'+json.dumps(x,ensure_ascii=False,indent=2)+'\n'+chr(96)*3+'\n'
def writecsv(path,rows):
    if not rows:return
    with (out/path).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
errors=read(out/'errors.json') if (out/'errors.json').exists() else {}
stage_labels={'board_selection':'选板与定位计划','board_gating':'Gate 提案','answer':'提交答案'}
rows=[]
for case in cases:
    t=case['time']
    rows.append(dict(question_id=case['number'],task_id=case['tid'],sample_id=t['sample_id'],group=case['group'],
                     status=t['status'],end_to_end_s=round(t['elapsed_s'],6),model_s=round(t['model_s'],3),
                     **{k+'_s':t['stages'].get(k) for k in stage_labels},source_edges=case['source_edges'],
                     kept_edges=case['kept'],distance_cells=case['visible'],extra_cells=case['redundant'],matched=case['matched'],accepted=case['accepted'],scope_verified=case['scope'],
                     verified=case['full'],**case['grammar'],reference=case['ref']['label'],submitted=case['got'],folder=t['folder']))
writecsv('timings.csv',rows)
print('完成',len(cases),'通过',total('full',cases),'状态',dict(Counter(c['status'] for c in cases)))
if '--final' not in sys.argv:sys.exit(0)
assert len(cases)==5
assert {x['number'] for x in cases if not x['full']}==set(errors)
calls=[s for c in cases for s in c['stages'] if s['called']]
answered=sum(s['stage']=='answer' for s in calls)
elapsed=sum(x['time']['elapsed_s'] for x in cases)
planning=sum(s['stage']!='answer' for s in calls)
assert all(any(st['called'] for st in c['stages']) for c in cases)
originals=cases[:4]
v=cases[-1]
def coverage(cases):
    n=total('needed',cases)
    return str(n-sum(len(c['missing']) for c in cases))+'/'+str(n)
doc=['# DIOR Spatial Difficult · 默认保留候选的 Gate 复测','',
     f"**运行完成情况**　4 道原题与 1 道改写题分开运行，共 {len(calls)} 次真实模型调用。{answered} 题进入答题轮，{total('accepted',cases)} 题通过程序校验。",'',
     f"**证据复核结论**　原题必要距离覆盖 **{coverage(originals)}**，完整通过 **{rate('full',originals)}**。改写题必要距离覆盖 **{coverage([v])}**，完整通过 **{int(v['full'])}/1**。改写题与原题共用样本 ID，单独统计。",'',
     '**后续单题复测**　[调整 Gate 约束后单独复测 q0033](q0033_gate_constraint/report.md)，5 × 2 矩阵覆盖 10/10 对必要距离，模型提交 o001，通过复核。其余题未在这次补充修改后重跑。','',
     '四道原题都曾因提前对主体取极值而漏掉必要候选。此处按新输出计分，只检验所选度量题。未对其他板、其他问法或全题库作准确率推断。','',
     '## 候选与关系覆盖','',
     '| 题号 | 同类对象数 | 关闭的参照行 ID | 实际矩阵 | 必要距离 | 额外距离格 | 答题提示中的必要候选 | 模型提交 | 完整通过 |',
     '|---|---:|---|---|---:|---:|---:|---|---|']
for c in cases:
    plan=c['plan']
    candidates=plan.get('effective_resolution',plan.get('resolution',{})).get('target',{}).get('category',[])
    closed=ids([k for e in plan.get('exclusions',[]) for k in e['closed_rows']]) if plan.get('gates') else '—'
    shape='、'.join(str(len(g['rows']))+' × '+str(len(g['columns'])) for g in plan.get('gates',[])) or '—'
    doc.append(f"| [{c['number']}](#{c['number']}) | {len(candidates)} | {closed} | {shape} | {coverage([c])} | {c['redundant']} | {c['grammar']['hint_coverage']}/{c['grammar']['candidate_count']} | {enc(c['raw']['answer']) if 'answer' in c['raw'] else '未进入答题'} | {'是' if c['full'] else '否'} |")
doc+=['',f"**筛选开销**　4 道原题共展示 {total('visible',originals)} 个非自身距离格，其中 {total('redundant',originals)} 个在必要范围之外。按行列方向统计可见单元格，同一对对象反向展示另计。保留边数按原图关系下标去重。",'',
'**q0028**　Gate 原始输出的 close_rows 和 close_columns 都是 none，未要求精简任何一轴。6 架风机形成 6 × 6 矩阵，除自身外有 30 格。实际只需 4 架候选分别对两个参照测距，多显示 22 格。原始选板描述还把 25 像素写进了两条距离描述。Gate 未执行阈值过滤，答题阶段依据原题正确比较了两列之差。','',
'**q0019 对照**　固定图与样本 ID 相同，仅改写英文 query。原题和改写版分别来自独立调用。两次运行的参照顺序与实际矩阵'+('一致。' if originals[1]['matrix']==v['matrix'] and originals[1]['plan'].get('bindings')==v['plan'].get('bindings') else '有差异。')+'每个版本各测一次，不能单独估计措辞的稳定影响。','',
      '## 分类索引','',
     '| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |',
     '|---|---|---:|---:|---:|---:|']
titles['variant']=v['group']
summary=[]
for title in titles.values():
    group=[c for c in cases if c['group']==title]
    if not group:continue
    mean=sum(c['time']['elapsed_s'] for c in group)/len(group)
    links=' '.join(f"[{c['number']}](#{c['number']})" for c in group)
    doc+=[f"| {title} | {links} | {total('accepted',group)}/{len(group)} | {total('matched',group)}/{len(group)} | {rate('full',group)} | {mean:.3f} |"]
    summary.append(dict(group=title,total=len(group),accepted=total('accepted',group),matched=total('matched',group),verified=total('full',group),avg_seconds=round(mean,3)))
writecsv('groups.csv',summary)
doc+=['',f"逐题总耗时合计 {elapsed:.3f} 秒，平均 {elapsed/len(cases):.3f} 秒。计时从下游接收单题至该题写盘，含模型调用、工具和校验。加载、释放、报告复核另计。各阶段耗时仅统计该轮模型调用。详见[逐题 CSV](timings.csv)和[分组 CSV](groups.csv)。",'']
if errors:
    doc+=['### 未通过题目','']
    for err in dict.fromkeys(errors[c['number']]['kind'] for c in cases if not c['full']):
        missed=[c for c in cases if not c['full'] and errors[c['number']]['kind']==err]
        doc+=[f"- **{err} · {len(missed)} 题**　"+'、'.join(f"[{c['tid']}](#{c['number']})" for c in missed)]
    doc+=['']
doc+=['**读表说明**　以本轮正式 answer 中的对象 ID 及映射出的 HBB 计分。必要距离由独立的题库参考记录确定，逐个核对 HBB 中心距、实际矩阵行列和原始关系。完整通过要求命中目标、通过程序校验、参照顺序正确、矩阵和答题提示覆盖全部必要候选。横线表示该步没有记录。','',
'**看图说明**　点击可放大。左图为原图，中图为本轮 Board，行是主体，列是参照。绿色为开启的关系格，灰蓝为自身，浅灰为关闭。格内距离显示一位小数，推理使用原始精度。右图为题库证据图，仅供复核。','',
'<details>','<summary>运行配置与原始记录</summary>','',
'使用基于 a1ed8902 修改选板和 Gate 的 D_graph_board 下游，模型 Qwen4-35B-A3B，六张 A100，seed 42，温度 0，关闭思考。上下文上限 40,960，规划和 Gate 各 1,024，答题上限 2,048。未调用上游或回放旧响应。题库指定的 graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl 按原顺序抽取 4 行，字节不变。改写题仅更改 query，模型只接收当前阶段的题干、知识库、节点、定位计划与按需投影或工具结果。','',
f"采用 spatial_v2 和 spatial_answers_v2。逐项核对输入 SHA-256、源码哈希、各轮用户输入和投影中完整的节点、原始关系字典及元数据。规划轮中 {sum(s['decoder']=='xgrammar' for s in calls if s['stage']!='answer')}/{planning} 次使用 XGrammar。逐轮保留原始顺序及 requirements，缺省时标横线。",'',
'[题目与哈希](selection.json) · [固定图输入](inputs.jsonl) · [改写题](variant.jsonl) · [下游改动](downstream.patch) · [设备配置](profile.yaml) · [计时脚本](timed_downstream.py) · [复核脚本](review_run.py) · [复核明细](review.json)','']
for name,events in runs:
    n=sum(e['event']=='finish' for e in events)
    runtime=out/name/'runtime/runtime.json'
    load=read(runtime).get('load_seconds') if runtime.exists() else None
    info=f'后端加载 {sec(load)} 秒' if load is not None else '未完成模型加载'
    paths=[('时间记录',name+'_time.jsonl'),('日志',name+'.log'),('源码哈希',name+'_launch.json'),('设备',name+'/runtime/runtime.json'),('原题汇总',name+'/originals/summary.json'),('原题提交',name+'/originals/answers.jsonl'),('改写题汇总',name+'/variant/summary.json'),('改写题提交',name+'/variant/answers.jsonl')]
    doc+=[f'**{name}**　{info}，完成 {n} 题。'+' · '.join(f'[{t}]({f})' for t,f in paths if (out/f).is_file()),'']
doc+=['</details>','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for c in cases:
    t=c['time'];no=c['number']
    doc+=[f"| [{no} · {c['tid']}](#{no}) | "+' | '.join(sec(t['stages'].get(s)) for s in stage_labels)+f" | {sec(t['elapsed_s'])} | {c['source_edges']} → {c['kept'] if c['kept'] is not None else '—'} | {c['status']} | {'命中' if c['matched'] else '未命中'} | {errors[no]['kind'] if no in errors else '通过'} |"]


for c in cases:
    no=c['number'];r=c['ref'];f=c['time']['folder'];plan=c['plan'];raw=c['raw']
    doc+=['',f'<a id="{no}"></a>','',f"## {no} · {c['tid']} · {c['group']}",'',
          ('**改写题**　' if no.endswith('reworded') else '**原题**　')+escape(c['query']),'','**中文译文**　'+escape(c['zh']),'',
          '| 原图 | 实际 Board | 题库证据图 |','|---|---|---|',
          '| '+' | '.join(pic(t,u) for t,u in [('原图',r['image']),('Board',c['board']),('题库证据图',r['picture'])])+' |','',
          f"- **[参考答案]({r['a']})**　{r['label']}",
          f"- **[模型提交]({f}/steps.json)**　"+(enc(raw['answer']) if 'answer' in raw else '未提交可解析的答案字段'),
          f"- **[实际结果]({f}/answer.json)**　{c['status']}。{c['got'] or '未得到可比较的答案'}。{'完整通过' if c['full'] else '未通过'}。",'']
    if no in errors:doc+=['**错误原因概述**　'+errors[no]['note'],'']
    if no=='q0033':doc+=['[后续单题复测](q0033_gate_constraint/report.md)已通过。这里保留首次失败记录。','']
    doc+=[f"**报告复核**　{r['note']}{c['extra']} [参考计算记录]({r['source']})",'']
    fields=' → '.join(c['grammar']['fields']) or '无完整 JSON'
    doc+=['**答题解码**　'+str(c['grammar']['decoder'])+'。原始字段顺序为 '+fields+'。','']
    if not plan.get('gates') and plan.get('resolution',{}).get('bindings'):
        doc+=['**Gate 前参照定位**　'+enc(plan['resolution']['bindings']),'']
    if plan.get('bindings'):
        doc+=['**实际参照绑定**　'+enc(plan['bindings']),'']
    if plan.get('exclusions'):
        doc+=['**关闭记录**　'+enc(plan['exclusions']),'']
    doc+=['| 轮次 | 动作 | requirements | 生成约束 | 输入 / 输出 token | 秒 | 状态 |','|---|---|---|---|---:|---:|---|']
    for j,s in enumerate(c['stages'],1):
        req=col(enc(s['requirements'])) if s['requirements'] is not None else '—'
        doc+=[f"| [第 {j} 轮]({f}/steps.json) | {stage_labels.get(s['stage'],s['stage'])} | {req} | {s['decoder'] or '—'} | {s['prompt']} / {s['tokens']} | {sec(s['elapsed'])} | {col(s['status'])} |"]
    if c['matrix'] or c['tool']:
        doc+=['','<details><summary>投影矩阵与工具结果</summary>','',c['matrix'] or '无成对关系矩阵。','']
        if c['tool']:doc+=[block(c['tool'])]
        doc+=['</details>','']
    doc+=['','<details><summary>模型原文、规划与校验记录</summary>','',
          f"[请求与响应]({f}/steps.json) · [定位与投影]({f}/prepared.json) · [实际答案]({f}/answer.json) · [配置]({f}/config.json)",'']
    for st in c['stages']:
        if st['reply']:doc+=['**'+stage_labels.get(st['stage'],st['stage'])+'**','', '<pre>'+escape(str(st['reply']))+'</pre>','']
    if c['feedback']:doc+=[block(c['feedback'])]
    doc+=['</details>','']
md='\n'.join(doc)
links=re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"',md)
for a,b in links:
    path=a or b
    if path.startswith('#'):assert f'id="{path[1:]}"' in md,path
    else:assert (out/path).is_file(),path
assert md.count('**错误原因概述**')==len(errors)
assert not list(out.rglob('*.html'))
(out/'report.md').write_text(md)
print(len(links),'links checked',len(calls),'calls',elapsed,'seconds')

