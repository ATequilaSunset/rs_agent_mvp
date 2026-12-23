"""Replace only the six C2 records, keeping historical views intact."""
import csv, json, re, hashlib
from pathlib import Path
out=Path(__file__).resolve().parent
base=out.parent
prior=base/'q0004_q0005_q0019_q0021_q0028_q0031_q0032_q0033'
dest=out/'combined'
dest.mkdir(exist_ok=True)
target=base/'report.md'
archive=base/'report_before_edit6.md'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='b9cee694b8e78effdc76abab2b5dda19b77850ac1e0d19ac4285e84339429c1a'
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
errors={k:v for k,v in prev_errors.items() if k not in new}
errors.update(read(out/'errors.json') if (out/'errors.json').exists() else {})
assert list(new)==[f'q{i:04d}' for i in range(7,13)]
assert list(csv.DictReader((out/'baseline.csv').open(encoding='utf-8-sig')))==[prev[k] for k in new]
original_input=(base/'inputs.jsonl').read_bytes().splitlines(keepends=True)
assert (out/'inputs.jsonl').read_bytes()==b''.join(original_input[6:12])
for k,c in fresh.items():
    assert prev[k]['sample_id']==new[k]['sample_id']==c['time']['sample_id']
    assert c['query']==json.loads(original_input[int(k[1:])-1])['query']
    assert c['full'] and all(c[key] for key in ['move_ok','shift_ok','radius_ok','geometry_ok'])
    assert c['time']['folder']==new[k]['folder']
    rows[k]={f:new[k][f] for f in prev[k] if f!='source'}
    rows[k].update(folder=str(out.name+'/'+new[k]['folder']),source='C2 复测')
for k,r in rows.items():
    assert (r['verified']=='False')==(k in errors)
    assert read(base/r['folder']/'answer.json')['status']==r['status']
