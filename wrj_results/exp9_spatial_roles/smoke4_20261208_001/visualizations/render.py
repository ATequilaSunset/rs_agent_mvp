"""Offline visual review of saved Exp9 outputs, with accepted/raw predictions separated."""
from pathlib import Path
import hashlib,html,json,re
from PIL import Image,ImageDraw,ImageFont
ROOT=Path('/data/lz/pythonProjects/RS_Agent_MVP')
OUT=Path(__file__).resolve().parent; RUN=OUT.parent
frozen=ROOT/'dataset/DIOR_unified_spatial/benchmark_77/versions/fixed_20261208_001'
read=lambda p:json.loads(p.read_text(encoding='utf-8'))
images={r['image_id']:r for r in map(json.loads,(frozen/'images.jsonl').read_text().splitlines())}
review=read(RUN/'smoke_review.json'); gold=read(RUN/'recovered_benchmark_evaluation.json')
gold_rows={r['sample_id']:r for r in gold['groups']['A_full']['rows']}
conds=['A_full','B_landmark','C_optimized']
status_names={'completed':'通过图内校验','invalid_answer_response':'输出校验失败','context_overflow':'上下文超限','landmark_insufficient_evidence':'地标校验拒绝','landmark_ambiguous':'地标歧义'}
colors={'normal':'#bfc4cc','gold':'#e95bfa','landmark':'#f9dd4a','accepted':'#35e075','raw':'#fc9638','candidate':'#38d5fb','rejected':'#f9dd4a'}
fontpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
boldpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def font(sz,bold=False):return ImageFont.truetype(boldpath if bold else fontpath,sz,index=2)
F_TITLE=font(36,True); F_HEAD=font(28,True); F=font(22); FF=font(19); FLABEL=font(15,True)
SIDE=650; GAP=13; M=20; TOP=128; H=SIDE+96; WIDTH=3*SIDE+2*GAP+2*M; HEIGHT=TOP+2*H+GAP+M

def rect(draw,box,color,width=3,dashed=False):
    x1,y1,x2,y2=box
    if not dashed:draw.rectangle(box,outline=color,width=width);return
    for a,b in [(x1,x2)]:
        for x in range(int(a),int(b)+1,14):
            draw.line([(x,y1),(min(x+8,b),y1)],fill=color,width=width);draw.line([(x,y2),(min(x+8,b),y2)],fill=color,width=width)
    for y in range(int(y1),int(y2)+1,14):
        draw.line([(x1,y),(x1,min(y+8,y2))],fill=color,width=width);draw.line([(x2,y),(x2,min(y+8,y2))],fill=color,width=width)

def overlay(im,things):
    """things: (bbox, label or None, color key, dashed, line width)."""
    result=im.resize((SIDE,SIDE),Image.Resampling.LANCZOS).copy();d=ImageDraw.Draw(result);sx=SIDE/im.width;sy=SIDE/im.height
    labels=[]
    for box,label,key,dashed,w in things:
        x1,y1,x2,y2=[max(0,min(SIDE-1,round(v*(sx if i%2==0 else sy)))) for i,v in enumerate(box)]
        col=colors[key];rect(d,(x1,y1,x2,y2),col,w,dashed)
        if label:
            bbox=d.textbbox((0,0),label,font=FLABEL);tw=bbox[2]+5;th=bbox[3]-bbox[1]+5
            tx=max(0,min(x1,SIDE-tw));ty=max(0,y1-th)
            # Keep nearby labels legible by staggering vertical positions.
            options=[y1-th-i*(th+2) for i in range(5)]+[y2+2+i*(th+2) for i in range(4)]+[y1+2]
            for py in options:
                if not 0<=py<=SIDE-th:continue
                if not any(tx < bx+2 and tx+tw+2 > ax and py < by+2 and py+th+2 > ay for ax,ay,bx,by,_,_,_ in labels):ty=py;break
            labels.append((tx,ty,tx+tw,ty+th,label,col,(x1,y1)))
    for tx,ty,x2,y2,label,col,anchor in labels:
        if abs(y2-anchor[1])>5:d.line([(tx, y2),anchor],fill=col,width=1)
        d.rectangle((tx,ty,x2,y2),fill='#161b25');d.text((tx+2,ty-1),label,font=FLABEL,fill=col)
    return result

def parse_raw(content):
    if not isinstance(content,str):return []
    content=content.strip();m=re.fullmatch(r'```(?:json)?\s*\n?(.*?)\n?```',content,re.DOTALL|re.IGNORECASE)
    if m:content=m.group(1)
    try:a=json.loads(content).get('answer')
    except (ValueError,AttributeError):return []
    return [v for v in a if isinstance(v,str)] if isinstance(a,list) else []

