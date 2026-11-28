"""Select 50 annotation-derived center-relative tasks; no detector or LLM calls."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

OUT=Path(__file__).resolve().parent
POOL=Path('/tmp/center50_scene_pool.jsonl')
TARGETS={'airplane':6,'vehicle':6,'ship':6,'baseballfield':6,'basketballcourt':6,
         'tenniscourt':6,'storagetank':6,'windmill':6,'bridge':2}
REFS=set(TARGETS)|{'chimney','dam','groundtrackfield','overpass','stadium'}
DIRECTIONS={'left':(-1,0),'right':(1,0),'above':(0,-1),'below':(0,1),
            'left_above':(-1,-1),'right_above':(1,-1),'left_below':(-1,1),'right_below':(1,1)}
QUALITY={'axis_margin_px':8,'reference_extremum_gap_px':20,'minimum_relevant_box_side_px':12,
         'maximum_reference_box_area_fraction':.40,'maximum_relevant_same_class_iou':.20,
         'cutoff_gap_min_px':10,'cutoff_gap_relative':.05,'selected_adjacent_gap_min_px':6,
         'selected_adjacent_gap_relative':.025,'require_ineligible_distractor':True,
         'require_more_eligible_than_top_k':True,'exclude_reference_target_center_containment':True}


def save(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def iou(a,b):
    area=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return area/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-area)


def contains_point(box,point):
    return box[0]<=point[0]<=box[2] and box[1]<=point[1]<=box[3]


def number_key(item):
    return hashlib.sha256(json.dumps(item,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def enumerate_scene(scene):
    if scene['historical_exposure']['prior_samples650_test_image'] and scene['image_id']!='12995':return []
    nodes=scene['nodes'];groups=collections.defaultdict(list)
    for n in nodes:groups[n['category_key']].append(n)
    proposals=[]
    for refcat,refs in groups.items():
        if refcat not in REFS:continue
        references=[]
        if len(refs)==1:references.append((refs[0],'unique',None))
        else:
            for mode,axis,sign in [('top',1,1),('bottom',1,-1),('leftmost',0,1),('rightmost',0,-1)]:
                ranked=sorted(refs,key=lambda n:sign*n['center'][axis])
                gap=abs(ranked[0]['center'][axis]-ranked[1]['center'][axis])
                if gap>=QUALITY['reference_extremum_gap_px']:references.append((ranked[0],mode,gap))
        for reference,mode,reference_gap in references:
            box=reference['bbox'];W,H=scene['image_size']['width'],scene['image_size']['height']
            if reference['min_bbox_side_px']<12 or (box[2]-box[0])*(box[3]-box[1])>.4*W*H:continue
            if scene['image_id']!='12995' and (box[0]<3 or box[1]<3 or box[2]>W-3 or box[3]>H-3):continue
            for targetcat,raw_candidates in groups.items():
                if targetcat not in TARGETS:continue
                candidates=[n for n in raw_candidates if n['id']!=reference['id']]
                if not 3<=len(candidates)<=16:continue
                if any(n['min_bbox_side_px']<12 or n.get('difficult') not in [None,'0',0] or n.get('truncated') not in [None,'0',0] for n in candidates):continue
                if any(n['bbox'][0]<3 or n['bbox'][1]<3 or n['bbox'][2]>W-3 or n['bbox'][3]>H-3 for n in candidates):continue
                if any(contains_point(box,n['center']) or contains_point(n['bbox'],reference['center']) for n in candidates):continue
                relevant=candidates+([reference] if refcat==targetcat else [])
                if any(iou(a['bbox'],b['bbox'])>.2 for i,a in enumerate(relevant) for b in relevant[i+1:]):continue
                for direction,(sx,sy) in DIRECTIONS.items():
                    deltas={n['id']:[n['center'][0]-reference['center'][0],n['center'][1]-reference['center'][1]] for n in candidates}
                    axis_margin=min(abs(delta[axis]) for delta in deltas.values() for axis,sgn in enumerate([sx,sy]) if sgn)
                    if axis_margin<8:continue
                    eligible=[n for n in candidates if all(not sgn or deltas[n['id']][axis]*sgn>0 for axis,sgn in enumerate([sx,sy]))]
                    if not 2<=len(eligible)<len(candidates):continue
                    distances={n['id']:math.dist(n['center'],reference['center']) for n in eligible}
                    base={'image_id':scene['image_id'],'reference_id':reference['id'],'reference_category':refcat,
                          'reference_mode':mode,'reference_extremum_gap_px':reference_gap,
                          'target_category':targetcat,'direction':direction,
                          'candidate_ids':[n['id'] for n in candidates],'eligible_ids':[n['id'] for n in eligible],
                          'candidate_count':len(candidates),'eligible_count':len(eligible),
                          'minimum_axis_margin_px':axis_margin,'same_category':refcat==targetcat,
                          'complexity':'small' if len(nodes)<=8 else 'medium' if len(nodes)<=14 else 'large',
                          'object_count':len(nodes)}
                    min_side=min(n['min_bbox_side_px'] for n in candidates+[reference])
                    score=min(axis_margin,80)/40+min(min_side,100)/50+min(reference_gap or 100,100)/100
                    if 2<=len(eligible)<=5:
                        p={**base,'task_type':'relative_position','rank':None,'top_k':None,
                           'answer_ids':[n['id'] for n in eligible],'cutoff_gap_px':None,'minimum_answer_distance_gap_px':None,
                           'quality_score':score}
                        p['proposal_id']=number_key(p)[:20];proposals.append(p)
                    for rank in ['nearest','farthest']:
                        ranked=sorted(eligible,key=lambda n:distances[n['id']],reverse=rank=='farthest')
                        for k in [1,2,3]:
                            if len(ranked)<=k:continue
                            gap=abs(distances[ranked[k]['id']]-distances[ranked[k-1]['id']])
                            if gap<max(10,.05*distances[ranked[k-1]['id']]):continue
                            pairs=[abs(distances[ranked[j]['id']]-distances[ranked[j-1]['id']]) for j in range(1,k)]
                            if any(g<max(6,.025*min(distances[ranked[j]['id']],distances[ranked[j-1]['id']])) for j,g in enumerate(pairs,1)):continue
                            p={**base,'task_type':'directional_distance_top_k','rank':rank,'top_k':k,
                               'answer_ids':[n['id'] for n in ranked[:k]],'cutoff_gap_px':gap,
                               'minimum_answer_distance_gap_px':min(pairs) if pairs else None,
                               'quality_score':score+min(gap,150)/150}
                            p['proposal_id']=number_key(p)[:20];proposals.append(p)
    # Avoid several inferior reference descriptions for the same task stratum/image.
    best={}
    for p in proposals:
        key=(p['image_id'],p['target_category'],p['direction'],p['task_type'],p['rank'],p['top_k'],p['same_category'])
        if key not in best or p['quality_score']>best[key]['quality_score']:best[key]=p
    return list(best.values())


def quotas():
    q={('class',c):n for c,n in TARGETS.items()}
    q.update({('type','relative_position'):10,('type','nearest'):20,('type','farthest'):20})
    q.update({('direction',d):(7 if d in ['left_below','right_below'] else 6) for d in DIRECTIONS})
    q.update({('k',1):14,('k',2):14,('k',3):12,('k',None):10})
    q.update({('same',True):25,('same',False):25})
    q.update({('complexity','small'):20,('complexity','medium'):20,('complexity','large'):10})
    return q


def features(p):
    return [('class',p['target_category']),('type',p['rank'] or 'relative_position'),
            ('direction',p['direction']),('k',p['top_k']),('same',p['same_category']),('complexity',p['complexity'])]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--ban-images',default='');parser.add_argument('--reselect',action='store_true');args=parser.parse_args()
    if (OUT/'curation/sample_plan.json').exists() and not args.reselect:
        raise FileExistsError('A sample plan exists. Reuse materialize.py or explicitly request --reselect.')
    scenes=[json.loads(line) for line in POOL.read_text().splitlines() if line.strip()]
    banned=set(args.ban_images.split(','))-{''}
    all_proposals=[]
    for index,scene in enumerate(scenes):
        if scene['image_id'] not in banned:all_proposals.extend(enumerate_scene(scene))
        if (index+1)%1000==0:print('enumerated',index+1,'proposals',len(all_proposals),flush=True)
    control=[p for p in all_proposals if p['image_id']=='12995' and p['reference_id']=='o003' and p['reference_mode']=='top' and p['target_category']=='airplane' and p['direction']=='left_below' and p['rank']=='nearest' and p['top_k']==2]
    assert len(control)==1,control
    control=control[0]
    strata=collections.defaultdict(list)
    for p in all_proposals:
        if p['image_id']=='12995' and p is not control:continue
        strata[tuple(features(p))].append(p)
    chosen={control['proposal_id']:control}
    # Keep multiple independent scenes per complete stratum for replacement options.
    for group in strata.values():
        group.sort(key=lambda p:(-p['quality_score'],p['proposal_id']))
        for p in group[:30]:chosen[p['proposal_id']]=p
    proposals=list(chosen.values());q=quotas();keys=list(q);rowindex={key:i for i,key in enumerate(keys)}
    images=sorted({p['image_id'] for p in proposals});image_row={image_id:len(keys)+i for i,image_id in enumerate(images)}
    I=[];J=[];V=[]
    for j,p in enumerate(proposals):
        for key in features(p):I.append(rowindex[key]);J.append(j);V.append(1.)
        I.append(image_row[p['image_id']]);J.append(j);V.append(1.)
    matrix=coo_matrix((V,(I,J)),shape=(len(keys)+len(images),len(proposals))).tocsc()
    lower=np.array([q[k] for k in keys]+[0]*len(images),dtype=float)
    upper=np.array([q[k] for k in keys]+[1]*len(images),dtype=float)
    lo=np.zeros(len(proposals));hi=np.ones(len(proposals));control_index=next(i for i,p in enumerate(proposals) if p['proposal_id']==control['proposal_id']);lo[control_index]=1
    costs=np.array([-p['quality_score']+int(p['proposal_id'][:5],16)/16**5*.05 for p in proposals])
    print('milp_variables',len(proposals),'images',len(images),'constraints',len(lower),flush=True)
    solution=milp(costs,integrality=np.ones(len(proposals)),bounds=Bounds(lo,hi),constraints=LinearConstraint(matrix,lower,upper),options={'time_limit':90,'mip_rel_gap':.005})
    if solution.x is None:raise RuntimeError(solution.message)
    selected=[p for p,x in zip(proposals,solution.x) if x>.5]
    assert len(selected)==50 and len({p['image_id'] for p in selected})==50
    for key,n in q.items():assert sum(key in features(p) for p in selected)==n,(key,n)
    selected.sort(key=lambda p:int(p['image_id']))
    scene_by_id={s['image_id']:s for s in scenes}
    curation=OUT/'curation';curation.mkdir(parents=True,exist_ok=True)
    save(curation/'quality_rules.json',QUALITY)
    save(curation/'selection_algorithm.json',{'seed':'deterministic SHA256 tie-break','source':'original DIOR test HBB XML, no old generated answers/predictions','proposal_count':len(all_proposals),'retained_solver_variable_count':len(proposals),'solver_message':solution.message,'solver_status':int(solution.status),'solver_gap':getattr(solution,'mip_gap',None),'quotas':{str(k):v for k,v in q.items()},'banned_image_ids':sorted(banned),'control_image_id':'12995','all_question_labels_computed_from_center_geometry':True})
    save(curation/'sample_plan.json',[{'task':p,'scene':scene_by_id[p['image_id']]} for p in selected])
    # Reserved alternatives are curation metadata, not extra dataset samples.
    Path('/tmp/center50_proposals.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in proposals))
    shutil_source=Path('/tmp/center50_source_audit.json')
    if shutil_source.exists():save(curation/'source_audit.json',json.loads(shutil_source.read_text()))
    print(json.dumps({'selected_count':len(selected),'class_counts':dict(collections.Counter(p['target_category'] for p in selected)),'image_ids':[p['image_id'] for p in selected]},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
