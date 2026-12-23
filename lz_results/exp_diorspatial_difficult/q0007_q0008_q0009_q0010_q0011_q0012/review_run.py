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
source_lines=src.read_bytes().splitlines(keepends=True)
assert rawlines==[source_lines[s['seq']-1] for s in sel['samples']]
qs=[qs[s['seq']-1] for s in sel['samples']]
assert len(qs)==len(rawlines)==6
titles={'counterfactual_translation':'平移后计数'}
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
    assert kind=="count"
    if kind=='count':
        k=c['moved'];assert centers[k]==c['old_center']
        centers[k]=[a+b for a,b in zip(centers[k],expr['delta_xy'])]
        assert centers[k]==c['new_center']
        pairs=list(combinations([i for i,n in ns.items() if n['category']==ns[k]['category']],2))
        matches=[(i,j) for i,j in pairs if dist(i,j)<=expr['threshold_px']]
        assert sorted({i for pair in matches for i in pair})==sorted(selected) and len(selected)==gold['count']
        label=str(gold['count'])+' 个，'+ids(selected)
        note=f"{k} 的中心由 {enc(c['old_center'])} 移至 {enc(c['new_center'])}。符合阈值的配对为 "+'、'.join(f'{i} 与 {j}（{dist(i,j):.2f} px）' for i,j in matches)+'。'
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
                incident=opened and tool.get('moved_id') in (k,l)
                fill='#2657ad' if incident else '#becfdf' if i==j else '#128776' if opened else '#e5edf3'
                x=136+j*cell;y=128+i*cell
                parts.append(f'<rect x="{x}" y="{y}" width="{cell-3}" height="{cell-3}" rx="4" fill="{fill}"><title>{k} / {l}</title></rect>')
                if opened and cell>53 and 'dist_center_px' in gate['layers']:
                    d=next((e['value'] for e in p['TEXT_star']['V'] if e['relation']=='dist_center_px' and {e['source'],e['target']}=={k,l}),None)
                    if incident:
                        other=l if k==tool['moved_id'] else k
                        text(x+cell/2-2,y+cell/2-11,f'was {d:.1f}',min(16,cell*.16),'#d4e6ff')
                        d=tool['updated_distances_from_moved_px'][other]
                    text(x+cell/2-2,y+cell/2+(15 if incident else 5),f'{d:.1f}' if d is not None else '?',min(20,cell*.22),'white')
        caption=f"{len(rows)} rows x {len(cols)} columns  /  {gate.get('mode','')}" if active else 'No opened cells'
        if 'components' in tool:caption='4-connected component IDs in query order  /  '+' , '.join(map(str,tool['components']))
        if 'translated_center' in tool:caption=tool['moved_id']+' translated   /   Blue: updated   /   Green: reused'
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
        stages.append(dict(stage=stage,called=step['model_called'],reply=reply,decoder=response.get('planning_decoder') or response.get('answer_decoder'),status=step['status'],requirements=step.get('requirements'),elapsed=step.get('elapsed_seconds',0),prompt=step.get('prompt_tokens'),tokens=response.get('usage',{}).get('completion_tokens',0)))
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
    size=len(set(values)) if isinstance(val,list) and len(values)==len(val) else None
    got=(str(size)+' 个，'+ids(values)) if size is not None else None
    matched=size==r['gold']['count']
    intent=plan.get('edit_intent',{})
    call=plan.get('tool_call',{})
    moved=tool.get('moved_id')
    move_ok=bool(moved and moved==r['c']['moved']==call.get('object_id'))
    shift_ok=move_ok and tool.get('translated_center')==r['c']['new_center'] and tool.get('original_center')==r['c']['old_center']
    radius_ok=intent.get('radius_px')==r['expr']['threshold_px']==tool.get('radius_px')
    geometry_ok=False
    if moved:
        assert len(steps)==3 and json.loads(stages[0]['reply'])==intent and 'selector' not in intent
        payload=json.loads(steps[1]['request']['messages'][-1]['content'])
        gate_response=json.loads(stages[1]['reply'])
        assert gate_response['tool_call']==call and call['object_id']==moved
        assert set(call)=={'tool','operation','object_id','delta_x','delta_y'} and call['operation']=='translate'
        assert gate_response['edit_reason']==plan['edit_reason']
        assert payload['edit_intent']==intent and moved in payload['candidate_centers']
        domain={i for pair in need for i in pair}
        pts={i:names[i]['center'] for i in domain}
        assert payload['candidate_centers']==pts
        assert gated and len(plan['gates'])==1 and set(plan['gates'][0]['rows'])==domain==set(plan['gates'][0]['columns'])
        assert tool['original_center']==pts[moved]
        pts[moved]=[v+call[k] for v,k in zip(pts[moved],('delta_x','delta_y'))]
        assert pts[moved]==tool['translated_center']
        nearest={i:min(math.dist(pts[i],pts[j]) for j in domain-{i}) for i in domain}
        updated=tool['updated_distances_from_moved_px']
        assert set(updated)==domain-{moved}
        assert all(math.isclose(d,math.dist(pts[moved],pts[j]),abs_tol=1e-6) for j,d in updated.items())
        geometry_ok=all(math.isclose(d,tool['nearest_dist_center_px'][i],abs_tol=1e-6) for i,d in nearest.items())
        assert geometry_ok
    scope=bool(eq and shift_ok and geometry_ok and radius_ok and gated and not missing)
    extra='模型选定 '+str(moved)+'，临时中心为 '+enc(tool.get('translated_center'))+'。' if moved else '未取得平移工具结果。'
    full=accepted and matched and scope
    detail=dict(move_ok=move_ok,shift_ok=shift_ok,geometry_ok=geometry_ok,radius_ok=radius_ok,number=no,tid=q['task_id'],kind=kind,group=titles[q['task_type']],time=tm,
                source_edges=len(g['V']),kept=len(ind) if audit else None,needed=len(need),missing=missing,raw=raw,
                stages=stages,got=got,matched=matched,accepted=accepted,scope=scope,full=full,
                board=plot(no,g,p),plan=plan,matrix=p.get('board_markdown'),tool=tool,feedback=a.get('feedback'),
                ref=r,extra=extra,query=q['query'],zh=q['query_zh'],status=a['status'])
    print(no,q['task_id'],a['status'],round(tm['elapsed_s'],1),str(got)[:80],full, '' if full else str(a.get('feedback'))[:150])
    return detail

