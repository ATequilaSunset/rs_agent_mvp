"""Refresh the active index with q0022 and retain archived results."""
import csv, json, re, hashlib
from pathlib import Path
out=Path(__file__).resolve().parent
base=out.parent
prior=base/'q0007_q0008_q0009_q0010_q0011_q0012'
dest=out/'combined'
dest.mkdir(exist_ok=True)
target=base/'report.md'
archive=base/'report_before_remove_q0023.md'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='5eaaf7763c0a410ab072f5802deb46086a4a8388b7ec1fa5250af00f33114582'
old=archive.read_text()
def read(p): return json.loads(p.read_bytes())
def times(folder):
    with (folder/'timings.csv').open(encoding='utf-8-sig') as f:
        return {r['question_id']:r for r in csv.DictReader(f)}
def save(name, rows):
    with (dest/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def blocks(md):
    parts=re.split(r'(?=^<a id="q\d+"></a>)',md,flags=re.M)
    return {re.match(r'<a id="([^"]+)">',p)[1]:p for p in parts[1:]}
def relative(text):
    return re.sub(r'(\]\(|(?:href|src)=")(?!#)',lambda m:m[0]+out.name+'/',text)
def sec(x):return f"{float(x):.3f}" if x else '—'
def duration(rows):return sum(float(c['end_to_end_s']) for c in rows)
def count(rows,key='verified'):return sum(c[key]=='True' for c in rows)
def ratio(rows,key='verified'):return f'{count(rows,key)}/{len(rows)}'
def pct(rows):return f'{ratio(rows)}（{count(rows)/len(rows):.1%}）'
prev=times(prior/'combined')
prev_errors=read(prior/'combined/errors.json')
new=times(out)
fresh={c['number']:c for c in read(out/'review.json')}
originals=blocks(old)
latest=blocks((out/'report.md').read_text())
assert list(new)==list(fresh)==list(latest)==[x['number'] for x in read(out/'selection.json')['samples']]
assert list(prev)==list(originals)==[f'q{i:04d}' for i in range(1,34)]

rows=prev.copy()
assert rows.pop('q0023')['sample_id']=='dior-difficult-SC-M05'
bank=Path(read(out/'selection.json')['source']).parents[2]
active={f"q{q['sequence']:04d}":q['sample_id'] for q in map(json.loads,(bank/'questions.jsonl').read_text().splitlines())}
assert list(rows)==list(active) and all(r['sample_id']==active[k] for k,r in rows.items())
assert list(new)==['q0022']
errors={k:v for k,v in prev_errors.items() if k in rows and k not in new}
errors.update(read(out/'errors.json') if (out/'errors.json').exists() else {})
original_input=(base/'inputs.jsonl').read_bytes().splitlines(keepends=True)
assert (out/'inputs.jsonl').read_bytes()==original_input[21]
for k,c in fresh.items():
    assert prev[k]['sample_id']==new[k]['sample_id']==c['time']['sample_id']
    assert c['query']==json.loads(original_input[int(k[1:])-1])['query']
    assert c['time']['folder']==new[k]['folder']
    rows[k]={f:new[k][f] for f in prev[k] if f!='source'}
    rows[k].update(folder=str(out.name+'/'+new[k]['folder']),source='单题复测')
for k,r in rows.items():
    assert (r['verified']=='False')==(k in errors)
    assert read(base/r['folder']/'answer.json')['status']==r['status']
save('timings.csv',list(rows.values()))
(dest/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
summary=list(rows.values()); group=list(new.values()); before_rows=[prev[k] for k in new];tag=out.name
batch=(out/'report.md').read_text()

past=old[old.index('## C2 按对象 ID 平移复测'):old.index('## 分类索引')]
past=past.replace('## C2 按对象','## 历史复测 · C2 按对象').replace('## 上一轮 · 八道','## 历史复测 · 八道').replace('上次汇总','当时汇总').replace('上次 | 本轮','之前 | 该轮')
observation=(out/'observation.md').read_text().strip()
lines=[old.splitlines()[0],'',
f"**运行完成情况**　题库移除 q0023 后保留 32 题，沿用原题号。本轮仅对 [q0022](#q0022) 做真实推理，其余 31 题保留各自最新记录。合计 {ratio(summary,'accepted')} 通过程序校验。",'',
f"**证据复核结论**　答案值命中 {ratio(summary,'matched')}，完整通过 **{pct(summary)}**。按相同的 32 题口径，复测前为 {pct([prev[k] for k in rows])}。本表汇总多个版本的结果。参考答案与水面标注仍待人工审核。",'',
f'[合并计时]({tag}/combined/timings.csv) · [合并分类]({tag}/combined/groups.csv) · [未通过原因]({tag}/combined/errors.json) · [更新前 33 题总报告]({archive.name}) · [首轮报告](report_before_answer_xgrammar.md)','',
'## q0022 单题复测','',
f"[本轮单题报告]({tag}/report.md)　完整通过 {ratio(group)}，单题耗时 {duration(group):.3f} 秒，不含加载和释放。{observation}",'',
past.rstrip(),'',
'## 分类索引','','| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |','|---|---|---:|---:|---:|---:|']
groups=[]
for title in dict.fromkeys(r['group'] for r in summary):
    g=[r for r in summary if r['group']==title]
    links=' '.join(f"[{r['task_id']}](#{r['question_id']})" for r in g)
    avg=duration(g)/len(g)
    lines.append(f'| {title} | {links} | {ratio(g,"accepted")} | {ratio(g,"matched")} | {pct(g)} | {avg:.3f} |')
    groups.append(dict(group=title,total=len(g),accepted=count(g,'accepted'),matched=count(g,'matched'),verified=count(g),avg_seconds=round(avg,3)))
save('groups.csv',groups)
lines+=['',f"32 道原题最新记录合计 {duration(summary):.3f} 秒，平均 {duration(summary)/32:.3f} 秒。包含单题准备、模型调用、工具、校验和写盘，不包含模型加载与释放。分阶段耗时仅统计模型调用。",'',f'### 未通过题目（{len(errors)} 题）','']
for kind in dict.fromkeys(errors[k]['kind'] for k in rows if k in errors):
    keys=[k for k in rows if k in errors and errors[k]['kind']==kind]
    lines.append(f'- **{kind} · {len(keys)} 题**　'+'、'.join(f"[{rows[k]['task_id']}](#{k})" for k in keys))

if not errors:lines+=['当前汇总中所有题目均已通过程序与证据复核。','']
guide=old[old.index('**读表说明**'):old.index('本次 C2 复测由')].strip()
lines+=['',guide,'','q0022 另核对三参照顺序、必要距离以及答题提示对候选对象的覆盖。','']
info=batch.split('<summary>运行配置与原始记录</summary>')[1].split('</details>')[0].strip()
lines+=['<details>','<summary>本轮 q0022 复测配置与原始记录</summary>','',relative(info),'','</details>','']
history=old[old.index('<details>'):old.index('## 逐题耗时与结果')]
history=history.replace('本轮 C2 六题','历史 C2 六题').replace('上一轮八题','历史八题').replace('本次沿用 17 题','本次沿用 15 题').replace('[本次合并脚本]','[C2 合并脚本]')
lines+=[history.rstrip(),'',f'[本次合并脚本]({tag}/update_report.py)','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for k,r in rows.items():
    suffix='' if r['source']=='67337def' else ' · '+r['source']
    lines.append(f"| [{k} · {r['task_id']}{suffix}](#{k}) | "+' | '.join(sec(r[t]) for t in ['board_selection_s','board_gating_s','answer_s','end_to_end_s'])+f" | {r['source_edges']} → {r['kept_edges'] or '—'} | {r['status']} | {'命中' if r['matched']=='True' else '未命中'} | {errors[k]['kind'] if k in errors else '通过'} |")
md='\n'.join(lines)+'\n\n'
for k in rows:
    if k not in new:
        md+=originals[k];continue
    header=f"**单题复测**　[更新前记录]({archive.name}#{k}) · [本轮独立报告]({tag}/report.md#{k})"
    part=relative(latest[k]).replace('**原题**',header+'\n\n**原题**',1).rstrip()
    md+=part+'\n\n'
updated=blocks(md)
assert list(updated)==list(rows) and "#q0023" not in md
assert {k for k in updated if updated[k]!=originals[k]}==set(new)
assert md.count('**错误原因概述**')==len(errors)
for k,r in rows.items():
    assert r['folder']+'/steps.json' in updated[k],k
    assert ('**错误原因概述**' in updated[k])==(k in errors)
links=re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"',md)
for a,b in links:
    link=a or b
    path,_,anchor=link.partition('#')
    if path:assert (base/path).is_file(),link
    if anchor:assert f'id="{anchor}"' in ((base/path).read_text() if path else md),link
assert md.count('<details>')==md.count('</details>')
assert target.read_text() in (old,md)
tmp=dest/'report.tmp'
tmp.write_text(md)
tmp.replace(target)
print('Updated',list(new),'unchanged',len(rows)-len(new),'links checked',len(links))
