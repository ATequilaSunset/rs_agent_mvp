"""Read-only scientific diagnosis; erosion/resize panels are hypotheses, not GT."""
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
EXP=BASE.parent
RUN=EXP/'run_002/samples/thinkgeo_q0138'
DATA=Path('/data/lz/Bench/ThinkGeo')
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle,Patch
from matplotlib.lines import Line2D
import numpy as np
from scipy import ndimage
from PIL import Image

FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font_manager.fontManager.addfont(FONT)
plt.rcParams.update({'font.family':[font_manager.FontProperties(fname=FONT).get_name(),'DejaVu Sans'],
                     'axes.unicode_minus':False,'font.size':10})


def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def main():
    original_data=DATA/'ThinkGeoBench.json'
    subset_data=DATA/'RGB_non_disaster/ThinkGeoBench.json'
    records=read(subset_data)
    reference=records['138']
    original=DATA/'image/P0206.png'
    subset=DATA/'RGB_non_disaster/image/P0206.png'
    input_path=EXP/'inputs/images/q0138.png'
    image=np.asarray(Image.open(input_path).convert('RGB'))
    observation=read(RUN/'upstream/round_02/observation.json')
    det=observation['detections'][0]
    mask_path=Path(det['mask_path'])
    with np.load(mask_path,allow_pickle=False) as f:mask=f['mask'].astype(bool)
    h,w=mask.shape
    assert image.shape[:2]==mask.shape==(1327,1164)
    assert sha(original)==sha(subset)==sha(input_path)==observation['image_sha256']
    assert reference==read(original_data)['138']
    ys,xs=np.nonzero(mask)
    bbox=[int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1]
    area=int(mask.sum());assert area==669==det['mask_area_px']
    reference_count=int(next(d['content']['content'] for d in reference['dialogs']
        if d.get('role')=='tool' and d.get('name')=='SegmentObjectPixels'))
    assert reference_count==409
    gsd=.1403
    raw=read(RUN/'upstream/round_02/tool/raw_predictions.json')
    extraction=read(RUN/'upstream/extraction_results.json')
    graph=read(RUN/'transition/graph.json')
    values={'binary_mask_recount':area,'raw_predictions':raw['detections'][0]['mask_area_px'],
            'tool_observation':det['mask_area_px'],'extraction_results':extraction['objects'][0]['attributes']['area_px2'],
            'spatial_v2_graph':graph['E'][0]['attributes']['area_px2']}
    assert set(values.values())=={669}
    distance=ndimage.distance_transform_edt(mask)
    erosion=[{'radius_original_pixels':r,'area_px2':int((distance>r).sum())} for r in range(6)]
    inside=distance>3
    removed=mask & ~inside
    resized=[]
    for name,nw,nh in [('square_1008',1008,1008),('square_1024',1024,1024),
                        ('long_side_1024',round(w*1024/max(w,h)),round(h*1024/max(w,h)))]:
        resized_mask=np.asarray(Image.fromarray(mask).resize((nw,nh),Image.Resampling.NEAREST))
        resized.append({'simulation':name,'width':nw,'height':nh,'area_px2':int(resized_mask.sum()),
                        'continuous_area_px2':area*nw*nh/(w*h)})
    required_scale=math.sqrt(reference_count/area)
    row_counts=[{'y':y,'count':int(mask[y].sum())} for y in range(bbox[1],bbox[3])]
    files=[original_data,subset_data,original,subset,input_path,mask_path,
           RUN/'upstream/round_02/observation.json',RUN/'upstream/extraction_results.json',RUN/'transition/graph.json']
    before={str(p):sha(p) for p in files}
    pipeline_paths=list((ROOT/'src/rs_agent').glob('*.py'))+list((ROOT/'prompts').glob('*.txt'))+list((ROOT/'configs').glob('*'))
    pipeline_before={str(p):sha(p) for p in pipeline_paths if p.is_file()}

    roi=(450,394,516,444)
    def raw_panel(ax,title):
        l,t,r,b=roi
        ax.imshow(image,interpolation='nearest')
        ax.set_xlim(l-.5,r-.5);ax.set_ylim(b-.5,t-.5)
        ax.set_xticks(np.arange(l,r,10));ax.set_yticks(np.arange(t,b,5))
        ax.grid(alpha=.15);ax.set_xlabel('原图 x / 像素');ax.set_ylabel('原图 y / 像素');ax.set_title(title)

    fig,axes=plt.subplots(2,2,figsize=(13,11),layout='constrained')
    axes[0,0].imshow(image,interpolation='nearest')
    axes[0,0].set_xlim(400,570);axes[0,0].set_ylim(495,365)
    axes[0,0].add_patch(Rectangle((roi[0],roi[1]),roi[2]-roi[0],roi[3]-roi[1],fill=False,edgecolor='#ffc400',lw=1.5))
    axes[0,0].set_title('A 目标所在上下文；黄色框为放大区域')
    raw_panel(axes[0,1],'B 原始像素放大，无掩码覆盖')
    raw_panel(axes[1,0],'C 红线：实际 SAM3 掩码；黄色虚线：HBB 框')
    axes[1,0].contour(mask,levels=[.5],colors=['#f32232'],linewidths=1.3)
    hb=observation['parameters']['box_prompts'][0]['bbox']
    axes[1,0].add_patch(Rectangle((hb[0],hb[1]),hb[2]-hb[0],hb[3]-hb[1],fill=False,edgecolor='#e4ac00',lw=1.2,linestyle='--'))
    ax=axes[1,1];l,t,r,b=roi
    ax.imshow(mask[t:b,l:r],cmap='Blues',interpolation='nearest',vmin=0,vmax=1,extent=[l-.5,r-.5,b-.5,t-.5])
    ax.set_title('D 原图网格上的二值掩码：669 像素²')
    ax.set_xticks(np.arange(l,r,10));ax.set_yticks(np.arange(t,b,5));ax.grid(alpha=.2)
    ax.text(.03,.03,'外接框 36×22＝792 像素²\n掩码实际占 84.5%\n参考仅提供 409 标量，无边界可叠加',transform=ax.transAxes,fontsize=10,
            bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
    fig.suptitle('q0138：先核对原始像素与真实掩码，避免仅凭面积数字判错',fontsize=17)
    fig.savefig(BASE/'01_pixel_audit.png',dpi=180);plt.close(fig)

    fig,axes=plt.subplots(1,3,figsize=(17,5.6),layout='constrained')
    raw_panel(axes[0],'A 红：669 原掩码；蓝：内缩 3 像素后的 408')
    axes[0].contour(mask,levels=[.5],colors=['#e52937'],linewidths=1.25)
    axes[0].contour(inside,levels=[.5],colors=['#0797e3'],linewidths=1.25)
    axes[0].legend(handles=[Line2D([0],[0],color='#e52937',label='真实 SAM3 边界'),
                             Line2D([0],[0],color='#0797e3',label='诊断用内缩边界；不是参考掩码')],loc='lower left',fontsize=8)
    l,t,r,b=roi
    rgba=np.zeros((b-t,r-l,4));rgba[removed[t:b,l:r]]=[1,.6,.05,1];rgba[inside[t:b,l:r]]=[.05,.55,.9,1]
    axes[1].imshow(rgba,interpolation='nearest',extent=[l-.5,r-.5,b-.5,t-.5]);axes[1].set_title('B 三像素边界带含 261 像素')
    axes[1].legend(handles=[Patch(color='#ff990d',label='诊断内缩移除 261'),Patch(color='#0d8ce6',label='剩余内部 408')],fontsize=9)
    axes[1].set_xlabel('原图 x / 像素');axes[1].set_ylabel('原图 y / 像素')
    axes[2].plot([x['radius_original_pixels'] for x in erosion],[x['area_px2'] for x in erosion],marker='o',color='#2374af')
    for e in erosion:axes[2].annotate(str(e['area_px2']),(e['radius_original_pixels'],e['area_px2']),xytext=(0,8),textcoords='offset points',ha='center')
    axes[2].axhline(reference_count,color='#dc412f',ls='--',label='参考标量 409')
    axes[2].set_xlabel('诊断性内缩半径 / 原图像素');axes[2].set_ylabel('剩余像素数');axes[2].set_title('C 小目标对边界位置非常敏感');axes[2].legend();axes[2].grid(alpha=.2)
    fig.suptitle('边界敏感性演示：约 3 像素差异可解释面积差幅；不构造或冒充 GT',fontsize=16)
    fig.savefig(BASE/'02_boundary_sensitivity.png',dpi=180);plt.close(fig)

    fig,axes=plt.subplots(1,3,figsize=(17,5.6),layout='constrained')
    labels=['参考工具\n原尺度未记录','SAM3\n原图网格','现有掩码\n转长边 1024','现有掩码\n转 1008 方形']
    counts=[409,669,resized[-1]['area_px2'],resized[0]['area_px2']]
    bars=axes[0].bar(labels,counts,color=['#d66537','#2d83b9','#999999','#bbbbbb'])
    for bar,n in zip(bars,counts):axes[0].text(bar.get_x()+bar.get_width()/2,n+8,str(n),ha='center')
    axes[0].set_ylim(0,780);axes[0].set_ylabel('像素数');axes[0].set_title('A 缩放模拟只改变计数网格')
    axes[0].text(.04,.95,'灰柱仅为缩放假设演示\n未重跑模型，也不证明参考曾缩放',va='top',transform=axes[0].transAxes,fontsize=9)
    px=np.arange(300,801);number=np.floor(40/(px*gsd**2)).astype(int)
    axes[1].step(px,number,where='mid',color='#4a6684')
    for p,c,label in [(409,'#d66537','参考：409 → 4 辆'),(669,'#2d83b9','本次证据演算：669 → 3 辆')]:
        n=math.floor(40/(p*gsd**2));axes[1].scatter([p],[n],color=c,s=60,zorder=3)
        axes[1].annotate(label,(p,n),xytext=(-25,22),textcoords='offset points',color=c,fontsize=9)
    axes[1].set_xlabel('车辆面积 / 原图像素²');axes[1].set_ylabel('floor(40 / 面积平方米)');axes[1].set_title('B 仅做算术演算，未调用下游');axes[1].grid(alpha=.2)
    axes[2].axis('off')
    axes[2].text(0,.98,'已证实\n• 原始母集与子集记录、图片一致\n• 669 在掩码、工具、上游、图中一致\n• 两组 GSD² 换算及 floor 均正确\n\n未能核实\n• 409 对应哪条车辆边界\n• 参考工具的输入/计数分辨率\n• 参考工具的模型与阈值\n\n可疑 ≠ 已证明参考有错\nSAM3 自身边界也需要独立核验',va='top',fontsize=12,linespacing=1.5)
    fig.suptitle('q0138：差异集中在面积观测，不在单位换算或协议传递',fontsize=16)
    fig.savefig(BASE/'03_scale_and_answer.png',dpi=180);plt.close(fig)

    reference_trace={key:{'question':records[key]['dialogs'][0]['content'],
         'segmentation_calls':[c for d in records[key]['dialogs'] for c in d.get('tool_calls',[]) if c['function']['name']=='SegmentObjectPixels'],
         'segmentation_outputs':[d for d in records[key]['dialogs'] if d.get('role')=='tool' and d.get('name')=='SegmentObjectPixels'],
         'gt_answer':records[key].get('gt_answer')} for key in ('89','138','163')}
    save(BASE/'reference_trace.json',reference_trace)
    after={str(p):sha(p) for p in files}
    assert before==after
    assert pipeline_before=={str(p):sha(p) for p in pipeline_paths if p.is_file()}
    report={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'scope':'offline visualization and scalar provenance analysis; no model calls or pipeline changes',
            'image_shape_wh':[w,h],'bbox_xyxy':bbox,'mask_area_px2':area,'reference_area_px2':reference_count,
            'reference_mask_available_in_question_record':False,'reference_bbox_available_in_question_record':False,
            'reference_resolution_recorded':False,'subset_record_and_parent_identical':True,'input_image_hash_matches_parent':True,
            'stage_area_values':values,'difference_px2':area-reference_count,'relative_to_reference':area/reference_count-1,
            'mask_box_area_px2':(bbox[2]-bbox[0])*(bbox[3]-bbox[1]),'mask_box_fill_fraction':area/((bbox[2]-bbox[0])*(bbox[3]-bbox[1])),
            'gsd_m_per_pixel':gsd,'reference_area_m2':reference_count*gsd**2,'mask_area_m2':area*gsd**2,
            'reference_arithmetic_vehicle_count':math.floor(40/(reference_count*gsd**2)),
            'mask_arithmetic_vehicle_count':math.floor(40/(area*gsd**2)),'counts_are_offline_arithmetic_not_downstream_answers':True,
            'erosion_sensitivity':erosion,'erosion_is_not_ground_truth':True,
            'hypothetical_bottom_strip_y_gte_425_removed':int(mask[425:].sum()),
            'resize_simulations':resized,'reference_scaling_not_proven':True,
            'scale_equating_current_area_to_409':required_scale,'implied_long_side_for_that_scale':max(w,h)*required_scale,
            'row_counts':row_counts,'source_hashes':before,'original_files_unchanged':True,'pipeline_source_unchanged':True,
            'conclusion':'Reference 409 is not pixel-auditable from supplied record. Both reference scale/definition differences and SAM3 boundary excess remain possible; neither is established as sole cause.'}
    save(BASE/'audit.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('row_counts','source_hashes')},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
