"""Plot this run's detections in matching scene coordinates, after inference."""
import json, math, hashlib, os, sys
from pathlib import Path
from PIL import Image
base=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(base.parents[2]/'.cache/matplotlib'))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patches, font_manager, patheffects
def read(p):
    return json.loads(p.read_text())
run=base/sys.argv[1]
extra=base/'definition_001'
cases=read(base/'plan.json')['cases']
log=read(run/'execution.json')
second=read(extra/'execution.json')
assert 'end' in log and 'end' in second
font=font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
bold=font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
fig=plt.figure(figsize=(13.8,11.65),dpi=110,facecolor='#f6f8fa')
def label(x,y,t,n=13,col='#162a3f',heavy=False,align='left'):
    fig.text(x,y,t,fontproperties=bold if heavy else font,fontsize=n,color=col,ha=align,va='center')
def box(ax,b,color,dashed=False):
    x,y,r,s=b
    rec=patches.Rectangle((x,y),r-x,s-y,fill=False,linewidth=2.1,edgecolor=color,linestyle='--' if dashed else '-')
    rec.set_path_effects([patheffects.Stroke(linewidth=4, foreground='#071725',alpha=0.8),patheffects.Normal()])
    ax.add_patch(rec)
def panel(left,top,im):
    ax=fig.add_axes([left,top-.36,.304,.36],facecolor='#e9eff3')
    ax.imshow(im,extent=(0,im.width,im.height,0))
    ax.set_xlim(0,im.width)
    ax.set_ylim(im.height,0)
    ax.set_axis_off()
    return ax
label(.028,.964,'Qwen4 环岛定位对照',21,heavy=True)
label(.97,.962,'每次只请求 roundabout   /   黄色虚线表示裁剪范围',13,'#475e73',align='right')
summary={}
prompts=set()
for row,(q,s) in enumerate(cases.items()):
    y=.884-.428*row
    crop=Image.open(s['crop'])
    full=Image.open(s['original'])
    roi=s['roi_xyxy']
    for left,mode,title,defined in [(.028,'original',q+'   原图',False),(.348,'crop','裁剪图',False),(.668,'crop','裁剪图 + 环岛定义',True)]:
        k=q+'_'+mode
        result=(second if defined else log)['results'][k]
        directory=(extra if defined else run)/k
        entry=summary[k+('_defined' if defined else '')]={}
        req=read(directory/'generation/request.json')
        assert req['image_sha256']==s[mode+'_sha256']==hashlib.sha256(Path(s[mode]).read_bytes()).hexdigest()
        if defined:
            assert req['user_prompt'].startswith(second['definition'])
            req['user_prompt']=req['user_prompt'][len(second['definition']):]
        prompts.add(json.dumps([req[f] for f in ('system_prompt','user_prompt','output_schema','max_new_tokens','enable_thinking','do_sample')],sort_keys=True))
        ax=panel(left,y,crop if mode=='crop' else full)
        if mode=='original':
            box(ax,roi,'#ffdf56',True)
        if 'error' in result:
            entry['error']=result['error']
            label(left,y+.023,title+'   请求失败',14,'#b53736',True)
            continue
        obs=read(directory/'observation.json')
        resp=read(directory/'generation/response.json')
        assert resp['complete'] and read(directory/'generation/structured_output.json')['grammar_terminated']
        assert len(json.loads(resp['content'])['detections'])==len(obs['detections'])
        assert result['vision_generation_requests']==1 and result['detections']==len(obs['detections'])
        entry['visual_evidence']=obs['visual_evidence']
        entry['boxes']=[]
        for i,det in enumerate(obs['detections']):
            shift=roi[:2] if mode=='crop' else [0,0]
            b=[v+shift[j%2] for j,v in enumerate(det['bbox'])]
            assert b==result['original_boxes'][i] and det['category']=='roundabout'
            local=det['bbox']
            center=[(b[i]+b[i+2])/2 for i in range(2)]
            offset=math.dist(center,s['manual_island_center'])
            entry['boxes'].append(dict(original_xyxy=b,center=center,center_error_px=offset))
            box(ax,local,'#44ffd0')
            ax.plot(center[0]-shift[0],center[1]-shift[1],'o',markersize=6,markeredgecolor='#0c2435',markerfacecolor='#44ffd0')
        n=len(entry['boxes'])
        label(left,y+.023,title+'   '+str(n)+' 个框',14,'#00745f' if n else '#a2472c',True)
assert len(prompts)==1
legend='绿色实线为模型检测框，圆点为框中心。' if any(e.get('boxes') for e in summary.values()) else '六次检测均返回空列表。'
label(.03,.044,'左、中两列使用项目原提示。右列在同一裁剪图上补充环岛定义与框选要求。'+legend,12,'#3d5363')
fig.savefig(base/'comparison.png')
(base/'measurements.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(summary,indent=2,ensure_ascii=False))