def collect():
    runs=[];cases=[]
    for f in sorted(out.glob('run*_time.jsonl'),key=lambda x:int(x.name.split('_')[0][3:])):
        name=f.name.split('_')[0];meta=read(out/(name+'_launch.json'))
        assert all(sha(out/"source"/k if (out/"source"/k).exists() else repo/k)==h for k,h in meta['source_sha256'].items())
        assert sha(out/meta['input'])==meta['sha256']
        assert (out/meta['input']).read_bytes()==b''.join(rawlines[len(cases):])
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
stage_labels={'board_selection':'选板与定位计划','board_gating':'选定 ID、调用 edit 和制定 Gate','answer':'提交答案'}
rows=[]
for case in cases:
    t=case['time']
    rows.append(dict(question_id=case['number'],task_id=case['tid'],sample_id=t['sample_id'],group=case['group'],
                     status=t['status'],end_to_end_s=round(t['elapsed_s'],6),model_s=round(t['model_s'],3),
                     **{k+'_s':t['stages'].get(k) for k in stage_labels},source_edges=case['source_edges'],
                     kept_edges=case['kept'],matched=case['matched'],accepted=case['accepted'],scope_verified=case['scope'],
                     moved_id=case['tool'].get('moved_id'),expected_id=case['ref']['c']['moved'],move_ok=case['move_ok'],
                     shift_ok=case['shift_ok'],geometry_ok=case['geometry_ok'],radius_ok=case['radius_ok'],verified=case['full'],reference=case['ref']['label'],submitted=case['got'],folder=t['folder']))
