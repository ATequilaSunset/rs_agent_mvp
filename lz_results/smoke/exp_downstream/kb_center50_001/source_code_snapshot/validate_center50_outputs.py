#!/usr/bin/env python3
"""Read-only final audit after all150 attempts AND offline analyze have finished.

Run only after analysis:
  python /tmp/validate_center50_outputs.py --output-dir /absolute/run/directory
The sole output written is output_dir/validation.json. No model calls, retries,
scoring corrections, request edits, dataset edits, or KB edits are performed.
Actual dataset ground_truth/tasks bodies are never decoded by this validator;
only their frozen bytes are hashed after the terminal gate. It validates scores
against the offline IDs already present in the completed analysis summary.
"""
from __future__ import annotations
import argparse,csv,datetime,hashlib,json,math,os,re,sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote,urlsplit
sys.dont_write_bytecode=True
ROOT=Path('/data/lz/pythonProjects/RS_Agent_MVP')
DEFAULT_OUTPUT=ROOT/'results/exp_downstream/kb_center50_001'
CONDITIONS=('A_baseline','B_workflow','C_retrieved_kb')
TERMINAL={'completed','api_error','context_error','interrupted_unknown'}
REVIEWED_ANALYZER_SHA='34b1336524840998d373564d940074c3f29d2e08d0be461ef5e3beaa82ca34a6'

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def jsonl(path):return [json.loads(s) for s in Path(path).read_text(encoding='utf-8').splitlines() if s.strip()]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def tree_hashes(folder):return {str(p.relative_to(folder)):sha(p) for p in sorted(Path(folder).rglob('*')) if p.is_file()}
def same(a,b):
 if isinstance(a,bool) or isinstance(b,bool):return type(a)==type(b) and a==b
 if isinstance(a,(int,float)) and isinstance(b,(int,float)):return math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-9)
 if isinstance(a,dict) and isinstance(b,dict):return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
 if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
 return a==b

class Audit:
 def __init__(self):self.checks=[];self.warnings=[]
 def check(self,name,okay,detail=None):
  row={'name':name,'passed':bool(okay)}
  if detail is not None:row['detail']=detail
  self.checks.append(row)
  return bool(okay)
 def require(self,name,okay,detail=None):
  if not self.check(name,okay,detail):raise ValueError(name)
 def warn(self,text):self.warnings.append(text)

class DuplicateKey(ValueError):pass
def parse_effective(content,node_ids,finish,status,normalize=False):
 def load(s):
  def unique(pairs):
   d={}
   for k,v in pairs:
    if k in d:raise DuplicateKey(k)
    d[k]=v
   return d
  def badconstant(s):raise ValueError(s)
  obj=json.loads(s,object_pairs_hook=unique,parse_constant=badconstant)
  if not isinstance(obj,dict) or set(obj)!={'target_ids'}:raise ValueError('shape')
  ids=obj['target_ids']
  if ids is None:return 'abstained',None
  if not isinstance(ids,list) or any(not isinstance(i,str) for i in ids):raise ValueError('ID type')
  if len(ids)!=len(set(ids)) or not set(ids)<=node_ids:raise ValueError('duplicate or unknown ID')
  return 'valid',ids
 parsed='invalid_response';ids=None;applied=False
 try:
  if not isinstance(content,str):raise ValueError('missing content')
  parsed,ids=load(content)
 except (ValueError,TypeError,RecursionError,OverflowError):
  if normalize and isinstance(content,str):
   m=re.fullmatch(r'\s*```(?:json)?\s*(.*?)\s*```\s*',content,re.DOTALL)
   if m and '```' not in m[1]:
    applied=True
    try:parsed,ids=load(m[1])
    except (ValueError,TypeError,RecursionError,OverflowError):parsed,ids='invalid_response',None
 available=status=='completed';valid=available and finish=='stop' and parsed=='valid'
 effective=list(ids) if valid else None
 score_status=status if not available else 'invalid_response' if finish!='stop' else parsed
 return {'prediction_valid':valid,'target_ids':effective,'status':score_status,'normalization_applied':applied,'finish_valid':available and finish=='stop','output_limit':available and finish=='length'}

