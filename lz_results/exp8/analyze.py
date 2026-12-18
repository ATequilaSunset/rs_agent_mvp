"""Inspect this experiment after inference; never changes model inputs or outputs."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
RUN = BASE/'run_001'
os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image

from rs_agent.spatial_graph import mask_geometry
from rs_agent.upstream_cli import validate_upstream_run

EXPECTED = {
    'thinkgeo_q0016': {'tenniscourt': {'bbox'}, 'baseballfield': {'bbox'}},
    'thinkgeo_q0138': {'vehicle': {'bbox', 'mask', 'area_px2'}},
    'thinkgeo_q0372': {'basketballcourt': {'bbox', 'color'}},
}


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def intrinsic_label(obj):
    value = obj['attributes'].get('color', obj['attributes'].get('fuselage_color'))
    area = obj['attributes'].get('area_px2')
    text = obj['id']+' | '+obj['category']
    if value is not None:
        text += ' | '+value
    if area is not None:
        text += f' | {area} px^2'
    return text


def visualize(sid, extraction, status):
    objects = extraction['objects']
    image = np.asarray(Image.open(extraction['image']['path']).convert('RGB'))
    palette = plt.get_cmap('tab10')
    categories = {c: palette(i%10) for i, c in enumerate(sorted({o['category'] for o in objects}))}
    size = {k: extraction['image'][k] for k in ('width','height')}
    masks = {}
    for obj in objects:
        measured = next((m for m in obj['measurements'] if m['tool']=='segment_objects'), None)
        if measured:
            _, attrs, mask = mask_geometry(measured['detection'], size, return_mask=True)
            assert attrs['area_px2'] == obj['attributes']['area_px2']
            masks[obj['id']] = mask
    fig, ax = plt.subplots(figsize=(10, 9))
    ax.imshow(image)
    for obj in objects:
        x1,y1,x2,y2 = obj['bbox']
        color = categories[obj['category']]
        if obj['id'] in masks:
            rgba = np.zeros((*image.shape[:2],4))
            rgba[masks[obj['id']]] = [*color[:3], .45]
            ax.imshow(rgba)
        ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.8))
        ax.text(x1,max(0,y1-5),intrinsic_label(obj),color='white',fontsize=8,
                bbox={'facecolor':'#152331','alpha':.9,'pad':3,'edgecolor':'none'})
    ax.set_title(f'{sid} | {status} | all retained candidates (predictions)',fontsize=12)
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(BASE/'figures'/(sid+'_objects.png'),dpi=180,bbox_inches='tight')
    plt.close(fig)
    if masks:
        cols = min(4,len(masks))
        rows = math.ceil(len(masks)/cols)
        fig, axes = plt.subplots(rows,cols,figsize=(4*cols,4*rows),squeeze=False)
        for ax in axes.flat:
            ax.axis('off')
        for ax,obj in zip(axes.flat,[o for o in objects if o['id'] in masks]):
            x1,y1,x2,y2 = obj['bbox']
            dx,dy = max(10,(x2-x1)*.4),max(10,(y2-y1)*.4)
            region = [max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),
                      min(size['width'],math.ceil(x2+dx)),min(size['height'],math.ceil(y2+dy))]
            left,top,right,bottom = region
            ax.imshow(image[top:bottom,left:right])
            local = masks[obj['id']][top:bottom,left:right]
            rgba = np.zeros((*local.shape,4));rgba[local]=[1,.2,.1,.4]
            ax.imshow(rgba)
            ax.set_title(obj['id']+f" | mask area = {int(local.sum())} px^2")
        fig.suptitle(sid+' | actual SAM3 masks; zooms are for review only')
        fig.tight_layout()
        fig.savefig(BASE/'figures'/(sid+'_mask_zooms.png'),dpi=180,bbox_inches='tight')
        plt.close(fig)
    crops = {}
    for path in sorted((RUN/'samples'/sid/'upstream').glob('round_*/perception/*/crop.png')):
        crops[path.parent.name] = path
    if crops:
        cols = min(4,len(crops)); rows = math.ceil(len(crops)/cols)
        fig,axes = plt.subplots(rows,cols,figsize=(4*cols,4*rows),squeeze=False)
        for ax in axes.flat:
            ax.axis('off')
        lookup={o['id']:o for o in objects}
        for ax,(oid,path) in zip(axes.flat,crops.items()):
            with Image.open(path) as im:
                ax.imshow(im)
            ax.set_title(intrinsic_label(lookup[oid]),fontsize=9,wrap=True)
        fig.suptitle(sid+' | actual VLM crop inputs; predictions added after inference')
        fig.tight_layout()
        fig.savefig(BASE/'figures'/(sid+'_color_crops.png'),dpi=180,bbox_inches='tight')
        plt.close(fig)


def main():
    report = read(RUN/'report.json')
    selection = read(BASE/'selection.json')
    assert len(report['cases']) == 3
    (BASE/'figures').mkdir(exist_ok=True)
    validation = validate_upstream_run(RUN)
    write(BASE/'independent_validation.json',validation)
    before = read(BASE/'source_before.json')
    changed = [name for name,h in before.items() if digest(ROOT/name)!=h]
    assert not changed, changed
    cases=[]
    for recorded in report['cases']:
        sid=recorded['sample_id']; folder=RUN/'samples'/sid
        status=read(folder/'upstream/status.json')
        extraction_file=folder/'upstream'/('extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json')
        extraction=read(extraction_file)
        trace=read(folder/'upstream/trace.json')
        assert status['downstream_called'] is False
        expected=EXPECTED[sid]
        declared={r['category']:set(r['attributes']) for r in status['requirements']}
        planning_missing=[{'category':c,'attribute':a} for c,attrs in expected.items() for a in sorted(attrs) if a not in declared.get(c,set())]
        evidence_missing=[]
        for category,attrs in expected.items():
            candidates=[o for o in extraction['objects'] if o['category']==category]
            if not candidates:
                evidence_missing.append({'category':category,'code':'category_missing'})
            for obj in candidates:
                for name in sorted(attrs):
                    if obj['attribute_status'].get(name)!='available':
                        evidence_missing.append({'object_id':obj['id'],'attribute':name,'status':obj['attribute_status'].get(name,'unknown')})
        requests=list((folder/'upstream').glob('round_*/decision/request.json'))+list((folder/'upstream').glob('round_*/perception/**/generation/request.json'))
        responses=[p.with_name('response.json') for p in requests]
        counters=status['counters']
        assert len(requests)==counters['backend_generation_requests']
        graph=read(folder/'transition/graph.json') if (folder/'transition/graph.json').exists() else None
        case={**status,'transition_passed':graph is not None,'graph_relations':len(graph['V']) if graph else None,
              'planning_missing_expected_attributes':planning_missing,'expected_evidence_missing':evidence_missing,
              'task_evidence_passed':status['status']=='completed' and not planning_missing and not evidence_missing,
              'raw_requests_saved':len(requests),'normal_generation_responses':sum(p.is_file() and read(p).get('complete') is True for p in responses),
              'category_counts':dict(Counter(o['category'] for o in extraction['objects'])),
              'actions':[{'round':r['round'],'decision':r.get('decision'),'execution':r.get('execution'),'error':r.get('error'),'finish_accepted':r.get('finish_accepted',False)} for r in trace['rounds']],
              'object_attributes':[{'id':o['id'],'category':o['category'],'bbox':o['bbox'],'attributes':o['attributes'],'attribute_status':o['attribute_status']} for o in extraction['objects']]}
        if graph:
            assert len(graph['E'])==len(extraction['objects'])
        visualize(sid,extraction,status['status'])
        cases.append(case)
    # Reference data is read only here, after all three cases have finished.
    references=read(selection['source_dataset'])
    selected={s['sample_id']:s for s in selection['samples']}
    reference_summary={sid:{'gt_answer':references[s['source_key']].get('gt_answer'),
        'evaluation':references[s['source_key']].get('evaluation')} for sid,s in selected.items()}
    write(BASE/'offline_reference.json',{'scope':'Post-inference reference for manual review only; never used by upstream',
          'reference_sha256':digest(selection['source_dataset']),'samples':reference_summary})
    summary={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'scope':'upstream acquisition plus existing spatial_v2 transition',
             'physical_gpus':[3,6,2,7],'source_unchanged':True,'independent_validation':validation,
             'completed':sum(c['status']=='completed' for c in cases),'task_evidence_passed':sum(c['task_evidence_passed'] for c in cases),
             'cases':cases,'downstream_model_calls':0,'sampling':'three purposively selected cases; not a random accuracy estimate',
             'reference_usage':'offline reference loaded after inference; no reference outputs enter the model'}
    write(BASE/'summary.json',summary)
    totals=[sum(c['counters'].get(k,0) for c in cases) for k in ('main_decision_requests','vision_generation_requests','external_tool_calls')]
    fig,ax=plt.subplots(figsize=(7,3.8))
    ax.bar(['Planner generations','Visual generations','External tool calls'],totals,color=['#31688e','#35b779','#fdae61'])
    for i,v in enumerate(totals):ax.text(i,v+.1,str(v),ha='center')
    ax.set_title('exp8 | actual request counts across three cases');ax.set_ylim(0,max(totals+[1])*1.2+1)
    fig.tight_layout();fig.savefig(BASE/'figures/request_counts.png',dpi=180);plt.close(fig)
    print(json.dumps({'completed':summary['completed'],'task_evidence_passed':summary['task_evidence_passed'],'validation':validation,
        'cases':[{k:c[k] for k in ('sample_id','status','category_counts','counters','failure','planning_missing_expected_attributes','expected_evidence_missing')} for c in cases]},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
