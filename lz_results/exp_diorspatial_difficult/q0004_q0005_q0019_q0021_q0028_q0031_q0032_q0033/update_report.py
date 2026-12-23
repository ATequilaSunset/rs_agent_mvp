"""Replace only the eight verified original questions, keeping historical views intact."""
import csv, json, re, hashlib
from pathlib import Path
out=Path(__file__).resolve().parent
base=out.parent
prior=base/'q0004_q0019_q0028_q0033_gate'
dest=out/'combined'
dest.mkdir(exist_ok=True)
target=base/'report.md'
archive=base/'report_before_gate8.md'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='7be4049a69f2dadf9a994c76e83d24b212afdc05e095ca300b69a399ce8a3909' and archive.read_bytes()==(out/'prior_report.txt').read_bytes()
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
def cov(c):return f"{c['needed']-len(c['missing'])}/{c['needed']}"
def shape(c):
    g=c['plan'].get('gates') or []
    return f"{len(g[0]['rows'])} × {len(g[0]['columns'])}" if g else '—'
def val(c):
    a=c['raw'].get('answer')
    return '、'.join(a) if a else ('空集合' if a==[] else '—')
baseline={c['number']:c for c in read(base/'review.json')}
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
before={k:next(c for c in read((base/prev[k]['folder'].split('/run')[0]/'review.json') if '/run' in prev[k]['folder'] else base/'review.json') if c['number']==k) for k in fresh}
for k,c in fresh.items():
    assert prev[k]['sample_id']==new[k]['sample_id']==c['time']['sample_id']
    assert c['query']==baseline[k]['query']==before[k]['query']
    rows[k]={f:new[k][f] for f in prev[k] if f!='source'}
    rows[k].update(folder=str(out.name+'/'+new[k]['folder']),source='八题复测')
for k,r in rows.items():
    assert (r['verified']=='False')==(k in errors)
    assert read(base/r['folder']/'answer.json')['status']==r['status']
save('timings.csv',list(rows.values()))
(dest/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
summary=list(rows.values()); group=list(new.values()); before_rows=[prev[k] for k in new];tag=out.name
n=0
for k,c in fresh.items():
    n+=c['needed']
assert n==79
def ncovered(d):return sum(d[k]['needed']-len(d[k]['missing']) for k in new)
def verdict(r):return '通过' if r['verified']=='True' else '未通过'
cells=sum(c['visible'] for c in fresh.values())
extra=sum(c['redundant'] for c in fresh.values())
assert cells-extra==ncovered(fresh)
assert sum(c['grammar']['hint_coverage'] for c in fresh.values())<=sum(c['grammar']['candidate_count'] for c in fresh.values())
lines=[old.splitlines()[0],'',
f"**运行完成情况**　按 33 道原题各自的最新记录汇总，{ratio(summary,'accepted')} 通过程序校验。本轮使用当前工作区的下游重新测试 8 道原题，另 25 道保留原记录。",'',
f"**证据复核结论**　答案值命中 {ratio(summary,'matched')}，完整通过 **{pct(summary)}**。更新前完整通过 {pct(list(prev.values()))}。本表汇总了不同下游版本的记录，不能用来估计当前版本的全库准确率。参考答案和水面标注仍待人工审核。",'',
f'[合并计时]({tag}/combined/timings.csv) · [合并分类]({tag}/combined/groups.csv) · [未通过原因]({tag}/combined/errors.json) · [更新前总报告]({archive.name}) · [首轮报告](report_before_answer_xgrammar.md)','',
'## 八道候选筛选题复测','',
f"**本轮单列**　[8 道原题]({tag}/report.md)使用同一份工作区代码和原始固定图，完整通过 **{pct(group)}**，更新前这 8 题通过 {ratio(before_rows)}。共用时 {duration(group):.3f} 秒，平均 {duration(group)/len(group):.3f} 秒，均不含加载时间。[本轮耗时]({tag}/timings.csv) · [本轮工作区差异]({tag}/downstream.patch)",'',
f'**候选覆盖**　这 8 题在首轮仅保留 {ncovered(baseline)}/{n} 对必要中心距。此前已有部分题目复测，更新前覆盖 {ncovered(before)}/{n} 对。本次覆盖 **{ncovered(fresh)}/{n}** 对。去除自身后共打开 {cells} 个有向距离格，其中 {extra} 格超出必要范围。下表列出实际矩阵行列数，自身格始终关闭。','',
'| 题号 | 更新前 → 本轮 | 更新前必要距离 | 本轮必要距离 | 本轮矩阵 | 本轮提交 | 耗时（秒） |','|---|---|---:|---:|---:|---|---:|']
for k,c in fresh.items():
    lines.append(f"| [{k}](#{k}) | {verdict(prev[k])} → {verdict(new[k])} | {cov(before[k])} | {cov(c)} | {shape(c)} | {val(c)} | {sec(new[k]['end_to_end_s'])} |")
lines+=['','[q0019 历史改写对照](#variant-q0019)保留原记录。本轮只复测原题，改写版不计入总分。','',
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
lines+=['','**读表说明**'+old.split('**读表说明**',1)[1].split('<details>',1)[0].rstrip(),'',
'本轮八题另逐项检查参照顺序与答题提示中的候选 ID，详见本轮复测报告。','']
info=(out/'report.md').read_text().split('<summary>运行配置与原始记录</summary>')[1].split('</details>')[0].strip()
lines+=['<details>','<summary>本轮八题复测配置与原始记录</summary>','',relative(info),'','</details>','']
history=old[old.index('<details>'):old.index('## 逐题耗时与结果')]
history=history.replace('沿用 3 道原题，附 q0019 改写对照','历史记录，附 q0019 改写对照').replace('沿用 q0033','历史记录').replace('沿用 5 题','本次沿用 3 题').replace('含沿用的 24 题','本次沿用 22 题').replace('[本次合并脚本]','[历史合并脚本]')
lines+=[history.rstrip(),'',f'[本次合并脚本]({tag}/update_report.py)','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for k,r in rows.items():
    suffix='' if r['source']=='67337def' else ' · '+r['source']
    lines.append(f"| [{k} · {r['task_id']}{suffix}](#{k}) | "+' | '.join(sec(r[t]) for t in ['board_selection_s','board_gating_s','answer_s','end_to_end_s'])+f" | {r['source_edges']} → {r['kept_edges'] or '—'} | {r['status']} | {'命中' if r['matched']=='True' else '未命中'} | {errors[k]['kind'] if k in errors else '通过'} |")
md='\n'.join(lines)+'\n\n'
for k in rows:
    if k not in new:
        md+=originals[k];continue
    header=f"**八题复测**　[更新前记录]({archive.name}#{k}) · [本轮独立报告]({tag}/report.md#{k})"
    c=fresh[k]
    if k in {'q0005','q0028'}:
        header+=f"。复测前矩阵为 {shape(before[k])}，本轮为 {shape(c)}。必要中心距从 {cov(before[k])} 变为 {cov(c)}。"
    part=relative(latest[k]).replace('**原题**',header+'\n\n**原题**',1).rstrip()
    if k=='q0019':
        part+='\n\n'+originals[k][originals[k].index('<a id="variant-q0019">'):].rstrip()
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
