"""Pure downstream A/B/C test: full annotation XML -> E/V, never detector outputs."""
import argparse
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.trace import save_json,sha256
from rs_agent.geometry import build_edges
from rs_agent.graph_io import make_record,validate_record,DIOR_CATEGORY_ZH
from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions
from run_exp6_kb_abc import parse as parse_response,now,compact
import run_kb_test8 as shared

KB=ROOT/'knowledge_base/rs_graph_qa/v0.1.0'
OUT=ROOT/'results/exp_downstream/kb_test8_gt_001'
PRIOR=ROOT/'results/exp_downstream/kb_test8_001'
GOLD_ROOT=Path('/data/lz/DIOR/samples_650/gold_category/test')
CONDITIONS=shared.CONDITIONS
# Reuse only the generic API executor and plotting functions. The detector-data
# prepare(), choose(), graph_oracle() and analyze() functions are NEVER called.
shared.OUT=OUT


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def hashes(folder):
    return {str(p.relative_to(folder)):sha256(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def task_metadata(gold_path):
    data=read(gold_path)
    # Only these source JSON fields are allowed in preparation. answer,
    # landmark and selection_rule are not copied into any prompt or record.
    return {k:data[k] for k in ['image_id','image','image_size','question','sources']}


def parse_xml(path):
    root=ET.parse(path).getroot()
    nodes=[];mapping=[]
    for index,obj in enumerate(root.findall('object'),1):
        raw_category=obj.findtext('name').strip()
        box=obj.find('bndbox')
        values=[]
        for key in ['xmin','ymin','xmax','ymax']:
            text=box.findtext(key)
            number=float(text)
            values.append(int(number) if number.is_integer() else number)
        node={'id':f'o{index:03d}','category':raw_category,'bbox':values}
        nodes.append(node)
        mapping.append({**node,'xml_object_index_1based':index})
    assert nodes
    return nodes,mapping,{'width':int(root.findtext('size/width')),'height':int(root.findtext('size/height'))}


def prepare():
    from PIL import Image
    from transformers import AutoTokenizer
    if OUT.exists() and any(OUT.iterdir()):raise FileExistsError('Output exists; do not overwrite')
    OUT.mkdir(parents=True,exist_ok=True)
    prior=read(PRIOR/'plan.json')
    selected=[{'sample_id':s['sample_id'],'query':s['query'],'previous_observed_node_count':s['nodes']} for s in prior['samples']]
    assert len(selected)==8
    check=subprocess.run([sys.executable,str(KB/'validate.py')],capture_output=True,text=True,check=True)
    checked=json.loads(check.stdout)
    assert checked['passed'] and checked['frozen_integrity']['verified']
    save_json(OUT/'kb_preflight_validation.json',checked)
    save_json(OUT/'kb_original_hashes.json',hashes(KB))
    shutil.copytree(KB,OUT/'kb_snapshot')
    system=(KB/'sources/system_template.txt').read_text().rstrip('\n')
    spec=importlib.util.spec_from_file_location('gt8_frozen_retriever',KB/'retrieve.py')
    retrieval_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(retrieval_module)
    workflow_lines=[line[2:] for line in (KB/'experiment_plan.md').read_text().splitlines() if line.startswith('> ')]
    assert len(workflow_lines)==1
    workflow=workflow_lines[0]
    (OUT/'fixed_workflow.txt').write_text(workflow+'\n')
    settings={'model':'qwen3-32b','temperature':.6,'top_p':.95,'seed':42,'max_tokens':4096,
        'extra_body':{'top_k':20,'min_p':0,'chat_template_kwargs':{'enable_thinking':True}}}
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    header='\n\n通用辅助规则：以下内容只解释如何使用当前图中的证据，不包含本题场景事实，不覆盖上方原始协议。\n'
    samples=[];graphs=[];provenance=[]
    for selected_item in selected:
        sample_id=selected_item['sample_id'];image_id=sample_id.split('-')[1]
        gold_files=list(GOLD_ROOT.glob('*/'+image_id+'.json'));assert len(gold_files)==1
        gold_path=gold_files[0];meta=task_metadata(gold_path)
        assert meta['question']==selected_item['query'],'Do not silently change the query'
        xml_path=Path(meta['sources']['annotation']);image_path=Path(meta['sources']['original_image'])
        plotting_images=list((ROOT/'dataset/DIOR_650/images').rglob(image_id+'.jpg'))
        assert len(plotting_images)==1 and sha256(plotting_images[0])==sha256(image_path),'Plot image differs from the original annotation image'
        nodes,mapping,xml_size=parse_xml(xml_path)
        with Image.open(image_path) as image:actual_size={'width':image.width,'height':image.height}
        assert actual_size==meta['image_size']
        edges=build_edges(nodes)
        record=make_record(sample_id,meta['question'],nodes,edges,system)
        validate_record(record,actual_size['width'],actual_size['height'],system)
        graph=json.loads(record['messages'][1]['content'])['TEXT']
        assert len(graph['E'])==len(ET.parse(xml_path).getroot().findall('object'))
        assert all(set(n)=={'id','category','bbox'} for n in graph['E'])
        assert set(graph)=={'E','V'} and graph['V']==build_edges(nodes)
        assert not any(e[1] in {'inside','same_heading','different_heading'} for e in edges)
        sample=OUT/'samples'/sample_id;sample.mkdir(parents=True)
        shutil.copy2(xml_path,sample/'annotation.xml')
        save_json(sample/'source_metadata.json',meta)
        save_json(sample/'xml_node_mapping.json',mapping)
        save_json(sample/'input_record.json',record)
        (sample/'graph.jsonl').write_text(compact(record)+'\n')
        graphs.append(record)
        retrieval=retrieval_module.retrieve(meta['question'],graph)
        save_json(sample/'retrieval.json',retrieval)
        knowledge=compact(retrieval['knowledge_context'])
        (sample/'knowledge_context.txt').write_text(knowledge)
        suffixes={'A_baseline':'','B_workflow':header+'<fixed_workflow>\n'+workflow+'\n</fixed_workflow>',
            'C_retrieved_kb':header+'<retrieved_task_rules kb_version="v0.1.0">\n'+knowledge+'\n</retrieved_task_rules>'}
        base_tokens=len(tokenizer.apply_chat_template(record['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
        cases=[]
        for name,label in CONDITIONS:
            messages=copy.deepcopy(record['messages']);messages[0]['content']+=suffixes[name]
            assert messages[1]==record['messages'][1]
            assert all(n['id'] not in suffixes[name] for n in graph['E'])
            request={**copy.deepcopy(settings),'messages':messages}
            tokens=len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=True))
            assert tokens+settings['max_tokens']<=40960,'Full GT graph must fit without pruning'
            case=sample/name
            save_json(case/'request.json',request)
            (case/'injected_system_suffix.txt').write_text(suffixes[name])
            info={'condition':name,'label':label,'input_tokens':tokens,'added_prompt_tokens':tokens-base_tokens,
                'fits_context':True,'request_sha256':sha256(case/'request.json'),'user_content_unchanged':True,
                'input_origin':'full original XML annotation','all_xml_objects_preserved':True,
                'all_ordered_pair_geometric_edges_preserved':True,'answer_or_landmark_labels_in_TEXT':False}
            save_json(case/'input_integrity.json',info);cases.append(info)
        entry={'sample_id':sample_id,'query':meta['question'],'metadata':shared.metadata(meta['question']),
            'nodes':len(nodes),'edges':len(edges),'previous_observed_nodes':selected_item['previous_observed_node_count'],
            'rule_ids':retrieval['matched_ids'],'rule_count':len(retrieval['matched_ids']),
            'source_gold_json':str(gold_path),'source_gold_sha256':sha256(gold_path),'source_xml':str(xml_path),
            'source_xml_sha256':sha256(xml_path),'source_image':str(image_path),'source_image_sha256':sha256(image_path),
            'xml_size':xml_size,'actual_image_size':actual_size,'xml_size_differs_from_image':xml_size!=actual_size,
            'shared_plot_image_byte_identical_to_original':True,
            'graph_sha256':sha256(sample/'graph.jsonl'),'cases':cases}
        samples.append(entry)
        provenance.append({'sample_id':sample_id,'annotation_path':str(xml_path),'annotation_sha256':sha256(xml_path),
            'gold_json_metadata_path':str(gold_path),'gold_json_sha256':sha256(gold_path),'image_path':str(image_path),
            'image_sha256':sha256(image_path),'xml_object_count':len(nodes),'exported_node_count':len(graph['E']),
            'all_coordinates_unmodified':True,'no_detection_predictions_used':True,'no_answer_based_object_filtering':True,
            'node_order':'XML object order, IDs by 1-based XML index','edges':'existing geometry.build_edges on ALL XML objects',
            'actual_image_size_used_for_validation':actual_size,'xml_declared_size':xml_size})
    (OUT/'gt_graphs.jsonl').write_text(''.join(compact(r)+'\n' for r in graphs))
    save_json(OUT/'input_provenance.json',provenance)
    save_json(OUT/'selection_reuse.json',{'source':str(PRIOR/'plan.json'),'purpose':'reuse only the eight selected IDs and query strings; no upstream objects or relations',
        'sample_ids':[s['sample_id'] for s in selected],'reselected':False})
    protected={str(p):sha256(p) for p in [ROOT/'src/rs_agent/geometry.py',ROOT/'src/rs_agent/graph_io.py',
        ROOT/'src/rs_agent/evaluation.py',ROOT/'src/rs_agent/graph_qa.py',ROOT/'scripts/run_kb_test8.py',ROOT/'scripts/run_exp6_kb_abc.py']}
    for s in samples:
        for key in ['source_gold_json','source_xml','source_image']:protected[s[key]]=sha256(s[key])
    # Hash prior artifacts for integrity only; never parse their predicted scene facts.
    save_json(OUT/'prior_experiment_hashes.json',hashes(PRIOR))
    save_json(OUT/'protected_files.json',protected)
    plan={'created_at_utc':now(),'experiment_type':'pure downstream on full human-annotated GT scene graphs',
        'sample_count':8,'conditions':CONDITIONS,'planned_conditions':24,'planned_model_requests':24,'samples':samples,
        'generation':settings,'model_path':'/data/lz/models/Qwen3-32B','base_url':'http://127.0.0.1:18000/v1','max_model_len':40960,
        'reasoning_parser':'deepseek_r1','seed':42,'samples_per_condition':1,'automatic_retries':0,'kb_version':'v0.1.0',
        'kb_manifest_sha256':sha256(KB/'manifest.json'),'kb_entries_sha256':sha256(KB/'entries.jsonl'),
        'output_budget_policy':'4096 for EVERY condition, predeclared before responses; complete dense GT graphs and rules retained',
        'budget_reason':'Largest complete-GT C prompt is 36771 tokens; 4096 output fits native 40960 without deleting any scene facts',
        'previous_end_to_end_output_budget':11487,'cross_experiment_caveat':'Budget and scene source differ; old and new runs are not a controlled source-only causal comparison',
        'gold_policy':'Only question/image/source metadata used in preparation; answer, landmark and selection_rule used only after all responses for offline scoring',
        'data_scope':'previously seen test IDs; pure-downstream diagnostic, not an unseen final benchmark',
        'graph_policy':'all XML objects, raw pixel bboxes, standard id/category/bbox; all deterministic ordered-pair geometry, no answer-based pruning or labels',
        'shared_executor':'scripts/run_kb_test8.py::generate_all (new OUT and new plan only)',
        'script_sha256':sha256(__file__)}
    save_json(OUT/'plan.json',plan)
    print(json.dumps({'prepared':True,'origin':'full XML GT','output_budget_all_conditions':4096,
        'samples':[{'id':s['sample_id'],'GT_nodes':s['nodes'],'prior_observed_nodes':s['previous_observed_nodes'],'edges':s['edges'],
        'tokens':{c['condition']:c['input_tokens'] for c in s['cases']}} for s in samples]},ensure_ascii=False,indent=2),flush=True)


def gt_oracle(record,gold,meta):
    """Offline annotation-guided audit; never called during request assembly."""
    graph=json.loads(record['messages'][1]['content'])['TEXT']
    def zh(category):return DIOR_CATEGORY_ZH.get(category,category)
    landmark=gold['landmark']
    refs=[n for n in graph['E'] if n['category']==zh(landmark['category']) and n['bbox']==landmark['bbox']]
    assert len(refs)==1
    ref=refs[0]
    rule=gold['selection_rule'];k=rule['top_k'];assert k==meta['k']
    requirements={'左上方':['left','above'],'右上方':['right','above'],'左下方':['left','below'],'右下方':['right','below'],
        '左侧':['left'],'右侧':['right'],'上方':['above'],'下方':['below'],None:[]}[meta['direction']]
    metric='dist_box_px' if requirements else 'dist_center_px'
    candidates=[]
    for node in graph['E']:
        if node['id']==ref['id'] or node['category']!=zh(rule['candidate_category']):continue
        x1,y1,x2,y2=node['bbox'];cx,cy=(x1+x2)/2,(y1+y2)/2
        a,b,c,d=ref['bbox'];predicates={'left':cx<a,'right':cx>c,'above':cy<b,'below':cy>d}
        if not all(predicates[p] for p in requirements):continue
        distance=next(e[3] for e in graph['V'] if e[:3]==[node['id'],metric,ref['id']])
        candidates.append({'id':node['id'],'distance':distance})
    candidates.sort(key=lambda n:n['distance'],reverse=meta['rank']=='farthest')
    assert len(candidates)>=k
    assert len(candidates)==k or candidates[k-1]['distance']!=candidates[k]['distance']
    expected=[n['id'] for n in candidates[:k]]
    prediction={'sample_id':record['id'],**parse_target_ids(compact({'target_ids':expected}),graph['E'])}
    compared,_=evaluate_predictions([record],[prediction],[gold],iou_threshold=.5)
    assert compared[0]['answer_set_correct'],'GT graph and gold answer disagree; do not silently repair'
    return {'scope':'offline gold-guided validation after ALL model responses','reference_id':ref['id'],
        'candidate_category':zh(rule['candidate_category']),'metric':metric,'eligible':candidates,'expected_ids':expected,
        'matches_gold':True,'status':'determinate','reference_label_and_expected_targets_supplied_to_model':False}


def resume_unstarted():
    """Continue only conditions with no attempt; never retry an interrupted one."""
    from openai import OpenAI
    plan=read(OUT/'plan.json')
    assert hashes(KB)==read(OUT/'kb_original_hashes.json')
    client=OpenAI(base_url=plan['base_url'],api_key='EMPTY',timeout=1800,max_retries=0)
    models=client.models.list().model_dump(mode='json')
    assert next(m for m in models['data'] if m['id']==plan['generation']['model'])['max_model_len']>=40960
    for sample in plan['samples']:
        for info in sample['cases']:
            case=OUT/'samples'/sample['sample_id']/info['condition']
            attempt_path=case/'request_attempt.json'
            if attempt_path.exists():
                assert read(attempt_path)['status']!='in_progress','Resolve externally interrupted condition explicitly before resuming'
                continue
            request=read(case/'request.json')
            assert sha256(case/'request.json')==info['request_sha256']
            assert {k:v for k,v in request.items() if k!='messages'}==plan['generation']
            assert info['fits_context']
            attempt={'attempt':1,'started_at_utc':now(),'automatic_retries':0,'status':'in_progress','launched_by':'resume_unstarted'}
            save_json(attempt_path,attempt)
            print(f"REQUEST unstarted {sample['sample_id']} {info['condition']}",flush=True)
            start=time.monotonic()
            try:
                response=client.chat.completions.create(**request).model_dump(mode='json')
                save_json(case/'response.json',response)
                save_json(case/'generation.json',{'elapsed_seconds':round(time.monotonic()-start,3),'response_id':response['id'],
                    'usage':response.get('usage'),'finish_reason':response['choices'][0]['finish_reason'],'completed_at_utc':now()})
                message=response['choices'][0]['message']
                (case/'llm_final_answer.txt').write_text(message.get('content') or '',encoding='utf-8')
                (case/'llm_thinking.txt').write_text(message.get('reasoning_content') or '',encoding='utf-8')
                attempt.update(status='completed',response_id=response['id'],completed_at_utc=now())
                save_json(attempt_path,attempt)
                print(f"DONE {sample['sample_id']} {info['condition']}: {compact(message.get('content'))}",flush=True)
            except Exception as error:
                attempt.update(status='api_error',error=f'{type(error).__name__}: {error}',completed_at_utc=now())
                save_json(attempt_path,attempt)
                print(f"API_ERROR {error}",flush=True)
            progress=[]
            for s in plan['samples']:
                for c in s['cases']:
                    p=OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json'
                    if p.exists():
                        status=read(p)['status']
                        if status!='in_progress':progress.append({'sample_id':s['sample_id'],'condition':c['condition'],'status':status})
            save_json(OUT/'progress.json',{'terminal_conditions':len(progress),'planned_conditions':24,'conditions':progress,'updated_at_utc':now()})


def analyze():
    plan=read(OUT/'plan.json')
    assert all(read(OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json')['status']!='in_progress' for s in plan['samples'] for c in s['cases'])
    records={};gold={};samples=[]
    predictions={name:{'strict':[],'secondary':[]} for name,_ in CONDITIONS}
    for sample in plan['samples']:
        sample_id=sample['sample_id'];folder=OUT/'samples'/sample_id
        assert sha256(sample['source_gold_json'])==sample['source_gold_sha256']
        g={'sample_id':sample_id,**read(sample['source_gold_json'])}
        record=read(folder/'input_record.json');records[sample_id]=record;gold[sample_id]=g
        assert json.loads(record['messages'][1]['content'])['query']==g['question']
        graph=json.loads(record['messages'][1]['content'])['TEXT']
        oracle=gt_oracle(record,g,sample['metadata']);save_json(folder/'graph_rule_audit.json',oracle)
        save_json(folder/'gold_record.json',g)
        results=[]
        for info in sample['cases']:
            case=folder/info['condition'];attempt=read(case/'request_attempt.json')
            if attempt['status']=='completed':
                response=read(case/'response.json');strict,secondary,method=parse_response(response,graph['E'])
                generation=read(case/'generation.json');finish=response['choices'][0]['finish_reason']
                reasoning=response['choices'][0]['message'].get('reasoning_content') or ''
                assert generation['usage']['prompt_tokens']==info['input_tokens']
            else:
                strict={'status':attempt['status'],'target_ids':None,'extracted_objects':[],'error':attempt.get('error')}
                secondary=copy.deepcopy(strict);method='no response';finish=None;reasoning=''
                generation={'elapsed_seconds':None,'usage':{'completion_tokens':None}}
            ps={'sample_id':sample_id,**strict};pn={'sample_id':sample_id,**secondary}
            save_json(case/'prediction_strict.json',ps);save_json(case/'prediction_fence_normalized.json',pn)
            predictions[info['condition']]['strict'].append(ps);predictions[info['condition']]['secondary'].append(pn)
            strict_comps,strict_metrics=evaluate_predictions([record],[ps],[g],iou_threshold=.5)
            comps,metrics=evaluate_predictions([record],[pn],[g],iou_threshold=.5)
            c=comps[0];coverage=c['graph_answer_coverage'];assert coverage['all_gold_answer_nodes_available']
            assert coverage['matched_gold_objects']==g['answer']['count']
            selected=set(secondary['target_ids'] or []);eligible={n['id'] for n in oracle['eligible']}
            failures=[]
            if strict['status']=='invalid_response':failures.append('strict_format_or_incomplete_generation')
            if finish=='length':failures.append('output_budget_exhausted')
            if attempt['status']!='completed':failures.append(attempt['status'])
            elif finish=='length':failures.append('generation_incomplete_on_verified_GT')
            elif not c['answer_set_correct']:failures.append('downstream_failed_on_verified_GT')
            if secondary['status']=='abstained':failures.append('abstained_despite_sufficient_GT')
            if secondary['status']=='valid' and len(selected)!=sample['metadata']['k']:failures.append('requested_count_not_met')
            invalid=sorted(selected-eligible) if secondary['status']=='valid' else None
            if invalid:failures.append('selected_wrong_category_reference_or_direction')
            result={'condition':info['condition'],'target_ids':secondary['target_ids'],'strict_status':strict['status'],'secondary_status':secondary['status'],
                'strict_correct':strict_comps[0]['answer_set_correct'],'secondary_correct':c['answer_set_correct'],
                'strict_tp':strict_comps[0]['tp'],'tp':c['tp'],'fp':c['fp'],'fn':c['fn'],'f1':c['f1'],'gold_count':c['gold_count'],
                'answer_nodes_available':True,'secondary_parse_method':method,'failure_tags':failures,
                'ineligible_selected_ids':invalid,'input_tokens':info['input_tokens'],'added_prompt_tokens':info['added_prompt_tokens'],
                'output_tokens':generation['usage']['completion_tokens'],'elapsed_seconds':generation['elapsed_seconds'],
                'reasoning_present':bool(reasoning.strip()),'finish_reason':finish}
            save_json(case/'summary.json',{**result,'strict_comparison':strict_comps[0],'strict_metrics':strict_metrics,
                'secondary_comparison':c,'secondary_metrics':metrics});results.append(result)
        samples.append({'sample_id':sample_id,'query':sample['query'],'nodes':sample['nodes'],'edges':sample['edges'],
            'metadata':sample['metadata'],'rule_sufficient':True,'expected_graph_ids':oracle['expected_ids'],'results':results,
            'gold_answer_count':g['answer']['count'],'input_origin':'full XML GT'})
    (OUT/'gold_records.jsonl').write_text(''.join(compact(gold[k])+'\n' for k in records))
    aggregate={}
    for name,label in CONDITIONS:
        _,strict_metrics=evaluate_predictions(list(records.values()),predictions[name]['strict'],list(gold.values()),iou_threshold=.5)
        _,secondary_metrics=evaluate_predictions(list(records.values()),predictions[name]['secondary'],list(gold.values()),iou_threshold=.5)
        results=[next(r for r in s['results'] if r['condition']==name) for s in samples]
        aggregate[name]={'label':label,'strict_metrics':strict_metrics,'secondary_metrics':secondary_metrics,
            'failure_counts':{tag:sum(tag in r['failure_tags'] for r in results) for tag in sorted({t for r in results for t in r['failure_tags']})},
            'actual_prompt_tokens':sum(r['input_tokens'] for r in results if r['output_tokens'] is not None),
            'actual_output_tokens':sum(r['output_tokens'] or 0 for r in results),
            'generation_seconds':round(sum(r['elapsed_seconds'] or 0 for r in results),3)}
        save_json(OUT/(name+'_aggregate.json'),aggregate[name])
    summary={'sample_count':8,'condition_count':24,'input_origin':'full human annotation XML','all_objects_preserved':True,
        'all_gt_answers_covered':True,'all_graph_rule_answers_verified_against_gold':True,'samples':samples,'conditions':aggregate,
        'all_samples_rule_sufficient':True,'common_output_budget':4096,'kb_version':'v0.1.0',
        'scope':'pure downstream on full GT scenes; previously seen test IDs, one seed',
        'cross_run_limit':'Previous detector-input experiment used max_tokens=11487; do not treat cross-run differences as a source-only causal comparison'}
    common_completed=[s['sample_id'] for s in plan['samples'] if all(read(OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json')['status']=='completed' for c in s['cases'])]
    summary['common_completed_sample_ids']=common_completed
    summary['common_completed_sample_count']=len(common_completed)
    for name,label in CONDITIONS:
        common=set(common_completed)
        _,strict_common=evaluate_predictions([records[k] for k in records if k in common],
            [p for p in predictions[name]['strict'] if p['sample_id'] in common],
            [gold[k] for k in records if k in common],iou_threshold=.5)
        _,secondary_common=evaluate_predictions([records[k] for k in records if k in common],
            [p for p in predictions[name]['secondary'] if p['sample_id'] in common],
            [gold[k] for k in records if k in common],iou_threshold=.5)
        aggregate[name]['common_completed_strict_metrics']=strict_common
        aggregate[name]['common_completed_secondary_metrics']=secondary_common
        save_json(OUT/(name+'_aggregate.json'),aggregate[name])
    save_json(OUT/'summary.json',summary)
    assert hashes(KB)==read(OUT/'kb_original_hashes.json')
    assert hashes(PRIOR)==read(OUT/'prior_experiment_hashes.json')
    assert all(sha256(path)==value for path,value in read(OUT/'protected_files.json').items())
    save_json(OUT/'validation.json',{'passed':True,'full_XML_object_counts_preserved':True,'all_raw_bboxes_preserved':True,
        'all_ordered_pair_geometry_preserved':True,'input_standard_schema_valid':True,'no_detection_predictions_used':True,
        'answer_and_reference_solution_fields_not_in_prompts':True,'all_gt_answer_nodes_available':True,
        'offline_gold_guided_oracle_matches_all_8_answers':True,'kb_frozen_unchanged':True,'prior_artifacts_unchanged':True,
        'all_24_contexts_fit':True,'same_generation_budget_all_conditions':4096})
    return summary,records,gold


def annotated_images(records):
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from PIL import Image
    for sample in read(OUT/'plan.json')['samples']:
        folder=OUT/'samples'/sample['sample_id'];mapping=read(folder/'xml_node_mapping.json')
        image=Image.open(sample['source_image']).convert('RGB')
        fig,ax=plt.subplots(figsize=(9,9),dpi=150);ax.imshow(image)
        for node in mapping:
            a,b,c,d=node['bbox'];ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor='#0891b2',linewidth=1))
            ax.text(a,b-3,node['id']+' '+node['category'],fontsize=6,color='white',
                bbox={'facecolor':'#075985','alpha':.85,'edgecolor':'none','pad':1})
        ax.set(xlim=(0,image.width),ylim=(image.height,0),xlabel='x (px)',ylabel='y (px)')
        ax.set_title(f"{sample['sample_id'].split('-')[1]} | ALL {len(mapping)} original XML objects\nNo answer-based pruning; IDs follow XML object order")
        fig.tight_layout();fig.savefig(folder/'gt_annotations.png',facecolor='white',dpi=150);plt.close(fig)


def visualize_result_matrix(summary):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    rows=[]
    for sample in summary['samples']:
        row=[]
        for result in sample['results']:
            color=1 if result['secondary_correct'] else 3 if result['secondary_status'] not in {'valid','abstained'} else 2 if result['secondary_status']=='abstained' else 0
            row.append(color)
        rows.append(row)
    fig,ax=plt.subplots(figsize=(8.5,6.5),dpi=180)
    ax.imshow(rows,cmap=ListedColormap(['#fca5a5','#86efac','#cbd5e1','#fdba74']),vmin=0,vmax=3,aspect='auto')
    ax.set_xticks(range(3),['A original','B workflow','C retrieved KB'])
    ax.set_yticks(range(8),[s['sample_id'].split('-')[1] for s in summary['samples']])
    for i,sample in enumerate(summary['samples']):
        for j,result in enumerate(sample['results']):
            text=f"{result['tp']}/{result['gold_count']}"
            if result['secondary_status']=='api_error':text='client interrupted'
            elif result['finish_reason']=='length':text='output limit'
            elif result['secondary_status']=='abstained':text='null'
            elif result['secondary_status']!='valid':text=result['secondary_status']
            ax.text(j,i,text,ha='center',va='center',fontsize=10)
    ax.set_title('Complete GT scene graphs | A/B/C target hits\nAll XML objects and geometric relations retained',fontsize=12)
    fig.text(.5,.015,'Uniform sole-fence normalization; interruption and output limit are separate execution outcomes.',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    for suffix in ['png','svg']:fig.savefig(OUT/('result_matrix.'+suffix),facecolor='white',dpi=180)
    plt.close(fig)


def report(summary):
    lines=['# 纠正输入来源：完整 GT 标注图上的 8 题下游 A/B/C','',
        '**本实验直接从原始 XML 的全部对象构建 TEXT，不使用上游检测输出。上一轮 kb_test8_001 是端到端诊断，不能作为纯下游能力结果。**','',
        '沿用相同八题和 query，不重新按答案挑题。E 保留 XML 中每个对象的类别和原像素 bbox，ID 按 XML 顺序；V 用原 geometry.build_edges 对全部对象产生全部有向几何边。没有只保留 gold 答案或参照物，也没有预先筛选方位、远近或 top-k。',
        '模型不接收 answer、landmark、selection_rule 或目标角色标记。以上字段仅在全部 24 条件结束后用于离线评分和一致性校验。原始图像仅用于输出可视化，模型仍为纯文本图问答。','',
        '## 参数与容量','',
        'Qwen3-32B BF16、TP=2、deepseek_r1、enable_thinking=true，temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42。',
        '三组统一 max_tokens=4096，在首个响应前确定。完整 15114-C 输入为 36771 tokens，仅剩 4189 的原生窗口，因此不能沿用 11487 的旧预算而仍保留完整图。没有裁剪节点、边或规则；全部 24 个条件均可容纳。达到输出上限的响应单独标记，不提取思考文本中的答案替代最终回复。',
        '旧实验和本实验的输出预算不同，因此跨实验结果只能描述，不可作为严格的“仅改变图来源”因果对照。新一轮 A/B/C 的输入图和生成设置完全一致，仅 system 辅助区不同。','',
        '## 总体评分','', '| 条件 | 严格集合正确 | 去单层围栏后集合正确 | 辅助 micro P/R/F1 | 输出长度上限次数 |','|---|---:|---:|---|---:|']
    for name,label in CONDITIONS:
        a=summary['conditions'][name];m=a['secondary_metrics']['micro']
        lines.append(f"| {label} | {a['strict_metrics']['exact_set_correct_count']}/8 | {a['secondary_metrics']['exact_set_correct_count']}/8 | {m['precision']:.3f}/{m['recall']:.3f}/{m['f1']:.3f} | {a['failure_counts'].get('output_budget_exhausted',0)} |")
    lines+=['','## 执行中断和共同样本指标','',
        '原运行器在 19503-A 请求期间收到 SIGTERM，工具返回 exit 143，原因未确认。该条件未持久化最终响应，记录为 api_error，而非模型选错。保留原 attempt 及日志，不重试该条件；只继续尚未发起的五个条件。',
        '24 个预定义条件均有终态；实际保存 23 个模型响应，另 1 个为客户端中断。15114-A 返回 finish_reason=length，达到 4096 输出上限；不从思考文本中截取答案。',
        f"三组均保存响应的共同子集为 {summary['common_completed_sample_count']} 题（排除 19503，不依据正确性选择）。15114-A 的输出上限仍在此子集分母中。",'',
        '| 条件 | 共同子集严格正确 | 共同子集辅助正确 |','|---|---:|---:|']
    for name,label in CONDITIONS:
        a=summary['conditions'][name];strict=a['common_completed_strict_metrics'];secondary=a['common_completed_secondary_metrics']
        lines.append(f"| {label} | {strict['exact_set_correct_count']}/{strict['sample_count']} | {secondary['exact_set_correct_count']}/{secondary['sample_count']} |")
    lines+=['','严格与统一去唯一外层 Markdown 围栏的辅助评分分开保存，所有八题保留在分母中。评分按现有同类别连续 IoU>=0.5 最大一对一匹配；GT 框原样输入，因此正确框的 IoU 为 1。','',
        '## 逐题结果','', '| 样本 | query | GT节点/几何边 | 正确图节点 | A | B | C |','|---|---|---|---|---|---|---|']
    for s in summary['samples']:
        cells=['null' if r['secondary_status']=='abstained' else f"{r['tp']}/{r['gold_count']} {r['target_ids']}" if r['secondary_status']=='valid' else r['secondary_status'] for r in s['results']]
        image_id=s['sample_id'].split('-')[1]
        lines.append(f"| [{image_id}](samples/{s['sample_id']}/comparison.png) | {s['query']} | {s['nodes']}/{s['edges']} | {s['expected_graph_ids']} | {' | '.join(cells)} |")
    lines+=['','所有八题在离线核验中均覆盖完整 gold 目标，且按标注参照物和任务规则得出的答案与 gold 一致；这轮不存在上一轮的漏检或空图混杂。GT 参照和答案 ID 仅为评分审计，没有放入模型输入。',
        '15776 的 XML 尺寸标记为 800×800，而实际图像及任务 JSON 为 800×787；全部原框均在实际图像内。本轮按实际图像验证，没有缩放或裁剪任何坐标。','',
        '## 产物','', '- [24 条件结果矩阵](result_matrix.png)','- [八题输出框总览](all_samples_overview.png)',
        '- [全部 GT 输入](gt_graphs.jsonl)','- [来源及全部对象保留证明](input_provenance.json)','- [参数和请求计划](plan.json)',
        '- [评分汇总](summary.json)','- [一致性检查](validation.json)',
        '每题目录含原 XML、节点到 XML 的映射、全部 GT 标注图 gt_annotations.png、标准输入 graph.jsonl、检索规则，以及 A/B/C 的实际请求、完整响应、思考文本、最终答案和两套评分。',
        '知识库仍为冻结 v0.1.0，没有修复之前发现的检索缺陷，以免把数据源纠正与知识库修改混在同一轮。每条件一个 seed、一次采样，无自动重试或按正确性重采样，不能据此宣称未见数据上的一般效果。','',
        'GT 节点 ID 按 XML 对象顺序重建，与旧上游图的同名 ID 没有跨运行身份对应。例如 18001 的正确框在新图为 o004，而旧检测图中为 o006；跨图只按类别与 bbox 比较。',
        '准备阶段会解析任务 JSON，但只白名单使用 question/image/source 元数据；答案、landmark、selection_rule 未用于请求组装。独立 query+XML 验证也确认八题参照唯一且目标框集合与 gold 精确相等，见 independent_gt_verification.json。',
        'query 的风力发电机与图类别风车在 agent.py::QUESTION_TERMS 有同类别定义；冻结知识库尚未收录此别名，本轮未因此改库或改写输入。','',
        '执行：`python scripts/run_kb_gt_test8.py`；已有请求时拒绝重复采样。重绘：`python scripts/run_kb_gt_test8.py --render-only`。','']
    (OUT/'README.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');parser.add_argument('--render-only',action='store_true');parser.add_argument('--resume-unstarted',action='store_true')
    args=parser.parse_args()
    if not args.render_only:
        if not (OUT/'plan.json').exists():prepare()
        if args.prepare_only:return
        if args.resume_unstarted:resume_unstarted()
        else:shared.generate_all()
    summary,records,gold=analyze()
    shared.visualize(summary,records,gold)
    annotated_images(records)
    visualize_result_matrix(summary)
    report(summary)
    print(json.dumps({'output':str(OUT),'input_origin':'complete XML GT','results':{name:{'strict_correct':summary['conditions'][name]['strict_metrics']['exact_set_correct_count'],
        'secondary_correct':summary['conditions'][name]['secondary_metrics']['exact_set_correct_count']} for name,_ in CONDITIONS}},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
