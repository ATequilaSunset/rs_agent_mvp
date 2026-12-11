from pathlib import Path
import json,hashlib,math,ast,copy
P=Path('/data/lz/pythonProjects/RS_Agent_MVP/scripts/analyze_center50_experiment.py');source=P.read_text();ns={'__name__':'independent_synthetic_review','__file__':str(P)};exec(compile(source,str(P),'exec'),ns)
score=ns['score_parse'];metrics=ns['_metrics'];tags=ns['_failure_tags'];paired=ns['_paired']
nodes=[{'id':s,'category':'synthetic','bbox':[i*10,0,i*10+4,4]} for i,s in enumerate(['id_a','id_b','id_c'])];gold=['id_a','id_b'];report=[]
def test(name,content,expected,**kwargs):
 r=score(content,nodes,gold,**kwargs)
 for k,v in expected.items():assert r[k]==v,(name,k,r[k],v)
 report.append({'name':name,'passed':True,'parameters':kwargs,'expected_fields':expected,'actual_fields':{k:r[k] for k in expected}});return r
ok=test('valid_exact','{"target_ids":["id_a","id_b"]}',{'set_correct':True,'ordered_correct':True,'count_correct':True,'tp':2,'fp':0,'fn':0,'target_ids':['id_a','id_b'],'prediction_valid':True})
rev=test('valid_reversed_set_order_separate','{"target_ids":["id_b","id_a"]}',{'set_correct':True,'ordered_correct':False,'count_correct':True,'tp':2,'fp':0,'fn':0})
fenced='```json\n{"target_ids":["id_a","id_b"]}\n```'
test('sole_fence_strict_fails',fenced,{'prediction_valid':False,'set_correct':False,'tp':0,'fn':2,'target_ids':None,'normalization_applied':False})
test('sole_fence_secondary_passes',fenced,{'prediction_valid':True,'set_correct':True,'tp':2,'fn':0,'normalization_applied':True},fence_normalized=True)
test('sole_fence_without_language_secondary','```\n{"target_ids":["id_a","id_b"]}\n```',{'set_correct':True,'normalization_applied':True},fence_normalized=True)
test('prose_not_extracted','答案如下：\n'+fenced,{'prediction_valid':False,'tp':0,'fn':2,'normalization_applied':False},fence_normalized=True)
test('multiple_fences_not_repaired',fenced+'\n'+fenced,{'prediction_valid':False,'tp':0,'normalization_applied':False},fence_normalized=True)
test('duplicate_output_IDs_invalid','{"target_ids":["id_a","id_a"]}',{'prediction_valid':False,'target_ids':None,'duplicate_ids':['id_a'],'tp':0,'fn':2,'id_integrity_valid':False})
test('unknown_output_ID_invalid_entire_prediction','{"target_ids":["id_a","missing_id"]}',{'prediction_valid':False,'target_ids':None,'unknown_ids':['missing_id'],'tp':0,'fn':2,'id_integrity_valid':False})
test('duplicate_JSON_field_invalid','{"target_ids":["id_a"],"target_ids":["id_a","id_b"]}',{'prediction_valid':False,'duplicate_json_keys':True,'target_ids':None,'tp':0})
test('extra_JSON_field_invalid','{"target_ids":["id_a","id_b"],"explanation":"x"}',{'prediction_valid':False,'json_shape_valid':False,'target_ids':None,'tp':0})
test('top_level_array_invalid','["id_a","id_b"]',{'prediction_valid':False,'target_ids':None,'tp':0})
test('numeric_ID_invalid','{"target_ids":["id_a",2]}',{'prediction_valid':False,'target_ids':None,'tp':0})
test('null_distinct_from_empty','{"target_ids":null}',{'status':'abstained','prediction_valid':False,'target_ids':None,'abstained':True,'empty_selection':False,'set_correct':False,'tp':0,'fn':2})
test('empty_selection_valid_but_wrong_nonempty_gold','{"target_ids":[]}',{'status':'valid','prediction_valid':True,'target_ids':[],'abstained':False,'empty_selection':True,'set_correct':False,'count_correct':False,'tp':0,'fn':2})
test('length_zero_even_with_complete_valid_JSON','{"target_ids":["id_a","id_b"]}',{'output_limit':True,'finish_valid':False,'prediction_valid':False,'target_ids':None,'raw_target_ids':['id_a','id_b'],'set_correct':False,'tp':0,'fn':2},finish_reason='length')
test('length_fence_secondary_still_zero',fenced,{'normalization_applied':True,'output_limit':True,'prediction_valid':False,'target_ids':None,'tp':0,'fn':2},finish_reason='length',fence_normalized=True)
test('tool_finish_zero','{"target_ids":["id_a","id_b"]}',{'finish_valid':False,'prediction_valid':False,'target_ids':None,'tp':0},finish_reason='tool_calls')
test('missing_finish_zero','{"target_ids":["id_a","id_b"]}',{'finish_valid':False,'prediction_valid':False,'target_ids':None,'tp':0},finish_reason=None)
test('API_error_zero_despite_fabricated_content','{"target_ids":["id_a","id_b"]}',{'status':'api_error','json_syntax_valid':None,'output_contract_valid':None,'prediction_valid':False,'target_ids':None,'tp':0,'fn':2},attempt_status='api_error')
test('context_failure_zero',None,{'status':'context_error','json_syntax_valid':None,'prediction_valid':False,'tp':0,'fn':2},attempt_status='context_error',finish_reason=None)
test('interrupted_failure_zero',None,{'status':'interrupted_unknown','prediction_valid':False,'tp':0,'fn':2},attempt_status='interrupted_unknown',finish_reason=None)
test('known_extra_ID_preserves_FP','{"target_ids":["id_a","id_c"]}',{'prediction_valid':True,'set_correct':False,'tp':1,'fp':1,'fn':1,'precision':.5,'recall':.5,'f1':.5})
test('non_JSON_NaN_invalid','{"target_ids":NaN}',{'prediction_valid':False,'tp':0,'target_ids':None})
test('overflow_float_invalid','{"target_ids":[1e999]}',{'prediction_valid':False,'tp':0})
test('absent_final_content_invalid',None,{'prediction_valid':False,'tp':0,'json_syntax_valid':False})
for typ,expected_tag in [('relative_position',False),('directional_distance_top_k',True)]:
 t=tags(rev,{'eligible_ids':['id_a','id_b'],'task_type':typ});assert ('order_only_error' in t)==expected_tag
 report.append({'name':'order_semantics_'+typ,'passed':True,'failure_tags':t,'primary_set_correct':rev['set_correct']})
