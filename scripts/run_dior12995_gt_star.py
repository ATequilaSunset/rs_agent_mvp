"""Retest old exp2 with current base-prompt downstream and full XML GT objects."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from rs_agent.geometry import build_edges
from rs_agent.graph_io import make_record,validate_record
from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions
from rs_agent.trace import save_json,sha256
from query_star_graph import project_record
from run_exp6_kb_abc import compact,now,parse as parse_response
from run_kb_gt_test8 import parse_xml,gt_oracle
from run_kb_test8 import metadata

EXP=ROOT/'results/exp_downstream/exp2'
OUT=EXP/'gt_star_retest_001'
KB=ROOT/'knowledge_base/rs_graph_qa/v0.1.0'
CURRENT=ROOT/'results/exp_downstream/kb_test8_gt_star_001'
GOLD=Path('/data/lz/DIOR/samples_650/gold_category/test/multiple_objects_multiple_classes/12995.json')
SAMPLE='dior-12995-distance_top_k'


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def prepare():
    from PIL import Image
    from transformers import AutoTokenizer
    if OUT.exists() and any(OUT.iterdir()):raise FileExistsError('Output exists; do not overwrite')
    OUT.mkdir(parents=True,exist_ok=True)
    task=read(GOLD)
    meta={k:task[k] for k in ['image_id','image','question','image_size','sources']}
    assert meta['image_id']=='12995'
    old_record=read(EXP/'input_record.json')
    assert json.loads(old_record['messages'][1]['content'])['query']==meta['question']
    save_json(OUT/'source_metadata.json',meta)
    xml=Path(meta['sources']['annotation']);image_path=Path(meta['sources']['original_image'])
    nodes,mapping,xml_size=parse_xml(xml)
    with Image.open(image_path) as image:size={'width':image.width,'height':image.height}
    assert size==meta['image_size']
    template=(KB/'sources/system_template.txt').read_text().rstrip('\n')
    full=make_record(SAMPLE,meta['question'],nodes,build_edges(nodes),template)
    validate_record(full,size['width'],size['height'],template)
    record,projection=project_record(full)
    validate_record(record,size['width'],size['height'],template)
    full_payload=json.loads(full['messages'][1]['content']);payload=json.loads(record['messages'][1]['content'])
    assert payload['TEXT']['E']==full_payload['TEXT']['E'] and len(nodes)==12
    assert len([n for n in nodes if n['category']=='airplane'])==11
    assert len([n for n in nodes if n['category']=='vehicle'])==1
    assert all(set(n)=={'id','category','bbox'} for n in payload['TEXT']['E'])
    save_json(OUT/'input_record.json',record)
    (OUT/'graph.jsonl').write_text(compact(record)+'\n',encoding='utf-8')
    (OUT/'full_GT_graph.jsonl').write_text(compact(full)+'\n',encoding='utf-8')
    save_json(OUT/'projection_audit.json',projection)
    save_json(OUT/'xml_node_mapping.json',mapping)
    shutil.copy2(xml,OUT/'annotation.xml')
    settings=read(CURRENT/'plan.json')['generation']
    assert settings['max_tokens']==4096 and settings['extra_body']['chat_template_kwargs']['enable_thinking'] is True
    request={**settings,'messages':record['messages']}
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    tokens=len(tokenizer.apply_chat_template(record['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
    full_tokens=len(tokenizer.apply_chat_template(full['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))
    assert tokens+settings['max_tokens']<=40960
    save_json(OUT/'request.json',request)
    old_config=read(EXP/'config.json')
    prior={str(p.relative_to(EXP)):sha256(p) for p in sorted(EXP.rglob('*')) if p.is_file() and OUT not in p.parents}
    save_json(OUT/'historical_exp2_hashes.json',prior)
    protected={str(p):sha256(p) for p in [GOLD,xml,image_path,KB/'entries.jsonl',KB/'manifest.json',
        ROOT/'scripts/query_star_graph.py',ROOT/'src/rs_agent/geometry.py',ROOT/'src/rs_agent/graph_io.py']}
    save_json(OUT/'protected_sources.json',protected)
    config={'sample_id':SAMPLE,'query':meta['question'],'created_at_utc':now(),'variant':'A base system only; no KB or extra workflow',
        'generation':settings,'current_downstream_settings_source':str(CURRENT/'plan.json'),
        'model_path':'/data/lz/models/Qwen3-32B','base_url':'http://127.0.0.1:18000/v1','max_model_len':40960,'reasoning_parser':'deepseek_r1',
        'input_origin':'ALL original XML human annotations; no detector outputs','source_xml':str(xml),'source_xml_sha256':sha256(xml),
        'source_image':str(image_path),'source_image_sha256':sha256(image_path),'source_gold_json':str(GOLD),'source_gold_sha256':sha256(GOLD),
        'XML_node_count':len(nodes),'full_V_count':projection['full_edge_count'],'projected_V_count':projection['projected_edge_count'],
        'candidate_count':len(projection['candidate_ids_in_E_order']),'reference_id_from_query_E':projection['reference_id'],
        'input_tokens':tokens,'full_GT_input_tokens':full_tokens,'input_graph_sha256':sha256(OUT/'graph.jsonl'),
        'request_sha256':sha256(OUT/'request.json'),'xml_declared_size':xml_size,'actual_image_size':size,
        'reference_policy':'query+E only; ALL category candidates excluding reference; no spatial, distance or top-k prefilter',
        'gold_policy':'task JSON parsed for white-listed question/image/source metadata; answer/landmark/selection_rule not used to construct prompts',
        'historical_max_tokens':old_config['generation']['max_tokens'],'historical_context':old_config['max_model_len'],
        'comparison_limit':'Historical exp2 used detector graph, different node IDs/bboxes, max_tokens=16384 and max_model_len=30720; not a single-variable ablation',
        'automatic_retries':0,'request_attempts_planned':1,'script_sha256':sha256(__file__)}
    save_json(OUT/'config.json',config)
    save_json(OUT/'input_integrity.json',{'passed':True,'all_XML_objects_preserved':True,'all_raw_bbox_values_preserved':True,
        'full_E_and_order_unchanged_by_projection':True,'stable_candidate_to_reference_V':True,'gold_solution_fields_not_in_prompt':True,
        'no_knowledge_rules_in_prompt':True,'question_equal_historical_exp2':True,'standard_schema_valid':True})
    print(json.dumps({'prepared':True,'query':meta['question'],'nodes':len(nodes),'V_full':projection['full_edge_count'],
        'V_projected':projection['projected_edge_count'],'input_tokens':tokens,'reference':projection['reference_id'],
        'candidate_count':len(projection['candidate_ids_in_E_order'])},ensure_ascii=False),flush=True)


def generate():
    from openai import OpenAI
    assert not (OUT/'request_attempt.json').exists(),'Refusing to resample'
    config=read(OUT/'config.json');request=read(OUT/'request.json')
    assert sha256(OUT/'request.json')==config['request_sha256']
    client=OpenAI(base_url=config['base_url'],api_key='EMPTY',timeout=1800,max_retries=0)
    deadline=time.monotonic()+600
    while True:
        try:
            models=client.models.list().model_dump(mode='json')
            assert next(m for m in models['data'] if m['id']==request['model'])['max_model_len']>=40960
            break
        except Exception:
            if time.monotonic()>=deadline:raise
            time.sleep(5)
    save_json(OUT/'service_models.json',models)
    launch=read(ROOT/'output/planner/launch.json');assert launch['reasoning_parser']=='deepseek_r1'
    save_json(OUT/'service_launch.json',launch)
    attempt={'attempt':1,'automatic_retries':0,'started_at_utc':now(),'status':'in_progress'}
    save_json(OUT/'request_attempt.json',attempt)
    print('Sending ONE real Qwen3-32B thinking request; no KB',flush=True)
    start=time.monotonic()
    try:
        response=client.chat.completions.create(**request).model_dump(mode='json')
        save_json(OUT/'response.json',response)
        generation={'elapsed_seconds':round(time.monotonic()-start,3),'completed_at_utc':now(),'response_id':response['id'],
            'usage':response.get('usage'),'finish_reason':response['choices'][0]['finish_reason']}
        save_json(OUT/'generation.json',generation)
        message=response['choices'][0]['message']
        (OUT/'llm_final_answer.txt').write_text(message.get('content') or '',encoding='utf-8')
        (OUT/'llm_thinking.txt').write_text(message.get('reasoning_content') or '',encoding='utf-8')
        attempt.update(status='completed',completed_at_utc=now(),response_id=response['id']);save_json(OUT/'request_attempt.json',attempt)
    except Exception as error:
        attempt.update(status='failed',error=f'{type(error).__name__}: {error}',ended_at_utc=now());save_json(OUT/'request_attempt.json',attempt);raise


def analyze():
    record=read(OUT/'input_record.json');response=read(OUT/'response.json');config=read(OUT/'config.json')
    assert read(OUT/'request_attempt.json')['status']=='completed'
    graph=json.loads(record['messages'][1]['content'])['TEXT']
    strict,secondary,method=parse_response(response,graph['E'])
    # Only after complete response persistence are solution fields used.
    assert sha256(GOLD)==config['source_gold_sha256']
    gold={'sample_id':SAMPLE,**read(GOLD)};save_json(OUT/'gold_record.json',gold)
    oracle=gt_oracle(record,gold,metadata(config['query']))
    assert oracle['reference_id']==read(OUT/'projection_audit.json')['reference_id']
    save_json(OUT/'graph_rule_audit.json',oracle)
    primary={'sample_id':SAMPLE,**strict};normalized={'sample_id':SAMPLE,**secondary}
    save_json(OUT/'prediction_strict.json',primary);save_json(OUT/'prediction_fence_normalized.json',normalized)
    p,pm=evaluate_predictions([record],[primary],[gold],iou_threshold=.5)
    s,sm=evaluate_predictions([record],[normalized],[gold],iou_threshold=.5)
    assert s[0]['graph_answer_coverage']['all_gold_answer_nodes_available']
    old=read(EXP/'summary.json');message=response['choices'][0]['message']
    by_id={n['id']:n for n in graph['E']}
    summary={'sample_id':SAMPLE,'query':config['query'],'variant':'current A base prompt + GT candidate-to-reference V',
        'target_ids':secondary['target_ids'],'selected_objects':[by_id[i] for i in secondary['target_ids'] or [] if i in by_id],
        'expected_target_ids':oracle['expected_ids'],'strict_status':strict['status'],'secondary_status':secondary['status'],
        'strict_answer_set_correct':p[0]['answer_set_correct'],'answer_set_correct':s[0]['answer_set_correct'],
        'tp':s[0]['tp'],'fp':s[0]['fp'],'fn':s[0]['fn'],'gold_count':s[0]['gold_count'],'parse_method':method,
        'reasoning_present':bool((message.get('reasoning_content') or '').strip()),'finish_reason':response['choices'][0]['finish_reason'],
        'usage':response.get('usage'),'generation':read(OUT/'generation.json'),
        'historical_exp2_target_ids':old['thinking_target_ids'],'historical_exp2_tp':old['comparison']['tp'],
        'historical_exp2_selected_bboxes':[n['bbox'] for n in old['comparison']['predicted_objects']],
        'comparison_note':'IDs were rebuilt in XML order. Compare categories/bboxes, not equal ID strings across detector and GT graphs. Sources and budgets differ.',
        'primary_comparison':p[0],'primary_metrics':pm,'secondary_comparison':s[0],'secondary_metrics':sm,
        'scope':'one previously seen case, one fixed seed, one request; no reliability or single-variable causal claim'}
    save_json(OUT/'summary.json',summary)
    assert all(sha256(path)==value for path,value in read(OUT/'protected_sources.json').items())
    prior=read(OUT/'historical_exp2_hashes.json')
    assert all(sha256(EXP/rel)==value for rel,value in prior.items())
    return summary,graph,gold


def visualize(summary,graph,gold):
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from PIL import Image
    config=read(OUT/'config.json');projection=read(OUT/'projection_audit.json')
    image=Image.open(config['source_image']).convert('RGB');by_id={n['id']:n for n in graph['E']}
    reference=by_id[projection['reference_id']];ref_center=[(reference['bbox'][0]+reference['bbox'][2])/2,(reference['bbox'][1]+reference['bbox'][3])/2]
    fig,axes=plt.subplots(1,3,figsize=(18,7.5),dpi=170)
    def box(ax,bbox,color,label=None,width=1.5,style='-'):
        a,b,c,d=bbox;ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor=color,linewidth=width,linestyle=style))
        if label:ax.text(a,b-4,label,fontsize=8,color='white',bbox={'facecolor':color,'edgecolor':'none','pad':1})
    for i,ax in enumerate(axes):
        ax.imshow(image)
        for n in graph['E']:box(ax,n['bbox'],'#0891b2' if i==0 else '#94a3b8',n['id'] if i==0 else None,width=1)
        box(ax,reference['bbox'],'#f59e0b',reference['id']+' ref',width=2.5)
        if i==1:
            for candidate_id in projection['candidate_ids_in_E_order']:
                n=by_id[candidate_id];a,b,c,d=n['bbox'];center=[(a+c)/2,(b+d)/2]
                ax.annotate('',xy=ref_center,xytext=center,arrowprops={'arrowstyle':'->','lw':.8,'color':'#38bdf8','alpha':.55})
            ax.axvline(reference['bbox'][0],color='#f59e0b',linestyle=':',linewidth=.9)
            ax.axhline(reference['bbox'][3],color='#f59e0b',linestyle=':',linewidth=.9)
        if i==2:
            for obj in gold['answer']['objects']:box(ax,obj['bbox'],'#16a34a',width=3.5,style='--')
            for node_id in summary['target_ids'] or []:
                if node_id in by_id:box(ax,by_id[node_id]['bbox'],'#2563eb',node_id,width=1.8)
        ax.set(xlim=(0,image.width),ylim=(image.height,0),xlabel='x (px)',ylabel='y (px)')
    axes[0].set_title('ALL XML GT objects: 11 airplanes + 1 vehicle\nIDs follow XML order; no answer-based pruning',fontsize=11)
    axes[1].set_title(f"Query-selected reference and ALL 10 airplane candidates\nV: {config['full_V_count']} -> {config['projected_V_count']} | candidate -> reference",fontsize=11)
    axes[2].set_title(f"Current A downstream | thinking | TP={summary['tp']}/{summary['gold_count']}\n{', '.join(summary['target_ids'] or [])} | strict JSON: {summary['strict_status']}",fontsize=11)
    fig.suptitle('DIOR 12995 | Retest with correct annotation TEXT and query-conditioned V',fontsize=16)
    fig.legend(handles=[Line2D([0],[0],color='#f59e0b',label='Reference from query + E'),Line2D([0],[0],color='#16a34a',linestyle='--',label='Gold answer boxes'),Line2D([0],[0],color='#2563eb',label='LLM selected boxes')],loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.025))
    fig.text(.5,.008,'Text-only LLM. Reference and solution labels are shown for post-run inspection, not added to the prompt.',ha='center',fontsize=9)
    fig.subplots_adjust(left=.035,right=.99,top=.85,bottom=.13,wspace=.15)
    for ext in ['png','svg']:fig.savefig(OUT/('12995_gt_star_retest.'+ext),facecolor='white',dpi=170)
    plt.close(fig)


def report(summary):
    c=read(OUT/'config.json')
    lines=['# DIOR12995：使用当前下游和正确标注TEXT复测旧exp2','',
        f"问题：{summary['query']}",'',
        '本轮直接导入原XML全部对象：11架飞机+1辆车，E为标准id/category/bbox，按XML顺序编号。没有使用旧检测图的框，没有按答案或方位预筛对象。',
        f"完整GT V共{c['full_V_count']}条，按当前query+E独立确定参照，保留全部10个候选飞机→参照的关系，得到{c['projected_V_count']}条V。E原样保留。",
        '当前A方案：原基础system，无知识库、无额外流程提示。模型只接收query和正确标注TEXT，不接收gold答案、landmark或selection_rule。','',
        '| 项目 | 结果 |','|---|---|',
        f"| 模型最终目标 | `{summary['target_ids']}` |",f"| GT规则正确目标 | `{summary['expected_target_ids']}` |",
        f"| 严格输出格式 | {summary['strict_status']} |",f"| 答案集合正确 | {summary['answer_set_correct']} |",
        f"| TP/FP/FN | {summary['tp']}/{summary['fp']}/{summary['fn']} |",f"| 实际返回思考内容 | {summary['reasoning_present']} |",
        f"| finish_reason | {summary['finish_reason']} |",f"| 输入/输出tokens | {summary['usage']['prompt_tokens']}/{summary['usage']['completion_tokens']} |",
        f"| 生成耗时 | {summary['generation']['elapsed_seconds']}秒 |",'',
        '## 与旧exp2的关系','',
        f"旧exp2 thinking选择{summary['historical_exp2_target_ids']}，命中{summary['historical_exp2_tp']}/2。旧输入是检测图；本轮是原XML正确标注。新旧ID体系不同，不能直接按同名节点判断同一对象。",
        '本轮沿用当前A的Qwen3-32B、BF16/TP=2、deepseek_r1、think=true、temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=4096、上下文40960。',
        '旧exp2输出预算16384、上下文30720，同时输入图和边组织不同；这是当前整体方案的单样本能力复测，不是单变量消融或稳定正确率证明。只发起一次请求，自动重试为0，不按正确性重采样。',
        '准备阶段解析任务JSON后只用白名单问题/图片/来源元数据；答案及其他解答字段在完整原始响应保存后才用于评分。参照物由query+E选择，模型后续筛选排序，故不是LLM独立参照定位实验。','',
        '## 文件','', '- [可视化PNG](12995_gt_star_retest.png)','- [可视化SVG](12995_gt_star_retest.svg)',
        '- [实际输入graph.jsonl](graph.jsonl)','- [完整GT图](full_GT_graph.jsonl)','- [模型思考文本](llm_thinking.txt)',
        '- [最终答案](llm_final_answer.txt)','- [完整响应](response.json)','- [评分汇总](summary.json)','- [投影记录](projection_audit.json)','',
        '执行：`python scripts/run_dior12995_gt_star.py`；已请求时拒绝重采样。重绘：`python scripts/run_dior12995_gt_star.py --render-only`。','']
    (OUT/'README.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');parser.add_argument('--render-only',action='store_true')
    args=parser.parse_args()
    if not args.render_only:
        if not (OUT/'config.json').exists():prepare()
        if args.prepare_only:return
        generate()
    summary,graph,gold=analyze();visualize(summary,graph,gold);report(summary)
    print(json.dumps({'output':str(OUT),'target_ids':summary['target_ids'],'correct':summary['answer_set_correct'],'strict_status':summary['strict_status']},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
