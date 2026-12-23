"""Merge verified Gate runs by original question number without rerunning inference."""
import csv, json, re, hashlib
from pathlib import Path
out = Path(__file__).resolve().parent
base = out.parent
first = base / 'q0003_q0004_q0009_q0019_q0021_q0028_q0030_q0031_q0033'
fix = out / 'q0033_gate_constraint'
dest = out / 'combined'
dest.mkdir(exist_ok=True)
target = base / 'report.md'
archive = base / 'report_before_gate.md'
original = archive.read_bytes() if archive.exists() else target.read_bytes()
assert hashlib.sha256(original).hexdigest() == '80db0fc366aa2fe553b05ae588928413bc862fde248899db7669160018da9ead'
if not archive.exists():
    with archive.open('xb') as f:
        f.write(original)
old = original.decode()
def read(p):
    return json.loads(p.read_bytes())
def cases(folder):
    return {c['number']:c for c in read(folder/'review.json')}
def times(folder):
    with (folder/'timings.csv').open(encoding='utf-8-sig') as f:
        return {r['question_id']:r for r in csv.DictReader(f)}
def csvsave(name, rows):
    with (dest/name).open('w', encoding='utf-8-sig', newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
def blocks(md):
    parts=re.split(r'(?=^<a id="q\d+(?:_reworded)?"></a>)',md,flags=re.M)
    return {re.match(r'<a id="([^"]+)">',p)[1]:p for p in parts[1:]}
def relative(folder,text):
    return re.sub(r'(\]\(|(?:href|src)=")(?!#)',lambda m:m[0]+str(folder.relative_to(base))+'/',text)
def sec(t):
    return f'{t:.3f}' if t is not None else '—'
def duration(rows):
    return sum(c['time']['elapsed_s'] for c in rows)
def count(rows,key='full'):
    return sum(c[key] for c in rows)
def ratio(rows,key='full'):
    return f'{count(rows,key)}/{len(rows)}'
def percent(rows):
    return f'{ratio(rows)}（{count(rows)/len(rows):.1%}）'
def coverage(c):
    return f"{c['needed']-len(c['missing'])}/{c['needed']}"
def shape(c):
    g=c['plan']['gates'][0]
    return f"{len(g['rows'])} × {len(g['columns'])}"
prev=cases(base)|cases(first)
initial=cases(out)
variant=initial.pop('q0019_reworded')
latest=initial|cases(fix)
assert list(latest)==['q0004','q0019','q0028','q0033']
assert all(prev[k]['query']==c['query'] and prev[k]['time']['sample_id']==c['time']['sample_id'] and c['full'] for k,c in latest.items())
assert variant['matrix']==latest['q0019']['matrix'] and variant['full']
assert initial['q0033']['status']=='needs_evidence'
current=prev|latest
prior=blocks(old)
assert list(current)==list(prior)==[f'q{i:04d}' for i in range(1,34)]
allrows=list(current.values())
fresh=list(latest.values())
errors={k:v for k,v in read(first/'combined/errors.json').items() if k not in latest}
assert set(errors)=={k for k,c in current.items() if not c['full']}
byid=times(first/'combined')
gate_times=times(out)|times(fix)
folders={k:fix if k=='q0033' else out for k in latest}
for k,c in latest.items():
    entry=gate_times[k]
    row={f:entry[f] for f in byid[k] if f!='source'}
    row['folder']=str(folders[k].relative_to(base)/row['folder'])
    row['source']='Gate 输出约束' if k=='q0033' else 'Gate 默认保留'
    byid[k]=row
for k,row in byid.items():
    c=current[k]
    assert row['sample_id']==c['time']['sample_id'] and row['verified']==str(c['full'])
    assert abs(float(row['end_to_end_s'])-c['time']['elapsed_s'])<1e-6
    assert read(base/row['folder']/'answer.json')['status']==c['status']
csvsave('timings.csv',list(byid.values()))
(dest/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
tag=out.name
sub=str(fix.relative_to(base))
lines=[old.splitlines()[0],'',
f"**运行完成情况**　33 道原题按题号各保留一条最新记录。{ratio(allrows,'accepted')} 题通过程序校验。此次更新 [q0004](#q0004)、[q0019](#q0019)、[q0028](#q0028)、[q0033](#q0033)，其余 29 题沿用原记录。",'',
f"**证据复核结论**　答案值命中 {ratio(allrows,'matched')}，完整通过 **{percent(allrows)}**，较更新前的 {percent(list(prev.values()))} 增加 4 题。仍有 {len(errors)} 题未通过。汇总涉及多个下游版本，仅反映逐题最新记录，无法据此推算当前版本的全库正确率。题库参考答案和可见水面标注仍待人工复核。",'',
f'[合并计时]({tag}/combined/timings.csv) · [合并分类]({tag}/combined/groups.csv) · [未通过原因]({tag}/combined/errors.json) · [更新前总报告](report_before_gate.md) · [首轮报告](report_before_answer_xgrammar.md)','',
'## Gate 复测','',
f'[默认保留候选的首次复测]({tag}/report.md)中，4 道原题通过 3 道，覆盖 33/43 对必要距离。q0033 在 Gate 阶段误报证据不足，未进入答题。收紧输出约束后，[单独复测 q0033]({sub}/report.md) 通过，覆盖 10/10 对必要距离。其余三道原题未在补充修改后重测。','',
'| 原题 | 更新前必要距离 | 最新必要距离 | 最新矩阵 | 正式提交 | 耗时（秒） |',
'|---|---:|---:|---:|---|---:|']
for k,c in latest.items():
    lines.append(f"| [{k}](#{k}) | {coverage(prev[k])} | {coverage(c)} | {shape(c)} | {c['raw']['answer'][0]} | {sec(c['time']['elapsed_s'])} |")
lines+=['','**候选覆盖**　四条最新记录合计保留 43/43 对必要距离。q0028 开放了全部行列，除自身外展示 30 格，其中 8 格为解题所需，另有 22 格冗余。','',
f"**q0019 改写对照**　[改写版](#variant-q0019)与原题使用相同固定图，均生成 5 × 3 矩阵并选中 o003。改写版用时 {sec(variant['time']['elapsed_s'])} 秒，单独记录，不计入 33 道原题的统计。",'',
'## 分类索引','',
'| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |',
'|---|---|---:|---:|---:|---:|']
groups=[]
for title in dict.fromkeys(c['group'] for c in allrows):
    g=[c for c in allrows if c['group']==title]
    links=' '.join(f"[{c['tid']}](#{c['number']})" for c in g)
    avg=duration(g)/len(g)
    lines.append(f'| {title} | {links} | {ratio(g,"accepted")} | {ratio(g,"matched")} | {percent(g)} | {avg:.3f} |')
    groups.append(dict(group=title,total=len(g),accepted=count(g,'accepted'),matched=count(g,'matched'),verified=count(g),avg_seconds=round(avg,3)))
csvsave('groups.csv',groups)
lines+=['',f"33 道原题的最新记录合计 {duration(allrows):.3f} 秒，平均 {duration(allrows)/len(allrows):.3f} 秒。计时包含单题准备、模型调用、工具、校验和写盘，不包含模型加载与释放。分阶段耗时仅统计模型调用。",'','### 未通过题目','']
for kind in dict.fromkeys(errors[k]['kind'] for k in current if k in errors):
    keys=[k for k in current if k in errors and errors[k]['kind']==kind]
    lines.append(f'- **{kind} · {len(keys)} 题**　'+'、'.join(f"[{current[k]['tid']}](#{k})" for k in keys))
lines+=['','**读表说明**'+old.split('**读表说明**',1)[1].split('<details>',1)[0].rstrip(),'']
for folder,title in [(out,'Gate 复测配置与原始记录（沿用 3 道原题，附 q0019 改写对照）'),(fix,'Gate 输出约束补充复测（沿用 q0033）')]:
    info=(folder/'report.md').read_text().split('<summary>运行配置与原始记录</summary>')[1].split('</details>')[0].strip()
    lines+=['<details>',f'<summary>{title}</summary>','',relative(folder,info),'','</details>','']
historical=old[old.index('<details>'):old.index('## 逐题耗时与结果')]
historical=historical.replace('本轮 9 题运行配置与原始记录','Answer XGrammar 复测配置与原始记录（沿用 5 题）').replace('27/18','18/18').replace('[合并报告脚本]','[上一轮合并脚本]')
lines+=[historical.rstrip(),'',f'[本次合并脚本]({tag}/update_report.py) · [Answer XGrammar 复测报告]({first.name}/report.md)','','## 逐题耗时与结果','',
'| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for k,c in current.items():
    t=c['time']
    label=byid[k]['source']
    suffix='' if label=='67337def' else ' · '+label
    lines.append(f"| [{k} · {c['tid']}{suffix}](#{k}) | "+' | '.join(sec(t['stages'].get(s)) for s in ['board_selection','board_gating','answer'])+f" | {sec(t['elapsed_s'])} | {c['source_edges']} → {c['kept'] if c['kept'] is not None else '—'} | {c['status']} | {'命中' if c['matched'] else '未命中'} | {errors[k]['kind'] if k in errors else '通过'} |")
md='\n'.join(lines)+'\n\n'
newparts=blocks((out/'report.md').read_text())|blocks((fix/'report.md').read_text())
for k in current:
    if k not in latest:
        md+=prior[k]
        continue
    header=f"**{byid[k]['source']}**　[更新前记录](report_before_gate.md#{k}) · [本次原始报告]({folders[k].relative_to(base)}/report.md#{k})"
    if k=='q0033':
        header+=f"。此前[首次 Gate 复测]({tag}/report.md#q0033)在投影前停止。下表采用收紧输出约束后的单题结果。"
    if k=='q0019':
        header+=' · [改写版对照](#variant-q0019)'
    part=relative(folders[k],newparts[k]).replace('**原题**',header+'\n\n**原题**',1).rstrip()
    if k=='q0019':
        detail=relative(out,newparts['q0019_reworded'].split('**改写题**',1)[1])
        part+='\n\n<a id="variant-q0019"></a>\n\n<details>\n<summary>q0019 改写对照 · 115.457 秒 · 通过（不计入总分）</summary>\n\n[中英文题干](q0019_reworded/question.md) · [改写版输入](q0019_reworded/inputs.jsonl)\n\n**改写题**'+detail.rstrip()+'\n\n</details>'
    md+=part+'\n\n'
updated=blocks(md)
assert list(updated)==list(prior)
assert {k for k in updated if updated[k]!=prior[k]}==set(latest)
assert md.count('**错误原因概述**')==len(errors)
for k,c in current.items():
    assert byid[k]['folder']+'/steps.json' in updated[k],k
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
print('Updated', list(latest), 'unchanged',len(prior)-len(latest),'links checked',len(links))
