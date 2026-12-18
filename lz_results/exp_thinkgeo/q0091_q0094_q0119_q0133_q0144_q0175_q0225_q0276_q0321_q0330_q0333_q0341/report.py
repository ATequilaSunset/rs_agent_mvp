"""Build the human review with only the selected batch's measured outputs."""
from pathlib import Path
import json, hashlib, re, collections, os
base=Path(__file__).resolve().parent
os.chdir(base)
def read(p): return json.loads(Path(p).read_text())
def write(p,data): Path(p).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sel=read('selection.json')
db=read(sel['dataset'])
assert sha(sel['dataset'])==sel['dataset_sha256']
ids=sel['selected']
assert len(ids)==12 and not set(ids)&set(sel['excluded'])
data={r['sample_id'][-5:]:r for r in map(json.loads,Path('inputs/inputs.jsonl').read_text().splitlines())}
meta=read('questions.json')
app=[dict(**read('execution.json'),returncode=143,interrupted='q0225 during round 3; retained for audit only',last_gpu_sample=json.loads(Path('gpu_monitor.jsonl').read_text().splitlines()[-1])['at']),dict(**read('resume_execution.json'),interrupted='session interrupted before completion of q0225, no finalized cases',last_gpu_sample=json.loads(Path('resume_gpu_monitor.jsonl').read_text().splitlines()[-1])['at']),read('continue_execution.json')]
runs=[Path('run_001'),Path('run_003')]
report={'cases':[]}
validation={}
origins={}
for run in runs:
    part=read(run/'report.json')
    assert read(run/'downstream_integrity.json')['passed'] and not part['downstream_called']
    v=read(run/'validation.json')
    assert v['cases']==len(part['cases']) and v['passed']
    validation[str(run)]=v
    assert all(sha(base.parents[2]/k)==v for k,v in read(run/'source_sha256.json').items())
    for c in part['cases']:origins[c['sample_id']]=run
    report['cases'].extend(part['cases'])
assert [s['sample_id'][-5:] for s in report['cases']]==ids
assert all(read(r/'config.json')==read(runs[0]/'config.json') for r in runs)
rv=read('review.json')
assert set(rv)==set(ids)
cases=[]
for s in report['cases']:
    k=s['sample_id'][-5:]
    d=data[k]
    folder=origins[s['sample_id']]/'samples'/s['sample_id']
    u=folder/'upstream'
    assert s['counters']['backend_generation_requests']>0 and not s['downstream_called']
    rounds=read(u/'trace.json')['rounds']
    ext=read(u/('extraction_results.json' if s['transition_passed'] else 'extraction_results.partial.json'))
    assert ext['image']['sha256']==sel['images'][d['image']]==sha('inputs/'+d['image'])
    assert d['question']==read(u/'request.json')['question']
    if s['transition_passed']:
        g=read(folder/'transition/graph.json')
        assert g['schema_version']=='spatial_v2' and len(g['E'])==len(ext['objects'])
    else:assert not (folder/'transition').exists()
    names=[]
    for r in rounds:
        dec=r.get('decision',{})
        act=dec.get('name') or dec.get('action') or '无有效决策'
        if act=='perceive':act+='（'+{'detect':'定位','attributes':'属性识别','refine_vehicles':'车辆细分'}.get(dec['arguments'].get('mode'),'视觉取证')+'）'
        names.append(act)
    gt=db[str(int(k[1:]))]
    assert gt['dialogs'][0]['content'].strip()==d['question']
    case=dict(id=k,folder=str(folder),question=d['question'],zh=meta[k][1],reference=meta[k][2],gt_answer=gt['gt_answer'],evaluation=gt['evaluation'],actions=names,objects=dict(collections.Counter(o['category'] for o in ext['objects'])),transition=s['transition_passed'],generation_requests=s['counters']['backend_generation_requests'],elapsed_seconds=s['elapsed_seconds'],**rv[k])
    assert case['transition']==(case['verdict']!='未构图')
    cases.append(case)
n=sum(c['transition'] for c in cases)
records=[line for r in runs for line in (r/'graph.jsonl').read_text().splitlines() if line.strip()]
assert len(records)==n
Path('graph.jsonl').write_text(''.join(line+'\n' for line in records))
peaks=collections.Counter()
logs=[json.loads(line) for name in ['gpu_monitor.jsonl','resume_gpu_monitor.jsonl','continue_gpu_monitor.jsonl'] for line in Path(name).read_text().splitlines()]
for log in logs:
    snap=collections.Counter()
    for proc in log.get('usage',[]):snap[proc['gpu']]+=proc['MiB']
    peaks|=snap
