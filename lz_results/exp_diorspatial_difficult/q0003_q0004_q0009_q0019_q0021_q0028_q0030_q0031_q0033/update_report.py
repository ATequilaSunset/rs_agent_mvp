"""Replace only the nine question blocks in the original Markdown; keep both runs' data intact."""
from pathlib import Path
import csv, json, re
from collections import Counter
out=Path(__file__).resolve().parent
root=out.parent
tag=out.name
def read(path):return json.loads(path.read_bytes())
def index(path):return {c['number']:c for c in read(path)}
def csvread(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def csvwrite(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def sections(md):
    split=re.split(r'(?=^<a id="q\d+"></a>)',md,flags=re.M)
    return {re.match(r'<a id="(q\d+)"></a>',v)[1]:v for v in split[1:]}
def prefix(text):
    return re.sub(r'(\]\(|(?:href|src)=")(?!#)',lambda m:m[0]+tag+'/',text)
def count(group,k):return sum(c[k] for c in group)
def rate(seq,k='full'):return f'{count(seq,k)}/{len(seq)}'
def pct(seq,k='full'):return f'{rate(seq,k)}（{count(seq,k)/len(seq):.1%}）'
def dur(seq):return sum(c['time']['elapsed_s'] for c in seq)
def sec(v):return f'{v:.3f}' if v is not None else '—'
old=(root/'report_before_answer_xgrammar.md').read_text()
new=(out/'report.md').read_text()
prior=index(root/'review.json');latest=index(out/'review.json')
assert list(latest)==[x['number'] for x in read(out/'selection.json')['samples']]
assert all(c['time']['sample_id']==prior[k]['time']['sample_id'] for k,c in latest.items())
assert len(prior)==33 and len(latest)==9
old_parts=sections(old);new_parts=sections(new)
assert list(old_parts)==list(prior) and list(new_parts)==list(latest)
scope=set(latest)
all_cases=prior|latest
errors={k:v for k,v in read(root/'errors.json').items() if k not in scope}|read(out/'errors.json')
assert set(errors)=={k for k,c in all_cases.items() if not c['full']}
all_rows=list(all_cases.values()); fresh=list(latest.values())
old_nine=[prior[k] for k in latest]
direct=['q0003','q0004','q0009','q0019','q0028']
assert not any(c['full'] for c in old_nine)
other=[n for n in latest if n not in direct]
old_times={r['question_id']:r for r in csvread(root/'timings.csv')}
new_times={r['question_id']:r for r in csvread(out/'timings.csv')}
record_dir=out/'combined'
record_dir.mkdir(exist_ok=True)
timings=[]
for k,r in old_times.items():
    t=new_times.get(k,r)
    row={key:t[key] for key in r}
    row['source']='Answer XGrammar' if k in scope else '67337def'
    if k in scope:row['folder']=tag+'/'+row['folder']
    assert (root/row['folder']/'answer.json').exists()
    timings.append(row)
csvwrite(record_dir/'timings.csv',timings)
(record_dir/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
called=[s for c in fresh for s in c['stages'] if s['called']]
answers=[s for s in called if s['stage']=='answer']
ordered=sum(c['grammar']['ordered'] for c in fresh)
xgr=sum(s['decoder']=='xgrammar' for s in answers)
before_bad=sum(c['status']=='invalid_response' for c in old_nine)
after_bad=sum(c['status']=='invalid_response' for c in fresh)
same_gates=sum(c['grammar']['gate_unchanged'] for c in fresh)
same_prompts=sum(c['grammar']['prompts_unchanged'] for c in fresh)
stopped=sum(c['grammar']['finish']=='stop' for c in fresh)
d=['# DIOR Spatial Difficult 1220 · Graph-Board 下游测试','',
   f"**运行完成情况**　定向复测 9/9 题，共 {len(called)} 次真实模型调用，{len(answers)} 题进入答题，{count(fresh,'accepted')} 题通过程序校验。下文按原题号保留 33 题，标记「复测」的 9 题已原位替换，其余 24 题保留首轮记录。",'',
   f"**证据复核结论**　9 题旧版完整通过 {rate(old_nine)}，本次答案值命中 {pct(fresh,'matched')}，完整通过 **{pct(fresh)}**。按各题最近一次记录汇总，完整通过 **{pct(all_rows)}**。这 33 题来自两个代码版本，不能据此估算新版全库正确率。题库参考答案和可见水面标注仍待人工复核。",'',
   f'**答题约束**　{xgr}/9 题启用 XGrammar，{ordered}/9 题在模型原始 JSON 中先生成非空 reason，再生成 answer，{stopped}/9 题正常结束。invalid_response 从 {before_bad} 题变为 {after_bad} 题。{same_prompts}/9 题各轮提示词一致，{same_gates}/9 题的 Gate 和投影矩阵与首轮一致。','',
   f'[本次 9 题报告]({tag}/report.md) · [复测计时]({tag}/timings.csv) · [首轮 33 题报告](report_before_answer_xgrammar.md) · [合并计时]({tag}/combined/timings.csv) · [合并分类]({tag}/combined/groups.csv) · [未通过原因]({tag}/combined/errors.json)','',
   '## Answer 阶段复测','',
   '**直接矛盾组**　逐项比对 5 题的新说明和正式提交，未再发现两者冲突。q0003 将正确的 o004 写入答案。q0004、q0019、q0028 都按表中已有的候选提交空数组，Gate 仍漏掉正确目标。q0009 按自行算错的距离多选 1 个储罐，程序拦截。该组完整通过 1/5。','',
   '**相关组**　q0030、q0031、q0033 的输出格式均恢复正常，只有 q0030 完整通过。q0021 不再放宽 375 px 上限，但只看到了不合格的 o003。q0033 在说明中找到了 o001，最终仍按候选提示选择了不合格的 o005。','',
   '**剩余问题**　未通过的 7 题中有 6 题在排除参照后继续对候选取极值，导致正确对象未进入关系矩阵。另 1 题为平移后计数错误。','',
   '**判断范围**　字段先后按模型原始 JSON 核对。该顺序本身不能证明模型内部推理过程或保证数值计算正确。下表仅比较同一批 9 道首轮失败题，耗时受当前设备负载和生成长度影响。','',
   '| 复测范围 | 首轮完整通过 | 复测答案命中 | 复测完整通过 | 首轮平均秒数 | 复测平均秒数 |',
   '|---|---:|---:|---:|---:|---:|']
for label,numbers in [('提交与判断矛盾',direct),('硬约束与输出格式相关',other),('合计',list(latest))]:
    a=[prior[k] for k in numbers];b=[latest[k] for k in numbers]
    d.append(f'| {label} | {rate(a)} | {rate(b,"matched")} | {rate(b)} | {dur(a)/len(a):.3f} | {dur(b)/len(b):.3f} |')
d+=['','| 题号 | 旧版提交 | 新版提交 | 旧版状态 → 新版状态 | 复测结论 |','|---|---|---|---|---|']
def show(c):
    return json.dumps(c['raw']['answer']) if 'answer' in c['raw'] else '未解析'
for no,c in latest.items():
    prev=prior[no]
    d+=[f"| [{no} · {c['tid']}](#{no}) | {show(prev)} | {show(c)} | {prev['status']} → {c['status']} | {errors[no]['kind'] if no in errors else '通过'} |"]
d+=['','## 分类索引','',
    '| 题型 | 题号 | 程序通过 | 答案值命中 | 完整通过 | 平均耗时（秒） |','|---|---|---:|---:|---:|---:|']
groups=[]
for title in dict.fromkeys(c['group'] for c in all_rows):
    g=[c for c in all_rows if c['group']==title]
    links=' '.join(f"[{c['tid']}](#{c['number']})" for c in g)
    d.append(f'| {title} | {links} | {rate(g,"accepted")} | {rate(g,"matched")} | {pct(g)} | {dur(g)/len(g):.3f} |')
    groups.append(dict(group=title,total=len(g),accepted=count(g,'accepted'),matched=count(g,'matched'),verified=count(g,'full'),avg_seconds=round(dur(g)/len(g),3)))
csvwrite(record_dir/'groups.csv',groups)
d+=['',f'本轮 9 题用时 {dur(fresh):.3f} 秒，平均 {dur(fresh)/9:.3f} 秒。按最新记录汇总，33 题用时合计 {dur(all_rows):.3f} 秒，平均 {dur(all_rows)/33:.3f} 秒。含单题准备、模型、工具、校验和写盘，加载和释放单列。阶段耗时仅统计模型调用。','',
    '### 未通过题目','']
for kind in dict.fromkeys(errors[k]['kind'] for k in all_cases if k in errors):
    missed=[k for k in all_cases if k in errors and errors[k]['kind']==kind]
    d+=[f'- **{kind} · {len(missed)} 题**　'+'、'.join(f"[{all_cases[k]['tid']}](#{k})" for k in missed)]


def settings(text):
    return text.split('<summary>运行配置与原始记录</summary>',1)[1].split('</details>',1)[0].strip()
d+=['','**读表说明**　'+old.split('**读表说明**',1)[1].split('<details>',1)[0].strip(),'',
    '<details>','<summary>本轮 9 题运行配置与原始记录</summary>','',prefix(settings(new)),'',
    f'[合并报告脚本]({tag}/update_report.py) · [规则与实现](../../docs/downstream_graph_board.md)','',
    '</details>','','<details>','<summary>首轮配置与原始记录（含沿用的 24 题）</summary>','',settings(old),'','</details>','',
    '## 逐题耗时与结果','',
    '| 题号 | 选板（秒） | Gate（秒） | 答题（秒） | 总计（秒） | 原始边 → 保留边 | 状态 | 答案值 | 复核 |','|---|---:|---:|---:|---:|---:|---|---|---|']
for no,c in all_cases.items():
    t=c['time'];suffix=' · 复测' if no in scope else ''
    d+=[f"| [{no} · {c['tid']}{suffix}](#{no}) | "+' | '.join(sec(t['stages'].get(s)) for s in ['board_selection','board_gating','answer'])+f" | {sec(t['elapsed_s'])} | {c['source_edges']} → {c['kept'] if c['kept'] is not None else '—'} | {c['status']} | {'命中' if c['matched'] else '未命中'} | {errors[no]['kind'] if no in errors else '通过'} |"]
md='\n'.join(d)+'\n\n'
for no in all_cases:
    if no in scope:
        part=prefix(new_parts[no]).rstrip()+'\n\n'
        part=part.replace('**原题**',f'**复测**　Answer XGrammar · [首轮同题](report_before_answer_xgrammar.md#{no})\n\n**原题**',1)
    else:part=old_parts[no]
    md+=part
updated=sections(md)
assert list(updated)==list(prior)
for no in updated:
    if no in scope:
        assert tag+'/'+latest[no]['time']['folder']+'/steps.json' in updated[no]
        assert '原始字段顺序' in updated[no]
    else:assert updated[no]==old_parts[no]
assert md.count('**错误原因概述**')==len(errors)
links=re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"',md)
for a,b in links:
    url=a or b
    path,_,anchor=url.partition('#')
    if path:assert (root/path).is_file(),url
    if anchor:assert f'id="{anchor}"' in ((root/path).read_text() if path else md),url
target=root/'report.md'
if target.read_text() not in (old,md):
    raise ValueError('Parent report was modified independently; preserve those edits before merging')
tmp=out/'report_merge.tmp'
tmp.write_text(md)
tmp.replace(target)
print('updated',len(scope),'unchanged',len(prior)-len(scope),'links',len(links))
print('\n'.join(d[:9]))
