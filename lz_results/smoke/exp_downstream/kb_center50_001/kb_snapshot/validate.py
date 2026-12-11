"""Read-only frozen center KB validation, using synthetic scenes only."""
import argparse,copy,difflib,hashlib,importlib.util,json,math,re,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def jsonl(path):
 def unique(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError('Duplicate JSON key: '+k)
   out[k]=v
  return out
 lines=Path(path).read_text(encoding='utf-8').splitlines();assert lines and all(s.strip() for s in lines)
 return [json.loads(s,object_pairs_hook=unique) for s in lines]
def module(filename):
 spec=importlib.util.spec_from_file_location('center_kb_'+filename.replace('.','_'),HERE/filename);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def synthetic_oracle(text):
 """Synthetic-only center oracle, never called by retrieve.py."""
 nodes=text['E'];ids=[n['id'] for n in nodes];assert len(ids)==len(set(ids))
 def center(n):
  c=n.get('center');b=n.get('bbox')
  if c is not None:
   assert len(c)==2 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in c)
   if b is not None:assert c==[(b[0]+b[2])/2,(b[1]+b[3])/2]
   return c
  if b is not None:
   assert len(b)==4 and all(math.isfinite(v) for v in b) and b[0]<b[2] and b[1]<b[3]
   return [(b[0]+b[2])/2,(b[1]+b[3])/2]
  return None
 refs=[n for n in nodes if n['category']=='烟囱']
 if len(refs)!=1:return None
 ref=refs[0];rc=center(ref)
 if rc is None:return None
 candidates=[n for n in nodes if n['category']=='桥梁' and n['id']!=ref['id']];eligible=[]
 for n in candidates:
  c=center(n)
  if c is None:return None
  if c[0]<rc[0] and c[1]<rc[1]:eligible.append((n['id'],math.hypot(c[0]-rc[0],c[1]-rc[1])))
 return [a for a,d in sorted(eligible,key=lambda x:x[1])[:2]]

def selfchecks():
 retrieve=module('retrieve.py').retrieve;cases=jsonl(HERE/'selfcheck_cases.jsonl');assert len(cases)==2;results=[]
 for case in cases:
  before=copy.deepcopy(case['TEXT']);r=retrieve(case['query'],case['TEXT']);assert before==case['TEXT']
  assert set(case['required_rule_ids'])<=set(r['matched_ids']),(case['id'],r['matched_ids'])
  assert r['matched_ids']==retrieve(case['query'],None)['matched_ids']==retrieve(case['query'],{'E':[],'V':[]})['matched_ids']
  answer=synthetic_oracle(case['TEXT']);assert answer==case['expected']['target_ids']
  result={'case_id':case['id'],'query':case['query'],'matched_ids':r['matched_ids'],'seed_ids':r['seed_ids'],'hit_reasons':[{'id':x['id'],'reasons':x['hit_reasons']} for x in r['rules']],
   'expected_handling':case['expected'],'oracle_answer':{'target_ids':answer},'evidence_independent_retrieval':True,'knowledge_context_characters':r['knowledge_context_characters'],'rule_count':len(r['matched_ids']),'LLM_invoked':False}
  if case['id']=='synthetic_complete':
   permutations=[]
   for field in ['E','V']:
    altered=copy.deepcopy(case['TEXT']);altered[field].reverse();assert synthetic_oracle(altered)==answer and retrieve(case['query'],altered)['matched_ids']==r['matched_ids'];permutations.append(field)
   noV=copy.deepcopy(case['TEXT']);noV['V']=[];assert synthetic_oracle(noV)==answer
   no_centers=copy.deepcopy(case['TEXT'])
   for n in no_centers['E']:n.pop('center',None)
   assert synthetic_oracle(no_centers)==answer
   result.update(permutation_checks=permutations,missing_edges_recoverable_from_E=True,missing_explicit_center_recoverable_from_bbox=True,center_delta_below_curation_threshold_still_eligible=True)
  else:
   witnesses=[]
   for c in [[47,47],[5,5]]:
    variant=copy.deepcopy(case['TEXT']);n=next(n for n in variant['E'] if n['id']=='synthetic_unknown');n.update(center=c,bbox=[c[0]-1,c[1]-1,c[0]+1,c[1]+1]);witnesses.append({'possible_center':c,'possible_target_ids':synthetic_oracle(variant)})
   assert set(witnesses[0]['possible_target_ids'])!=set(witnesses[1]['possible_target_ids'])
   result.update(missing_evidence='An eligible candidate lacks center, bbox and center-distance evidence; multiple geometric completions change the answer set.',ambiguity_witness=witnesses)
  result['passed']=True;results.append(result)
 return {'passed':True,'method':'query-only unchanged lexical retrieval plus entirely synthetic center-geometry oracle; no model inference','case_count':2,'cases':results}

