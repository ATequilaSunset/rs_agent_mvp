import json
from pathlib import Path
BASE=Path(__file__).resolve().parent
RUN=BASE/'run_002'
report=RUN/'report.json'
if report.exists():
    a=json.loads(report.read_text())
    print('completed_case_records',json.dumps([{k:r.get(k) for k in ('sample_id','status','objects','failure')} for r in a['cases']],ensure_ascii=False))
active=[]
for p in sorted((RUN/'samples').glob('*')):
    up=p/'upstream'
    if (up/'status.json').exists():continue
    rounds=sorted(up.glob('round_*'))
    if not rounds:continue
    r=rounds[-1];generations=[]
    for q in sorted(r.rglob('request.json')):
        a=json.loads(q.read_text())
        if 'purpose' not in a:continue
        row={'purpose':a['purpose'],'budget':a['max_new_tokens']}
        for name in ('progress.json','response.json','error.json'):
            f=q.with_name(name)
            if f.exists():
                x=json.loads(f.read_text())
                row.update({k:x[k] for k in ('generated_tokens','elapsed_seconds','complete','error') if k in x})
        generations.append(row)
    active.append({'sample_id':p.name,'round':r.name,'generations':generations})
print('active',json.dumps(active,ensure_ascii=False))
runtime=RUN/'runtime/runtime.json'
if runtime.exists():
    a=json.loads(runtime.read_text());print('model_load_seconds',a.get('load_seconds','loading'))