save('timings.csv',list(rows.values()))
(dest/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
summary=list(rows.values()); group=list(new.values()); before_rows=[prev[k] for k in new];tag=out.name
batch=(out/'report.md').read_text()
gate8=old[old.index('## 八道候选筛选题复测'):old.index('## 分类索引')]
gate8=gate8.replace('## 八道候选筛选题复测','## 上一轮 · 八道候选筛选题复测').replace('本轮','该轮').replace('本次覆盖','该轮覆盖')
table=batch[batch.index('| 题号 | 原题位置条件'):batch.index('逐题合计')].rstrip()
lines=[old.splitlines()[0],'',
f"**运行完成情况**　按 33 道原题各自的最新记录汇总，{ratio(summary,'accepted')} 通过程序校验。本次合并 C2 系列 6 道原题的按 ID 平移复测结果，另 27 道保留原记录。",'',
f"**证据复核结论**　答案值命中 {ratio(summary,'matched')}，完整通过 **{pct(summary)}**。更新前完整通过 {pct(list(prev.values()))}。各题来自不同下游版本，当前版本仅复测 C2 系列。参考答案和水面标注仍待人工审核。",'',
f'[合并计时]({tag}/combined/timings.csv) · [合并分类]({tag}/combined/groups.csv) · [未通过原因]({tag}/combined/errors.json) · [更新前总报告]({archive.name}) · [首轮报告](report_before_answer_xgrammar.md)','',
'## C2 按对象 ID 平移复测','',
f"**同版复测**　[六题独立报告]({tag}/report.md)中，模型选定的对象 ID、平移后中心、计数和成员集合均正确。完整通过率由上次汇总的 {ratio(before_rows)} 提升至 **{pct(group)}**。逐题耗时合计 {duration(group):.3f} 秒，平均 {duration(group)/6:.3f} 秒，不含模型加载和中断开销。[逐题计时]({tag}/timings.csv) · [执行版本差异]({tag}/downstream.patch)",'',
'**两道转为通过的题目**　[q0007](#q0007) 正确移动左上角的 o001，与 o002 的中心距变为 231.02 px，计入 2 个储罐。[q0009](#q0009) 正确排除最近邻距离为 403.04 px 的 o005，提交 3 个储罐。','',
table,'',
next(line for line in batch.splitlines() if line.startswith('**文字说明的局限**')),'',
gate8.rstrip(),'',
'## 分类索引','','| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |','|---|---|---:|---:|---:|---:|']
groups=[]
for title in dict.fromkeys(r['group'] for r in summary):
    g=[r for r in summary if r['group']==title]
    links=' '.join(f"[{r['task_id']}](#{r['question_id']})" for r in g)
    avg=duration(g)/len(g)
    lines.append(f'| {title} | {links} | {ratio(g,"accepted")} | {ratio(g,"matched")} | {pct(g)} | {avg:.3f} |')
    groups.append(dict(group=title,total=len(g),accepted=count(g,'accepted'),matched=count(g,'matched'),verified=count(g),avg_seconds=round(avg,3)))
save('groups.csv',groups)
lines+=['',f"33 道原题最新记录合计 {duration(summary):.3f} 秒，平均 {duration(summary)/33:.3f} 秒。包含单题准备、模型调用、工具、校验和写盘，不包含模型加载与释放。分阶段耗时仅统计模型调用。",'',f'### 未通过题目（{len(errors)} 题）','']
for kind in dict.fromkeys(errors[k]['kind'] for k in rows if k in errors):
    keys=[k for k in rows if k in errors and errors[k]['kind']==kind]
    lines.append(f'- **{kind} · {len(keys)} 题**　'+'、'.join(f"[{rows[k]['task_id']}](#{k})" for k in keys))
guide=old[old.index('**读表说明**'):old.index('本轮八题另')].strip()
guide=guide.replace('本轮正式 answer','各题最新记录的正式 answer').replace('平移题的 Board 展示原始距离，临时中心见工具结果。','C2 平移题的蓝格显示更新后的距离，小字为原值，绿格沿用未受影响的测量。临时结果仅供本题计算，原始投影单独保留。')
lines+=['',guide,'','本次 C2 复测由模型在第二轮指定移动对象并提交 Gate，逐题核对原始 ID、位移、计数半径与最近邻距离。上一轮八题另核对参照顺序与答题提示中的候选 ID。','']
info=(out/'report.md').read_text().split('<summary>运行配置与原始记录</summary>')[1].split('</details>')[0].strip()
lines+=['<details>','<summary>本轮 C2 六题复测配置与原始记录</summary>','',relative(info),'','</details>','']
history=old[old.index('<details>'):old.index('## 逐题耗时与结果')]
history=history.replace('本轮八题复测配置','上一轮八题复测配置').replace('本次沿用 3 题','本次沿用 2 题').replace('本次沿用 22 题','本次沿用 17 题').replace('[本次合并脚本]','[八题合并脚本]')
lines+=[history.rstrip(),'',f'[本次合并脚本]({tag}/update_report.py)','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for k,r in rows.items():
    suffix='' if r['source']=='67337def' else ' · '+r['source']
    lines.append(f"| [{k} · {r['task_id']}{suffix}](#{k}) | "+' | '.join(sec(r[t]) for t in ['board_selection_s','board_gating_s','answer_s','end_to_end_s'])+f" | {r['source_edges']} → {r['kept_edges'] or '—'} | {r['status']} | {'命中' if r['matched']=='True' else '未命中'} | {errors[k]['kind'] if k in errors else '通过'} |")
md='\n'.join(lines)+'\n\n'
for k in rows:
    if k not in new:
        md+=originals[k];continue
    header=f"**C2 按 ID 平移复测**　[更新前记录]({archive.name}#{k}) · [本轮独立报告]({tag}/report.md#{k})"
    part=relative(latest[k]).replace('**原题**',header+'\n\n**原题**',1).rstrip()
    md+=part+'\n\n'
updated=blocks(md)
assert list(updated)==list(originals)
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
