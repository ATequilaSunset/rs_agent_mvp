"""Post-run diagnostic only; compare original strict scores and raw target selections."""
import json,sys,re,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from wrj_scripts.exp8_benchmark_scoring import match_center_objects
BASE=ROOT/'wrj_results/exp9_spatial_roles';GT=BASE/'gt_hbb_smoke4_20261208_001';PRED=BASE/'smoke4_20261208_001';HBB=BASE/'hbb_only_smoke4_20261208_001';read=lambda p:json.loads(p.read_text())
conditions=['A_full','B_landmark','C_optimized']

def raw_ids(content):
    if not isinstance(content,str):return None,'no_answer_request_or_response'
    s=content.strip();fence=re.fullmatch(r'```(?:json)?\s*\n?(.*?)\n?```',s,re.I|re.S)
    if fence:s=fence.group(1)
    try:d=json.loads(s)
    except (TypeError,ValueError):return None,'invalid_json'
    if not isinstance(d,dict) or d.get('answer_type')!='objects':return None,'invalid_answer_type'
    a=d.get('answer')
    if not isinstance(a,list) or any(not isinstance(x,str) for x in a) or len(a)!=len(set(a)):return None,'null_or_invalid_id_list'
    return a,'single_json_fence' if fence else 'json'

def inspect(run,evaluation):
    cases={};counts={}
    for c in conditions:
        rows=evaluation['groups'][c]['rows'];assert len(rows)==4
        for row in rows:
            sid=row['sample_id']; folder=run/c/'samples'/sid;r=read(folder/'result.json');inp=read(folder/'input_record.json');g=inp['TEXT'];view=r.get('TEXT_star');raw=next((st['response']['choices'][0]['message']['content'] for st in r.get('steps',[]) if st['stage']=='answer' and st.get('response')),None)
            ids,format_status=raw_ids(raw);nodes={n['id']:n for n in g['E']};valid=ids is not None and all(i in nodes for i in ids);objs=[{k:nodes[i][k] for k in ('id','category','bbox')} for i in ids] if valid else []
            raw_correct=bool(valid and match_center_objects(objs,row['gold_objects'],evaluation['rules']['bbox_iou_threshold']))
            a=r['actual_completion_attempts'];item=cases.setdefault(sid,{'query':inp['query']['query'],'graph_nodes':len(g['E']),'graph_edges':len(g['V']),'gold_object_ids':[o['id'] for o in row['gold_objects']],'conditions':{}})
            item['conditions'][c]={'route':r['route'],'status':r['status'],'error':r.get('error'),'landmarks':r.get('landmarks'),'locator_validation':r.get('locator_validation'),'verified_answer':r.get('answer'),'gold_correct':row['correct'],'raw_model_ids':ids,'raw_answer_format':format_status,'raw_id_list_matches_gold':raw_correct,'subgraph_edges':len(view['V']) if view is not None else None,'first_and_followup_requests':[{'stage':x['stage'],'prompt_tokens':x['prompt_tokens_local'],'actual_api_call':x['actual_api_call'],'finish_reason':x.get('finish_reason')} for x in a],'composed_input_tokens':sum(x['prompt_tokens_local'] for x in a),'raw_final_content':raw,'projection_transport':(r.get('projection_audit') or {}).get('transport')}
        counts[c]={'strict_correct':sum(row['correct'] is True for row in rows),'raw_answer_correct':sum(x['conditions'][c]['raw_id_list_matches_gold'] for x in cases.values()),'evidence_accepted_cases':sum(x['conditions'][c]['status']=='completed' for x in cases.values()),'samples':len(rows)}
    return cases,counts

summary=read(HBB/'summary.json');assert summary['status']=='live_completed' and summary['model_inference_performed']
g_eval=read(GT/'benchmark_evaluation.json');p_eval=read(PRED/'recovered_benchmark_evaluation.json');h_eval=read(HBB/'benchmark_evaluation.json');g_cases,g_counts=inspect(GT,g_eval);p_cases,p_counts=inspect(PRED,p_eval);h_cases,h_counts=inspect(HBB,h_eval)
assert list(g_cases)==list(p_cases)==list(h_cases) and len(h_cases)==4
for sid in h_cases:assert g_cases[sid]['query']==p_cases[sid]['query']==h_cases[sid]['query']
res={'status':'completed','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Four identical public queries and identical Exp9 parameters; GT-HBB, cached HBB-only predicted input (not actual planner execution), 3-source predicted input. Raw ID-list diagnostic ignores evidence errors but retains category+IoU matching; official scores are unchanged.','hbb_source':read(HBB/'config.json')['source'],'gt_scores':g_counts,'hbb_only_scores':h_counts,'three_source_scores':p_counts,'gt_cases':g_cases,'hbb_only_cases':h_cases,'three_source_cases':p_cases,'physical_usage':summary['session_physical_usage']}
for out,payload in [(HBB/'three_input_comparison.json',res),(HBB/'smoke_review.json',{'cases':h_cases,'status':'live_completed','run_id':HBB.name,'scores':h_counts,'physical_usage':summary['session_physical_usage']})]:
    with out.open('x') as f:json.dump(payload,f,ensure_ascii=False,indent=2);f.write('\n')
print('GT',g_counts);print('HBB only',h_counts);print('three source',p_counts)
for sid in h_cases:
    print(sid,'HBB only',[(c,h_cases[sid]['conditions'][c]['status'],h_cases[sid]['conditions'][c]['raw_model_ids'],h_cases[sid]['conditions'][c]['raw_id_list_matches_gold']) for c in conditions])
