#!/usr/bin/env python3
"""Post-run only: official, raw-answer-only, and observed-graph diagnostics.

All reference data comes from the finished run's benchmark_evaluation.json and
native saved graph. No gold files are opened independently; no prompts, model
outputs, graph facts, or official scores are altered. The graph-only diagnostic
is not an annotation accuracy metric. It checks the documented public task
semantics against measurements in the observed graph and marks absent or
ambiguous evidence undetermined.
"""
from collections import Counter
from pathlib import Path
import datetime
import json
import math
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'wrj_results/exp9_spatial_roles/expanded20_20261208_001'
DATA = ROOT / 'dataset/DIOR_unified_spatial/expanded20_20261208_001'
CONDITIONS = ('A_full', 'B_landmark', 'C_optimized')
CENTER = {'14431','16236','15347','22570','20496','12938','18673','12995','23241','14525','17617','18655','22071'}
OBB = {'SR10','SR17','SR28'}
SAM3 = {'SR02','SR08','SR12','SR15'}
TERMINAL = {'completed','completed_null','context_overflow','unsupported_query',
            'invalid_landmark_response','deferred_ambiguous','deferred_no_landmark',
            'projection_error','api_error','invalid_answer_response','pipeline_error',
            'locator_preparation_failed','landmark_ambiguous','landmark_no_landmark',
            'landmark_insufficient_evidence','landmark_invalid_binding',
            'landmark_invalid_response','landmark_unsupported_rule','landmark_invalid_graph'}
DIRECTIONS = {'左上方','右上方','左下方','右下方','上方','下方','左侧','右侧'}
EXPECTED_TYPES = {'bboxes':'objects','ordered_bboxes':'objects','count':'count','direction':'direction',
                  'boolean':'boolean','area_px2':'number','area_difference_px2':'number','distance_px':'distance'}