def panel(canvas,col,row,im,title,sub):
    x=M+col*(SIDE+GAP);y=TOP+row*(H+GAP);d=ImageDraw.Draw(canvas)
    d.rounded_rectangle((x,y,x+SIDE,y+H),radius=9,fill='#f3f5f7',outline='#c9d1db',width=2)
    d.text((x+12,y+8),title,font=F_HEAD,fill='#142233')
    d.text((x+12,y+48),sub,font=FF,fill='#48596b')
    canvas.paste(im,(x,y+95))

links=[]
for sid,item in review['cases'].items():
    iid=gold_rows[sid]['image_id']; meta=images[iid]; ip=ROOT/meta['image_path'];assert hashlib.sha256(ip.read_bytes()).hexdigest()==meta['image_sha256']
    im=Image.open(ip).convert('RGB');g=read(RUN/'A_full'/'samples'/sid/'input_record.json')['TEXT'];nodes={n['id']:n for n in g['E']};gt=gold_rows[sid]['gold_objects']
    board=Image.new('RGB',(WIDTH,HEIGHT),'#ffffff');draw=ImageDraw.Draw(board)
    draw.text((M,12),f'{iid}  |  {item["query"]}',font=F_TITLE,fill='#152336')
    legend=[('gold','标注目标'),('landmark','已核验地标'),('accepted','已通过图内校验的模型选择'),('raw','未通过校验的原始答案'),('candidate','地标候选'),('rejected','未通过定位校验（虚线）')]
    x=M
    for k,label in legend:
        draw.rectangle((x,79,x+21,100),fill=colors[k],outline='#45505d');draw.text((x+29,73),label,font=FF,fill='#293849');x+=29+draw.textlength(label,font=FF)+30
    base=[(n['bbox'],None,'normal',False,1) for n in nodes.values()]
    panel(board,0,0,im.resize((SIDE,SIDE),Image.Resampling.LANCZOS),'原始遥感图像',f'{im.width} × {im.height} 像素')
    panel(board,1,0,overlay(im,[(n['bbox'],n['id']+' '+n['category'],'normal',False,2) for n in nodes.values()]),'冻结 Graph：全部观测节点',f'E={len(nodes)}，V={len(g["V"])}（图中仅绘制 bbox）')
    panel(board,2,0,overlay(im,[(n['bbox'],n['id']+' '+n['category'],'gold',False,4) for n in gt]),'Ground Truth：标注目标',f'{len(gt)} 个（标注 ID 与预测 Graph ID 不同）')
    for col,c in enumerate(conds):
        d=RUN/c/'samples'/sid;r=read(d/'result.json');ci=item['conditions'][c];raw=parse_raw(ci.get('raw_final_content'));selected=r.get('answer') or [];landmark=set(r.get('landmarks',{}).values());raw_loc=set((r.get('locator_validation') or {}).get('raw_landmarks',{}).values())-landmark
        candidate=set();request=d/'01_landmark'/'request.json'
        if request.exists() and not landmark:
            body=json.loads(read(request)['messages'][1]['content']);candidate={n['id'] for group in body.get('role_candidates',{}).values() for n in group}
        things=list(base)
        for ids,key,dashed,width in [(candidate-raw_loc,'candidate',True,3),(raw_loc,'rejected',True,4),(set(raw)-set(selected),'raw',True,4),(set(selected),'accepted',False,4),(landmark,'landmark',False,4)]:
            for nid in sorted(ids):
                if nid in nodes:things.append((nodes[nid]['bbox'],nid+' '+nodes[nid]['category'],key,dashed,width))
        state=status_names.get(r['status'],r['status']);correct='标注匹配正确' if ci['gold_correct'] else '标注匹配失败';edge=ci['subgraph_edges'];view=f'V={edge}' if edge is not None else ('未执行Step2' if c!='A_full' else f'V={len(g["V"])}')
        status=f'{state} | {correct} | {view}'
        panel(board,col,1,overlay(im,things),{'A_full':'A：完整图','B_landmark':'B：地标筛选','C_optimized':'C：优化筛选'}[c],status)
    dest=OUT/f'{iid}_comparison.png';board.save(dest,optimize=True);links.append((dest.name,item['query']));print(dest.name,board.size)
page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exp9 4题可视化</title><style>body{font-family:system-ui,sans-serif;max-width:1800px;margin:auto;padding:24px;background:#f4f6f8;color:#162335}article{background:white;padding:16px;margin:20px 0;border-radius:12px}img{width:100%;height:auto}a{color:#245cb0}</style><h1>Exp9 — 4题可视化结果</h1><p>基于已保存的真实推理结果离线绘制。绿色为通过图内校验的目标，并不代表与人工标注匹配；橙色为未通过校验的原始模型选择。未生成或拒绝的答案不会被替换。Graph 面板展示融合节点的 bbox，不重新执行检测或推理。</p>'''
for name,q in links:page+=f'<article><h2>{html.escape(q)}</h2><a href="{name}"><img src="{name}" alt="{html.escape(q)}"></a></article>'
(OUT/'index.html').write_text(page,encoding='utf-8')