empty=score('{"target_ids":[]}',nodes,[]);assert empty['set_correct'] and empty['count_correct'] and empty['prediction_valid']
null_empty=score('{"target_ids":null}',nodes,[]);assert not null_empty['set_correct'] and not null_empty['prediction_valid']
report.append({'name':'complete_empty_gold_vs_abstention','passed':True})
for malformed in [['id_a','id_a'],'id_a']:
 try:score('{"target_ids":[]}',nodes,malformed)
 except ValueError:pass
 else:raise AssertionError('Invalid gold IDs accepted')
report.append({'name':'reject_malformed_gold_contract','passed':True})
# Purely synthetic 50x3 result dictionaries exercise aggregate denominators and
# the explicit 49/control split, without opening any dataset labels.
all_samples=[];by_condition={c:[] for c in ns['CONDITIONS']}
for i in range(50):
 task_type='relative_position' if i<10 else 'directional_distance_top_k';entries=[]
 for name in ns['CONDITIONS']:
  if name=='A_baseline':content='{"target_ids":["id_a","id_b"]}' if i<25 else 'bad';kwargs={}
  elif name=='B_workflow':content=fenced;kwargs={}
  else:content='{"target_ids":["id_a","id_b"]}' if i<30 else None;kwargs={} if i<30 else {'attempt_status':'api_error','finish_reason':None}
  strict=score(content,nodes,gold,**kwargs);secondary=score(content,nodes,gold,fence_normalized=True,**kwargs);task={'eligible_ids':['id_a','id_b'],'task_type':task_type}
  r={'condition':name,'task_type':task_type,'strict':strict,'secondary':secondary,'strict_failure_tags':tags(strict,task),'secondary_failure_tags':tags(secondary,task),'input_tokens':100+(10 if name=='C_retrieved_kb' else 0),'elapsed_seconds':None if i>=30 else 1.0}
  entries.append(r);by_condition[name].append(r)
 all_samples.append({'sample_id':f'synthetic-case-{i}','image_id':'12995' if i==0 else f'synthetic-image-{i}','results':entries})
