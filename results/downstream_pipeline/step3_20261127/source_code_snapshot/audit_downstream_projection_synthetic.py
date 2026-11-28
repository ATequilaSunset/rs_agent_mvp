from pathlib import Path
from collections import Counter
import copy,hashlib,json,math
P=Path('/data/lz/pythonProjects/RS_Agent_MVP/src/rs_agent/query_graph.py');SRC=P.read_text();NS={'__name__':'independent_synthetic_query_graph_audit','__file__':str(P)};exec(compile(SRC,str(P),'exec'),NS)
prepare=NS['prepare_query_graph'];parse=NS['parse_query'];answer=NS['check_answer'];rows=[]
def box(i,cat,x,y):return {'id':i,'category':cat,'bbox':[x-1,y-1,x+1,y+1]}
T={'E':[{'id':'ref','category':'vehicle','bbox':[40,40,60,60]},box('far','桥梁',10,10),box('wrong','bridge',70,70),box('near','桥梁',45,45),box('mid','bridge',30,30),box('unrelated','ship',10,75)],'V':[]}
Q='找到那辆车左上方最近的两座桥梁。'
def record(name,func):
 try:details=func();rows.append({'name':name,'passed':True,'details':details})
 except Exception as e:rows.append({'name':name,'passed':False,'error':repr(e)})
def need(status,q=Q,text=None,code=None):
 r=prepare(q,T if text is None else text);assert r['status']==status,(r['status'],r['feedback'])
 if code:assert any(x['code']==code for x in r['feedback']),r['feedback']
 return {'status':r['status'],'feedback_codes':[x['code'] for x in r['feedback']]}
def must_reject_query(q):
 try:parse(q)
 except NS['QueryGraphError'] as e:assert e.status=='unsupported_query';return {'status':e.status,'code':e.code}
 raise AssertionError('Unparsed or contradictory constraint was accepted: '+q)
def full_projection():
 before=copy.deepcopy(T);r=prepare(Q,T);assert r['status']=='ready' and T==before and len(r['TEXT_star']['E'])==6
 assert r['bindings']['candidate_ids']==['far','wrong','near','mid'] and {e[0] for e in r['TEXT_star']['V']}==set(r['bindings']['candidate_ids'])
 assert all(e[2]=='ref' for e in r['TEXT_star']['V']) and len(r['TEXT_star']['V'])==12
 assert not any(k in r['bindings'] for k in ['eligible_ids','answer_ids','target_ids','expected_ids'])
 assert not any(k in r['audit'] for k in ['eligible_ids','answer_ids','target_ids','expected_ids'])
 assert [(n['id'],n['category'],n['bbox']) for n in r['TEXT_star']['E']]==[(n['id'],n['category'],n['bbox']) for n in T['E']]
 return {'candidate_count':4,'all_E_preserved':6,'all_candidate_reference_edges':12,'has_no_answer_labels':True}
record('projection_enumerates_all_candidates_without_solving',full_projection)
def projection_independent_of_selection():
 qs=['找到那辆车左上方最近的一座桥梁。','找到那辆车左上方最远的三座桥梁。','标出那辆车右下方的所有桥梁。'];graphs=[prepare(q,T)['TEXT_star'] for q in qs];assert graphs[0]==graphs[1]==graphs[2]
 return {'same_TEXT_star_across_direction_rank_k':True}
record('projection_not_direction_or_topk_prescreened',projection_independent_of_selection)
def source_isolated():
 t=copy.deepcopy(T);t['E'][1]['confidence']=.7;r=prepare(Q,t);before=copy.deepcopy(t);r['TEXT_star']['E'][1]['bbox'][0]=999;assert t==before
 assert r['audit']['omitted_node_fields']['far']==['confidence'];return {'source_not_mutated':True,'output_not_aliasing_source':True}
record('normalization_does_not_mutate_source_or_leak_extra_fields',source_isolated)
def legacy_separation():
 t=copy.deepcopy(T);t['V']=[['near','dist_box_px','ref',0],['far','left','ref'],['far','above','ref'],['near','inside','ref']];r=prepare(Q,t);assert r['status']=='ready'
 v=r['TEXT_star']['V'];assert all(e[1] in {'left','right','above','below','dist_center_px'} for e in v)
 assert ['near','left','ref'] in v and ['near','above','ref'] in v;d=next(e[3] for e in v if e[:3]==['near','dist_center_px','ref']);assert math.isclose(d,math.sqrt(50)) and d!=0
 assert r['audit']['source_V_semantics_assumed'] is False and r['audit']['ignored_source_V_indices']==[0,3]
 return {'legacy_box_distance_not_reused':True,'missing_center_relations_derived_from_E':True}
