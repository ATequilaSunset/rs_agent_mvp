"""Read only the current SR10 outputs after inference and overlay native DIOR axes for review."""
from pathlib import Path
import base64,json,html
out=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
case=out/'run_002/samples/dior-spatial-SR10'
up=case/'upstream'
graph=case/'transition/graph.json'
obs=read(graph)['E'] if graph.exists() else read(up/'extraction_results.partial.json')['objects']
refs=read(out.parents[2]/'dataset/DIOR_spatial_reasoning_pilot/samples/07674/objects.json')['native_obb_objects']
view=base64.b64encode((out/'inputs/images/dior-spatial-SR10.jpg').read_bytes()).decode()
def polygon(corners):
    points=' '.join(f'{x:.2f},{y:.2f}' for x,y in corners)
    return f'<polygon points="{points}" />'
def label(x,y,s):
    return f'<text x="{min(max(4,x),680)}" y="{max(17,y)}">{html.escape(s)}</text>'
pred,boxes,ref,rows=[],[],[],[]
for o in obs:
    if o['category']!='bridge': continue
    a=o['attributes']
    name=o['id']
    x,y,r,b=o['bbox']
    boxes.append(f'<rect x="{x}" y="{y}" width="{r-x}" height="{b-y}"/>'+label(x,y-4,name))
    z='缺少长轴'
    if a.get('axis_orientation_deg') is not None:
        z=f"{a['axis_orientation_deg']:.2f}°"
        corners=a['obb_corners']
        xx,yy=min(corners,key=lambda p:p[0])
        pred.append(polygon(corners)+label(xx,yy-6,f'{name}  {z}'))
    rows.append(f'<tr><td>{name}</td><td>{z}</td><td>{x:.1f}, {y:.1f}, {r:.1f}, {b:.1f}</td></tr>')
for r in refs:
    if r['category']=='bridge':
        ref.append(polygon(r['obb_corners']))
        xx,yy=min(r['obb_corners'],key=lambda p:p[0])
        ref.append(label(xx,yy+26,f"标注 {r['source_obb_index_1based']} · {r['axis_orientation_deg']:.2f}°"))
(out/'sr10.html').write_text(f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SR10 · 桥梁长轴复核</title><style>body{{margin:22px auto;max-width:850px;padding:0 14px;background:#101922;color:#e3ecf1;font:16px/1.6 system-ui}}h1{{font-size:23px}}label{{display:inline-block;cursor:pointer;margin:0 15px 10px 0}}svg{{width:100%;background:#203040}}g{{stroke-width:2.4;fill:none;stroke:currentColor}}text{{stroke:#05141b;stroke-width:4;fill:currentColor;paint-order:stroke;font-size:15px;font-weight:700}}.a{{color:#fdbd4d}}.b{{color:#56e9dd}}.c{{color:#fb8fba}}td,th{{text-align:left;border-bottom:1px solid #3a4a56;padding:6px 12px}}table{{width:100%}}</style>
<h1>SR10　图中的两座桥梁是平行关系么？</h1>
<label class="a"><input type="checkbox" checked onchange="document.querySelector('#a').style.display=this.checked?'':'none'">本轮旋转框</label>
<label class="b"><input type="checkbox" checked onchange="document.querySelector('#b').style.display=this.checked?'':'none'">DIOR 参考旋转框</label>
<label class="c"><input type="checkbox" onchange="document.querySelector('#c').style.display=this.checked?'':'none'">候选定位框</label>
<svg viewBox="0 0 800 800"><image href="data:image/jpeg;base64,{view}" width="800" height="800"/><g id="b" class="b" stroke-dasharray="7 4">{''.join(ref)}</g><g id="c" class="c" style="display:none">{''.join(boxes)}</g><g id="a" class="a">{''.join(pred)}</g></svg>
<p>仅展示桥梁候选。角度取原图坐标中的无向长轴，按 180° 取模。青色虚线仅供事后复核，未用于推理。</p>
<table><tr><th>对象</th><th>长轴</th><th>原图定位框（像素）</th></tr>{''.join(rows) or '<tr><td colspan="3">没有桥梁候选</td></tr>'}</table></html>""")
