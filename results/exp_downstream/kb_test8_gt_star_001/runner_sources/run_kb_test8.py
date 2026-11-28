"""Frozen-KB A/B/C diagnostic on eight query-stratified, preselected test items."""
import argparse
from collections import Counter
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.trace import save_json,sha256
from rs_agent.evaluation import evaluate_predictions
from rs_agent.graph_qa import parse_target_ids
from rs_agent.graph_io import DIOR_CATEGORY_ZH
from run_exp6_kb_abc import parse as parse_response,now,compact

SOURCE=ROOT/'output/runs/dior39_001/graph.jsonl'
KB=ROOT/'knowledge_base/rs_graph_qa/v0.1.0'
OUT=ROOT/'results/exp_downstream/kb_test8_001'
BASE=ROOT/'results/exp_downstream/exp6/rerun_top9_removed'
CONDITIONS=[('A_baseline','A 原输入'),('B_workflow','B 固定流程'),('C_retrieved_kb','C 检索规则')]
EXCLUDED='dior-23416-distance_top_k'
DIRECTIONS=['左上方','右上方','左下方','右下方','左侧','右侧','上方','下方']


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def hashes(folder):
    return {str(p.relative_to(folder)):sha256(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def metadata(query):
    rank='nearest' if '最近' in query else 'farthest' if '最远' in query else 'unknown'
    match=re.search(r'(?:最近|最远)的?([一二两三])',query)
    k={'一':1,'二':2,'两':2,'三':3}.get(match.group(1)) if match else None
    stripped=query
    for term in ['最上方','最下方','最左侧','最右侧']:
        stripped=stripped.replace(term,'')
    direction=next((d for d in DIRECTIONS if d in stripped),None)
    ref='top' if '最上方' in query else 'bottom' if '最下方' in query else 'leftmost' if '最左侧' in query else 'rightmost' if '最右侧' in query else 'unique'
    return {'rank':rank,'k':k,'direction':direction,
        'direction_type':'diagonal' if direction and len(direction)==3 else 'cardinal' if direction else 'unrestricted',
        'reference_type':ref}


def choose(rows):
    candidates=[r for r in rows if r['id']!=EXCLUDED]
    assert len(candidates)==38
    shuffled=candidates.copy()
    random.Random(42).shuffle(shuffled)
    order={r['id']:i for i,r in enumerate(shuffled)}
    metas={r['id']:metadata(json.loads(r['messages'][1]['content'])['query']) for r in candidates}
    def features(m):
        return {('rank',m['rank']),('k',str(m['k'])),('direction_type',m['direction_type']),('reference_type',m['reference_type'])}
    covered=set()
    counts=Counter()
    chosen=[]
    trace=[]
    for step in range(8):
        available=[r for r in shuffled if r['id'] not in {c['id'] for c in chosen} and counts[metas[r['id']]['rank']]<4]
        selected=min(available,key=lambda r:(-len(features(metas[r['id']])-covered),order[r['id']]))
        meta=metas[selected['id']]
        new=features(meta)-covered
        trace.append({'step':step+1,'sample_id':selected['id'],'new_query_features':sorted([list(x) for x in new]),'metadata':meta})
        covered |= features(meta)
        counts[meta['rank']]+=1
        chosen.append(selected)
    assert counts=={'nearest':4,'farthest':4}
    positions={r['id']:i for i,r in enumerate(rows)}
    chosen.sort(key=lambda r:positions[r['id']])
    universe=set().union(*(features(m) for m in metas.values()))
    return chosen,{'algorithm':'greedy maximize previously uncovered query-only rank/k/direction-type/reference-type features; seeded shuffle breaks ties; fixed quota 4 nearest + 4 farthest',
        'seed':42,'excluded_ids':[EXCLUDED],'selection_trace':trace,'source_order_execution':True,
        'covered_features':sorted([list(x) for x in covered]),'uncovered_features':sorted([list(x) for x in universe-covered]),
        'gold_or_predictions_used':False,'graph_node_counts_used_for_selection':False,'metadata':metas}


def prepare():
    from transformers import AutoTokenizer
    if OUT.exists() and any(OUT.iterdir()):
        raise FileExistsError('Existing output; do not overwrite experiment')
    OUT.mkdir(parents=True,exist_ok=True)
    check=subprocess.run([sys.executable,str(KB/'validate.py')],capture_output=True,text=True,check=True)
    v=json.loads(check.stdout)
    assert v['passed'] and v['frozen_integrity']['verified']
    save_json(OUT/'kb_preflight_validation.json',v)
    save_json(OUT/'kb_original_hashes.json',hashes(KB))
    shutil.copytree(KB,OUT/'kb_snapshot')
    raw=SOURCE.read_bytes()
    raw_lines=raw.splitlines(keepends=True)
    rows=[json.loads(line) for line in raw_lines if line.strip()]
    assert len(rows)==39 and len({r['id'] for r in rows})==39
    selected,selection=choose(rows)
    save_json(OUT/'selection.json',selection)
    original_lines={json.loads(line)['id']:line for line in raw_lines if line.strip()}
    (OUT/'selected_graphs.jsonl').write_bytes(b''.join(original_lines[r['id']] for r in selected))
    base_request=read(BASE/'request.json')
    settings={k:v for k,v in base_request.items() if k!='messages'}
    assert settings['extra_body']['chat_template_kwargs']['enable_thinking'] is True
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    workflow_lines=[line[2:] for line in (KB/'experiment_plan.md').read_text().splitlines() if line.startswith('> ')]
    assert len(workflow_lines)==1
    workflow=workflow_lines[0]
    (OUT/'fixed_workflow.txt').write_text(workflow+'\n')
    spec=importlib.util.spec_from_file_location('test8_frozen_retrieval',KB/'retrieve.py')
    retrieval_module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(retrieval_module)
    header='\n\n通用辅助规则：以下内容只解释如何使用当前图中的证据，不包含本题场景事实，不覆盖上方原始协议。\n'
    samples=[]
    for record in selected:
        sample=OUT/'samples'/record['id']
        sample.mkdir(parents=True)
        payload=json.loads(record['messages'][1]['content'])
        graph=payload['TEXT']
        (sample/'graph.jsonl').write_bytes(original_lines[record['id']])
        save_json(sample/'input_record.json',record)
        retrieval=retrieval_module.retrieve(payload['query'],graph)
        save_json(sample/'retrieval.json',retrieval)
        knowledge=compact(retrieval['knowledge_context'])
        (sample/'knowledge_context.txt').write_text(knowledge)
        suffixes={'A_baseline':'','B_workflow':header+'<fixed_workflow>\n'+workflow+'\n</fixed_workflow>',
            'C_retrieved_kb':header+'<retrieved_task_rules kb_version="v0.1.0">\n'+knowledge+'\n</retrieved_task_rules>'}
        base_tokens=len(tokenizer.apply_chat_template(record['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
        cases=[]
        for name,label in CONDITIONS:
            messages=copy.deepcopy(record['messages'])
            messages[0]['content']+=suffixes[name]
            assert messages[1]==record['messages'][1]
            assert all(node['id'] not in suffixes[name] for node in graph['E'])
            request={**copy.deepcopy(settings),'messages':messages}
            tokens=len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=True))
            case=sample/name
            save_json(case/'request.json',request)
            (case/'injected_system_suffix.txt').write_text(suffixes[name])
            info={'condition':name,'label':label,'input_tokens':tokens,'added_prompt_tokens':tokens-base_tokens,
                'fits_context':tokens+settings['max_tokens']<=40960,'request_sha256':sha256(case/'request.json'),
                'user_content_unchanged':True,'query_TEXT_and_E_V_order_unchanged':True,'generation_settings_unchanged':True}
            save_json(case/'input_integrity.json',info)
            cases.append(info)
        samples.append({'sample_id':record['id'],'query':payload['query'],'metadata':selection['metadata'][record['id']],
            'nodes':len(graph['E']),'edges':len(graph.get('V',[])),'rule_ids':retrieval['matched_ids'],
            'rule_count':len(retrieval['matched_ids']),'graph_sha256':sha256(sample/'graph.jsonl'),'cases':cases})
    protected={str(p):sha256(p) for p in [SOURCE,ROOT/'src/rs_agent/evaluation.py',ROOT/'src/rs_agent/graph_qa.py',ROOT/'scripts/run_exp6_kb_abc.py']}
    save_json(OUT/'protected_files.json',protected)
    plan={'created_at_utc':now(),'source':str(SOURCE),'source_sha256':sha256(SOURCE),'selection_policy':selection['algorithm'],
        'sample_count':8,'conditions':CONDITIONS,'planned_conditions':24,'samples':samples,'generation':settings,
        'model_path':'/data/lz/models/Qwen3-32B','base_url':'http://127.0.0.1:18000/v1','max_model_len':40960,
        'reasoning_parser':'deepseek_r1','seed':42,'samples_per_condition':1,'automatic_retries':0,
        'kb_version':'v0.1.0','kb_manifest_sha256':sha256(KB/'manifest.json'),'kb_entries_sha256':sha256(KB/'entries.jsonl'),
        'primary_parser':'strict raw final JSON','secondary_parser':'uniform sole outer Markdown fence stripping; no target repair',
        'gold_policy':'gold only after all 24 conditions have terminal records; never used for selection/retrieval/prompt assembly',
        'context_policy':'no truncation; record context_error if full input plus fixed output budget exceeds native 40960',
        'development_scope':'previously available test pool; development diagnostic, not an unseen final benchmark',
        'script_sha256':sha256(__file__)}
    plan['planned_model_requests']=sum(c['fits_context'] for s in samples for c in s['cases'])
    plan['preflight_context_errors']=24-plan['planned_model_requests']
    plan['common_runnable_sample_ids']=[s['sample_id'] for s in samples if all(c['fits_context'] for c in s['cases'])]
    save_json(OUT/'plan.json',plan)
    print(json.dumps({'prepared':True,'samples':[{'id':s['sample_id'],'query':s['query'],'nodes':s['nodes'],'tokens':{c['condition']:c['input_tokens'] for c in s['cases']},'context_fit':{c['condition']:c['fits_context'] for c in s['cases']}} for s in samples]},ensure_ascii=False,indent=2),flush=True)


def generate_all():
    from openai import OpenAI
    plan=read(OUT/'plan.json')
    assert all(not (OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json').exists() for s in plan['samples'] for c in s['cases'])
    assert hashes(KB)==read(OUT/'kb_original_hashes.json')
    client=OpenAI(base_url=plan['base_url'],api_key='EMPTY',timeout=1800,max_retries=0)
    deadline=time.monotonic()+600
    while True:
        try:
            models=client.models.list().model_dump(mode='json')
            assert next(m for m in models['data'] if m['id']==plan['generation']['model'])['max_model_len']>=40960
            break
        except Exception:
            if time.monotonic()>deadline:raise
            time.sleep(5)
    launch=read(ROOT/'output/planner/launch.json')
    assert launch['reasoning_parser']=='deepseek_r1' and launch['max_model_len']==40960
    save_json(OUT/'service_launch.json',launch)
    save_json(OUT/'service_models.json',models)
    completed=0
    progress=[]
    for sample in plan['samples']:
        for info in sample['cases']:
            case=OUT/'samples'/sample['sample_id']/info['condition']
            request=read(case/'request.json')
            assert sha256(case/'request.json')==info['request_sha256']
            assert {k:v for k,v in request.items() if k!='messages'}==plan['generation']
            attempt={'attempt':1,'started_at_utc':now(),'automatic_retries':0,'status':'in_progress'}
            if not info['fits_context']:
                attempt.update(status='context_error',error='Full input plus unchanged output budget exceeds 40960; no truncation')
                save_json(case/'request_attempt.json',attempt)
            else:
                save_json(case/'request_attempt.json',attempt)
                print(f"REQUEST {completed+1}/24 {sample['sample_id']} {info['condition']} input={info['input_tokens']}",flush=True)
                started=time.monotonic()
                try:
                    response=client.chat.completions.create(**request).model_dump(mode='json')
                    save_json(case/'response.json',response)
                    save_json(case/'generation.json',{'elapsed_seconds':round(time.monotonic()-started,3),'response_id':response['id'],
                        'usage':response.get('usage'),'finish_reason':response['choices'][0]['finish_reason'],'completed_at_utc':now()})
                    message=response['choices'][0]['message']
                    (case/'llm_final_answer.txt').write_text(message.get('content') or '')
                    (case/'llm_thinking.txt').write_text(message.get('reasoning_content') or '')
                    attempt.update(status='completed',response_id=response['id'],completed_at_utc=now())
                    save_json(case/'request_attempt.json',attempt)
                    print(f"DONE {sample['sample_id']} {info['condition']}: {compact(message.get('content'))}",flush=True)
                except Exception as error:
                    attempt.update(status='api_error',error=f'{type(error).__name__}: {error}',completed_at_utc=now())
                    save_json(case/'request_attempt.json',attempt)
                    print(f"API_ERROR {sample['sample_id']} {info['condition']}: {error}",flush=True)
            completed+=1
            progress.append({'sample_id':sample['sample_id'],'condition':info['condition'],'status':attempt['status']})
            save_json(OUT/'progress.json',{'terminal_conditions':completed,'planned_conditions':24,'conditions':progress,'updated_at_utc':now()})


def graph_oracle(record,meta):
    """Conservative post-generation geometric audit, not a model-input solver."""
    payload=json.loads(record['messages'][1]['content'])
    query=payload['query'];graph=payload['TEXT']
    if not graph['E']:
        return {'status':'empty_graph','expected_ids':None}
    target_match=re.search(r'(?:最近|最远)的?[一二两三](?:辆|艘|架|座|块|台|处)(.+?)[。？?]?$',query)
    target_name=target_match.group(1).rstrip('。？?') if target_match else None
    canonical=set(DIOR_CATEGORY_ZH.values())
    if target_name not in canonical:
        return {'status':'unresolved_target_category','expected_ids':None,'target_term':target_name}
    names=sorted(canonical,key=lambda s:(-len(s),s))
    prefix=query[:target_match.start()]
    candidates=[]
    for name in names:
        for match in re.finditer(re.escape(name),prefix):
            candidates.append((match.start(),-len(name),name))
    candidates.sort()
    if not candidates:return {'status':'unresolved_reference_category','expected_ids':None}
    ref_name=candidates[0][2]
    refs=[n for n in graph['E'] if n['category']==ref_name]
    if not refs:return {'status':'reference_not_observed','expected_ids':None,'reference_category':ref_name}
    def center(node):
        a,b,c,d=node['bbox'];return ((a+c)/2,(b+d)/2)
    kind=meta['reference_type']
    if kind!='unique':
        axis=1 if kind in ('top','bottom') else 0
        values=[center(n)[axis] for n in refs]
        value=(min if kind in ('top','leftmost') else max)(values)
        refs=[n for n in refs if center(n)[axis]==value]
        if len(refs)>1 and '并列时选最左侧的' in query:
            xmin=min(center(n)[0] for n in refs)
            refs=[n for n in refs if center(n)[0]==xmin]
    if len(refs)!=1:return {'status':'reference_ambiguous','expected_ids':None,'reference_candidates':[n['id'] for n in refs]}
    ref=refs[0];a,b,c,d=ref['bbox'];rx,ry=center(ref)
    eligible=[]
    for node in graph['E']:
        if node['id']==ref['id'] or node['category']!=target_name:continue
        cx,cy=center(node)
        predicates={'left':cx<a,'right':cx>c,'above':cy<b,'below':cy>d}
        requirements={'左上方':['left','above'],'右上方':['right','above'],'左下方':['left','below'],'右下方':['right','below'],
            '左侧':['left'],'右侧':['right'],'上方':['above'],'下方':['below'],None:[]}[meta['direction']]
        if not all(predicates[p] for p in requirements):continue
        metric='dist_box_px' if requirements else 'dist_center_px'
        computed=math.hypot(max(a-cx,0,cx-c),max(b-cy,0,cy-d)) if requirements else math.hypot(cx-rx,cy-ry)
        supplied=[e[3] for e in graph.get('V',[]) if e[:3]==[node['id'],metric,ref['id']]]
        if supplied and (len(supplied)!=1 or abs(supplied[0]-computed)>1e-6):
            return {'status':'geometry_conflict','expected_ids':None}
        distance=supplied[0] if supplied else computed
        eligible.append({'id':node['id'],'distance':distance})
    eligible.sort(key=lambda n:n['distance'],reverse=meta['rank']=='farthest')
    base={'reference_id':ref['id'],'reference_category':ref_name,'target_category':target_name,'eligible':eligible,'expected_ids':None}
    k=meta['k']
    if not isinstance(k,int):return {**base,'status':'unparsed_k'}
    if len(eligible)<k:return {**base,'status':'fewer_known_candidates_than_k'}
    if len(eligible)>k and eligible[k-1]['distance']==eligible[k]['distance']:
        return {**base,'status':'top_k_boundary_tie'}
    return {**base,'status':'determinate','expected_ids':[n['id'] for n in eligible[:k]]}


def analyze():
    plan=read(OUT/'plan.json')
    records={s['sample_id']:read(OUT/'samples'/s['sample_id']/'input_record.json') for s in plan['samples']}
    assert all(read(OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json')['status']!='in_progress' for s in plan['samples'] for c in s['cases'])
    gold={}
    with (ROOT/'dataset/DIOR_650/ground_truth.jsonl').open() as f:
        for row in map(json.loads,f):
            if row['sample_id'] in records:gold[row['sample_id']]=row
    assert set(gold)==set(records)
    (OUT/'gold_records.jsonl').write_text(''.join(compact(gold[k])+'\n' for k in records))
    predictions={name:{'strict':[],'secondary':[]} for name,_ in CONDITIONS}
    per_sample=[]
    for sample in plan['samples']:
        sample_dir=OUT/'samples'/sample['sample_id']
        record=records[sample['sample_id']]
        graph=json.loads(record['messages'][1]['content'])['TEXT']
        oracle=graph_oracle(record,sample['metadata'])
        oracle_match=False
        if oracle['status']=='determinate':
            pred={'sample_id':record['id'],**parse_target_ids(compact({'target_ids':oracle['expected_ids']}),graph['E'])}
            scored,_=evaluate_predictions([record],[pred],[gold[record['id']]],iou_threshold=.5)
            oracle_match=scored[0]['answer_set_correct']
        oracle['matches_gold']=oracle_match
        save_json(sample_dir/'graph_rule_audit.json',oracle)
        results=[]
        for info in sample['cases']:
            case=sample_dir/info['condition']
            attempt=read(case/'request_attempt.json')
            if attempt['status']=='completed':
                response=read(case/'response.json')
                strict,secondary,method=parse_response(response,graph['E'])
                generation=read(case/'generation.json')
                reasoning=response['choices'][0]['message'].get('reasoning_content') or ''
                finish=response['choices'][0]['finish_reason']
                assert generation['usage']['prompt_tokens']==info['input_tokens']
            else:
                strict={'status':attempt['status'],'target_ids':None,'extracted_objects':[],'error':attempt.get('error')}
                secondary=copy.deepcopy(strict)
                method='no completed response';reasoning='';finish=None
                generation={'elapsed_seconds':None,'usage':{'completion_tokens':None}}
            ps={'sample_id':record['id'],**strict};pn={'sample_id':record['id'],**secondary}
            save_json(case/'prediction_strict.json',ps);save_json(case/'prediction_fence_normalized.json',pn)
            predictions[info['condition']]['strict'].append(ps)
            predictions[info['condition']]['secondary'].append(pn)
            cs,ms=evaluate_predictions([record],[ps],[gold[record['id']]],iou_threshold=.5)
            cn,mn=evaluate_predictions([record],[pn],[gold[record['id']]],iou_threshold=.5)
            c=cn[0];coverage=c['graph_answer_coverage'];selected=set(secondary['target_ids'] or [])
            failures=[]
            if strict['status']=='invalid_response':failures.append('strict_format_invalid')
            if attempt['status']!='completed':failures.append(attempt['status'])
            if not coverage['all_gold_answer_nodes_available']:failures.append('input_missing_gold_answer_nodes')
            if oracle['status']!='determinate':failures.append('graph_oracle_unavailable:'+oracle['status'])
            elif not oracle_match:failures.append('graph_rule_answer_differs_from_gold')
            elif not c['answer_set_correct'] and attempt['status']=='completed':
                failures.append('model_failed_with_rule_sufficient_graph')
            if secondary['status']=='abstained':failures.append('abstained')
            if secondary['status']=='valid' and len(selected)!=sample['metadata']['k']:failures.append('requested_count_not_met')
            eligible={n['id'] for n in oracle.get('eligible',[])}
            direction_violations=sorted(selected-eligible) if oracle['status']=='determinate' and secondary['status']=='valid' else None
            if direction_violations:failures.append('selected_ineligible_nodes')
            result={'condition':info['condition'],'target_ids':secondary['target_ids'],'strict_status':strict['status'],'secondary_status':secondary['status'],
                'strict_correct':cs[0]['answer_set_correct'],'secondary_correct':c['answer_set_correct'],
                'strict_tp':cs[0]['tp'],'tp':c['tp'],'fp':c['fp'],'fn':c['fn'],'f1':c['f1'],
                'gold_count':c['gold_count'],'answer_nodes_available':coverage['all_gold_answer_nodes_available'],
                'strict_parse_error':strict.get('error'),'secondary_parse_method':method,'failure_tags':failures,
                'direction_or_category_violation_ids':direction_violations,'reasoning_present':bool(reasoning.strip()),'finish_reason':finish,
                'input_tokens':info['input_tokens'],'added_prompt_tokens':info['added_prompt_tokens'],
                'output_tokens':generation['usage']['completion_tokens'],'elapsed_seconds':generation['elapsed_seconds']}
            save_json(case/'summary.json',{**result,'strict_comparison':cs[0],'strict_metrics':ms,'secondary_comparison':c,'secondary_metrics':mn})
            results.append(result)
        per_sample.append({'sample_id':record['id'],'query':sample['query'],'metadata':sample['metadata'],'nodes':sample['nodes'],'edges':sample['edges'],
            'oracle_status':oracle['status'],'oracle_matches_gold':oracle_match,'rule_sufficient':oracle['status']=='determinate' and oracle_match,
            'expected_graph_ids':oracle['expected_ids'],'gold_answer_count':gold[record['id']]['answer']['count'],'results':results})
    aggregate={}
    all_records=list(records.values());all_gold=[gold[k] for k in records]
    sufficient={s['sample_id'] for s in per_sample if s['rule_sufficient']}
    common={s['sample_id'] for s in plan['samples'] if all(c['fits_context'] for c in s['cases'])}
    common_sufficient=common&sufficient
    for name,label in CONDITIONS:
        strict_comps,strict_metrics=evaluate_predictions(all_records,predictions[name]['strict'],all_gold,iou_threshold=.5)
        comps,metrics=evaluate_predictions(all_records,predictions[name]['secondary'],all_gold,iou_threshold=.5)
        rs=[next(r for r in s['results'] if r['condition']==name) for s in per_sample]
        subset={}
        if sufficient:
            _,ss=evaluate_predictions([records[k] for k in records if k in sufficient],
                [p for p in predictions[name]['secondary'] if p['sample_id'] in sufficient],
                [gold[k] for k in records if k in sufficient],iou_threshold=.5)
            subset=ss
        common_metrics={}
        common_strict_metrics={}
        if common:
            common_records=[records[k] for k in records if k in common]
            common_gold=[gold[k] for k in records if k in common]
            _,common_metrics=evaluate_predictions(common_records,[p for p in predictions[name]['secondary'] if p['sample_id'] in common],common_gold,iou_threshold=.5)
            _,common_strict_metrics=evaluate_predictions(common_records,[p for p in predictions[name]['strict'] if p['sample_id'] in common],common_gold,iou_threshold=.5)
        common_sufficient_metrics={}
        if common_sufficient:
            _,common_sufficient_metrics=evaluate_predictions([records[k] for k in records if k in common_sufficient],
                [p for p in predictions[name]['secondary'] if p['sample_id'] in common_sufficient],
                [gold[k] for k in records if k in common_sufficient],iou_threshold=.5)
        aggregate[name]={'label':label,'strict_metrics':strict_metrics,'secondary_metrics':metrics,'rule_sufficient_subset_metrics':subset,
            'common_runnable_secondary_metrics':common_metrics,'common_runnable_strict_metrics':common_strict_metrics,
            'common_runnable_rule_sufficient_metrics':common_sufficient_metrics,
            'failure_counts':dict(Counter(t for r in rs for t in r['failure_tags'])),
            'total_input_tokens':sum(r['input_tokens'] for r in rs),
            'total_output_tokens':sum(r['output_tokens'] or 0 for r in rs),
            'total_generation_seconds':round(sum(r['elapsed_seconds'] or 0 for r in rs),3)}
        save_json(OUT/(name+'_aggregate.json'),aggregate[name])
    summary={'samples':per_sample,'sample_count':8,'condition_count':24,'conditions':aggregate,
        'common_runnable_sample_ids':sorted(common),'common_runnable_sample_count':len(common),
        'common_runnable_rule_sufficient_sample_ids':sorted(common_sufficient),'common_runnable_rule_sufficient_sample_count':len(common_sufficient),
        'rule_sufficient_sample_ids':sorted(sufficient),'rule_sufficient_sample_count':len(sufficient),
        'kb_version':plan['kb_version'],'source_graph_unchanged':sha256(SOURCE)==plan['source_sha256'],
        'scope':'eight query-stratified already-available test samples; single seed; development diagnostic, not unseen benchmark',
        'scoring':'strict primary; uniform sole-fence normalized secondary; all 8 samples retained per condition'}
    save_json(OUT/'summary.json',summary)
    assert hashes(KB)==read(OUT/'kb_original_hashes.json')
    assert sha256(SOURCE)==plan['source_sha256']
    assert all(sha256(path)==value for path,value in read(OUT/'protected_files.json').items())
    save_json(OUT/'validation.json',{'passed':True,'kb_frozen_and_unchanged':True,'source_graph_unchanged':True,
        'selection_uses_query_only':True,'all_conditions_terminal':True,'no_gold_in_requests':True,
        'all_original_user_messages_unchanged':True,'fixed_generation_settings':True,'conditions_scored':24})
    return summary,records,gold


def visualize(summary,records,gold):
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from PIL import Image
    images={p.stem:p for p in (ROOT/'dataset/DIOR_650/images').rglob('*.jpg')}
    overview=[]
    for sample in summary['samples']:
        record=records[sample['sample_id']]
        graph=json.loads(record['messages'][1]['content'])['TEXT']
        image_id=sample['sample_id'].split('-')[1]
        image=Image.open(images[image_id]).convert('RGB')
        fig,axes=plt.subplots(1,3,figsize=(16,6.5),dpi=150)
        for ax,r in zip(axes,sample['results']):
            ax.imshow(image)
            for node in graph['E']:
                a,b,c,d=node['bbox'];ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor='#94a3b8',linewidth=.6))
            for target in gold[sample['sample_id']]['answer']['objects']:
                a,b,c,d=target['bbox'];ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor='#16a34a',linewidth=2.2,linestyle='--'))
            selected=set(r['target_ids'] or [])
            for node in graph['E']:
                if node['id'] in selected:
                    a,b,c,d=node['bbox'];ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor='#2563eb',linewidth=1.5))
                    ax.text(a,b,node['id'],fontsize=7,color='white',bbox={'facecolor':'#2563eb','pad':1,'edgecolor':'none'})
            title=f"{r['condition'][0]} | TP {r['tp']}/{r['gold_count']} | strict: {r['strict_status']}\n"+(', '.join(r['target_ids'] or []) if r['target_ids'] is not None else 'null')
            ax.set_title(title,fontsize=10)
            ax.set(xlim=(0,image.width),ylim=(image.height,0),xlabel='x (px)',ylabel='y (px)')
        fig.suptitle(f"{image_id} | frozen KB A/B/C | graph E={sample['nodes']}, V={sample['edges']}",fontsize=14)
        fig.legend(handles=[Line2D([0],[0],color='#16a34a',linestyle='--',label='Gold boxes'),Line2D([0],[0],color='#2563eb',label='Selected IDs (uniform fence normalization)')],loc='lower center',ncol=2,frameon=False)
        fig.subplots_adjust(left=.035,right=.99,top=.86,bottom=.12,wspace=.15)
        dest=OUT/'samples'/sample['sample_id']/'comparison.png'
        fig.savefig(dest,facecolor='white',dpi=150)
        fig.savefig(dest.with_suffix('.svg'),facecolor='white',dpi=150)
        plt.close(fig)
        overview.append((image_id,dest))
    fig,axes=plt.subplots(4,2,figsize=(18,15),dpi=130)
    for ax,(image_id,p) in zip(axes.flat,overview):
        ax.imshow(Image.open(p));ax.axis('off');ax.set_title(image_id,fontsize=10)
    fig.suptitle('8 test items | A original / B workflow / C frozen retrieved rules',fontsize=17)
    fig.subplots_adjust(left=.01,right=.99,top=.96,bottom=.01,wspace=.015,hspace=.05)
    fig.savefig(OUT/'all_samples_overview.png',facecolor='white',dpi=130)
    plt.close(fig)
    from matplotlib.colors import ListedColormap
    values=[]
    labels=[]
    for s in summary['samples']:
        values.append([1 if r['secondary_correct'] else 2 if r['secondary_status']=='abstained' else 3 if r['secondary_status']!='valid' else 0 for r in s['results']])
        labels.append(s['sample_id'].split('-')[1]+(' *' if s['rule_sufficient'] else ''))
    fig,ax=plt.subplots(figsize=(8,6),dpi=180)
    ax.imshow(values,cmap=ListedColormap(['#fca5a5','#86efac','#cbd5e1','#fdba74']),vmin=0,vmax=3,aspect='auto')
    ax.set_xticks(range(3),['A original','B workflow','C retrieved KB']);ax.set_yticks(range(8),labels)
    for i,s in enumerate(summary['samples']):
        for j,r in enumerate(s['results']):ax.text(j,i,'null' if r['secondary_status']=='abstained' else f"{r['tp']}/{r['gold_count']}" if r['secondary_status']=='valid' else r['secondary_status'],ha='center',va='center',fontsize=10)
    ax.set_title('Target hits after uniform outer-fence normalization\n* = graph-rule answer is determinate and matches gold',fontsize=11)
    fig.tight_layout();fig.savefig(OUT/'result_matrix.png',facecolor='white',dpi=180);plt.close(fig)


def report(summary):
    lines=['# 冻结知识库：8 个 test 样本 A/B/C 诊断','',
        '保持知识库 v0.1.0 冻结，排除之前 exp6 的样本。仅根据 query 的最近/最远、k、方位类型和参照类型做 seed=42 的贪心覆盖选题，最近/最远各四题；未利用 gold、预测、节点数量或正确率选题。',
        '每题三组保留相同原始 user.content 和 E/V 排列；A 原 system，B 追加固定流程，C 追加冻结检索规则。全部条件结束后才读取 gold。','',
        'Qwen3-32B thinking，temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=11487，上下文 40960、BF16、TP=2、deepseek_r1。每条件一次，无自动重试；超上下文显式失败，不裁剪。','',
        '## 总体结果','', '| 条件 | 严格集合正确 | 去单层围栏后集合正确 | 辅助 micro P/R/F1 | null | 无效/上下文失败 |','|---|---:|---:|---|---:|---:|']
    for name,label in CONDITIONS:
        a=summary['conditions'][name];p=a['strict_metrics'];s=a['secondary_metrics'];m=s['micro']
        lines.append(f"| {label} | {p['exact_set_correct_count']}/8 | {s['exact_set_correct_count']}/8 | {m['precision']:.3f}/{m['recall']:.3f}/{m['f1']:.3f} | {s['null_count']} | {s['invalid_count']} |")
    lines+=['','主评分为原始内容严格 JSON。辅助分析统一只移除唯一外层 Markdown 围栏，不改 ID；两种结果分开保存。所有八题保持在各组分母中。','',
        '## 逐题目标命中（辅助解析）','', '| 样本 | query | E/V | 规则充分 | A | B | C |','|---|---|---|---|---|---|---|']
    for s in summary['samples']:
        cells=[]
        for r in s['results']:
            cells.append('null' if r['secondary_status']=='abstained' else f"{r['tp']}/{r['gold_count']} ({r['target_ids']})" if r['secondary_status']=='valid' else r['secondary_status'])
        image_id=s['sample_id'].split('-')[1]
        lines.append(f"| [{image_id}](samples/{s['sample_id']}/comparison.png) | {s['query']} | {s['nodes']}/{s['edges']} | {s['rule_sufficient']} | {' | '.join(cells)} |")
    lines+=['','“规则充分”表示能从当前图和 query 唯一确定参照及几何 top-k，且图规则答案与 gold 匹配。它在所有请求结束后核验，不用于选题。答案节点覆盖充分本身不保证参照物或几何排序充分。',
        f"规则充分子集共 {summary['rule_sufficient_sample_count']} 题：{summary['rule_sufficient_sample_ids']}。",'',
        f"三组共同可运行子集共 {summary['common_runnable_sample_count']} 题：{summary['common_runnable_sample_ids']}。完整八题分母结果保留上下文失败，公平配对的共同可运行指标见各条件 common_runnable_*_metrics。",'',
        f"其中共同可运行且图规则充分的交集仅 {summary['common_runnable_rule_sufficient_sample_count']} 题：{summary['common_runnable_rule_sufficient_sample_ids']}；不能据此估计总体推理准确率。",'',
        '## 证据和失败类型','']
    for s in summary['samples']:
        lines.append(f"- {s['sample_id']}：图核验={s['oracle_status']}，图规则与 gold 匹配={s['oracle_matches_gold']}；"+'；'.join(f"{r['condition'][0]}={','.join(r['failure_tags']) or 'correct'}" for r in s['results']))
    lines+=['','## 产物与解释边界','',
        '- [8 题框总览](all_samples_overview.png)','- [逐题结果矩阵](result_matrix.png)','- [完整汇总](summary.json)','- [选题算法与轨迹](selection.json)','- [预先保存的请求计划](plan.json)',
        '每题目录含原图记录、检索命中和规则正文、A/B/C 请求、完整模型响应、思考文本、最终答案、严格/辅助预测与评分、图规则核验和 PNG/SVG 可视化。',
        '这是已知 test 池中的八题、单 seed 的开发性诊断，不是独立未见最终测试。结果不能证明总体效果、固定排序策略或模型内部机制。C 同时改变内容细节和长度，不能把差异全部归因于检索。',
        '知识库不能恢复当前图缺失的目标或参照物；这些限制与模型在规则充分图上的错误分开记录。图规则审计对未核实类别词、参照歧义、候选不足 k 和并列保持不可判定，不强行制造标准答案。','',
        '运行：`python scripts/run_kb_test8.py`；已有请求时拒绝重复采样。重绘：`python scripts/run_kb_test8.py --render-only`。','']
    (OUT/'README.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--render-only',action='store_true')
    args=parser.parse_args()
    if not args.render_only:
        if not (OUT/'plan.json').exists():prepare()
        if args.prepare_only:return
        generate_all()
    summary,records,gold=analyze()
    visualize(summary,records,gold)
    report(summary)
    print(json.dumps({'output':str(OUT),'rule_sufficient_samples':summary['rule_sufficient_sample_count'],
        'results':{name:{'strict_correct':summary['conditions'][name]['strict_metrics']['exact_set_correct_count'],
        'secondary_correct':summary['conditions'][name]['secondary_metrics']['exact_set_correct_count']} for name,_ in CONDITIONS}},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