record('legacy_V_never_masquerades_as_center_V',legacy_separation)
def rank_never_used_before_LLM():
 r=prepare('找到那辆车左上方最近的12座桥梁。',T);assert r['status']=='ready' and len(r['bindings']['candidate_ids'])==4;return {'preparation_did_not_compute_qualified_shortfall':True}
record('insufficient_topk_is_not_pre_solved_during_projection',rank_never_used_before_LLM)
def changed_source(change):
 t=copy.deepcopy(T);change(t);return t
record('contradictory_source_direction_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['V'].append(['wrong','left','ref'])),code='direction_evidence_conflict'))
record('contradictory_source_center_distance_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['V'].append(['near','dist_center_px','ref',999])),code='distance_evidence_conflict'))
record('duplicate_E_ID_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'].append(copy.deepcopy(t['E'][0]))),code='invalid_node_id'))
record('NaN_numeric_ID_rejected_structurally',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1].update(id=float('nan'))),code='invalid_node_id'))
record('whitespace_only_ID_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1].update(id=' ')),code='invalid_node_id'))
record('NaN_bbox_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1]['bbox'].__setitem__(0,float('nan')))))
record('infinite_bbox_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1]['bbox'].__setitem__(2,float('inf')))))
record('boolean_coordinate_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1]['bbox'].__setitem__(0,False))))
record('huge_JSON_integer_rejected_without_uncaught_exception',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1].update(bbox=[10**500,10,10**500+10**490,20]))))
record('finite_bbox_sum_overflow_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1].update(bbox=[1e308,10,1.1e308,20]))))
record('explicit_center_conflict_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['E'][1].update(center=[100,100])),code='center_bbox_conflict'))
record('unknown_edge_endpoint_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['V'].append(['missing','left','ref'])),code='invalid_edge_endpoint'))
record('duplicate_relation_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['V'].extend([['far','left','ref'],['far','left','ref']])),code='duplicate_edge'))
record('NaN_unknown_metric_rejected',lambda:need('invalid_input',text=changed_source(lambda t:t['V'].append(['far','dist_box_px','ref',float('nan')]))))
record('unqualified_unique_reference_is_ambiguous',lambda:need('needs_evidence',text=changed_source(lambda t:t['E'].append(box('second_car','车',80,50))),code='ambiguous_reference'))
record('unobserved_target_not_silently_empty',lambda:need('needs_evidence',text={'E':[copy.deepcopy(T['E'][0])],'V':[]},code='missing_target_category'))
for name,q in [('multi_reference','找到那辆车和那座烟囱左侧最近的一座桥梁。'),('undefined_nearby','标出那辆车附近的所有桥梁。'),('unparsed_color','标出那辆车左侧的所有红色桥梁。'),('OR_not_AND','标出那辆车左侧或上方的所有桥梁。'),('negative_condition','标出那辆车不在左侧的所有桥梁。'),('conflicting_nearest_farthest','找到那辆车左侧最近最远的一座桥梁。'),('all_vs_topk','找到那辆车左侧最近的所有桥梁。'),('conflicting_tie_clauses','找到最上方那辆车（以左边为先）（以右边为先）左侧最近的一座桥梁。'),('tie_clause_wrong_role_position','找到那辆车左侧最近的两座（以左边为先）桥梁。')]:record('reject_'+name,lambda q=q:must_reject_query(q))
def explicit_tie():
 t=copy.deepcopy(T);t['E'].append(box('second_car','车',80,50));r=prepare('找到最上方那辆车（以左边为先）左上方最近的一座桥梁。',t);assert r['status']=='ready' and r['bindings']['reference_id']=='ref';return {'reference_id':'ref'}
record('explicit_reference_tie_clause_supported',explicit_tie)
def coreference():
 p=parse('找到图中那辆车右下方、距离这辆车最远的两座桥梁。');assert p['reference_category']=='vehicle' and p['direction']=='right_below' and p['rank']=='farthest' and p['top_k']==2;return p
record('distance_repeated_reference_binds_same_role',coreference)
def counts():
 p=parse('找到那辆车左侧最近的十二座桥梁。');assert p['top_k']==12
 try:parse('找到那辆车左侧最近的一二座桥梁。')
 except NS['QueryGraphError']:return {'twelve':12,'malformed_count_rejected':True}
 raise AssertionError('Malformed count accepted')
record('multi_character_count_not_silently_truncated',counts)
def category_aliases():
 t={'E':[box('wind_ref','windmill',50,10),box('wind_a','风车',60,30),box('wind_b','风力发电机',70,40),box('wind_c','wind turbine',40,30)],'V':[]};r=prepare('找到最上方那台风力发电机右下方最近的两台风力发电机。',t);assert r['status']=='ready' and r['bindings']['reference_id']=='wind_ref' and set(r['bindings']['candidate_ids'])=={'wind_a','wind_b','wind_c'}
 t={'E':[box('service','Expressway-Service-area',50,50),box('car','vehicle',60,30)],'V':[]};r=prepare('标出那处高速公路服务区上方的所有车。',t);assert r['status']=='ready' and r['bindings']['reference_id']=='service';return {'wind_aliases_and_raw_DI0R_category':True}
record('aliases_and_same_category_self_exclusion',category_aliases)
def permutations():
 baseline=prepare(Q,T);t=copy.deepcopy(T);t['E'].reverse();r=prepare(Q,t);assert r['status']=='ready' and r['bindings']['reference_id']=='ref';assert [n['id'] for n in r['TEXT_star']['E']]==[n['id'] for n in t['E']]
 assert Counter(json.dumps(e,sort_keys=True) for e in baseline['TEXT_star']['V'])==Counter(json.dumps(e,sort_keys=True) for e in r['TEXT_star']['V']);return {'all_facts_preserved_under_E_reordering':True}
record('E_permutation_preserves_facts_without_picking_targets',permutations)
def checking(q,ids,expect,required_codes=()):
 r=prepare(q,T);before=copy.deepcopy(r);before_ids=copy.deepcopy(ids);v=answer(ids,r);assert v['status']==expect,v;codes={x['code'] for x in v['feedback']};assert set(required_codes)<=codes,v;assert r==before and ids==before_ids
 return {'status':v['status'],'feedback_codes':sorted(codes),'checker_did_not_modify_answer_or_prepared':True}
record('nearest_correct',lambda:checking(Q,['near','mid'],'consistent'))
record('nearest_global_omitted_better_candidate',lambda:checking(Q,['mid','far'],'answer_conflict',['selection_rank_conflict']))
record('nearest_order_not_automatically_fixed',lambda:checking(Q,['mid','near'],'answer_conflict',['selection_order_conflict']))
record('farthest_correct',lambda:checking('找到那辆车左上方最远的两座桥梁。',['far','mid'],'consistent'))
record('farthest_global_omitted_better_candidate',lambda:checking('找到那辆车左上方最远的两座桥梁。',['far','near'],'answer_conflict',['selection_rank_conflict']))
record('all_uses_complete_qualified_set',lambda:checking('标出那辆车左上方的所有桥梁。',['far','near','mid'],'consistent'))
record('all_omitted_object_diagnosed',lambda:checking('标出那辆车左上方的所有桥梁。',['near','mid'],'answer_conflict',['incomplete_all_selection']))
record('all_E_order_diagnosed_not_repaired',lambda:checking('标出那辆车左上方的所有桥梁。',['near','far','mid'],'answer_conflict',['selection_order_conflict']))
record('wrong_direction_selection_diagnosed',lambda:checking(Q,['near','wrong'],'answer_conflict',['selected_direction_conflict']))
record('known_wrong_category_ID_rejected',lambda:checking(Q,['near','unrelated'],'answer_conflict',['invalid_candidate_ids']))
record('duplicate_answer_IDs_not_deduplicated',lambda:checking(Q,['near','near'],'answer_conflict',['invalid_candidate_ids']))
record('unknown_answer_ID_not_replaced',lambda:checking(Q,['near','missing'],'answer_conflict',['invalid_candidate_ids']))
record('observed_shortfall_diagnosed_after_model_only',lambda:checking('找到那辆车左上方最近的四座桥梁。',['far','near','mid'],'answer_conflict',['insufficient_qualified_candidates','selection_count_conflict']))
def ties(crosses):
 t={'E':[{'id':'ref','category':'车','bbox':[40,40,60,60]},box('a','桥梁',49 if crosses else 40,50),box('b','桥梁',40 if crosses else 44,50 if crosses else 42),box('c','桥梁',44 if crosses else 30,42 if crosses else 50)],'V':[]};r=prepare('找到那辆车左侧最近的两座桥梁。',t);v=answer(['a','b'],r)
 if crosses:assert v['status']=='answer_conflict' and any(x['code']=='ambiguous_distance_cutoff' for x in v['feedback'])
 else:assert v['status']=='consistent'
 return {'status':v['status'],'checks':v['checks']}
record('topk_cutoff_tie_not_ID_tiebroken',lambda:ties(True))
record('equal_distance_within_selected_set_not_false_rejected',lambda:ties(False))
def exact_axes_and_small_delta():
 t={'E':[{'id':'ref','category':'车','bbox':[40,40,60,60]},box('equal_x','桥梁',50,10)],'V':[]};r=prepare('标出那辆车左侧的所有桥梁。',t);assert r['status']=='ready' and ['equal_x','left','ref'] not in r['TEXT_star']['V'] and answer([],r)['status']=='consistent'
 t={'E':[{'id':'ref','category':'车','bbox':[40,40,60,60]},{'id':'tiny_delta','category':'桥梁','bbox':[49.5,49.5,50,50]}],'V':[]};r=prepare('标出那辆车左上方的所有桥梁。',t);assert r['status']=='ready' and answer(['tiny_delta'],r)['status']=='consistent';return {'strict_equal_axis_false':True,'no_curation_axis_threshold_used':True}
record('strict_center_axes_without_curation_thresholds',exact_axes_and_small_delta)
def consistent_center_tolerance_must_not_flip_strict_axis():
 t={'E':[{'id':'ref','category':'车','bbox':[40,40,60,60],'center':[50,50]},{'id':'candidate','category':'桥梁','bbox':[49,30,51,32],'center':[49.9999995,31]}],'V':[]};before=copy.deepcopy(t);r=prepare('标出那辆车左侧的所有桥梁。',t);assert t==before
 if r['status']=='ready':
  candidate=next(n for n in r['TEXT_star']['E'] if n['id']=='candidate');assert candidate['center'][0]==50 and ['candidate','left','ref'] not in r['TEXT_star']['V'];assert answer([],r)['status']=='consistent'
 else:assert r['status']=='invalid_input'
 return {'numerical_tolerance_does_not_create_new_direction':True,'status':r['status']}
record('near_consistent_center_cannot_flip_strict_equal_axis',consistent_center_tolerance_must_not_flip_strict_axis)
report={'review':'query_graph independent synthetic projection and post-answer audit','reviewed_source':str(P),'reviewed_source_sha256':hashlib.sha256(SRC.encode()).hexdigest(),'source_sha256_at_end':hashlib.sha256(P.read_bytes()).hexdigest(),'source_changed_during_review':hashlib.sha256(SRC.encode()).hexdigest()!=hashlib.sha256(P.read_bytes()).hexdigest(),'test_count':len(rows),'passed_count':sum(x['passed'] for x in rows),'passed':all(x['passed'] for x in rows),'tests':rows,'test_script':'/tmp/audit_downstream_projection_synthetic.py','dataset_task_gold_or_model_answers_read':False,'files_modified':['/tmp/audit_downstream_projection_synthetic.py','/tmp/downstream_projection_audit.json'],'model_calls':0,'root_source_or_prompt_files_modified':False,'notes':['Projection is checked independently of direction/rank/k; deterministic answer checks run only after supplied synthetic IDs.','Input mutation, aliases, legacy V isolation, unknown constraints and numerical edge cases are explicitly tested.']}
Path('/tmp/downstream_projection_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'passed':report['passed'],'test_count':len(rows),'passed_count':report['passed_count'],'failed':[r for r in rows if not r['passed']],'source_changed':report['source_changed_during_review'],'source_sha256':report['reviewed_source_sha256']},ensure_ascii=False))
