"""Score only this live run's upstream observations against independent DIOR labels."""
import json, hashlib, sys, base64
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.optimize import linear_sum_assignment
out = Path(__file__).resolve().parent
root = out.parents[2]
sys.path.insert(0, str(root/'src'))
from rs_agent.geometry import _iou
from rs_agent.spatial_graph import axis_difference
read=lambda p:json.loads(p.read_text())
manifest=read(out/'inputs/manifest.json')
run=out/'run_001'
wanted={'11896':['baseballfield','tenniscourt'],'12091':['basketballcourt','tenniscourt'],
        'SR27':['ship','vehicle'],'SR18':['vehicle','basketballcourt'],'SR22':['airplane'],
        'SR10':['bridge'],'SR24':['basketballcourt','tenniscourt']}
angles={'SR10':'bridge','SR24':'tenniscourt'}

def match(refs, preds):
    if not refs or not preds: return []
    values=np.array([[_iou(r['bbox'],p['bbox']) if r['category']==p['category'] else 0 for p in preds] for r in refs])
    i,j=linear_sum_assignment((values>=.5)*(len(refs)+1+values),maximize=True)
    return [(refs[a],preds[b],float(values[a,b])) for a,b in zip(i,j) if values[a,b]>=.5]

summary={}
for row in read(root/manifest['source']):
    sid=row['sample_id']
    short=sid.split('-')[-1]
    case=run/'samples'/sid
    u=case/'upstream'
    if not (u/'status.json').exists(): continue
    st=read(u/'status.json')
    if st['status']=='completed' and not (case/'transition/graph.json').exists(): continue
    graph=read(case/'transition/graph.json') if st['status']=='completed' else None
    if graph:
        assert graph['schema_version']=='spatial_v2'
        assert all(e['relation']=='dist_center_px' for e in graph['V'] if e['relation'].startswith('dist_'))
        assert graph['metadata']['image_sha256']==manifest['images'][sid]
        objects=graph['E']
    else: objects=read(u/'extraction_results.partial.json')['objects']
    original=Path(row['image'])
    assert hashlib.sha256(original.read_bytes()).hexdigest()==manifest['images'][sid]
    refs=[]
    if short=='SR10':
        for r in read(original.parent/'objects.json')['native_obb_objects']:
            if r['category']=='bridge':
                refs.append(dict(r,bbox=r['envelope'],id='obb'+str(r['source_obb_index_1based'])))
    else:
        refs=[r for r in read(original.parent/'all_xml_objects.json') if r['category'] in wanted[short]]
    if short=='SR24':
        obbs=read(root/'dataset/DIOR_spatial_reasoning_pilot/samples/13930/objects.json')
        assert obbs['image_sha256']==manifest['images'][sid]
        for r,o,_ in match(refs,[dict(x,bbox=x['envelope']) for x in obbs['native_obb_objects']]):
            if r['category']=='tenniscourt':
                r.update({k:o[k] for k in ['axis_orientation_deg','obb_corners']})
    preds=[o for o in objects if o['category'] in wanted[short]]
    pairs=[]
    for r,o,iou in match(refs,preds):
        pair=dict(ref=r['id'],pred=o['id'],category=r['category'],iou=round(iou,4))
        if r['category']==angles.get(short):
            a=o['attributes'].get('axis_orientation_deg')
            pair['angle_error_deg']=round(axis_difference(r['axis_orientation_deg'],a),3) if a is not None else None
        pairs.append(pair)
    missing=[r['id'] for r in refs if r['id'] not in {x['ref'] for x in pairs}]
    extra=[o['id'] for o in preds if o['id'] not in {x['pred'] for x in pairs}]
    axes=[x for x in pairs if 'angle_error_deg' in x and x['angle_error_deg'] is not None]
    rounds=[]
    for item in read(u/'trace.json')['rounds']:
        d=item.get('decision') or {}
        rounds.append(dict(n=item['round'],action=d.get('name') or d.get('action','invalid_output'),args=d.get('arguments'),error=item.get('error'),failed_finish=item.get('failed_finish_accepted',False)))
    result=dict(id=sid,question=row['question'],status=st['status'],graph=bool(graph),rounds=rounds,
                predicted=dict(Counter(o['category'] for o in preds)),refs=dict(Counter(r['category'] for r in refs)),
                count_all=len(objects),n_edges=len(graph['V']) if graph else 0,revision=graph['metadata']['graph_revision'] if graph else None,
                pairs=pairs,missing=missing,extra=extra,axes_matched=len(axes),axes_required=sum(r['category']==angles.get(short) for r in refs),
                counters=st['counters'],failure=st.get('failure'),requirements=st['requirements'])
    print(short,result['status'],result['predicted'],len(pairs),'/',len(refs),'missing',missing,'extra',extra,'axes',len(axes),'/',result['axes_required'],[x['action'] for x in rounds])
    summary[short]=result
    result['references']=refs
    result['detections']=[dict(id=o['id'],category=o['category'],bbox=o['bbox'],axis=o['attributes'].get('axis_orientation_deg'),obb_corners=o['attributes'].get('obb_corners')) for o in preds]
(out/'review.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
