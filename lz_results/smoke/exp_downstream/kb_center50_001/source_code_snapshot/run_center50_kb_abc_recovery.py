"""Frozen A/B/C thinking experiment on the center-relative 50-case dataset."""
import argparse
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'dataset/DIOR_center_relative_50'
KB=ROOT/'knowledge_base/rs_graph_qa/v0.2.0_center'
DEFAULT_OUT=ROOT/'results/exp_downstream/kb_center50_001'
CONDITIONS=[('A_baseline','A: baseline'),('B_workflow','B: fixed workflow'),('C_retrieved_kb','C: retrieved rules')]
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.trace import sha256


def now():return datetime.now(timezone.utc).isoformat()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def rows(path):return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
def compact(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8');temporary.replace(path)


def hashes(folder):
    return {str(p.relative_to(folder)):sha256(p) for p in sorted(Path(folder).rglob('*')) if p.is_file()}


def verify_manifest(folder):
    manifest=read(Path(folder)/'manifest.json')
    expected=manifest['artifact_sha256']
    mismatches=[name for name,digest in expected.items() if not (Path(folder)/name).is_file() or sha256(Path(folder)/name)!=digest]
    assert not mismatches,(str(folder),'Artifact hash mismatch',mismatches)
    return manifest


def prepare(out):
    from transformers import AutoTokenizer
    if out.exists() and any(out.iterdir()):raise FileExistsError('Refuse to overwrite an existing experiment; use its frozen requests or a fresh run ID.')
    source_manifest=verify_manifest(DATA)
    assert source_manifest['sample_count']==50 and source_manifest['geometry_semantics']=='center_v1'
    assert source_manifest['dataset_version']=='1.0.1'
    assert source_manifest.get('independent_review_passed') is True
    kb_manifest=read(KB/'manifest.json')
    preflight=subprocess.run([sys.executable,str(KB/'validate.py')],text=True,capture_output=True,check=True)
    kb_validation=json.loads(preflight.stdout)
    assert kb_validation.get('passed') is True,kb_validation
    assert kb_manifest.get('frozen') is True,kb_manifest
    out.mkdir(parents=True,exist_ok=True)
    save(out/'kb_preflight_validation.json',kb_validation)
    save(out/'dataset_manifest_snapshot.json',source_manifest)
    save(out/'dataset_frozen_hashes.json',hashes(DATA))
    save(out/'kb_frozen_hashes.json',hashes(KB))
    save(out/'legacy_kb_frozen_hashes.json',hashes(ROOT/'knowledge_base/rs_graph_qa/v0.1.0'))
    shutil.copytree(KB,out/'kb_snapshot')
    for name in ['task_spec.json','system_prompt.txt','evaluation_spec.json','statistics.json']:
        shutil.copy2(DATA/name,out/('dataset_'+name))
    workflow=[line[2:] for line in (ROOT/'knowledge_base/rs_graph_qa/v0.1.0/experiment_plan.md').read_text().splitlines() if line.startswith('> ')]
    assert len(workflow)==1
    workflow=workflow[0]
    (out/'fixed_workflow.txt').write_text(workflow+'\n',encoding='utf-8')
    spec=importlib.util.spec_from_file_location('frozen_center_rule_retrieval',out/'kb_snapshot/retrieve.py')
    retriever=importlib.util.module_from_spec(spec);spec.loader.exec_module(retriever)
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    generation={'model':'qwen3-32b','temperature':.6,'top_p':.95,'seed':42,'max_tokens':4096,
                'extra_body':{'top_k':20,'min_p':0,'chat_template_kwargs':{'enable_thinking':True}}}
    source_records=rows(DATA/'graph.jsonl');inputs={r['sample_id']:r for r in rows(DATA/'inputs.jsonl')}
    assert len(source_records)==50 and len(inputs)==50
    header='\n\n通用辅助规则：以下内容只解释如何使用当前图中的证据，不包含本题场景事实，不覆盖上方原始协议。\n'
    samples=[];raw_lines={json.loads(line)['id']:line for line in (DATA/'graph.jsonl').read_text().splitlines() if line.strip()}
    for record in source_records:
        sid=record['id'];image_id=sid.removeprefix('dior-center-');folder=out/'samples'/sid
        payload=json.loads(record['messages'][1]['content']);query=payload['query'];text=payload['TEXT']
        assert query==inputs[sid]['question'] and set(payload)=={'query','TEXT'}
        save(folder/'input_record.json',record)
        (folder/'graph.jsonl').write_text(raw_lines[sid]+'\n',encoding='utf-8')
        retrieval=retriever.retrieve(query,text)
        context=compact(retrieval['knowledge_context'])
        # Rule packs are scene-independent; literal object IDs must not be injected.
        assert not any(node['id'] in context for node in text['E']),sid
        save(folder/'retrieval.json',retrieval)
        (folder/'knowledge_context.txt').write_text(context+'\n',encoding='utf-8')
        suffixes={'A_baseline':'','B_workflow':header+'<fixed_workflow>\n'+workflow+'\n</fixed_workflow>',
                  'C_retrieved_kb':header+f'<retrieved_task_rules kb_version="{kb_manifest["kb_version"]}">\n'+context+'\n</retrieved_task_rules>'}
        baseline_tokens=len(tokenizer.apply_chat_template(record['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
        cases=[]
        for condition,label in CONDITIONS:
            messages=copy.deepcopy(record['messages']);messages[0]['content']+=suffixes[condition]
            assert messages[1]==record['messages'][1]
            request={**copy.deepcopy(generation),'messages':messages}
            tokens=len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=True))
            case=folder/condition;save(case/'request.json',request)
            (case/'injected_system_suffix.txt').write_text(suffixes[condition],encoding='utf-8')
            info={'condition':condition,'label':label,'input_tokens':tokens,'added_prompt_tokens':tokens-baseline_tokens,
                  'request_sha256':sha256(case/'request.json'),'fits_context':tokens+generation['max_tokens']<=40960,
                  'query_and_TEXT_unchanged':True,'all_E_V_order_unchanged':True,'gold_in_prompt':False}
            save(case/'input_integrity.json',info);cases.append(info)
        samples.append({'sample_id':sid,'image_id':image_id,'query':query,'task_type':inputs[sid]['task_type'],
                        'image_path':str(DATA/inputs[sid]['image']),'nodes':len(text['E']),'edges':len(text['V']),
                        'record_sha256':sha256(folder/'input_record.json'),'cases':cases,
                        'matched_rule_ids':retrieval['matched_ids'],'rule_count':len(retrieval['matched_ids']),
                        'historical_seen_control':image_id=='12995'})
    (out/'selected_graphs.jsonl').write_text(''.join(raw_lines[r['id']]+'\n' for r in source_records),encoding='utf-8')
    snapshot=out/'source_code_snapshot';snapshot.mkdir(exist_ok=True)
    source_files=[Path(__file__),ROOT/'scripts/analyze_center50_experiment.py']
    for p in source_files:
        if p.exists():shutil.copy2(p,snapshot/p.name)
    plan={'created_at_utc':now(),'experiment_id':out.name,'dataset_root':str(DATA),
          'dataset_version':source_manifest['dataset_version'],'dataset_manifest_sha256':sha256(DATA/'manifest.json'),
          'source_graph_sha256':sha256(DATA/'graph.jsonl'),'TEXT_variant':'GT center_v1; all E plus every target-category candidate -> query reference relation',
          'programmatic_reference_projection':True,'sample_count':50,'planned_conditions':150,
          'planned_model_requests':sum(c['fits_context'] for s in samples for c in s['cases']),
          'preflight_context_errors':sum(not c['fits_context'] for s in samples for c in s['cases']),
          'conditions':CONDITIONS,'condition_execution_order':'sample-plan order, then A/B/C; one request per case',
          'samples':samples,'generation':generation,'model_path':'/data/lz/models/Qwen3-32B',
          'base_url':'http://127.0.0.1:18000/v1','max_model_len':40960,'reasoning_parser':'deepseek_r1',
          'service_precision':'bfloat16','tensor_parallel_size':2,'max_num_seqs':1,
          'kb_root':str(KB),'kb_version':kb_manifest['kb_version'],'kb_manifest_sha256':sha256(KB/'manifest.json'),
          'retrieval_policy':'Frozen query-only retriever and dependency expansion, no sample facts/outcomes in rule selection',
          'B_workflow_source':'Exact quote from unchanged legacy experiment_plan.md; same general workflow as prior comparisons',
          'samples_per_condition':1,'automatic_retries':0,'max_tokens':4096,
          'gold_policy':'Gold JSON/answers/task solution metadata are never read to build requests. Only integrity hashes are computed before inference. Analysis may read gold only after all 150 requests have terminal attempt records.',
          'primary_scoring':'Strict valid JSON, finish_reason stop, unique known IDs, exact target-ID set over all 50; no IoU or ID repairs',
          'secondary_scoring':'One sole outer Markdown fence removed uniformly; everything else identical',
          'non_stop_policy':'length/non-stop responses receive zero valid predicted targets in both scores and effective prediction figures',
          'denominator_policy':'All 50 cases retained in every condition; additionally report 49 non-legacy images and the 12995 known control',
          'interpretation_limits':['Single seed and one generation per condition.','Base system already defines center geometry and a minimal solve order.','C versus B changes rule detail and prompt length; it does not isolate retrieval alone.','Reference is preselected by query-conditioned graph projection, not independent LLM reference discovery.'],
          'resume_policy':'Terminal attempts never repeated. An unfinished attempt with no saved response is marked interrupted_unknown, not retried.',
          'context_policy':'No truncation of TEXT/knowledge; a context overflow is an explicit failed condition',
          'runner_sha256':sha256(__file__)}
    assert plan['planned_model_requests']==150 and plan['preflight_context_errors']==0
    save(out/'plan.json',plan)
    save(out/'frozen_requests.json',{f"{s['sample_id']}/{c['condition']}/request.json":c['request_sha256'] for s in samples for c in s['cases']})
    save(out/'plan_freeze.json',{'plan_sha256':sha256(out/'plan.json'),'requests_index_sha256':sha256(out/'frozen_requests.json'),'created_at_utc':now(),'request_count':150})
    save(out/'run_status.json',{'status':'prepared','planned_conditions':150,'terminal_conditions':0,'updated_at_utc':now()})
    print(compact({'prepared':True,'planned_requests':150,'kb':plan['kb_version'],'tokens':{name:{'minimum':min(c['input_tokens'] for s in samples for c in s['cases'] if c['condition']==name),'maximum':max(c['input_tokens'] for s in samples for c in s['cases'] if c['condition']==name)} for name,_ in CONDITIONS}}),flush=True)


def verify_frozen_plan(out):
    freeze=read(out/'plan_freeze.json')
    assert sha256(out/'plan.json')==freeze['plan_sha256']
    assert sha256(out/'frozen_requests.json')==freeze['requests_index_sha256']
    plan=read(out/'plan.json')
    for relative,digest in read(out/'frozen_requests.json').items():assert sha256(out/'samples'/relative)==digest,relative
    return plan


def progress(out,plan,status='running'):
    done=[];active=[]
    for sample in plan['samples']:
        for info in sample['cases']:
            path=out/'samples'/sample['sample_id']/info['condition']/'request_attempt.json'
            if path.exists():
                attempt=read(path);row={'sample_id':sample['sample_id'],'condition':info['condition'],'status':attempt['status']}
                (active if attempt['status']=='in_progress' else done).append(row)
    data={'status':status,'planned_conditions':150,'terminal_conditions':len(done),'active_conditions':active,
          'completed_responses':sum(r['status']=='completed' for r in done),'conditions':done,'updated_at_utc':now()}
    save(out/'progress.json',data);save(out/'run_status.json',{k:v for k,v in data.items() if k!='conditions'})
    return data


def stop_owned_service(out):
    owner_path=out/'service_owner.json'
    if not owner_path.exists():return
    owner=read(owner_path);current=read(ROOT/'output/planner/launch.json')
    if owner['pid']!=current['pid']:
        save(out/'service_shutdown.json',{'status':'not_stopped','reason':'Recorded operational service PID changed; refusing to stop another process.'});return
    result=subprocess.run([sys.executable,str(ROOT/'scripts/stop_planner.py')],text=True,capture_output=True)
    if (ROOT/'output/planner/shutdown.json').exists():shutil.copy2(ROOT/'output/planner/shutdown.json',out/'service_shutdown.json')
    save(out/'stop_service_command.json',{'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
    if result.returncode:print('SERVICE_STOP_FAILED '+result.stderr,flush=True)


def _run(out):
    from openai import OpenAI
    plan=verify_frozen_plan(out)
    assert hashes(DATA)==read(out/'dataset_frozen_hashes.json'),'Dataset changed after request freeze'
    assert hashes(KB)==read(out/'kb_frozen_hashes.json'),'Knowledge base changed after request freeze'
    client=OpenAI(base_url=plan['base_url'],api_key='EMPTY',timeout=1800,max_retries=0)
    save(out/'run_status.json',{'status':'waiting_for_service','updated_at_utc':now(),'planned_conditions':150,'terminal_conditions':0})
    deadline=time.monotonic()+600
    while True:
        try:
            models=client.models.list().model_dump(mode='json')
            model=next(m for m in models['data'] if m['id']==plan['generation']['model'])
            assert model['max_model_len']>=40960
            break
        except Exception:
            if time.monotonic()>deadline:raise
            time.sleep(2)
    launch=read(ROOT/'output/planner/launch.json')
    assert launch['max_model_len']==40960 and launch['reasoning_parser']=='deepseek_r1'
    assert launch['model_path']==plan['model_path']
    save(out/'service_launch.json',launch);save(out/'service_models.json',models)
    completed_normally=False
    try:
        for sample in plan['samples']:
            for info in sample['cases']:
                case=out/'samples'/sample['sample_id']/info['condition'];attempt_path=case/'request_attempt.json'
                if attempt_path.exists():
                    previous=read(attempt_path)
                    if previous['status']!='in_progress':continue
                    if (case/'response.json').exists():
                        response=read(case/'response.json');choice=response['choices'][0];message=choice['message']
                        if not (case/'generation.json').exists():
                            save(case/'generation.json',{'elapsed_seconds':None,'response_id':response['id'],'usage':response.get('usage'),'finish_reason':choice['finish_reason'],'completed_at_utc':now(),'recovered_from_saved_response':True,'elapsed_time_unavailable_after_interruption':True})
                        (case/'llm_final_answer.txt').write_text(message.get('content') or '',encoding='utf-8')
                        (case/'llm_thinking.txt').write_text(message.get('reasoning_content') or '',encoding='utf-8')
                        previous.update(status='completed',response_id=response['id'],finish_reason=choice['finish_reason'],recovered_saved_response=True,completed_at_utc=now())
                    else:previous.update(status='interrupted_unknown',error='Unfinished prior attempt has no saved response; not resampled.',completed_at_utc=now())
                    save(attempt_path,previous);progress(out,plan);continue
                request=read(case/'request.json');assert sha256(case/'request.json')==info['request_sha256']
                assert {k:v for k,v in request.items() if k!='messages'}==plan['generation']
                attempt={'attempt':1,'started_at_utc':now(),'automatic_retries':0,'status':'in_progress'}
                if not info['fits_context']:
                    attempt.update(status='context_error',error='Untruncated input plus fixed output budget exceeds context limit.',completed_at_utc=now());save(attempt_path,attempt);progress(out,plan);continue
                save(attempt_path,attempt);state=progress(out,plan)
                print(f"REQUEST {state['terminal_conditions']+1}/150 {sample['sample_id']} {info['condition']} input={info['input_tokens']}",flush=True)
                started=time.monotonic()
                try:
                    response=client.chat.completions.create(**request).model_dump(mode='json')
                    save(case/'response.json',response)
                    choice=response['choices'][0];message=choice['message']
                    save(case/'generation.json',{'elapsed_seconds':round(time.monotonic()-started,3),'response_id':response['id'],'usage':response.get('usage'),'finish_reason':choice['finish_reason'],'completed_at_utc':now()})
                    (case/'llm_final_answer.txt').write_text(message.get('content') or '',encoding='utf-8')
                    (case/'llm_thinking.txt').write_text(message.get('reasoning_content') or '',encoding='utf-8')
                    attempt.update(status='completed',response_id=response['id'],finish_reason=choice['finish_reason'],completed_at_utc=now())
                    print(f"DONE {sample['sample_id']} {info['condition']} finish={choice['finish_reason']} output={response.get('usage',{}).get('completion_tokens')} final={compact(message.get('content'))}",flush=True)
                except Exception as error:
                    attempt.update(status='api_error',error=f'{type(error).__name__}: {error}',completed_at_utc=now())
                    save(case/'generation.json',{'elapsed_seconds':round(time.monotonic()-started,3),'usage':{},'finish_reason':None,'error':attempt['error']})
                    print(f"API_ERROR {sample['sample_id']} {info['condition']} {attempt['error']}",flush=True)
                save(attempt_path,attempt);progress(out,plan)
        state=progress(out,plan,status='inference_complete');assert state['terminal_conditions']==150
        assert hashes(DATA)==read(out/'dataset_frozen_hashes.json')
        assert hashes(KB)==read(out/'kb_frozen_hashes.json')
        assert hashes(ROOT/'knowledge_base/rs_graph_qa/v0.1.0')==read(out/'legacy_kb_frozen_hashes.json')
        save(out/'postflight_input_integrity.json',{'passed':True,'dataset_unchanged':True,'center_KB_unchanged':True,'legacy_KB_unchanged':True,'all_frozen_requests_unchanged':True,'checked_at_utc':now()})
        verify_frozen_plan(out);completed_normally=True
    finally:
        if not completed_normally:save(out/'run_status.json',{'status':'runner_error','updated_at_utc':now(),'note':'Review attempt records and runner log before resume; no automatic resampling.'})


def run(out,stop_service=False):
    try:
        _run(out)
    finally:
        if stop_service:stop_owned_service(out)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','run','analyze','status'])
    parser.add_argument('--output-dir',type=Path,default=DEFAULT_OUT);parser.add_argument('--detach',action='store_true');parser.add_argument('--stop-owned-service',action='store_true');args=parser.parse_args();out=args.output_dir.resolve()
    if args.stage=='prepare':prepare(out)
    elif args.stage=='status':print(json.dumps(progress(out,read(out/'plan.json')),ensure_ascii=False,indent=2))
    elif args.stage=='analyze':
        script=ROOT/'scripts/analyze_center50_experiment.py'
        subprocess.run([sys.executable,str(script),'--output-dir',str(out)],check=True)
    elif args.detach:
        verify_frozen_plan(out)
        if (out/'runner_launch.json').exists():
            previous=read(out/'runner_launch.json')
            try:os.kill(previous['pid'],0)
            except ProcessLookupError:pass
            else:raise RuntimeError('A recorded experiment process is still alive; do not launch a duplicate.')
        command=[sys.executable,'-u',str(Path(__file__).resolve()),'run','--output-dir',str(out)]
        if args.stop_owned_service:command.append('--stop-owned-service')
        with (out/'run.log').open('ab',buffering=0) as log:
            process=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(out/'runner_launch.json',{'pid':process.pid,'command':command,'started_at_utc':now(),'runner_sha256':sha256(__file__)})
        print(json.dumps(read(out/'runner_launch.json'),ensure_ascii=False),flush=True)
    else:run(out,stop_service=args.stop_owned_service)


if __name__=='__main__':main()
