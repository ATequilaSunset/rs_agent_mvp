"""Review only this live invocation. No answer replay."""
from pathlib import Path
from html import escape
import json, math, shutil, re
import xml.etree.ElementTree as XML
out=Path(__file__).resolve().parent
run=out/'run'
bench=Path('/data/lz/Bench/DIOR_Spatial_difficult_1220')
def read(path):return json.loads(path.read_bytes())
def pretty(x):return json.dumps(x,ensure_ascii=False)
sid='dior-difficult-SC-M04'
q,=[json.loads(line) for line in (bench/'questions.jsonl').read_text().splitlines() if sid in line]
assert q['sequence']==22
g=read(bench/q['reference_graph'])
a,p,steps,cfg,summary=[read(run/(n+'.json')) for n in ('answer','prepared','steps','config','summary')]
assert '--condition' not in (out/'command.txt').read_text()
assert cfg['condition']==a['condition']=='D_graph_board' and summary['conditions']==[a['condition']]
assert a['sample_id']==sid and q['query']==p['query']
assert a['answer_schema_version']=='spatial_answers_v2' and g['schema_version']=='spatial_v2'
nodes={e['id']:e for e in g['E']}
centers={k:[(v['bbox'][i]+v['bbox'][i+2])/2 for i in (0,1)] for k,v in nodes.items()}
refs=[fun(centers,key=lambda x:centers[x][i]) for i,fun in [(0,min),(1,min),(1,max)]]
needed={(i,j) for i in nodes if i not in refs for j in refs}
valid=[k for k in nodes if k not in refs and all(math.dist(centers[k],centers[r])<=t for r,t in zip(refs,(650,550,650)))]
gold=read(bench/q['answer'])['answer']['bboxes']
assert [nodes[k]['bbox'] for k in valid]==gold
plan=p.get('board_plan',{})
audit=p.get('projection_audit',{})
edges=[g['V'][i] for i in audit.get('retained_edge_indices',[])]
if audit:assert p['TEXT_star']==dict(g,V=edges)
pairs={frozenset((e['source'],e['target'])) for e in edges if e['relation']=='dist_center_px'}
visible={(i,j) for gate in plan.get('gates',[]) if 'dist_center_px' in gate['layers'] for i in gate['rows'] for j in gate['columns'] if frozenset((i,j)) in pairs}
matches=needed&visible
bindings=plan.get('bindings',{})
stages=[x['stage'] for x in steps if x['model_called']]
passed=(a['status']=='answered' and a['target_ids']==valid and list(bindings.values())==refs and matches==needed
        and stages==['board_selection','board_gating','answer'] and a['route']=='graph_board')
print(a['status'],a.get('target_ids'),bindings,len(matches),passed)
if not passed and not (out/'error.md').exists():raise ValueError('Review actual error first')
(out/'views').mkdir(exist_ok=True)
for key,name in [('image','original.jpg'),('visualization','evidence.png'),('answer','reference.json'),('reference_graph','graph.json')]:
    shutil.copyfile(bench/q[key],out/name)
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


plot('q0022',g,p)
def pic(title,filename):
    return f'<a href="{filename}"><img src="{filename}" width="300" alt="{title}"></a>'
seconds=sum(s.get('elapsed_seconds',0) for s in steps)
doc=['# DIOR Spatial Difficult · Graph-Board 默认入口验证','',
f"**运行完成情况**　独立下游命令未传策略参数。仅运行 q0022，实际策略为 {a['condition']}，路径为 {a['route']}，状态为 {a['status']}。模型调用合计 {seconds:.3f} 秒，不含权重加载、程序投影及写盘。",'',
f"**证据复核结论**　完整通过 {int(passed)}/1。实际保留必要距离 {len(matches)}/{len(needed)} 对。使用题库标注图，参考答案待人工审核。本次未运行上游或全量评测。",'',
'## 分类索引','','三参照距离约束 · [q0022 / SC-M04](#q0022)','',
'**读表和看图说明**　动作表按实际调用顺序记录，耗时为单次调用秒数。点击图片可放大。Board 的行表示候选，列表示参照，绿色表示已打开，灰蓝表示自身，浅灰表示关闭。图中距离保留一位小数，报告按原始精度复核。','',
'<details><summary>运行配置与原始记录</summary>','',
'Qwen4-35B-A3B，温度 0，关闭思考，规划 1024 token，答题 2048 token。基于 5e084279 与本地改动。','',
'[实际命令](command.txt) · [下游改动](downstream.patch) · [部署配置](profile.yaml) · [启动日志](run.log) · [设备](run/runtime/runtime.json) · [推理配置](run/config.json) · [汇总](run/summary.json) · [图](graph.json) · [复核代码](review.py)','',
'</details>','','<a id="q0022"></a>','','## q0022 · SC-M04 · 三参照距离约束','',
'**原题**　'+escape(q['query']),'','**中文译文**　'+escape(q['query_zh']),'',
'| 原图 | 实际 Board | 标注证据图 |','|---|---|---|',
'| '+' | '.join(pic(t,f) for t,f in [('原图','original.jpg'),('Board','views/q0022_board.svg'),('标注证据图','evidence.png')])+' |','',
f"- [参考答案](reference.json)　{pretty(gold)}",
f"- [实际结果](run/answer.json)　{a['status']}，模型提交 {pretty((a.get('raw_answer') or {}).get('answer'))}，对应 HBB {pretty([n['bbox'] for n in a.get('objects',[])])}",'']
if not passed:doc+=['**错误原因概述**　'+(out/'error.md').read_text().strip(),'']
doc+=[f"**报告复核**　[实际绑定及投影](run/prepared.json)为 {pretty(bindings)}。复核按 HBB 中心确定最左、最上、最下参照为 {'、'.join(refs)}。原图 {len(g['V'])} 条关系，投影保留 {len(edges)} 条。唯一满足 650、550、650 像素三个上限的目标为 {valid[0]}，对应中心距离分别为 "+'、'.join(f'{math.dist(centers[valid[0]],centers[r]):.2f}' for r in refs)+' 像素。','',
'| 轮次 | 动作 | requirements | 输入 token | 输出 token | 秒 | 状态 |','|---|---|---|---:|---:|---:|---|']
for j,s in enumerate(steps,1):
    req=pretty(s['requirements']).replace('|','&#124;') if s.get('requirements') is not None else '—'
    doc+=[f"| [第 {j} 轮](run/steps.json) | {s['stage']} | {req} | {s['prompt_tokens']} | {s.get('response',{}).get('usage',{}).get('completion_tokens','—')} | {s.get('elapsed_seconds','—')} | {s['status']} |"]
doc+=['','<details><summary>实际矩阵与模型原文</summary>','',p.get('board_markdown') or '无关系矩阵','']
for s in steps:
    for choice in s.get('response',{}).get('choices',[]):
        doc+=['<pre>'+escape(str(choice['message']['content']))+'</pre>','']
doc+=['</details>','']
md='\n'.join(doc)
for link in re.findall(r'(?:\]\(|href="|src=")([^")]+)',md):
    if not link.startswith('#'):assert (out/link).is_file(),link
(out/'report.md').write_text(md)
print(seconds)

