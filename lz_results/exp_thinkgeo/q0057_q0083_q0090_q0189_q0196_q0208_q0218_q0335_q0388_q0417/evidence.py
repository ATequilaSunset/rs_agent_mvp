"""Render the current run's extraction boxes as optional overlays on unchanged inputs."""
import json
from html import escape
from pathlib import Path
from collections import Counter
b=Path(__file__).resolve().parent
def read(p): return json.loads(p.read_text())
rows=[json.loads(s) for s in (b/'inputs/inputs.jsonl').read_text().splitlines()]
review=read(b/'review.json') if (b/'review.json').exists() else {}
palette=['#18e7ed','#ffb231','#ff6481','#b4f55a','#d3a6ff']
doc=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ThinkGeo · 上游证据复核</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f9;color:#152c43;font:16px/1.55 system-ui,sans-serif}nav{position:sticky;top:0;z-index:3;background:#132b40;padding:12px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;justify-content:center}a{color:#006380}nav a{color:white;text-underline-offset:4px}main{max-width:1440px;margin:auto;padding:0 3%}article{scroll-margin-top:110px;border-top:1px solid #bcccdc;margin:32px 0;padding:18px 0}h2{margin:4px 0}small{color:#47617b}.grid{display:grid;grid-template-columns:minmax(0,2fr) minmax(280px,1fr);gap:22px;align-items:start}.pic{position:relative;background:#0e2234}img{width:100%;display:block}svg{position:absolute;inset:0;width:100%;height:100%}input:not(:checked)~.pic svg{display:none}label,a,input{cursor:pointer}label{display:inline-block;margin:6px 0}rect{fill:none;stroke-width:2;vector-effect:non-scaling-stroke;pointer-events:all}rect:hover{fill:#fffffd33;stroke:white}text{fill:white;font-weight:bold;paint-order:stroke;stroke:#0a2033;stroke-width:3;pointer-events:none}aside{background:white;border-radius:9px;padding:16px}.list{max-height:410px;overflow:auto}details{padding:6px 0;border-top:1px solid #e4ebf2;overflow-wrap:anywhere}summary{cursor:pointer}em{display:inline-block;width:12px;height:12px;border:1px solid #536477;border-radius:3px}p{margin:8px 0} @media(max-width:850px){.grid{display:block}aside{margin-top:10px}nav{font-size:14px;gap:8px}article{scroll-margin-top:125px}}
</style><nav><b style="color:#7cfff3">ThinkGeo</b>''']
doc.extend(f'<a href="#{i}">{i}</a>' for i in [r['sample_id'][-5:] for r in rows])
doc.append('</nav><main><h1>上游证据复核</h1><p>框和编号取自本轮提取结果，编号按对象在文件中的顺序排列。可隐藏标注查看原图，展开对象查看坐标与来源。失败题仅展示保留下来的部分证据。全程未调用下游。</p>')
for row in rows:
 s=row['sample_id']; key=s[-5:]
 folder=Path('run_001/samples')/s
 u=b/folder/'upstream'
 if not (u/'status.json').exists(): continue
 status=read(u/'status.json')
 complete=status['status']=='completed'
 name='extraction_results.json' if complete else 'extraction_results.partial.json'
 objects=read(u/name)['objects']
 labels=Counter(o['category'] for o in objects)
 colors={k:palette[i%len(palette)] for i,k in enumerate(labels)}
 w,h=row['image_size'].values()
 title='已构图' if complete else '未构图'
 img='inputs/'+row['image']
 doc.append(f'<article id="{key}"><h2>{key} <small>{title} · {len(objects)} 个对象</small></h2><p lang="en">{escape(row["question"])}</p><div class="grid"><div><input type="checkbox" checked id="show{key}"><label for="show{key}">显示提取框</label>　<a href="{img}">原图 {w} × {h}</a><div class="pic"><img src="{img}" width="{w}" height="{h}" style="height:auto" loading="lazy" alt="{key}"><svg viewBox="0 0 {w} {h}">')
 entries=[]
 for j,o in enumerate(objects,1):
  x,y,r,t=o['bbox']; c=colors[o['category']]
  text=escape(f"{j} · {o['category']} · {o['id']}")
  fs=max(10,round(w/65))
  doc.append(f'<rect x="{x}" y="{y}" width="{r-x}" height="{t-y}" stroke="{c}"><title>{text}</title></rect><text x="{x}" y="{max(y-3,fs)}" font-size="{fs}">{j}</text>')
  attrs=' · '.join(f'{k}={round(v,3) if isinstance(v,float) else v}' for k,v in o['attributes'].items() if v is not None)
  src=', '.join(m['tool'] for m in o['measurements'])
  entries.append(f'<details><summary><em style="background:{c}"></em> {text}</summary>原图框 {str([round(z,2) for z in o["bbox"]])}<br>来源 {escape(src)}<br>{escape(attrs)}</details>')
 doc.append('</svg></div></div><aside>')
 if key in review:
  d=review[key]
  doc.append('<b>'+escape(d['verdict'])+'</b><p>'+escape(d['result'])+'</p>')
  if d.get('cause'): doc.append('<strong>错误原因概述</strong><p>'+escape(d['cause'])+'</p>')
 doc.append(f'<p><a href="{folder}/upstream/trace.json">决策记录</a>　<a href="{folder}/upstream/{name}">提取结果</a>　')
 if complete: doc.append(f'<a href="{folder}/transition/graph.json">空间图</a>')
 doc.append('</p><div class="list">'+''.join(entries)+'</div></aside></div></article>')
(b/'evidence.html').write_text(''.join(doc)+'</main></html>')