agg={c:{k:metrics(rs,k) for k in ['strict','secondary']} for c,rs in by_condition.items()}
assert all(v[k]['denominator']==50 and v[k]['distance_order_denominator']==40 and v[k]['pure_position_denominator']==10 for v in agg.values() for k in ['strict','secondary'])
assert agg['A_baseline']['strict']['exact_set_correct_count']==25 and agg['C_retrieved_kb']['strict']['exact_set_correct_count']==30
assert agg['B_workflow']['strict']['exact_set_correct_count']==0 and agg['B_workflow']['secondary']['exact_set_correct_count']==50
assert agg['C_retrieved_kb']['strict']['format_unavailable_count']==20 and agg['C_retrieved_kb']['strict']['status_counts']['api_error']==20
pair=paired(all_samples,'A_baseline','C_retrieved_kb','strict');pair49=paired(all_samples,'A_baseline','C_retrieved_kb','strict',True)
assert pair['denominator']==50 and pair49['denominator']==49 and pair['net_correct_change']==pair49['net_correct_change']==5
report.append({'name':'synthetic_50_case_denominators_and_49_control_split','passed':True,'A_strict_correct':25,'B_strict_correct':0,'B_secondary_correct':50,'C_strict_correct':30,'all_case_denominator':50,'distance_order_denominator':40,'pure_position_denominator':10,'paired_denominator':pair['denominator'],'paired_without_control_denominator':pair49['denominator'],'failure_denominator_retained':True})
# Static gate/plot inspection only: never call analyze.
tree=ast.parse(source);analyze=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='analyze');gate_line=next(n.lineno for n in ast.walk(analyze) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='_load_terminal_run')
label_read_lines=[n.lineno for n in ast.walk(analyze) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='read_text' and any(isinstance(x,ast.Constant) and x.value in ['ground_truth.jsonl','tasks.jsonl'] for x in ast.walk(n))]
assert label_read_lines and min(label_read_lines)>gate_line
vis=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_visualize');guarded_loops=[]
for n in ast.walk(vis):
 if isinstance(n,ast.If) and isinstance(n.test,ast.Subscript) and isinstance(n.test.value,ast.Name) and n.test.value.id=='score' and isinstance(n.test.slice,ast.Constant) and n.test.slice.value=='prediction_valid':
  guarded_loops.extend(x.lineno for x in ast.walk(n) if isinstance(x,ast.For))
assert guarded_loops
report.append({'name':'static_no_analyze_invocation_and_gate_before_gold_body','passed':True,'terminal_gate_line':gate_line,'gold_or_task_body_read_lines':label_read_lines,'valid_prediction_plot_guard_loop_lines':guarded_loops})
out=Path('/tmp/center50_score_parse_independent_report.json');result={'passed':True,'test_count':len(report),'reviewed_script':str(P),'script_sha256':hashlib.sha256(source.encode()).hexdigest(),'tests':report,'actual_dataset_gold_or_tasks_read':False,'analyze_or_main_called':False,'model_requests_sent':False,'synthetic_only':True,'script_modified':False}
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'passed':True,'test_count':len(report),'report':str(out),'script_sha256':result['script_sha256']},ensure_ascii=False))