def expected_score(ids,gold,valid):
 pred=set(ids or []);expected=set(gold);tp=len(pred&expected);fp=len(pred-expected);fn=len(expected-pred)
 return {'set_correct':valid and pred==expected,'ordered_correct':valid and ids==gold,'count_correct':valid and len(ids)==len(gold),
  'predicted_count':len(pred),'gold_count':len(gold),'tp':tp,'fp':fp,'fn':fn,
  'precision':tp/(tp+fp) if tp+fp else 0.0,'recall':tp/(tp+fn) if tp+fn else 0.0,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0,
  'missing_gold_ids':sorted(expected-pred),'extra_prediction_ids':sorted(pred-expected)}

def metrics(results,key):
 scores=[r[key] for r in results];n=len(scores);tp=sum(s['tp'] for s in scores);fp=sum(s['fp'] for s in scores);fn=sum(s['fn'] for s in scores)
 distance=[r[key] for r in results if r['task_type']=='directional_distance_top_k'];position=[r[key] for r in results if r['task_type']=='relative_position'];correct=sum(s['set_correct'] for s in scores)
 return {'denominator':n,'exact_set_correct_count':correct,'exact_set_accuracy':correct/n if n else None,'count_correct_count':sum(s['count_correct'] for s in scores),'count_accuracy':sum(s['count_correct'] for s in scores)/n if n else None,
  'micro':{'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else 0.0,'recall':tp/(tp+fn) if tp+fn else 0.0,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0},
  'macro':{k:sum(s[k] for s in scores)/n if n else None for k in ['precision','recall','f1']},'distance_order_denominator':len(distance),'distance_exact_order_correct_count':sum(s['ordered_correct'] for s in distance),'distance_exact_order_accuracy':sum(s['ordered_correct'] for s in distance)/len(distance) if distance else None,'distance_set_correct_count':sum(s['set_correct'] for s in distance),
  'pure_position_denominator':len(position),'pure_position_set_correct_count':sum(s['set_correct'] for s in position),'pure_position_canonical_order_correct_count':sum(s['ordered_correct'] for s in position),'status_counts':dict(Counter(s['status'] for s in scores)),'valid_prediction_count':sum(s['prediction_valid'] for s in scores),
  'strict_JSON_syntax_valid_count':sum(s['json_syntax_valid'] is True for s in scores),'output_contract_valid_count':sum(s['output_contract_valid'] is True for s in scores),'output_contract_valid_rate_all_cases':sum(s['output_contract_valid'] is True for s in scores)/n if n else None,'format_unavailable_count':sum(s['json_syntax_valid'] is None for s in scores),'null_count':sum(s['abstained'] for s in scores),'empty_selection_count':sum(s['empty_selection'] for s in scores),'output_limit_count':sum(s['output_limit'] for s in scores),'failure_tag_counts':dict(Counter(t for r in results for t in r[key+'_failure_tags']))}

def costs(results):
 def vals(field):return [r[field] for r in results if isinstance(r.get(field),(int,float))]
 elapsed,output,observed=vals('elapsed_seconds'),vals('output_tokens'),vals('observed_input_tokens')
 return {'planned_input_tokens':sum(r['input_tokens'] for r in results),'planned_added_prompt_tokens':sum(r['added_prompt_tokens'] for r in results),'mean_planned_input_tokens':sum(r['input_tokens'] for r in results)/len(results) if results else None,'observed_prompt_tokens':sum(observed),'prompt_usage_available_count':len(observed),'observed_completion_tokens':sum(output),'completion_usage_available_count':len(output),'observed_generation_seconds':sum(elapsed),'elapsed_available_count':len(elapsed),'mean_elapsed_seconds_available':sum(elapsed)/len(elapsed) if elapsed else None,'reasoning_present_count':sum(r['reasoning_present'] for r in results),'attempt_status_counts':dict(Counter(r['attempt_status'] for r in results))}

def expected_pairs(samples,source,key,exclude_control=False):
 groups={k:[] for k in ['both_correct','source_only_correct','target_only_correct','both_wrong']};added=[];elapsed=[]
 for s in samples:
  if exclude_control and s['image_id']=='12995':continue
  by={r['condition']:r for r in s['results']};a,b=by[source],by['C_retrieved_kb'];av,bv=a[key]['set_correct'],b[key]['set_correct'];group='both_correct' if av and bv else 'source_only_correct' if av else 'target_only_correct' if bv else 'both_wrong';groups[group].append(s['sample_id']);added.append(b['input_tokens']-a['input_tokens'])
  if a['elapsed_seconds'] is not None and b['elapsed_seconds'] is not None:elapsed.append(b['elapsed_seconds']-a['elapsed_seconds'])
 return {'source':source,'target':'C_retrieved_kb','denominator':sum(map(len,groups.values())),'counts':{k:len(v) for k,v in groups.items()},**groups,'net_correct_change':len(groups['target_only_correct'])-len(groups['source_only_correct']),'mean_added_input_tokens':sum(added)/len(added) if added else None,'paired_elapsed_available_count':len(elapsed),'mean_paired_elapsed_change_seconds':sum(elapsed)/len(elapsed) if elapsed else None}

class Links(HTMLParser):
 def __init__(self):super().__init__();self.local=[];self.articles=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='article':self.articles.append(a.get('data-id'))
  for key in ['href','src']:
   value=a.get(key,'');parts=urlsplit(value)
   if value and not parts.scheme and not value.startswith('#'):self.local.append(unquote(parts.path))

def live_group(group):
 members=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   s=(p/'stat').read_text();f=s[s.rfind(')')+2:].split()
   if int(f[2])==group and f[0]!='Z':members.append({'pid':int(p.name),'state':f[0]})
  except (FileNotFoundError,ProcessLookupError,PermissionError,ValueError):continue
 return members

def validate(output,audit):
 out=Path(output).resolve();audit.require('output_directory_exists',out.is_dir())
 freeze=read(out/'plan_freeze.json');audit.require('frozen_plan_and_request_index_hashes',sha(out/'plan.json')==freeze['plan_sha256'] and sha(out/'frozen_requests.json')==freeze['requests_index_sha256'])
 plan=read(out/'plan.json');index=read(out/'frozen_requests.json');samples=plan['samples'];audit.require('planned_50_distinct_samples_150_conditions',len(samples)==50 and len({s['sample_id'] for s in samples})==50 and [c for c,l in plan['conditions']]==list(CONDITIONS) and plan['planned_conditions']==len(index)==150)
 terminals={};records={};caseplans={};request_issues=[];attempt_issues=[];completed_missing=[]
 for s in samples:
  sid=s['sample_id'];folder=out/'samples'/sid;record=read(folder/'input_record.json');records[sid]=record
  if sha(folder/'input_record.json')!=s['record_sha256']:request_issues.append(sid+':input_record_hash')
  if len(record['messages'])!=2 or [m['role'] for m in record['messages']]!=['system','user']:request_issues.append(sid+':input_record_roles')
  payload=json.loads(record['messages'][1]['content'])
  if set(payload)!={'query','TEXT'} or payload['query']!=s['query']:request_issues.append(sid+':input_record_query')
  if len(s['cases'])!=3 or {c['condition'] for c in s['cases']}!=set(CONDITIONS):request_issues.append(sid+':condition_set')
  for info in s['cases']:
   name=info['condition'];case=folder/name;key=(sid,name);caseplans[key]=info;p=case/'request_attempt.json'
   if not p.exists():attempt_issues.append(sid+'/'+name+':missing_attempt');continue
   attempt=read(p);terminals[key]=attempt
   if attempt.get('status') not in TERMINAL:attempt_issues.append(sid+'/'+name+':nonterminal:'+str(attempt.get('status')))
   if attempt.get('attempt')!=1 or attempt.get('automatic_retries')!=0:attempt_issues.append(sid+'/'+name+':unexpected_attempt_or_retry_count')
   rel=str(Path(sid)/name/'request.json');reqpath=case/'request.json'
   if not reqpath.exists() or sha(reqpath)!=info['request_sha256'] or index.get(rel)!=info['request_sha256']:request_issues.append(rel+':hash');continue
   request=read(reqpath)
   if {k:v for k,v in request.items() if k!='messages'}!=plan['generation']:request_issues.append(rel+':generation')
   messages=request['messages']
   if len(messages)!=2 or messages[1]!=record['messages'][1] or not messages[0]['content'].startswith(record['messages'][0]['content']):request_issues.append(rel+':original_messages_changed')
   if name=='A_baseline' and messages!=record['messages']:request_issues.append(rel+':A_changed')
   suffix=case/'injected_system_suffix.txt'
   if suffix.is_file() and messages[0]['content'][len(record['messages'][0]['content']):]!=suffix.read_text():request_issues.append(rel+':injected_suffix')
   if attempt.get('status')=='completed':
    for f in ['response.json','generation.json','llm_final_answer.txt','llm_thinking.txt']:
     if not(case/f).is_file():completed_missing.append(sid+'/'+name+'/'+f)
 audit.require('150_attempts_all_terminal_without_required_success_rate',len(terminals)==150 and not attempt_issues,{'status_counts':dict(Counter(t.get('status') for t in terminals.values())),'issues':attempt_issues})
 audit.require('all_150_requests_and_original_records_unchanged',not request_issues,request_issues)
 audit.require('completed_attempt_response_and_actual_text_artifacts_present',not completed_missing,completed_missing)
 # No summary/offline score content is opened until ALL150 attempts are terminal.
 audit.require('analyze_outputs_exist_after_terminal_gate',all((out/f).is_file() for f in ['summary.json','comparisons.csv','analysis.md','README.md','index.html','result_matrix.png','result_matrix_fence_normalized.png']))
 dataset=Path(plan['dataset_root']);kb=Path(plan['kb_root']);legacy=ROOT/'knowledge_base/rs_graph_qa/v0.1.0';frozen_reports={}
 for label,folder,filename in [('dataset',dataset,'dataset_frozen_hashes.json'),('center_KB',kb,'kb_frozen_hashes.json'),('legacy_KB',legacy,'legacy_kb_frozen_hashes.json')]:
  expected=read(out/filename);actual=tree_hashes(folder);missing=sorted(set(expected)-set(actual));extra=sorted(set(actual)-set(expected));changed=sorted(k for k in set(expected)&set(actual) if expected[k]!=actual[k]);frozen_reports[label]={'file_count':len(expected),'missing':missing,'extra':extra,'changed':changed};audit.check(label+'_entire_frozen_tree_unchanged',not missing and not extra and not changed,frozen_reports[label])
 audit.check('dataset_and_KB_manifest_pins_unchanged',sha(dataset/'manifest.json')==plan['dataset_manifest_sha256'] and sha(kb/'manifest.json')==plan['kb_manifest_sha256'])
 audit.check('source_graph_hash_and_KB_snapshot_match_frozen_inputs',sha(dataset/'graph.jsonl')==plan['source_graph_sha256'] and tree_hashes(out/'kb_snapshot')==read(out/'kb_frozen_hashes.json'))
 audit.check('selected_graph_records_match_frozen_source', [r['id'] for r in jsonl(out/'selected_graphs.jsonl')]==[s['sample_id'] for s in samples] and all(r==records[r['id']] for r in jsonl(out/'selected_graphs.jsonl')))
 if (out/'postflight_input_integrity.json').exists():audit.check('runner_postflight_integrity_report_passed',read(out/'postflight_input_integrity.json').get('passed') is True)
 else:audit.warn('No runner postflight report; current full-tree freeze checks are the independent integrity evidence.')
 summary=read(out/'summary.json');audit.require('summary_50_samples_150_conditions_and_fixed_order',summary['sample_count']==50 and summary['condition_count']==150 and [s['sample_id'] for s in summary['samples']]==[s['sample_id'] for s in samples] and set(summary['conditions'])==set(CONDITIONS))
 audit.check('summary_matches_frozen_model_KB_and_dataset_plan',summary['generation']==plan['generation'] and summary['dataset_manifest_sha256']==plan['dataset_manifest_sha256'] and summary['kb_version']==plan['kb_version'] and summary['all_attempts_terminal_before_gold_read'] is True and summary['model_called_by_analysis'] is False)
 audit.check('thinking_and_fixed_seed_budget',plan['generation']['extra_body']['chat_template_kwargs']['enable_thinking'] is True and plan['generation']['seed']==42 and plan['generation']['max_tokens']==4096)
 by_condition={name:[] for name in CONDITIONS};case_reports=[];score_issues=[];artifact_issues=[];token_mismatch=[];case_keys=set()
 for s,ps in zip(summary['samples'],samples):
  sid=s['sample_id'];gold=s['expected_ids'];payload=json.loads(records[sid]['messages'][1]['content']);nodeids={n['id'] for n in payload['TEXT']['E']};audit.check('summary_sample_'+sid,s['query']==ps['query'] and s['image_id']==ps['image_id'] and s['task_type']==ps['task_type'] and isinstance(gold,list) and len(gold)>0 and len(gold)==len(set(gold)) and set(gold)<=nodeids and [r['condition'] for r in s['results']]==list(CONDITIONS))
  for result in s['results']:
   name=result['condition'];key=(sid,name);case=out/'samples'/sid/name;attempt=terminals[key];case_keys.add(key);info=caseplans[key];status=attempt['status'];content=None;thinking='';finish=None;generation=read(case/'generation.json') if (case/'generation.json').exists() else {};usage={}
   if status=='completed':
    response=read(case/'response.json');choices=response.get('choices') or [] if isinstance(response,dict) else []
    if choices and isinstance(choices[0],dict):
     message=choices[0].get('message') or {};message=message if isinstance(message,dict) else {};content=message.get('content');thinking=message.get('reasoning_content') or '';thinking=thinking if isinstance(thinking,str) else '';finish=choices[0].get('finish_reason')
    usage=generation.get('usage') or (response.get('usage') if isinstance(response,dict) else None) or {}
    if isinstance(content,str) and (case/'llm_final_answer.txt').read_text()!=content:artifact_issues.append(str(case/'llm_final_answer.txt'))
    if (case/'llm_thinking.txt').read_text()!=thinking:artifact_issues.append(str(case/'llm_thinking.txt'))
    if generation.get('finish_reason')!=finish:artifact_issues.append(str(case/'generation.json')+':finish_reason')
   else:usage=generation.get('usage') or {}
   usage=usage if isinstance(usage,dict) else {}
   if result['attempt_status']!=status or result['finish_reason']!=finish or result['input_tokens']!=info['input_tokens'] or result['added_prompt_tokens']!=info['added_prompt_tokens'] or result['reasoning_present']!=bool(thinking.strip()) or result['reasoning_characters']!=len(thinking):score_issues.append(sid+'/'+name+':response_metadata')
   if result['observed_input_tokens']!=usage.get('prompt_tokens') or result['output_tokens']!=usage.get('completion_tokens') or not same(result['elapsed_seconds'],generation.get('elapsed_seconds')):score_issues.append(sid+'/'+name+':usage_or_elapsed')
   if usage.get('prompt_tokens') is not None and usage['prompt_tokens']!=info['input_tokens']:token_mismatch.append(sid+'/'+name)
   for which,normalize,predfile in [('strict',False,'prediction_strict.json'),('secondary',True,'prediction_fence_normalized.json')]:
    parsed=parse_effective(content,nodeids,finish,status,normalize);score=result[which];expected={**parsed,**expected_score(parsed['target_ids'],gold,parsed['prediction_valid'])}
    if not all(same(score.get(k),v) for k,v in expected.items()):score_issues.append(sid+'/'+name+':'+which+':effective_IDs_or_scoring')
    if not score['prediction_valid'] and not(score['target_ids'] is None and score['tp']==score['fp']==0 and score['fn']==len(gold)):score_issues.append(sid+'/'+name+':'+which+':invalid_received_targets')
    p=case/predfile
    if not p.is_file():artifact_issues.append(str(p))
    else:
     saved=read(p)
     if any(not same(saved.get(k),score.get(k)) for k in ['target_ids','prediction_valid','status','attempt_status','finish_reason']):artifact_issues.append(str(p)+':prediction_fields')
   scoring=case/'scoring.json';per_summary=case/'summary.json'
   if not scoring.exists() or not per_summary.exists():artifact_issues.append(str(case)+':scoring_or_summary_missing')
   else:
    sc=read(scoring)
    if sc.get('offline_expected_ids')!=gold or not same(sc.get('strict'),result['strict']) or not same(sc.get('sole_fence_normalized_auxiliary'),result['secondary']) or not same(read(per_summary),result):artifact_issues.append(str(case)+':scoring_or_summary_disagreement')
   by_condition[name].append(result);case_reports.append({'sample_id':sid,'condition':name,'attempt_status':status,'finish_reason':finish,'strict_prediction_valid':result['strict']['prediction_valid'],'strict_set_correct':result['strict']['set_correct'],'secondary_set_correct':result['secondary']['set_correct'],'effective_prediction_ids':result['strict']['target_ids'],'attempt_sha256':sha(case/'request_attempt.json'),'response_sha256':sha(case/'response.json') if(case/'response.json').is_file() else None})
 audit.check('all_150_cases_scored_without_dropping_failures',len(case_keys)==150 and all(len(v)==50 for v in by_condition.values()))
 audit.check('raw_responses_independently_match_effective_IDs_and_scores',not score_issues,score_issues)
 audit.check('actual_text_predictions_and_case_scoring_artifacts_consistent',not artifact_issues,artifact_issues)
 audit.check('observed_prompt_tokens_match_preflight_when_available',not token_mismatch,token_mismatch)
 audit.check('exactly_one_control_and49_new',sum(s['image_id']=='12995' for s in summary['samples'])==1 and all(s['cohort']==('seen_control_12995' if s['image_id']=='12995' else 'new_49') for s in summary['samples']))
 aggregate_issues=[]
 for name,results in by_condition.items():
  a=summary['conditions'][name]
  if not same(read(out/(name+'_aggregate.json')),a):aggregate_issues.append(name+':aggregate_file')
  groups={'all_50':results,'new_49':[r for r in results if r['image_id']!='12995'],'control_12995':[r for r in results if r['image_id']=='12995']}
  for which in ['strict','secondary']:
   for group,subset in groups.items():
    if not same(a[which][group],metrics(subset,which)):aggregate_issues.append(name+':'+which+':'+group)
   prediction_rows=jsonl(out/(name+'_predictions_'+which+'.jsonl'))
   if not same(prediction_rows,[{'sample_id':r['sample_id'],'condition':name,**r[which]} for r in results]):aggregate_issues.append(name+':prediction_jsonl:'+which)
  if not same(jsonl(out/(name+'_scoring.jsonl')),results) or not same(a['costs'],costs(results)):aggregate_issues.append(name+':scoring_jsonl_or_costs')
  if a['strict']['all_50']['denominator']!=50 or a['strict']['all_50']['distance_order_denominator']!=40 or a['strict']['all_50']['pure_position_denominator']!=10:aggregate_issues.append(name+':50_40_10_denominators')
 audit.check('aggregate_files_and_50_49_1_denominators_and_costs_recompute',not aggregate_issues,aggregate_issues)
 pair_issues=[]
 for field,key,exclude in [('pairwise_strict','strict',False),('pairwise_strict_new49','strict',True),('pairwise_fence_normalized_auxiliary','secondary',False)]:
  for label,source in [('A_to_C','A_baseline'),('B_to_C','B_workflow')]:
   if not same(summary[field][label],expected_pairs(summary['samples'],source,key,exclude)):pair_issues.append(field+':'+label)
 audit.check('paired_gains_losses_and_denominators_recompute',not pair_issues,pair_issues)
 with (out/'comparisons.csv').open(encoding='utf-8-sig',newline='') as stream:table=list(csv.DictReader(stream))
 csv_issues=[]
 if len(table)!=50:csv_issues.append('not50rows')
 for row,s in zip(table,summary['samples']):
  if any(row.get(k)!=s[k] for k in ['sample_id','image_id','query','cohort']) or json.loads(row['gold_ids'])!=s['expected_ids']:csv_issues.append(s['sample_id']+':identity')
  by={r['condition'][0]:r for r in s['results']}
  for letter,r in by.items():
   if json.loads(row[letter+'_ids'])!=r['strict']['target_ids']:csv_issues.append(s['sample_id']+':'+letter+':ids')
   for field,value in [('set_correct',r['strict']['set_correct']),('normalized_set_correct',r['secondary']['set_correct']),('ordered_correct',r['strict']['ordered_correct'])]:
    if row[letter+'_'+field]!=str(value):csv_issues.append(s['sample_id']+':'+letter+':'+field)
   if row[letter+'_status']!=r['strict']['status'] or row[letter+'_finish_reason']!=('' if r['finish_reason'] is None else str(r['finish_reason'])):csv_issues.append(s['sample_id']+':'+letter+':status')
   for field in ['input_tokens','output_tokens','elapsed_seconds']:
    v=r[field];cell=row[letter+'_'+field]
    if (v is None and cell!='') or (v is not None and not same(float(cell),v)):csv_issues.append(s['sample_id']+':'+letter+':'+field)
  if int(row['C_minus_A_exact'])!=int(by['C']['strict']['set_correct'])-int(by['A']['strict']['set_correct']) or int(row['C_minus_B_exact'])!=int(by['C']['strict']['set_correct'])-int(by['B']['strict']['set_correct']):csv_issues.append(s['sample_id']+':paired_delta')
 audit.check('CSV50_rows_scores_order_status_and_costs_match_summary',not csv_issues,csv_issues)
 # Validate that all expected graphics exist/decode, without rerendering anything.
 from PIL import Image
 import xml.etree.ElementTree as ET
 image_errors=[];png_count=svg_count=0;graphic_hashes={}
 for s in summary['samples']:
  for ext in ['png','svg']:
   p=out/'samples'/s['sample_id']/('comparison.'+ext)
   try:
    if ext=='png':
     with Image.open(p) as im:im.verify()
     png_count+=1
    else:ET.parse(p);svg_count+=1
    graphic_hashes[str(p.relative_to(out))]=sha(p)
   except Exception as error:image_errors.append(str(p)+':'+repr(error))
 pages=summary.get('overview_pages',[]);audit.check('five_overview_pages_expected',pages==[f'overview_{i:02d}.jpg' for i in range(1,6)])
 for filename in ['result_matrix.png','result_matrix_fence_normalized.png']+pages:
  p=out/filename
  try:
   with Image.open(p) as im:im.verify()
   graphic_hashes[filename]=sha(p)
  except Exception as error:image_errors.append(str(p)+':'+repr(error))
 audit.check('50_PNG50_SVG_two_matrices_five_overviews_valid',png_count==svg_count==50 and not image_errors,image_errors)
 page=Links();page.feed((out/'index.html').read_text());missing_links=[]
 for relative in page.local:
  p=(out/relative).resolve()
  if not p.is_relative_to(out) or not p.is_file():missing_links.append(relative)
 audit.check('index50_sample_cards_and_all_local_links_resolve',page.articles==[s['sample_id'] for s in summary['samples']] and not missing_links,{'article_count':len(page.articles),'local_link_count':len(page.local),'missing':missing_links})
 log=out/'run.log';audit.check('actual_run_log_present',log.is_file())
 if log.is_file():
  text=log.read_text(errors='replace');logged=re.findall(r'^REQUEST\s+\d+/150\s+(\S+)\s+(\S+)\s+input=',text,re.MULTILINE);counts=Counter(logged);extra=[k for k in counts if k not in terminals];repeated=[{'key':list(k),'count':v} for k,v in counts.items() if v>1];missing_sent=[list(k) for k,a in terminals.items() if a['status'] not in ['context_error'] and not counts[k]]
  audit.check('request_log_has_no_duplicates_or_missing_sent_cases',not extra and not repeated and not missing_sent,{'request_log_lines':len(logged),'extra':extra,'repeated':repeated,'missing':missing_sent})
 # Service cleanup evidence: inspect only; never signal a process or call a GPU.
 cleanup={'owned_service_present':(out/'service_owner.json').exists()}
 if cleanup['owned_service_present']:
  owner=read(out/'service_owner.json');cleanup['owner_pid']=owner.get('pid');shutdownpath=out/'service_shutdown.json';audit.check('owned_service_shutdown_report_present',shutdownpath.is_file())
  if shutdownpath.is_file():
   shutdown=read(shutdownpath);cleanup['shutdown_status']=shutdown.get('status');cleanup['recorded_group_members_after']=shutdown.get('group_members_after');cleanup['recorded_port_closed']=shutdown.get('port_closed');pid=int(owner['pid']);cleanup['live_group_members_now']=live_group(pid)
   audit.check('owned_service_stopped_and_group_empty',shutdown.get('target_pid')==pid and shutdown.get('status') in ['stopped','already_stopped'] and shutdown.get('group_members_after')==[] and not cleanup['live_group_members_now'],cleanup)
   audit.check('owned_service_port_closed_at_shutdown',shutdown.get('port_closed') is True)
  if(out/'stop_service_command.json').exists():audit.check('owned_service_stop_command_succeeded',read(out/'stop_service_command.json').get('returncode')==0)
 else:audit.warn('No service_owner.json: validator will not infer ownership or stop unrelated services.')
 current_analysis=ROOT/'scripts/analyze_center50_experiment.py';analysis_sha=sha(current_analysis);audit.check('analysis_code_matches_synthetically_reviewed_revision',analysis_sha==REVIEWED_ANALYZER_SHA,{'current':analysis_sha,'reviewed':REVIEWED_ANALYZER_SHA})
 runner=ROOT/'scripts/run_center50_kb_abc.py';current_runner_sha=sha(runner);amendment_path=out/'code_safety_amendment.json'
 if amendment_path.is_file():
  amendment=read(amendment_path);initial_snapshot=out/'source_code_snapshot/run_center50_kb_abc.py';recovery_snapshot=out/'source_code_snapshot/run_center50_kb_abc_recovery.py';launch_path=out/'runner_launch.json'
  initial_snapshot_sha=sha(initial_snapshot) if initial_snapshot.is_file() else None;launch=read(launch_path) if launch_path.is_file() else {};initial_declared=amendment.get('actual_running_process_uses_initial_runner_sha256');recovery_declared=amendment.get('runner_recovery_source_sha256')
  audit.check('actual_initial_runner_snapshot_and_launch_match_frozen_plan',initial_snapshot_sha==launch.get('runner_sha256')==initial_declared==plan['runner_sha256'],{'frozen_plan_runner_sha256':plan['runner_sha256'],'initial_snapshot_sha256':initial_snapshot_sha,'runner_launch_sha256':launch.get('runner_sha256'),'amendment_actual_initial_runner_sha256':initial_declared})
  recovery_snapshot_sha=sha(recovery_snapshot) if recovery_snapshot.is_file() else None
  audit.check('current_runner_matches_declared_safety_amendment',isinstance(recovery_declared,str) and current_runner_sha==recovery_declared and recovery_snapshot_sha==recovery_declared,{'current_runner_sha256':current_runner_sha,'amendment_runner_recovery_source_sha256':recovery_declared,'recovery_snapshot_sha256':recovery_snapshot_sha,'amendment_file_sha256':sha(amendment_path)})
  audit.check('runner_safety_amendment_preserves_scoring_and_frozen_requests',amendment.get('scoring_contract_unchanged') is True and amendment.get('frozen_requests_and_generation_settings_unchanged') is True)
 else:
  audit.check('runner_matches_frozen_plan_revision',current_runner_sha==plan['runner_sha256'])
 # Recheck externally frozen trees at the end; writing validation.json is outside
 # all dataset/KB/request trees and does not change a request or score artifact.
 audit.check('plan_request_index_unchanged_during_validation',sha(out/'plan.json')==freeze['plan_sha256'] and sha(out/'frozen_requests.json')==freeze['requests_index_sha256'])
 return {'sample_count':50,'attempt_count':150,'attempt_status_counts':dict(Counter(t['status'] for t in terminals.values())),'case_reports':case_reports,'frozen_tree_checks':frozen_reports,'graphics_sha256':graphic_hashes,'service_cleanup':cleanup,'summary_sha256':sha(out/'summary.json'),'CSV_sha256':sha(out/'comparisons.csv'),'run_log_sha256':sha(log) if log.is_file() else None,'analysis_script_sha256':analysis_sha,
 'limitations':['Rendered boxes are not re-detected from pixels; renderer code revision and effective strict selection data are checked.','Missing usage is not treated as evidence of zero model consumption; failure cases remain in all denominators.','Only analysis summary IDs are decoded for score consistency; original offline gold/task files are checked as frozen bytes.']}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,default=DEFAULT_OUTPUT);args=parser.parse_args();out=args.output_dir.resolve();audit=Audit();payload={};error=None
 try:payload=validate(out,audit)
 except Exception as exc:error=f'{type(exc).__name__}: {exc}';audit.check('validation_completed_without_exception',False,error)
 report={'schema_version':1,'validator':'center50 final experiment outputs','validator_script':str(Path(__file__).resolve()),'validator_sha256':sha(__file__),'executed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'output_dir':str(out),'passed':all(c['passed'] for c in audit.checks) and error is None,'checks':audit.checks,'warnings':audit.warnings,'error':error,**payload,'LLM_requests_sent':False,'retries_or_resampling_performed':False,'score_or_request_artifacts_modified':False,'dataset_or_KB_modified':False,'actual_gold_or_task_bodies_decoded':False,'only_output_written':'validation.json'}
 if not out.is_dir():raise FileNotFoundError('Existing experiment output directory required; nothing written')
 (out/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print(json.dumps({'passed':report['passed'],'report':str(out/'validation.json'),'checks':len(audit.checks),'failed_checks':[c['name'] for c in audit.checks if not c['passed']],'error':error},ensure_ascii=False));return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