OBSERVED_DISTANCE_TOLERANCE_PX = .05


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def rows(path):
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value):
    try:
        return type(value) in (int,float) and math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def no_duplicate_keys(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError(f'duplicate key: {k}')
        d[k] = v
    return d


def reject_constant(value):
    raise ValueError(f'nonfinite JSON constant: {value}')


def raw_final(result):
    for step in result.get('steps', []):
        if step.get('stage') == 'answer' and step.get('response'):
            choices = step['response'].get('choices', [])
            if choices:
                return choices[0].get('message',{}).get('content')
    return None


def parse_raw(content, kind):
    """Ignore envelope/evidence only, not types or multiple/ambiguous answers."""
    if not isinstance(content,str):
        return None, 'no_answer_request_or_response', None
    text=content.strip()
    fence=re.fullmatch(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```',text,flags=re.S|re.I)
    if fence:
        text=fence.group(1)
    try:
        raw=json.loads(text,object_pairs_hook=no_duplicate_keys,parse_constant=reject_constant)
    except (ValueError,TypeError):
        return None,'invalid_json',None
    if not isinstance(raw,dict):
        return None,'invalid_json_object',raw
    fmt='single_json_fence' if fence else 'json'
    if raw.get('answer_type')!=EXPECTED_TYPES[kind]:
        fmt+='+answer_type_mismatch'
    if 'answer' not in raw:
        return None,'missing_answer_field',raw
    answer=raw['answer']
    if answer is None:
        return None,'null_answer',raw
    if kind in {'bboxes','ordered_bboxes'}:
        valid=isinstance(answer,list) and all(isinstance(i,str) and i for i in answer) and len(set(answer))==len(answer)
    elif kind=='boolean':
        valid=type(answer) is bool
    elif kind=='direction':
        valid=type(answer) is str and answer in DIRECTIONS
    elif kind=='distance_px':
        valid=finite(answer) and answer>=0
    elif kind in {'count','area_px2','area_difference_px2'}:
        valid=type(answer) is int and (answer>=0 or kind=='area_difference_px2')
    else:
        raise ValueError(f'Unknown answer kind {kind}')
    return (answer,fmt,raw) if valid else (None,'invalid_answer_value',raw)


class Undetermined(ValueError):
    pass


def known(condition,message):
    if not condition:
        raise Undetermined(message)


class Observed:
    def __init__(self,graph):
        self.nodes={n['id']:n for n in graph['E']}
        self.edges=graph['V']
        self.policy=graph['metadata'].get('policy',{})

    def group(self, category):
        return [i for i,n in self.nodes.items() if n.get('category')==category]

    def center(self,obj):
        ctr=self.nodes[obj].get('center')
        known(isinstance(ctr,list) and len(ctr)==2 and all(finite(v) for v in ctr), f'missing center {obj}')
        return ctr

    def area(self,obj):
        a=self.nodes[obj].get('attributes',{}).get('area_px2')
        known(type(a) is int and a>0,f'missing positive observed mask area: {obj}')
        return a

    def measured(self,rel,a,b,unit,*,symmetric=False):
        edges=[e for e in self.edges if e['relation']==rel and ((e['source'],e['target'])==(a,b) or
               (symmetric and e.get('symmetric') is True and (e['source'],e['target'])==(b,a)))]
        known(bool(edges) and all(finite(e.get('value')) and e.get('unit')==unit for e in edges),
              f'missing/invalid measured {rel}: {a}->{b}')
        vals=[e['value'] for e in edges]
        known(all(math.isclose(v,vals[0],rel_tol=0,abs_tol=1e-6) for v in vals),f'conflicting {rel}: {a}->{b}')
        return vals[0]

    def direction(self,rel,a,b):
        ax,ay=self.center(a);bx,by=self.center(b)
        expected={'left':ax<bx,'right':ax>bx,'above':ay<by,'below':ay>by}[rel]
        actual=any(e['relation']==rel and (e['source'],e['target'])==(a,b) for e in self.edges)
        known(expected==actual, f'center and direction relation disagree: {a} {rel} {b}')
        return actual

    def distance(self,a,b):
        return self.measured('dist_center_px',a,b,'pixel')

    def angle(self,a,b):
        known(all(self.nodes[i].get('attributes',{}).get('axis_status')=='valid' for i in (a,b)),
              f'missing valid OBB axis: {a}/{b}')
        return self.measured('axis_angle_difference',a,b,'degree',symmetric=True)

    def key(self,obj,attr):
        if attr in ('center.0','center.1'):
            return self.center(obj)[int(attr[-1])]
        if attr=='attributes.area_px2':
            return self.area(obj)
        raise Undetermined(f'unsupported attribute {attr}')


def extremal_candidates(values, order):
    known(bool(values),'no observed candidates')
    known(order in ('min','max') and all(finite(x) for x in values.values()), 'invalid measured extremum')
    v=(max if order=='max' else min)(values.values())
    return [i for i,x in values.items() if x==v]


def rank(g,candidates,ranking,k,ref):
    known(type(k) is int and k>0 and len(candidates)>=k, f'only {len(candidates)} observed matching candidates for requested top-{k}')
    known(ranking in ('nearest','farthest','largest_area'), f'unsupported observed ranking {ranking}')
    vals={i:g.area(i) if ranking=='largest_area' else g.distance(i,ref) for i in candidates}
    ordered=sorted(vals,key=lambda i:vals[i],reverse=ranking in ('farthest','largest_area'))
    if len(ordered)>k:
        known(not math.isclose(vals[ordered[k-1]],vals[ordered[k]],rel_tol=0,abs_tol=1e-6), 'ambiguous top-k boundary tie')
    return ordered[:k],vals


def single_role(g,task):
    known(task.get('status')=='ready' and len(task.get('roles',[]))==1 and not task.get('target_groups'), 'not a single explicit supported observed task')
    r=task['roles'][0]; rule=r['locator_rule']; candidates=g.group(r['category'])
    if 'category_count' in rule:
        known(len(candidates)==rule['category_count'],f'landmark category requires {rule["category_count"]}, observed {len(candidates)}')
    facts={'reference_category':r['category'],'reference_candidates':candidates,'locator_rule':rule}
    if rule['kind']=='unique':
        selected=candidates
    elif rule['kind']=='extreme':
        values={i:g.key(i,rule['attribute']) for i in candidates}; facts['reference_values']=values
        selected=extremal_candidates(values,rule['order'])
        if len(selected)>1 and rule.get('tie_break'):
            tb=rule['tie_break']; values={i:g.key(i,tb['attribute']) for i in selected}; facts['reference_tie_values']=values
            selected=extremal_candidates(values,tb['order'])
    else:
        raise Undetermined('unsupported single-role locator '+str(rule['kind']))
    known(len(selected)==1,f'non-unique observed landmark: {selected}')
    return selected[0],facts


def observed_expected(query,graph,task):
    """Audit public task semantics after completion, never used as prompt or repair."""
    g=Observed(graph);facts={};tid=query['task_id'];kind=query['answer_kind']
    try:
        if query['source_dataset']=='center50' or tid in {'SR12','SR17','SR28'}:
            ref,f=single_role(g,task);facts.update(f,selected_reference=ref)
            category=task['target_category']; targets=[i for i in g.group(category) if i!=ref]
            known(bool(targets),f'no observed target-category candidates: {category}')
            facts.update(target_category=category,target_candidates=targets)
            cons=task.get('constraints',[])
            known(len(cons)==1,'unsupported constraint count')
            c=cons[0]; dirs=c.get('directions') or []
            known(all(x in {'left','right','above','below'} for x in dirs),'unsupported direction constraint')
            candidates=[i for i in targets if all(g.direction(d,i,ref) for d in dirs)]
            facts.update(direction_constraints=dirs,direction_matching=candidates)
            predicate=c.get('predicate')
            if predicate=='parallel':
                limit=g.policy.get('parallel_tolerance_deg');known(finite(limit),'missing graph parallel tolerance')
                angles={i:g.angle(i,ref) for i in candidates};facts.update(angles_deg=angles,parallel_tolerance_deg=limit)
                candidates=[i for i in candidates if angles[i]<=limit]
            else:
                known(predicate is None,'unsupported observed predicate '+str(predicate))
            facts['eligible_candidates']=candidates
            selection=task.get('selection')
            if selection in ('top_k','ordered_top_k'):
                chosen,vals=rank(g,candidates,task.get('rank'),task.get('top_k'),ref);facts['ranking_values']=vals
            else:
                known(selection=='all_matching','unsupported observed selection '+str(selection));chosen=candidates
            expected=len(chosen) if kind=='count' else chosen
        elif tid=='SR02':
            tanks=g.group('storagetank');known(len(tanks)==2,'need exactly two observed storage tanks')
            a={i:g.area(i) for i in tanks};chosen=extremal_candidates(a,'max');known(len(chosen)==1,'equal observed mask areas')
            subject=chosen[0];ref=next(i for i in tanks if i!=subject)
            x,y=g.center(subject);rx,ry=g.center(ref)
            horiz='左' if x<rx else '右' if x>rx else ''; vert='上' if y<ry else '下' if y>ry else ''
            known(horiz or vert,'coincident centers')
            if horiz:
                known(g.direction('left' if horiz=='左' else 'right',subject,ref),'missing horizontal relation')
            if vert:
                known(g.direction('above' if vert=='上' else 'below',subject,ref),'missing vertical relation')
            expected=horiz+vert+'方' if vert else horiz+'侧'
            facts.update(mask_areas_px2=a,larger_tank=subject,smaller_tank=ref,centers={i:g.center(i) for i in tanks})
        elif tid=='SR08':
            facts.update(observed_bridges=g.group('bridge'),observed_river_categories=[c for c in sorted({n['category'] for n in g.nodes.values()}) if 'river' in c or 'water' in c],
                         mask_object_ids=[i for i,n in g.nodes.items() if n.get('attributes',{}).get('area_px2') is not None])
            raise Undetermined('required bridge/river intersection masks unavailable in selected cached observations; no area inferred from HBB/OBB')
        elif tid=='SR10':
            bridges=g.group('bridge');facts['observed_bridges']=bridges;known(len(bridges)==2,'need exactly two observed bridges')
            limit=g.policy.get('parallel_tolerance_deg');known(finite(limit),'missing parallel tolerance')
            angle=g.angle(*bridges);expected=angle<=limit;facts.update(angle_deg=angle,parallel_tolerance_deg=limit)
        elif tid=='SR15':
            ships=g.group('ship');facts['observed_ships']=ships
            areas={i:g.area(i) for i in ships};facts['mask_areas_px2']=areas
            chosen=extremal_candidates(areas,'max');known(len(chosen)==1,'non-unique largest observed mask');expected=chosen
        else:
            raise Undetermined('No graph-only evaluator for this explicit task')
    except Undetermined as exc:
        return {'status':'undetermined','reason':str(exc),'facts':facts,'answer':None}
    return {'status':'determined','facts':facts,'answer':expected}


def observed_match(answer,expected,kind,nodes):
    if expected['status']!='determined':
        return None
    if answer is None:
        return False
    target=expected['answer']
    if kind in {'bboxes','ordered_bboxes'}:
        if not isinstance(answer,list) or not all(isinstance(i,str) and i in nodes for i in answer) or len(answer)!=len(set(answer)):
            return False
        return answer==target if kind=='ordered_bboxes' else set(answer)==set(target)
    if kind=='distance_px':
        return bool(finite(answer) and math.isclose(answer,target,rel_tol=0,abs_tol=OBSERVED_DISTANCE_TOLERANCE_PX))
    return bool(type(answer) is type(target) and answer==target)


def raw_annotation(answer, row, nodes, scorer, threshold, tolerance):
    """Use unchanged saved reference from official eligible row, not a new gold read."""
    if row['correct'] is None:
        return None
    if answer is None:
        return False
    kind=row['answer_kind']
    if row['source_dataset']=='center50':
        pred=[{k:nodes[i].get(k) for k in ('id','category','bbox')} for i in answer] if isinstance(answer,list) and all(i in nodes for i in answer) else None
        return scorer.match_center_objects(pred,row['gold_objects'],threshold)
    expected=row['draft_answer']
    if kind in {'bboxes','ordered_bboxes'}:
        pred=[nodes[i].get('bbox') for i in answer] if isinstance(answer,list) and all(i in nodes for i in answer) else None
        return scorer.match_boxes(pred,expected['bboxes'],ordered=kind=='ordered_bboxes',threshold=threshold)
    if kind=='distance_px':
        return bool(finite(answer) and finite(expected[kind]) and math.isclose(answer,expected[kind],rel_tol=0,abs_tol=tolerance))
    actual=expected['value' if kind=='boolean' else kind]
    return bool(type(answer) is type(actual) and answer==actual)


def modality(q):
    if q['source_dataset']=='center50' and q['image_id'] in CENTER: return 'hbb'
    if q['task_id'] in OBB: return 'obb'
    if q['task_id'] in SAM3: return 'sam3'
    raise ValueError('Unexpected selected query '+q['sample_id'])


def summarize(case_rows,condition):
    rows=[r['conditions'][condition] for r in case_rows]
    n=len(rows); eligible=[r for r in rows if r['official_correct'] is not None]
    obs=[r for r in rows if r['raw_observed_graph_match'] is not None]
    def rate(value,denominator): return value/denominator if denominator else None
    strict=sum(r['official_correct'] is True for r in eligible); raw=sum(r['raw_annotation_correct'] is True for r in eligible)
    observed_raw=sum(r['raw_observed_graph_match'] is True for r in obs); observed_verified=sum(r['verified_observed_graph_match'] is True for r in obs)
    attempts=[a for r in rows for a in r['requests']]
    phys=[a for a in attempts if a['actual_api_call']]
    def tokens(requests,key):
        vals=[a['usage'][key] for a in requests if isinstance(a.get('usage'),dict) and type(a['usage'].get(key)) is int]
        return {'total':sum(vals) if vals else None,'coverage':len(vals),'requests':len(requests)}
    return {'samples':n,'annotation_eligible':len(eligible),'annotation_unscored':n-len(eligible),'official_correct':strict,
            'official_accuracy':rate(strict,len(eligible)),'raw_annotation_correct':raw,'raw_annotation_accuracy':rate(raw,len(eligible)),
            'observed_graph_determined':len(obs),'observed_graph_undetermined':sum(r['observed_reference_status']=='undetermined' for r in rows),
            'observed_graph_not_assessed':sum(r['observed_reference_status']=='not_assessed' for r in rows), 'raw_observed_graph_matches':observed_raw,
            'raw_observed_graph_accuracy':rate(observed_raw,len(obs)),'verified_observed_graph_matches':observed_verified,
            'verified_observed_graph_accuracy':rate(observed_verified,len(obs)),
            'native_accepted':sum(r['native_accepted'] for r in rows),'native_acceptance_rate':rate(sum(r['native_accepted'] for r in rows),n),
            'routes':dict(Counter(r['route'] for r in rows)), 'statuses':dict(Counter(r['status'] for r in rows)),
            'locator_statuses':dict(Counter(r['locator_status'] for r in rows)),
            'raw_output_formats':dict(Counter(r['raw_answer_format'] for r in rows)),
            'score_statuses':dict(Counter(r['score_status'] for r in rows)),
            'planned_context_overflow':sum(r['plan_status']=='context_overflow' for r in rows),
            'actual_context_overflow':sum(r['status']=='context_overflow' for r in rows),
            'standalone_composed_input_tokens_local':sum(r['composed_input_tokens'] for r in rows),
            'physical_input_tokens_local':sum(r['physical_input_tokens'] for r in rows),'standalone_requests':len(attempts),'physical_requests':len(phys),
            'shared_locator_requests':len(attempts)-len(phys),
            'standalone_usage':{k:tokens(attempts,k) for k in ('prompt_tokens','completion_tokens','total_tokens')},
            'physical_usage':{k:tokens(phys,k) for k in ('prompt_tokens','completion_tokens','total_tokens')}}


def main():
    summary=load(RUN/'summary.json')
    require(summary.get('status')=='live_completed' and summary.get('model_inference_performed') is True and summary.get('gold_read') is True,
            'Refuse diagnostics until live inference and official scoring complete')
    require(summary.get('selected_questions')==20 and summary.get('selected_images')==20,'Incorrect selected size')
    # Verify all 60 terminal outcomes and their order BEFORE opening evaluation.
    queries=rows(DATA/'queries.jsonl');ids=[q['sample_id'] for q in queries]
    require(len(queries)==20 and len(set(ids))==20 and len({q['image_id'] for q in queries})==20,'Invalid query sample count')
    require({q['image_id'] for q in queries if q['source_dataset']=='center50'}==CENTER and
            {q['task_id'] for q in queries if q['source_dataset']=='pilot27'}==OBB|SAM3,'Unexpected expanded query set')
    outcomes={}
    for c in CONDITIONS:
        rs=rows(RUN/c/'outcomes.jsonl')
        require(len(rs)==20 and [r['sample_id'] for r in rs]==ids,f'Missing/out-of-order outcomes {c}')
        for q,r in zip(queries,rs):
            require(r['condition']==c and r['image_id']==q['image_id'] and r['answer_kind']==q['answer_kind'],f'Misaligned outcome {c}/{q["sample_id"]}')
            require(r['status'] in TERMINAL,f'Unfinished/unknown outcome {r["status"]}')
            require(all(a['status'] in {'completed','api_error','reused_api_error'} for a in r.get('actual_completion_attempts',[])), 'Unfinished request')
        require(summary['conditions'][c]['terminal_samples']==20,f'Incomplete summary: {c}')
        outcomes[c]=rs
    evaluation=load(RUN/'benchmark_evaluation.json')
    require(evaluation.get('gold_read_after_all_selected_conditions') is True,'Missing official score provenance')
    require(set(evaluation['groups'])==set(CONDITIONS),'Unexpected official condition set')
    threshold=evaluation['rules']['bbox_iou_threshold']; tolerance=evaluation['rules']['distance_absolute_tolerance_px']
    sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
    from wrj_scripts import exp8_benchmark_scoring as scorer
    graphs={r['image_id']:r['TEXT'] for r in rows(DATA/'graphs.jsonl')}
    require(set(graphs)=={q['image_id'] for q in queries},'Graph/query ID mismatch')
    plans=load(RUN/'plan.json')
    for c in CONDITIONS:
        require([r['sample_id'] for r in evaluation['groups'][c]['rows']]==ids and [p['sample_id'] for p in plans[c]]==ids,f'Misaligned official scores/plans {c}')
    cases={}
    for j,q in enumerate(queries):
        sid=q['sample_id'];graph=graphs[q['image_id']];nodes={n['id']:n for n in graph['E']}
        try:
            ref=observed_expected(q,graph,plans['A_full'][j]['task'])
        except (KeyError,TypeError,ValueError,OverflowError) as exc:
            # A diagnostic-only implementation gap cannot corrupt official scores.
            ref={'status':'not_assessed','reason':f'{type(exc).__name__}: {exc}','facts':{},'answer':None}
        case={'sample_id':sid,'image_id':q['image_id'],'task_id':q['task_id'],'source_dataset':q['source_dataset'],'query':q['query'],
              'answer_kind':q['answer_kind'],'modality':modality(q),'measurement_sources':graph['metadata'].get('measurement_sources'),
              'graph_nodes':len(graph['E']),'graph_edges':len(graph['V']),'complex_graph':plans['A_full'][j]['complex_graph'],
              'observed_reference':ref,'conditions':{}}
        for c in CONDITIONS:
            r=outcomes[c][j]; plan=plans[c][j]; score=evaluation['groups'][c]['rows'][j]
            folder=RUN/c/'samples'/sid; inp=load(folder/'input_record.json'); saved=load(folder/'result.json')
            require(saved==r and inp['query']==q and inp['TEXT']==graph,f'Per-sample artifact mismatch: {c}/{sid}')
            require(score['status']==r['status'] and score['prediction']==r.get('answer') and score['answer_kind']==q['answer_kind'],f'Official row mismatch: {c}/{sid}')
            require(plan['complex_graph']==case['complex_graph'],f'Inconsistent graph complexity: {sid}')
            raw=raw_final(r);answer,fmt,raw_dict=parse_raw(raw,q['answer_kind']);accepted=r['status']=='completed'
            view=r.get('TEXT_star'); attempts=r['actual_completion_attempts']
            req=[{'stage':a['stage'],'prompt_tokens':a['prompt_tokens_local'],'actual_api_call':a['actual_api_call'],'status':a['status'],
                  'finish_reason':a.get('finish_reason'),'usage':a.get('usage') if a['actual_api_call'] else a.get('source_usage')} for a in attempts]
            loc=r.get('locator_validation');loc_status=(loc or {}).get('status')
            if not loc_status:
                loc_status='not_requested' if plan['route'] not in {'single_landmark','multi_landmark','dependent_landmark'} else 'not_validated'
            case['conditions'][c]={'route':r['route'],'status':r['status'],'plan_status':plan['status'],'error':r.get('error'),
                'planned_full_prompt_tokens':plan.get('full_prompt_tokens'),'planned_first_prompt_tokens':plan.get('first_prompt_tokens'),
                'landmarks':r.get('landmarks'),'locator_validation':loc,'locator_status':loc_status,'answer_validation':r.get('answer_validation'),
                'native_accepted':accepted,'verified_answer':r.get('answer'),'raw_answer':answer,'raw_answer_format':fmt,'raw_final_content':raw,
                'observed_reference_status':ref['status'],'raw_observed_graph_match':observed_match(answer,ref,q['answer_kind'],nodes),
                'verified_observed_graph_match':observed_match(r.get('answer') if accepted else None,ref,q['answer_kind'],nodes),
                'official_correct':score['correct'],'score_status':score['score_status'],
                'raw_annotation_correct':raw_annotation(answer,score,nodes,scorer,threshold,tolerance),
                'saved_reference':{k:score[k] for k in ('gold_objects','draft_answer') if k in score},
                'raw_model_witnesses':{k:raw_dict[k] for k in ('witness_ids','subject_id','reference_id','calculation','reference_ids') if isinstance(raw_dict,dict) and k in raw_dict},
                'subgraph_nodes':len(view['E']) if view is not None else None,'subgraph_edges':len(view['V']) if view is not None else None,
                'projection_audit':r.get('projection_audit'),'requests':req,'composed_input_tokens':sum(a['prompt_tokens'] for a in req),
                'physical_input_tokens':sum(a['prompt_tokens'] for a in req if a['actual_api_call'])}
        cases[sid]=case
    all_cases=list(cases.values())
    subsets={'all':all_cases,'hbb':[r for r in all_cases if r['modality']=='hbb'],
             'obb':[r for r in all_cases if r['modality']=='obb'],'sam3':[r for r in all_cases if r['modality']=='sam3'],
             'simple':[r for r in all_cases if not r['complex_graph']],'complex':[r for r in all_cases if r['complex_graph']],
             'center50':[r for r in all_cases if r['source_dataset']=='center50'],'pilot27':[r for r in all_cases if r['source_dataset']=='pilot27']}
    groups={c:{k:summarize(v,c) for k,v in subsets.items()} for c in CONDITIONS}
    for c in CONDITIONS:
        g=groups[c]['all']; e=evaluation['groups'][c]
        require(g['official_correct']==e['correct'] and g['annotation_eligible']==e['eligible_scored_samples'],'Official score parity failure')
    review={'status':'completed','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'scope':'Official reference/draft score unchanged; separate answer-only diagnostic ignores well-formed single JSON fences and answer_type/evidence errors, not ambiguous/ill-typed answers. Raw comparison uses only eligible saved references and original score thresholds. Observed-graph diagnostic is post-run, independent of raw predictions, based on the actual graph and public task constraints; not GT, not target-label repair. Missing/ambiguous graph facts marked undetermined rather than guessed.',
            'samples':20,'outcomes':60,'rules':evaluation['rules'],'observed_distance_tolerance_px':OBSERVED_DISTANCE_TOLERANCE_PX,
            'physical_usage':summary.get('session_physical_usage'),'groups':groups,'cases':cases}
    out=RUN/'expanded_review.json'
    with out.open('x',encoding='utf-8') as f:
        json.dump(review,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
    for c,g in groups.items():
        print(c, {k:g['all'][k] for k in ('official_correct','annotation_eligible','raw_annotation_correct','raw_observed_graph_matches','observed_graph_determined','native_accepted','actual_context_overflow','standalone_composed_input_tokens_local')})
        for m in ('hbb','obb','sam3','simple','complex'):
            z=g[m];print(' ',m,{k:z[k] for k in ('samples','official_correct','annotation_eligible','raw_annotation_correct','raw_observed_graph_matches','observed_graph_determined','native_accepted')})
    print('saved',out)


if __name__=='__main__':
    main()