def validate(write_report=False):
 manifest=read(HERE/'manifest.json');assert not(write_report and manifest.get('frozen')),'Frozen KB is read-only'
 entries=jsonl(HERE/'entries.jsonl');sources=jsonl(HERE/'sources.jsonl');byid={e['id']:e for e in entries};smap={s['id']:s for s in sources}
 assert len(entries)==len(byid)==manifest['entry_count'] and len(sources)==len(smap)==manifest['source_count']
 required={'id','task_id','title','type','triggers','applies_when','required_evidence','steps','exceptions','if_missing','sources'}
 for e in entries:
  assert required<=set(e) and e['task_id']==manifest['task_id']
  assert all(isinstance(e[k],str) and e[k] for k in ['id','task_id','title','type','applies_when'])
  assert all(isinstance(e[k],list) and e[k] for k in ['triggers','required_evidence','steps','exceptions','if_missing','sources'])
  assert all(isinstance(x,str) and x for x in e['triggers']+e['steps']+e['exceptions']+e['if_missing'])
  assert all(set(x)=={'field','need'} and all(isinstance(v,str) and v for v in x.values()) for x in e['required_evidence'])
  assert all(d in byid and d!=e['id'] for d in e.get('dependencies',[]))
  for ref in e['sources']:
   source=smap[ref['source_id']];assert ref['path']==source['path'] and ref['category']==source['category'] and ref['locator'] in {x['locator'] for x in source['segments']}
   assert source['purpose'] in ['task_rule_source','conversation_definition_snapshot']
 seen=set();active=set()
 def visit(i):
  assert i not in active,'Dependency cycle'
  if i in seen:return
  active.add(i)
  for d in byid[i].get('dependencies',[]):visit(d)
  active.remove(i);seen.add(i)
 for i in byid:visit(i)
 source_results=[]
 for source in sources:
  original=ROOT/source['path'];assert original.is_file() and sha(original)==source['source_sha256'],source['path']
  lines=original.read_text().splitlines(keepends=True);expected=''
  for segment in source['segments']:
   a,b=segment['start_line'],segment['end_line'];assert 1<=a<=b<=len(lines);text=''.join(lines[a-1:b]);assert hashlib.sha256(text.encode()).hexdigest()==segment['sha256']
   expected+=f"# {source['path']}:{a}-{b} :: {segment['locator']}\n{text}\n"
  assert (HERE/source['snapshot']).read_text()==expected and sha(HERE/source['snapshot'])==source['snapshot_sha256'];assert source['sample_content_used'] is False
  source_results.append({'id':source['id'],'live_hash_verified':True,'source_segments_and_snapshot_verified':True,'sample_content_used':False})
 old=HERE.parent/'v0.1.0';assert sha(HERE/'retrieve.py')==sha(old/'retrieve.py')=='2144d38385b1d316190d038ad3fc2a88a4db42806e442f51449ec7c20a2078bd'
 assert sha(HERE/'retrieval_config.json')==sha(old/'retrieval_config.json')=='77b1f8e22076f860c6bcc689291f1e094ce75aac9d478749a94e8479af927203'
 assert sha(HERE/'entries.jsonl')==manifest['entries_sha256'] and sha(HERE/'retrieval_config.json')==manifest['retrieval_config_sha256']
 config=read(HERE/'retrieval_config.json');assert config['seed_top_k']==6 and not config['text_assisted_ranking'] and config['hard_rule_cap'] is None and config['always_include']==['RGQ-024','RGQ-025']
 assert all(x in byid for x in config['always_include'])
 serialized=json.dumps(entries,ensure_ascii=False)
 leaks={'scene_node_IDs':r'\bo\d{3,}\b','scene_image_IDs':r'(?:dior-center-|dior-)\d+','numeric_bbox_examples':r'\[\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*\]',
 'forbidden_sample_paths':r'(?:ground_truth\.jsonl|tasks\.jsonl|/task\.json|curation/|samples/|results/|output/runs/)', 'old_distance_metric':r'dist_box_px','curation_thresholds_as_rules':r'(?:8|20)\s*(?:px|像素)'}
 hits={name:re.findall(pattern,serialized) for name,pattern in leaks.items()};assert not any(hits.values()),hits
 assert all(manifest['data_split'][x]==0 for x in ['training_examples_used','validation_examples_used','test_examples_used','scene_answers_used'])
 texts=[(e['id'],re.sub(r'\s+','',e['title']+e['applies_when']+''.join(e['steps']))) for e in entries];assert len({t for i,t in texts})==len(texts)
 near=[]
 for pos,(i,a) in enumerate(texts):
  for j,b in texts[pos+1:]:
   ratio=difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
   if ratio>=.85:
    expected=({i,j}<={f'RGQ-{x:03d}' for x in [8,9,10,11]} or {i,j}=={'RGQ-017','RGQ-018'});near.append({'left':i,'right':j,'ratio':ratio,'intentional_direction_or_rank_opposites':expected});assert expected
 checks=selfchecks();frozen=bool(manifest.get('frozen'));artifacts=manifest.get('artifact_sha256',{});verified=False
 if frozen:
  assert artifacts
  for path,h in artifacts.items():assert (HERE/path).is_file() and sha(HERE/path)==h,path
  checklines=(HERE/'checksums.sha256').read_text().splitlines();checksum_paths={}
  for l in checklines:
   h,path=l.split('  ',1);assert sha(HERE/path)==h;checksum_paths[path]=h
  assert set(checksum_paths)==set(artifacts)|{'manifest.json'}
  actual={str(p.relative_to(HERE)) for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts};assert actual==set(artifacts)|{'manifest.json','checksums.sha256'}
  verified=True
 result={'passed':True,'task_id':manifest['task_id'],'kb_version':manifest['kb_version'],'entry_count':len(entries),'source_count':len(sources),'entry_IDs_unique':True,'required_fields_passed':True,'acyclic_dependencies':True,
 'sources':source_results,'no_sample_answer_leakage':True,'leak_pattern_hits':hits,'near_duplicate_checks':near,'query_only_retriever_identical_to_legacy':True,'fixed_workflow_verbatim_legacy':True,'selfchecks':checks,
 'frozen_integrity':{'frozen':frozen,'verified':verified,'artifact_count':len(artifacts)},'LLM_invoked':False}
 oldflow=[line[2:] for line in (old/'experiment_plan.md').read_text().splitlines() if line.startswith('> ')];assert len(oldflow)==1 and (HERE/'fixed_workflow.txt').read_text()==oldflow[0]+'\n'
 if write_report:
  (HERE/'selfcheck_results.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n');(HERE/'validation_report.json').write_text(json.dumps({**result,'report_stage':'pre-freeze static evidence; run validate.py after freeze for live hash verification'},ensure_ascii=False,indent=2)+'\n')
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--write-report',action='store_true');a=p.parse_args();print(json.dumps(validate(a.write_report),ensure_ascii=False,indent=2))
