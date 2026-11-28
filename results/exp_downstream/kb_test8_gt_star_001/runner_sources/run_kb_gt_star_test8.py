"""Compare historical full-V GT requests with query-conditioned candidate->ref V."""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.trace import save_json,sha256
from rs_agent.graph_io import validate_record
from rs_agent.evaluation import evaluate_predictions
from run_exp6_kb_abc import compact,now,parse as parse_response
from query_star_graph import project_record
import run_kb_gt_test8 as gt_helpers
import run_kb_test8 as executor

BASE=ROOT/'results/exp_downstream/kb_test8_gt_001'
KB=ROOT/'knowledge_base/rs_graph_qa/v0.1.0'
OUT=ROOT/'results/exp_downstream/kb_test8_gt_star_001'
CONDITIONS=executor.CONDITIONS
executor.OUT=OUT


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def hashes(folder):return {str(p.relative_to(folder)):sha256(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def prepare():
    from transformers import AutoTokenizer
    if OUT.exists() and any(OUT.iterdir()):raise FileExistsError('Output is not empty; never overwrite requests')
    OUT.mkdir(parents=True,exist_ok=True)
    baseline_plan=read(BASE/'plan.json')
    assert baseline_plan['generation']['max_tokens']==4096
    assert len(baseline_plan['samples'])==8
    validation=subprocess.run([sys.executable,str(KB/'validate.py')],capture_output=True,text=True,check=True)
    v=json.loads(validation.stdout);assert v['passed'] and v['frozen_integrity']['verified']
    save_json(OUT/'kb_preflight_validation.json',v)
    save_json(OUT/'kb_original_hashes.json',hashes(KB))
    shutil.copytree(KB,OUT/'kb_snapshot')
    save_json(OUT/'full_V_baseline_hashes.json',hashes(BASE))
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    spec=importlib.util.spec_from_file_location('star_frozen_retriever',KB/'retrieve.py')
    retrieval_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(retrieval_module)
    samples=[];records=[];audits=[]
    for source in baseline_plan['samples']:
        sample_id=source['sample_id'];baseline=BASE/'samples'/sample_id
        full=read(baseline/'input_record.json')
        projected,roles=project_record(full)
        payload=json.loads(projected['messages'][1]['content']);old_payload=json.loads(full['messages'][1]['content'])
        restored=copy.deepcopy(payload);restored['TEXT']['V']=old_payload['TEXT']['V'];assert restored==old_payload
        size=source['actual_image_size']
        validate_record(projected,size['width'],size['height'],full['messages'][0]['content'])
        folder=OUT/'samples'/sample_id;folder.mkdir(parents=True)
        save_json(folder/'input_record.json',projected)
        (folder/'graph.jsonl').write_text(compact(projected)+'\n',encoding='utf-8')
        save_json(folder/'projection_audit.json',roles)
        for name in ['annotation.xml','xml_node_mapping.json','source_metadata.json','gt_annotations.png']:
            shutil.copy2(baseline/name,folder/name)
        retrieval=retrieval_module.retrieve(payload['query'],payload['TEXT'])
        old_retrieval=read(baseline/'retrieval.json')
        assert retrieval==old_retrieval,'Frozen query retrieval must remain identical'
        save_json(folder/'retrieval.json',retrieval)
        (folder/'knowledge_context.txt').write_text(compact(retrieval['knowledge_context']),encoding='utf-8')
        old_a=read(baseline/'A_baseline/request.json')
        base_tokens=len(tokenizer.apply_chat_template(projected['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
        cases=[]
        for name,label in CONDITIONS:
            full_request=read(baseline/name/'request.json')
            assert full_request['messages'][1]==full['messages'][1]
            request=copy.deepcopy(full_request)
            request['messages'][1]=copy.deepcopy(projected['messages'][1])
            assert request['messages'][0]==full_request['messages'][0]
            assert {k:v for k,v in request.items() if k!='messages'}==baseline_plan['generation']
            tokens=len(tokenizer.apply_chat_template(request['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
            assert tokens+4096<=40960
            case=folder/name;save_json(case/'request.json',request)
            shutil.copy2(baseline/name/'injected_system_suffix.txt',case/'injected_system_suffix.txt')
            full_info=read(baseline/name/'input_integrity.json')
            info={'condition':name,'label':label,'input_tokens':tokens,'added_prompt_tokens':tokens-base_tokens,'fits_context':True,
                'request_sha256':sha256(case/'request.json'),'full_V_request_sha256':sha256(baseline/name/'request.json'),
                'full_V_input_tokens':full_info['input_tokens'],'tokens_saved':full_info['input_tokens']-tokens,
                'only_TEXT_V_changed_from_full_V_request':True,'all_E_nodes_and_order_unchanged':True,
                'system_query_and_generation_parameters_unchanged':True,'candidate_to_reference_only':True}
            save_json(case/'input_integrity.json',info);cases.append(info)
        entry={k:source[k] for k in ['sample_id','query','metadata','nodes','source_xml','source_xml_sha256','source_image','source_image_sha256',
            'source_gold_json','source_gold_sha256','actual_image_size']}
        entry.update(edges=roles['projected_edge_count'],full_edges=roles['full_edge_count'],reference_id=roles['reference_id'],
            candidate_count=len(roles['candidate_ids_in_E_order']),cases=cases,projection_audit_sha256=sha256(folder/'projection_audit.json'))
        samples.append(entry);records.append(projected);audits.append({'sample_id':sample_id,**roles})
    (OUT/'star_graphs.jsonl').write_text(''.join(compact(r)+'\n' for r in records),encoding='utf-8')
    save_json(OUT/'projection_summary.json',audits)
    plan={'created_at_utc':now(),'experiment':'same eight full-GT scenes; stable V-only candidate-to-query-reference projection',
        'historical_baseline':str(BASE),'baseline_request_policy':'Reuse historical full-V responses, not fresh full-V generation; exclude missing historical response in paired result denominators',
        'sample_count':8,'planned_conditions':24,'planned_model_requests':24,'conditions':CONDITIONS,'samples':samples,
        'generation':copy.deepcopy(baseline_plan['generation']),'base_url':'http://127.0.0.1:18000/v1','max_model_len':40960,'reasoning_parser':'deepseek_r1',
        'kb_version':'v0.1.0','kb_manifest_sha256':sha256(KB/'manifest.json'),'samples_per_condition':1,'automatic_retries':0,
        'projection_policy':'E unchanged; reference from query+E only; ALL target-category candidates; stable keep e[0] in candidates AND e[2]==reference; all existing types retained',
        'no_gold_in_projection':True,'no_spatial_distance_or_topk_candidate_filtering':True,'knowledge_context_unchanged':True,
        'interpretation':'This is question-conditioned graph preprocessing, including programmatic reference selection, not an isolated test of LLM reference selection',
        'gold_policy':'Full-GT source record reused; solution JSON/old scored outcomes read only after all new responses, for evaluation',
        'data_scope':'previously seen eight test samples; diagnostic, single seed',
        'scripts_sha256':{str(p.relative_to(ROOT)):sha256(p) for p in [Path(__file__),ROOT/'scripts/query_star_graph.py',ROOT/'scripts/run_kb_test8.py',ROOT/'scripts/run_kb_gt_test8.py',ROOT/'scripts/run_exp6_kb_abc.py']},
        'source_sha256':{str(ROOT/'src/rs_agent/agent.py'):sha256(ROOT/'src/rs_agent/agent.py'),str(ROOT/'src/rs_agent/graph_io.py'):sha256(ROOT/'src/rs_agent/graph_io.py')}}
    save_json(OUT/'plan.json',plan)
    print(json.dumps({'prepared':True,'nodes_unchanged':sum(s['nodes'] for s in samples),'full_edges':sum(s['full_edges'] for s in samples),
        'star_edges':sum(s['edges'] for s in samples),'samples':[{'id':s['sample_id'],'ref':s['reference_id'],'candidates':s['candidate_count'],
        'edges':f"{s['full_edges']} -> {s['edges']}",'tokens':{c['condition']:c['input_tokens'] for c in s['cases']}} for s in samples]},ensure_ascii=False,indent=2),flush=True)


def analyze():
    plan=read(OUT/'plan.json')
    assert all(read(OUT/'samples'/s['sample_id']/c['condition']/'request_attempt.json')['status']!='in_progress' for s in plan['samples'] for c in s['cases'])
    records={};golds={};samples=[];predictions={name:{'strict':[],'secondary':[]} for name,_ in CONDITIONS}
    baseline_summary=read(BASE/'summary.json')
    baseline_samples={s['sample_id']:s for s in baseline_summary['samples']}
    common_paired=set()
    for source in plan['samples']:
        sample_id=source['sample_id'];folder=OUT/'samples'/sample_id
        record=read(folder/'input_record.json');records[sample_id]=record
        assert sha256(source['source_gold_json'])==source['source_gold_sha256']
        gold={'sample_id':sample_id,**read(source['source_gold_json'])};golds[sample_id]=gold
        graph=json.loads(record['messages'][1]['content'])['TEXT']
        audit=gt_helpers.gt_oracle(record,gold,source['metadata'])
        projection=read(folder/'projection_audit.json')
        assert audit['reference_id']==projection['reference_id'],'Query-only reference disagrees with offline annotated reference'
        save_json(folder/'graph_rule_audit.json',audit);save_json(folder/'gold_record.json',gold)
        results=[];baseline=baseline_samples[sample_id]
        all_saved=True
        for info in source['cases']:
            name=info['condition'];case=folder/name;attempt=read(case/'request_attempt.json')
            if attempt['status']=='completed':
                response=read(case/'response.json');strict,secondary,method=parse_response(response,graph['E'])
                generation=read(case/'generation.json');finish=response['choices'][0]['finish_reason'];reasoning=response['choices'][0]['message'].get('reasoning_content') or ''
                assert generation['usage']['prompt_tokens']==info['input_tokens']
            else:
                strict={'status':attempt['status'],'target_ids':None,'extracted_objects':[],'error':attempt.get('error')};secondary=copy.deepcopy(strict)
                method='no response';generation={'elapsed_seconds':None,'usage':{'completion_tokens':None}};reasoning='';finish=None
            ps={'sample_id':sample_id,**strict};pn={'sample_id':sample_id,**secondary}
            save_json(case/'prediction_strict.json',ps);save_json(case/'prediction_fence_normalized.json',pn)
            predictions[name]['strict'].append(ps);predictions[name]['secondary'].append(pn)
            primary,pm=evaluate_predictions([record],[ps],[gold],iou_threshold=.5)
            secondary_comp,sm=evaluate_predictions([record],[pn],[gold],iou_threshold=.5)
            p=primary[0];c=secondary_comp[0]
            assert c['graph_answer_coverage']['all_gold_answer_nodes_available']
            expected=set(audit['expected_ids']);eligible={n['id'] for n in audit['eligible']};selected=set(secondary['target_ids'] or [])
            failures=[]
            if attempt['status']!='completed':failures.append(attempt['status'])
            elif finish=='length':failures.append('output_budget_exhausted')
            elif not c['answer_set_correct']:failures.append('downstream_failed_with_sufficient_query_conditioned_GT')
            if strict['status']=='invalid_response':failures.append('strict_format_or_incomplete_response')
            if secondary['status']=='valid' and len(selected)!=source['metadata']['k']:failures.append('requested_count_not_met')
            invalid=sorted(selected-eligible) if secondary['status']=='valid' else None
            if invalid:failures.append('selected_wrong_category_reference_or_direction')
            old=next(r for r in baseline['results'] if r['condition']==name)
            old_attempt=read(BASE/'samples'/sample_id/name/'request_attempt.json')
            pair_available=old_attempt['status']=='completed' and attempt['status']=='completed'
            all_saved &= pair_available
            outcome=('both_correct' if old['secondary_correct'] and c['answer_set_correct'] else 'improved' if c['answer_set_correct'] else 'regressed' if old['secondary_correct'] else 'both_incorrect') if pair_available else 'unpaired_execution_failure'
            result={'condition':name,'target_ids':secondary['target_ids'],'strict_status':strict['status'],'secondary_status':secondary['status'],
                'strict_correct':p['answer_set_correct'],'secondary_correct':c['answer_set_correct'],'strict_tp':p['tp'],'tp':c['tp'],'fp':c['fp'],'fn':c['fn'],
                'f1':c['f1'],'gold_count':c['gold_count'],'reasoning_present':bool(reasoning.strip()),'finish_reason':finish,
                'input_tokens':info['input_tokens'],'full_V_input_tokens':info['full_V_input_tokens'],'input_tokens_saved':info['tokens_saved'],
                'output_tokens':generation['usage']['completion_tokens'],'elapsed_seconds':generation['elapsed_seconds'],
                'parse_method':method,'failure_tags':failures,'ineligible_selected_ids':invalid,'missing_expected_ids':sorted(expected-selected),
                'full_V_target_ids':old['target_ids'],'full_V_strict_correct':old['strict_correct'],'full_V_secondary_correct':old['secondary_correct'],
                'full_V_finish_reason':old['finish_reason'],'full_V_attempt_status':old_attempt['status'],'historical_pair_available':pair_available,'pair_outcome':outcome}
            save_json(case/'summary.json',{**result,'primary_comparison':p,'primary_metrics':pm,'secondary_comparison':c,'secondary_metrics':sm});results.append(result)
        if all_saved:common_paired.add(sample_id)
        samples.append({'sample_id':sample_id,'query':source['query'],'nodes':source['nodes'],'edges':source['edges'],'full_edges':source['full_edges'],
            'candidate_count':source['candidate_count'],'reference_id':projection['reference_id'],'rule_sufficient':True,'expected_graph_ids':audit['expected_ids'],
            'results':results,'gold_answer_count':gold['answer']['count']})
    aggregate={}
    for name,label in CONDITIONS:
        _,primary=evaluate_predictions(list(records.values()),predictions[name]['strict'],list(golds.values()),iou_threshold=.5)
        _,secondary=evaluate_predictions(list(records.values()),predictions[name]['secondary'],list(golds.values()),iou_threshold=.5)
        results=[next(r for r in s['results'] if r['condition']==name) for s in samples]
        available=[r for r in results if r['historical_pair_available']]
        common_results=[next(r for r in s['results'] if r['condition']==name) for s in samples if s['sample_id'] in common_paired]
        outcomes={v:sum(r['pair_outcome']==v for r in available) for v in ['improved','regressed','both_correct','both_incorrect']}
        a={'label':label,'strict_metrics':primary,'secondary_metrics':secondary,
            'historical_full_V_strict_metrics':baseline_summary['conditions'][name]['strict_metrics'],
            'historical_full_V_secondary_metrics':baseline_summary['conditions'][name]['secondary_metrics'],
            'available_pair_count':len(available),'paired_full_V_correct':sum(r['full_V_secondary_correct'] for r in available),
            'paired_star_V_correct':sum(r['secondary_correct'] for r in available),'pair_outcome_counts':outcomes,
            'common_pair_count':len(common_results),'common_full_V_correct':sum(r['full_V_secondary_correct'] for r in common_results),
            'common_star_V_correct':sum(r['secondary_correct'] for r in common_results),
            'star_total_input_tokens':sum(r['input_tokens'] for r in results),'full_V_total_input_tokens':sum(r['full_V_input_tokens'] for r in results),
            'star_saved_response_output_tokens':sum(r['output_tokens'] or 0 for r in results),
            'star_generation_seconds':round(sum(r['elapsed_seconds'] or 0 for r in results),3),
            'failure_counts':{tag:sum(tag in r['failure_tags'] for r in results) for tag in sorted({t for r in results for t in r['failure_tags']})}}
        aggregate[name]=a;save_json(OUT/(name+'_aggregate.json'),a)
    summary={'sample_count':8,'condition_count':24,'input_origin':'complete GT E, query-conditioned candidate-to-reference V',
        'full_edge_total':sum(s['full_edges'] for s in samples),'star_edge_total':sum(s['edges'] for s in samples),'all_E_unchanged':True,
        'common_historical_pair_sample_ids':sorted(common_paired),'common_historical_pair_sample_count':len(common_paired),
        'samples':samples,'conditions':aggregate,'kb_version':'v0.1.0','generation_budget':4096,
        'scope':'same seen eight test samples, one seed, historical full-V response pairing; projection includes programmatic reference resolution',
        'historical_execution_limits':'Full-V A19503 client interrupted, excluded from available pairs; Full-V A15114 length is retained as budget-limited generation failure'}
    save_json(OUT/'summary.json',summary)
    (OUT/'gold_records.jsonl').write_text(''.join(compact(golds[k])+'\n' for k in records),encoding='utf-8')
    assert hashes(KB)==read(OUT/'kb_original_hashes.json')
    assert hashes(BASE)==read(OUT/'full_V_baseline_hashes.json')
    assert all(sha256(p)==h for p,h in plan['source_sha256'].items())
    save_json(OUT/'validation.json',{'passed':True,'all_E_nodes_and_order_unchanged':True,'query_and_all_system_messages_unchanged':True,
        'only_V_projected_from_historical_requests':True,'candidate_set_not_spatially_or_distance_filtered':True,'gold_not_used_in_projection':True,
        'query_reference_matches_offline_gold_reference_all_8':True,'all_GT_answer_nodes_available':True,
        'kb_frozen_unchanged':True,'full_V_historical_artifacts_unchanged':True,'all_generation_settings_equal_baseline':True,
        'output_budget_4096_all_conditions':True})
    return summary,records,golds


def visualize(summary,records,golds):
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    executor.visualize(summary,records,golds)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from PIL import Image
    matrix=[]
    for s in summary['samples']:
        row=[]
        for r in s['results']:
            old=2 if r['full_V_attempt_status']!='completed' or r['full_V_finish_reason']=='length' else 1 if r['full_V_secondary_correct'] else 0
            new=1 if r['secondary_correct'] else 2 if r['secondary_status'] not in {'valid','abstained'} else 0
            row += [old,new]
        matrix.append(row)
    fig,ax=plt.subplots(figsize=(12,6),dpi=180)
    ax.imshow(matrix,cmap=ListedColormap(['#fca5a5','#86efac','#fdba74']),vmin=0,vmax=2,aspect='auto')
    ax.set_xticks(range(6),['A full V','A projected V','B full V','B projected V','C full V','C projected V'])
    ax.set_yticks(range(8),[s['sample_id'].split('-')[1] for s in summary['samples']])
    for i,s in enumerate(summary['samples']):
        for j,r in enumerate(s['results']):
            old='interrupted' if r['full_V_attempt_status']!='completed' else 'output limit' if r['full_V_finish_reason']=='length' else 'correct' if r['full_V_secondary_correct'] else 'wrong'
            new='correct' if r['secondary_correct'] else r['secondary_status'] if r['secondary_status']!='valid' else 'wrong'
            ax.text(j*2,i,old,ha='center',va='center',fontsize=9);ax.text(j*2+1,i,new,ha='center',va='center',fontsize=9)
    ax.set_title('Same GT E, query, system and generation settings | V-only projection\nFull V = historical response; selected-ID scoring after uniform sole-fence normalization')
    fig.tight_layout()
    for ext in ['png','svg']:fig.savefig(OUT/('full_vs_star_matrix.'+ext),facecolor='white',dpi=180)
    plt.close(fig)
    for sample in read(OUT/'plan.json')['samples']:
        folder=OUT/'samples'/sample['sample_id'];roles=read(folder/'projection_audit.json')
        graph=json.loads(records[sample['sample_id']]['messages'][1]['content'])['TEXT']
        by_id={n['id']:n for n in graph['E']};reference=by_id[roles['reference_id']]
        image=Image.open(sample['source_image']).convert('RGB')
        fig,ax=plt.subplots(figsize=(9,9),dpi=150);ax.imshow(image)
        ref_center=[(reference['bbox'][0]+reference['bbox'][2])/2,(reference['bbox'][1]+reference['bbox'][3])/2]
        candidates=set(roles['candidate_ids_in_E_order'])
        for n in graph['E']:
            a,b,c,d=n['bbox'];color='#f59e0b' if n['id']==reference['id'] else '#0891b2' if n['id'] in candidates else '#94a3b8'
            ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor=color,linewidth=2 if n['id']==reference['id'] else 1))
            ax.text(a,b-3,n['id'],color='white',fontsize=7,bbox={'facecolor':color,'pad':1,'edgecolor':'none'})
            if n['id'] in candidates:
                center=[(a+c)/2,(b+d)/2]
                ax.annotate('',xy=ref_center,xytext=center,arrowprops={'arrowstyle':'->','color':'#38bdf8','alpha':.45,'lw':.8})
        ax.set(xlim=(0,image.width),ylim=(image.height,0),xlabel='x (px)',ylabel='y (px)')
        ax.set_title(f"{sample['sample_id'].split('-')[1]} | reference from query + E: {reference['id']}\nALL {len(candidates)} category candidates retained; V {sample['full_edges']} -> {sample['edges']}")
        fig.text(.5,.015,'Arrows show candidate-reference pairs, not individual relation types or selected answers.',ha='center',fontsize=8)
        fig.tight_layout(rect=(0,.03,1,1));fig.savefig(folder/'projection_structure.png',facecolor='white',dpi=150);plt.close(fig)


def report(summary):
    lines=['# GT 图的 V 投影：同八题 A/B/C 历史配对','',
        '本轮只改变 TEXT.V：保留全部 E/原顺序、query、每组原 system/知识区块和生成参数。参照与目标类别只由 query+E 及现有类别别名确定，不读取 gold 参照或答案用于投影。',
        '保留所有目标类别候选（排除参照自身）→参照物的所有已有关系类型及原 V 相对顺序；没有按方位、距离或 top-k 预筛候选，也没有只保留正确目标。','',
        f"全部65个GT对象不变，V 总数 {summary['full_edge_total']} → {summary['star_edge_total']}。",'',
        '## 集合正确题数','', '| 条件 | 历史全V（完整8题） | 投影V（完整8题） | 有效历史配对：全V→投影V |','|---|---:|---:|---|']
    for name,label in CONDITIONS:
        a=summary['conditions'][name]
        lines.append(f"| {label} | {a['historical_full_V_secondary_metrics']['exact_set_correct_count']}/8 | {a['secondary_metrics']['exact_set_correct_count']}/8 | {a['paired_full_V_correct']}/{a['available_pair_count']} → {a['paired_star_V_correct']}/{a['available_pair_count']} |")
    lines+=['','表中为统一去唯一外层 Markdown 围栏后的辅助集合评分；严格原始 JSON 另存 summary.json 和各条件 aggregate。评分保留失败在完整八题分母中，不修复 ID。',
        '全V使用上一轮历史响应，没有重新采样全V。两轮同模型配置、seed和4096输出预算，但并非同一服务内的新鲜全V/投影V随机交错试验。',
        '历史19503-A客户端中断，无可评分响应；该项保留在完整八题结果，但不能把投影输出当作相对历史模型错误的改进。历史15114-A输出预算耗尽，保留为同预算下的生成失败并单列。',
        f"三组共同有历史配对的子集为 {summary['common_historical_pair_sample_count']} 题，见 common_historical_pair_sample_ids；不依据正确性删题。",'',
        '## 逐题结构与结果','', '| 图 | 参照/候选数 | V全量→投影 | A | B | C |','|---|---|---|---|---|---|']
    for s in summary['samples']:
        outcomes=[]
        for r in s['results']:
            old='中断' if r['full_V_attempt_status']!='completed' else '长度上限' if r['full_V_finish_reason']=='length' else '正确' if r['full_V_secondary_correct'] else '错'
            new='正确' if r['secondary_correct'] else r['secondary_status'] if r['secondary_status']!='valid' else '错'
            outcomes.append(f"{old} → {new}")
        image_id=s['sample_id'].split('-')[1]
        lines.append(f"| [{image_id}](samples/{s['sample_id']}/projection_structure.png) | {s['reference_id']} / {s['candidate_count']} | {s['full_edges']} → {s['edges']} | {' | '.join(outcomes)} |")
    lines+=['','## 输入开销','', '| 条件 | 全V总输入tokens | 投影V总输入tokens | 投影输出tokens |','|---|---:|---:|---:|']
    for name,label in CONDITIONS:
        a=summary['conditions'][name];lines.append(f"| {label} | {a['full_V_total_input_tokens']} | {a['star_total_input_tokens']} | {a['star_saved_response_output_tokens']} |")
    lines+=['','## 适用范围和解释','',
        'Qwen3-32B、BF16/TP=2、deepseek_r1、think=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=4096。每条件一次采样、无自动重试，不根据正确性重采样。',
        '程序已从 query+E 完成参照物定位和候选类别限定，再做 V 投影。这是问题相关输入组织的整体效果，不再单独衡量 LLM 是否自行定位了参照物。参照选择在生成后与标注离线核验，不能把 gold 当作前处理。',
        '只支持当前已验证的单参照直接几何距离题。未知语法、参照不唯一或并列会拒绝投影，不任取第一个；多参照、嵌套关系、候选间朝向比较需要单独保留相关路径。',
        '当前保留所有 E，因此参照极值选择仍可由模型复核；程序没有替模型计算方位合格集合或距离top-k。删除的边为不参与这道直接几何问题的其他对象对关系，所需候选→参照事实全部保留。',
        '这是一批已见样本、单seed的诊断，知识库仍为冻结v0.1.0，无检索修复。不能把结果当作未见测试泛化保证。','',
        '## 文件入口','', '- [全V与投影V结果矩阵](full_vs_star_matrix.png)','- [本轮8题框总览](all_samples_overview.png)',
        '- [全部投影输入](star_graphs.jsonl)','- [各题参照、全部候选及保留边索引](projection_summary.json)',
        '- [请求计划与参数](plan.json)','- [结果汇总](summary.json)','- [校验](validation.json)',
        '每题目录保留原XML、E到XML映射、完整标注图、投影结构图、实际检索内容，以及A/B/C的请求、响应、思考文本、最终答案和严格/辅助评分。',
        '准备：`python scripts/run_kb_gt_star_test8.py --prepare-only`；后台执行：`python scripts/run_kb_gt_star_test8.py --detach`；离线重绘：`python scripts/run_kb_gt_star_test8.py --render-only`。','']
    (OUT/'README.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');parser.add_argument('--detach',action='store_true');parser.add_argument('--execute',action='store_true');parser.add_argument('--render-only',action='store_true')
    args=parser.parse_args()
    if not args.render_only:
        if not (OUT/'plan.json').exists():prepare()
        if args.prepare_only:return
        if args.detach:
            assert not (OUT/'runner_launch.json').exists(),'Already launched; inspect saved process/log instead of resampling'
            assert not list(OUT.glob('samples/*/*/request_attempt.json'))
            with (OUT/'run.log').open('ab',buffering=0) as log:
                process=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--execute'],cwd=ROOT,
                    stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            launch={'pid':process.pid,'started_at_utc':now(),'detached':True,'log_path':str(OUT/'run.log')}
            save_json(OUT/'runner_launch.json',launch);print(json.dumps(launch,ensure_ascii=False,indent=2),flush=True);return
        executor.generate_all()
    summary,records,golds=analyze();visualize(summary,records,golds);report(summary)
    print(json.dumps({'output':str(OUT),'results':{name:{'strict_correct':summary['conditions'][name]['strict_metrics']['exact_set_correct_count'],
        'secondary_correct':summary['conditions'][name]['secondary_metrics']['exact_set_correct_count']} for name,_ in CONDITIONS}},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