runtime=read(run/'runtime/runtime.json')
devices=list(map(int,runtime['physical_gpus'].split(',')))
assert len(devices)==6 and set(devices)==set(peaks) and 0 not in peaks
gpu=[dict(physical_gpu=i,weights_GiB=round(weight,2),sampled_peak_GiB=round(peaks[i]/1024,2)) for i,weight in zip(devices,runtime['planned_placement']['weight_gib'])]
write('gpu_summary.json',dict(devices=gpu,samples=len(logs),sampling_errors=sum('error' in x for x in logs)))
counts=collections.Counter(c['verdict'] for c in cases)
write('summary.json',dict(sample_count=len(cases),graphs=n,review_counts=dict(counts),downstream_calls=0,model_requests=sum(c['generation_requests'] for c in cases),execution=app,validation=validation,gpu=gpu,cases=cases))
groups=['未构图','不相符','证据不足','判据矛盾','条件相符','相符']
assert counts.keys()<=set(groups)
ordered=[c for v in groups for c in cases if c['verdict']==v]
mask=any(r.exists() for r in Path('.').glob('run_*/samples/**/masks/*.npz'))
intro=['# ThinkGeo 上游复盘｜剩余 12 题',f'**{n}/12 题成功构图。** 本轮只运行上游，未进入下游。以下计数、距离和方向均按本轮证据复核，不代表端到端答题准确率。']
toc=[]
for v in groups:
    if not counts[v]:continue
    entries=[f"[{c['id']} {c['short']}](#{c['id']})" for c in ordered if c['verdict']==v]
    toc.append(f"- **{v}（{len(entries)}）**　"+' · '.join(entries))
intro.append('\n'.join(toc))
intro.append('**读表说明**　`requirements` 列按原始顺序列出规划器每轮声明的「类别 → 所需属性」。加粗表示相较上一轮新增的属性。点击列名可查看该题的原始决策记录。')
def format_requirements(reqs, previous):
    prior = {item['category']: item['attributes'] for item in previous or []}
    lines = []
    for item in reqs:
        category = item['category']
        attrs = []
        for attr in item['attributes']:
            new = previous is not None and attr not in prior.get(category, [])
            attrs.append(f'**`{attr}`**' if new else f'`{attr}`')
        lines.append(f'`{category}` → '+(', '.join(attrs) or '`[]`'))
    return '<br>'.join(lines) or '`[]`'
intro.append('**看图说明**　每题依次展示原图与动作结果，点击可放大。框号 01 对应对象 `o001`。多轮题可点轮次查看单轮结果。HBB 是水平框，OBB 是旋转框。虚线标示长轴，角度从图像向右的水平轴顺时针量起，范围为 0° 至 180°（不含 180°），不能单独确定头尾。'+('' if mask else '本轮未产生分割掩码。'))
def image(file,alt,width):
    assert Path(file).is_file()
    return f'<a href="{file}"><img src="{file}" alt="{alt}" width="{width}%"></a>'
intro.append('前 6 题取自 run_001，后 6 题取自同配置的 run_003。q0225 前两次运行中断（首次退出码 143，原因未确认，第二次会话中断），只计完整重跑结果。两批均通过项目校验。')
for c in ordered:
    k=c['id']
    d=data[k]
    wide=d['image_size']['width']/d['image_size']['height']>1.7
    intro.extend(['## '+k,'**原题**　'+c['question'],'**中文**　'+c['zh']])
    intro.append(image('inputs/'+d['image'],k+' 原图',78 if wide else 33)+('\n\n' if wide else ' ')+image('action_views/'+k+'.png',k+' '+meta[k][0]+'的动作结果',100 if wide else 65))
    def link(j):
        name=f'第 {j} 轮'
        f=f'action_views/{k}_r{j}.png'
        return f'[{name}]({f})' if Path(f).is_file() else name
    intro.append(f"- **参考答案**　{c['reference']}\n- **实际结果（{c['verdict']}）**　"+c['result']+('未进入下游。' if c['verdict']!='相符' else ''))
    if c.get('cause'):intro.extend(['**错误原因概述**',c['cause']])
    if c['verdict']!='相符':assert c.get('cause') and c.get('steps')
    steps=c.get('steps')
    if k=='q0091':
        steps=['检出网球场 05、06，检测词表不含斑马线。',
               '补检到北侧斑马线 14 和南侧斑马线 15。',
               '确认两类目标都有检测框，结束取证并构图。']
    trace=Path(c['folder'])/'upstream/trace.json'
    rounds=read(trace)['rounds']
    assert len(steps)==len(c['actions'])==len(rounds),k
    table=[f'| 轮次 | 执行动作 | [requirements]({trace}) | 本轮结果 |','|---|---|---|---|']
    previous=None
    for j,(r,act,obs) in enumerate(zip(rounds,c['actions'],steps),1):
        assert r['round']==j
        reqs=r['decision']['requirements']
        a,sep,b=act.partition('（')
        table.append(f'| {link(j)} | `{a}`{sep}{b} | {format_requirements(reqs,previous)} | {obs} |')
        previous=reqs
    intro.append('\n'.join(table))
result='\n\n'.join(intro)+'\n'
assert result.count('<img ')==24
assert not [f for f in Path('action_views').glob('*.png') if str(f) not in result]
Path('report.md').write_text(result)
print(n,counts,gpu)