writecsv('timings.csv',rows)
print('完成',len(cases),'通过',total('full',cases),'状态',dict(Counter(c['status'] for c in cases)))
if '--final' not in sys.argv:sys.exit(0)
assert len(cases)==6
assert {x['number'] for x in cases if not x['full']}==set(errors)
calls=[s for c in cases for s in c['stages'] if s['called']]
answered=sum(s['stage']=='answer' for s in calls)
elapsed=sum(x['time']['elapsed_s'] for x in cases)
planning=sum(s['stage']!='answer' for s in calls)
assert all(any(st['called'] for st in c['stages']) for c in cases)
prior={r['question_id']:r for r in csv.DictReader((out/'baseline.csv').open(encoding='utf-8-sig'))}
doc=['# DIOR Spatial Difficult 1220 · C2 按 ID 平移复测','',
     f"**运行完成情况**　6/6 题完成，共 {len(calls)} 次真实模型调用。{answered} 题进入答题轮，{total('accepted',cases)} 题通过程序校验。",'',
     f"**证据复核结论**　对象 ID 正确 {total('move_ok',cases)}/6，移动对象与新中心均正确 {total('shift_ok',cases)}/6，计数命中 {total('matched',cases)}/6，完整通过 **{rate('full',cases)}**。原题库参考标注仍待人工审核。",'',
     '**文字说明的局限**　q0007、q0009、q0010、q0011、q0012 的自由文本中有个别定位描述或距离与记录不符，见逐题说明。通过率按实际 ID、工具计算、结构化答案与证据校验统计，不代表文字解释逐句正确。','',
     '## 平移后计数 · 逐题对照','',
     '上次汇总通过 4/6，包含不同下游版本，仅作历史对照。本轮采用同一版工作区代码重新推理。详见[上次汇总的六条记录](baseline.csv)。','',
     '| 题号 | 原题位置条件 | 模型选定 | 参考 ID | 原中心 → 临时中心 | 参考数量 | 模型提交数量 | 上次 | 本轮 |','|---|---|---|---|---|---:|---:|---|---|']
for c in cases:
    no=c['number'];a=c['tool'];ref=c['ref'];before=prior[no]
    assert c['time']['sample_id']==before['sample_id']
    loc=c['query'].split('storage tank')[0].replace('Move only the ','').strip()
    doc.append(f"| [{no} · {c['tid']}](#{no}) | {loc} | {a.get('moved_id','—')} | {ref['c']['moved']} | {enc(a.get('original_center'))} → {enc(a.get('translated_center'))} | {ref['gold']['count']} | {(c['got'] or '—').split(' ')[0]} | {'通过' if before['verified']=='True' else '未通过'} | {'通过' if c['full'] else '未通过'} |")
doc+=['',f"逐题合计 {elapsed:.3f} 秒，平均 {elapsed/len(cases):.3f} 秒。含推理、工具、校验及单题写盘，不含模型加载和释放。详见[耗时和复核 CSV](timings.csv)。",'',
'**读表说明**　第一轮只保留对象描述和计数半径。第二轮由模型看完候选中心后提交对象 ID、位移和 Gate。第三轮提交合格对象集合。按去重数量统计计数命中。完整通过还要求程序接受，正确移动指定对象，保持整组 Gate，移动后的中心、半径、全部最近邻距离和合格成员集合均符合参考计算。逐轮表按实际响应顺序展示，缺少 requirements 时标横线。','',
'**看图说明**　点击图片放大。左侧原图，中间为实际 Gate 上按工具结果整理的临时距离矩阵，右侧为题库参考图。蓝格显示涉及移动对象的更新距离，小字标出原值。绿格沿用原图中心距。灰格为自身。单位为像素，复核使用未舍入值。原始投影和临时工具结果分开展示。','',
'<details>','<summary>运行配置与原始记录</summary>','',
'基于 a1ed8902 及工作区现有改动，使用 D_graph_board 下游、Qwen4-35B-A3B、六张 A100。温度 0，seed 42，关闭思考，上下文上限 40,960，规划和 Gate 各 1,024，最终答题 2,048。固定图取自原题库的 graphs/annotation_hbb_obb_geometry_v4/inputs.jsonl，保持原题与原图字节一致。未运行上游或回放旧响应。','',
f"沿用 spatial_v2 和 spatial_answers_v2。逐项检查源码和输入哈希、模型选定的 ID、原始关系字典、节点、元数据与实际工具结果。规划 {sum(s['decoder']=='xgrammar' and s['stage']!='answer' for s in calls)}/{planning} 次、答题 {sum(s['decoder']=='xgrammar' and s['stage']=='answer' for s in calls)}/{answered} 次使用 XGrammar。",'',
'[题目与哈希](selection.json) · [输入](inputs.jsonl) · [配置](profile.yaml) · [计时脚本](timed_downstream.py) · [执行版本差异](downstream.patch) · [复核脚本](review_run.py) · [复核明细](review.json)','']
doc+=['**中断与续跑**　run1 完成前两题后在 q0009 生成期间退出，退出码 143，具体原因未确认。该次 q0009 目录为空。run2 使用相同代码与配置，从[余下四题](inputs2.jsonl)继续。表中时间、调用次数与评分只计有完整记录的运行，未计加载和中断开销。','']
for name,events in runs:
    n=sum(e['event']=='finish' for e in events)
    runtime=out/name/'runtime/runtime.json'
    load=read(runtime).get('load_seconds') if runtime.exists() else None
    info=f'后端加载 {sec(load)} 秒' if load is not None else '未完成模型加载'
    paths=[('时间记录',name+'_time.jsonl'),('日志',name+'.log'),('源码哈希',name+'_launch.json'),('设备',name+'/runtime/runtime.json'),('汇总',name+'/summary.json'),('提交记录',name+'/answers.jsonl'),('汇总',name+'/sample/summary.json'),('提交记录',name+'/sample/answers.jsonl')]
    doc+=[f'**{name}**　{info}，完成 {n} 题。'+' · '.join(f'[{t}]({f})' for t,f in paths if (out/f).is_file()),'']
