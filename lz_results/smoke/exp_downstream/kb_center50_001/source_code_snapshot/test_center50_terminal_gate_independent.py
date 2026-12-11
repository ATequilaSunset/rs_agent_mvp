from pathlib import Path
from tempfile import TemporaryDirectory
import json,hashlib
P=Path('/data/lz/pythonProjects/RS_Agent_MVP/scripts/analyze_center50_experiment.py');source=P.read_text();ns={'__name__':'synthetic_terminal_gate_review','__file__':str(P)};exec(compile(source,str(P),'exec'),ns)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,sort_keys=True)+'\n')
checks=[]
with TemporaryDirectory(prefix='center50_scoring_gate_') as dirname:
 root=Path(dirname);dataset=root/'synthetic_dataset';dataset.mkdir();out=root/'synthetic_run';out.mkdir();save(dataset/'manifest.json',{'dataset':'synthetic_only'})
 # Deliberately non-JSON label bytes: the gate may hash these, never decode.
 for f in ['ground_truth.jsonl','tasks.jsonl']:(dataset/f).write_text('SYNTHETIC_LABEL_BODY_DO_NOT_DECODE\n')
 save(out/'dataset_frozen_hashes.json',{f:sha(dataset/f) for f in ['ground_truth.jsonl','tasks.jsonl']})
 generation={'model':'synthetic_only','max_tokens':1};samples=[];index={};attempt_paths=[]
 for i in range(50):
  sid=f'synthetic-{i:02d}';q=f'synthetic query {i}';record={'id':sid,'messages':[{'role':'system','content':'SYNTHETIC SYSTEM'},{'role':'user','content':json.dumps({'query':q,'TEXT':{'E':[{'id':'synthetic_node'}],'V':[]}})}]};folder=out/'samples'/sid;save(folder/'input_record.json',record);cases=[]
  for condition in ns['CONDITIONS']:
   case=folder/condition;request={**generation,'messages':record['messages']};save(case/'request.json',request);h=sha(case/'request.json');cases.append({'condition':condition,'request_sha256':h});index[str(Path(sid)/condition/'request.json')]=h;save(case/'request_attempt.json',{'status':'api_error'});attempt_paths.append(case/'request_attempt.json')
  samples.append({'sample_id':sid,'query':q,'cases':cases,'record_sha256':sha(folder/'input_record.json')})
 first=attempt_paths[0].parent;save(attempt_paths[0],{'status':'completed'});save(first/'response.json',{'choices':[]});save(first/'generation.json',{'elapsed_seconds':1})
 plan={'dataset_root':str(dataset),'dataset_manifest_sha256':sha(dataset/'manifest.json'),'samples':samples,'conditions':[(c,c) for c in ns['CONDITIONS']],'planned_conditions':150,'generation':generation};save(out/'plan.json',plan);save(out/'frozen_requests.json',index);save(out/'plan_freeze.json',{'plan_sha256':sha(out/'plan.json'),'requests_index_sha256':sha(out/'frozen_requests.json')})
 original_read,original_sha=ns['_read'],ns['_sha'];label_hash_reads=[];label_body_reads=[]
 def guarded_read(p):
  path=Path(p).resolve();assert path.is_relative_to(root)
  if path.name in ['ground_truth.jsonl','tasks.jsonl']:label_body_reads.append(str(path));raise AssertionError('Offline labels were decoded by terminal gate')
  return original_read(path)
 def guarded_sha(p):
  path=Path(p).resolve();assert path.is_relative_to(root)
  if path.name in ['ground_truth.jsonl','tasks.jsonl']:label_hash_reads.append(str(path))
  return original_sha(path)
 ns['_read']=guarded_read;ns['_sha']=guarded_sha
 def expect_reject(name,expected_exception):
  try:ns['_load_terminal_run'](out)
  except expected_exception as e:checks.append({'name':name,'passed':True,'exception':type(e).__name__,'message':str(e)})
  else:raise AssertionError(name+' failed to reject')
 save(attempt_paths[-1],{'status':'in_progress'});expect_reject('149_terminal_plus_one_in_progress_blocks_analysis',RuntimeError);assert not label_hash_reads and not label_body_reads
 save(attempt_paths[-1],{'status':'api_error'});result=ns['_load_terminal_run'](out);assert len(result[3])==150 and len(result[2])==50 and len(label_hash_reads)==2 and not label_body_reads
 checks.append({'name':'150_terminal_accepts_and_hashes_labels_without_decoding','passed':True,'terminal_count':150,'label_hash_checks':2,'label_body_decodes':0})
 def tamper(path,name,exc=ValueError):
  original=path.read_bytes();path.write_bytes(original+b' ')
  try:expect_reject(name,exc)
  finally:path.write_bytes(original)
 tamper(out/'plan.json','changed_frozen_plan_rejected')
 tamper(out/'frozen_requests.json','changed_frozen_request_index_rejected')
 tamper(first/'request.json','changed_actual_request_rejected')
 tamper(dataset/'manifest.json','changed_dataset_manifest_rejected')
 tamper(dataset/'ground_truth.jsonl','changed_offline_gold_bytes_rejected_after_terminal_gate')
 tamper(dataset/'tasks.jsonl','changed_offline_task_bytes_rejected_after_terminal_gate')
 saved=(first/'generation.json').read_bytes();(first/'generation.json').unlink()
 try:expect_reject('completed_case_missing_generation_rejected',ValueError)
 finally:(first/'generation.json').write_bytes(saved)
 apicase=attempt_paths[1].parent;save(apicase/'generation.json',{'elapsed_seconds':12.5,'usage':{}});api=ns['_response_data'](apicase,{'status':'api_error'});assert api['elapsed_seconds']==12.5 and api['content'] is None
 checks.append({'name':'API_failure_keeps_observed_elapsed_without_effective_content','passed':True,'elapsed_seconds':api['elapsed_seconds']})
 assert not label_body_reads
report_path=Path('/tmp/center50_score_parse_independent_report.json');report=json.loads(report_path.read_text());assert report['script_sha256']==hashlib.sha256(source.encode()).hexdigest();report['tests'].extend(checks);report['test_count']=len(report['tests']);report['synthetic_terminal_gate_fixture_removed']=True;report['terminal_gate_tests_use_only_tmp_synthetic_files']=True;report['analyze_or_main_called']=False;report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':True,'test_count':report['test_count'],'script_sha256':report['script_sha256'],'report':str(report_path),'terminal_gate_check_count':len(checks)},ensure_ascii=False))