doc+=['</details>','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for c in cases:
    t=c['time'];no=c['number']
    doc+=[f"| [{no} · {c['tid']}](#{no}) | "+' | '.join(sec(t['stages'].get(s)) for s in stage_labels)+f" | {sec(t['elapsed_s'])} | {c['source_edges']} → {c['kept'] if c['kept'] is not None else '—'} | {c['status']} | {'命中' if c['matched'] else '未命中'} | {errors[no]['kind'] if no in errors else '通过'} |"]


for c in cases:
    no=c['number'];r=c['ref'];f=c['time']['folder'];plan=c['plan'];raw=c['raw']
    doc+=['',f'<a id="{no}"></a>','',f"## {no} · {c['tid']} · {c['group']}",'',
          '**原题**　'+escape(c['query']),'','**中文译文**　'+escape(c['zh']),'',
          '| 原图 | 实际 Board | 题库证据图 |','|---|---|---|',
          '| '+' | '.join(pic(t,u) for t,u in [('原图',r['image']),('Board',c['board']),('题库证据图',r['picture'])])+' |','',
          f"- **[参考答案]({r['a']})**　{r['label']}",
          f"- **[模型提交]({f}/steps.json)**　"+(enc(raw['answer']) if 'answer' in raw else '未提交可解析的答案字段'),
          f"- **[实际结果]({f}/answer.json)**　{c['status']}。{c['got'] or '未得到可比较的答案'}。{'完整通过' if c['full'] else '未通过'}。",'']
    if no in errors:doc+=['**错误原因概述**　'+errors[no]['note'],'']
    doc+=[f"**报告复核**　{r['note']}{c['extra']} [参考计算记录]({r['source']})",'']
    if no=='q0007':
        doc+=['**说明文字复核**　模型选择和移动的 ID 均正确，但选择理由中的“x 最小且 y 最小”不成立。o004 更靠左，o002 更靠上。o001 是上排靠左的对象。答题说明还把 o002 与 o004 的距离写为 427.00 px，原始边为 599.10 px，427.00 px 对应 o003 与 o004。两者都大于 300 px，未影响最近邻判定及本题计数。','']
    if no=='q0009':
        doc+=['**说明文字复核**　模型称 o004 最近的是 o005（403.04 px）。实际最近的是 o002（393.21 px），工具返回值正确。两者均超过 325 px。','']
    if no=='q0010':
        doc+=['**说明文字复核**　模型补述的 o002 与 o005、o003 与 o005 两段距离不准确，原图实测分别为 326.81、344.22 px，均超过 225 px。实际达标的是 o002 与 o003、o005 与 o006，提交集合与工具结果一致。','']
    if no=='q0011':
        doc+=['**说明文字复核**　模型将 o002 至 o003、o004 的距离写作 103.5、217.5 px，实际为 110.78、220.79 px。两对均在 225 px 内，成员集合正确。','']
    if no=='q0012':
        doc+=['**说明文字复核**　模型将 o006 与 o007 的距离估为 76.3 px，原始边为 74.84 px。该偏差不改变 200 px 半径判定。','']
    if plan.get('edit_reason'):
        doc+=['**模型选定对象的依据**　'+escape(plan['edit_reason']),'',block(plan['tool_call'])]
    if c['tool']:
        radius=c['tool']['radius_px']
        doc+=['| 对象 | 平移后最近邻距离（px） | 满足半径 '+str(radius)+' px |','|---|---:|---|']
        for k,d in c['tool']['nearest_dist_center_px'].items():
            doc.append(f"| {k} | {d:.3f} | {'是' if d<=radius else '否'} |")
        doc+=['']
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

