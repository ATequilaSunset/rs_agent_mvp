"""Compare real exp5/exp6 observations and preserve the actual model answer."""
import collections
import html
import json
import math
import re
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
OLD = EXP.parent/'exp5'
SID = 'thinkgeo-Q0087'


def read(path):
    return json.loads(Path(path).read_text())


def graph(path):
    rows = [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]
    record = next(r for r in rows if r['id'] == SID)
    return json.loads(record['messages'][1]['content'])['TEXT']


def esc(x):
    return html.escape(str(x))


def main():
    assert read(EXP/'execution_status.json')['status'] == 'completed'
    old_graph = graph(OLD/'upstream/graph.jsonl')
    new_graph = graph(EXP/'upstream/graph.jsonl')
    trace = read(EXP/'upstream/traces'/f'{SID}.json')
    answer = read(EXP/'downstream/answer.json')
    generation = read(EXP/'downstream/generation.json')
    final = (EXP/'downstream/llm_final_answer.txt').read_text()
    original = read(EXP/'input_provenance.json')
    picture = Image.open(EXP/'runtime_inputs/88.png').convert('RGB')
    old_audit = read(OLD/'downstream'/SID/'context_audit.json')
    new_audit = read(EXP/'downstream/context_audit.json')
    actions = [{k:r.get(k) for k in ['round','action','resolved_arguments','tool_observation_file','error']}
               for r in trace['rounds']]
    old_counts = dict(collections.Counter(n['category'] for n in old_graph['E']))
    new_counts = dict(collections.Counter(n['category'] for n in new_graph['E']))
    # Benchmark is accessed only after inference, for display/review.
    benchmark = read(Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster/ThinkGeoBench.json'))['87']
    reference = {'read_after_inference_completed':True,'not_used_for_inference':True,
                 'gt_answer':benchmark['gt_answer'],'evaluation':benchmark['evaluation']}
    (EXP/'posthoc_reference.json').write_text(json.dumps(reference,ensure_ascii=False,indent=2)+'\n')
    raw = answer.get('raw_answer') or {}
    accepted = answer['status'] == 'answered'
    numeric_check = None
    operands = (raw.get('calculation') or {}).get('operand_ids', [])
    if len(operands) == 2 and isinstance(raw.get('answer'), (int,float)):
        edge = next((e for e in new_graph['V'] if e['relation'] == 'dist_center_px'
                     and e['source'] == operands[0] and e['target'] == operands[1]), None)
        if edge:
            bounds = re.search(r'between ([\d.]+) meters and ([\d.]+) meters', reference['evaluation'][0]['question'])
            numeric_check = {'posthoc_only':True,'model_answer_m':raw['answer'],'observed_distance_px':edge['value'],
                'gsd_m_per_px':.6,'graph_distance_times_gsd_m':edge['value']*.6,
                'arithmetic_consistent_to_0_01m':math.isclose(raw['answer'],edge['value']*.6,abs_tol=.01),
                'benchmark_tolerance_m':[float(bounds[1]),float(bounds[2])] if bounds else None,
                'within_benchmark_tolerance':float(bounds[1]) <= raw['answer'] <= float(bounds[2]) if bounds else None,
                'native_answer_status':answer['status'],'native_answer_modified':False}
    if not new_audit['fits_context']:
        review = '本次完整图仍超过下游上下文预算，预检阻断调用；未生成模型答案。'
    elif accepted:
        review = '下游返回了程序接受的答案；请结合原始输出和 benchmark 参考复核题意与单位。'
    else:
        review = ('上游已完成，完整图已能进入下游。下游未产生程序接受的答案；保留模型原文和原生反馈，'
                  '未修复输出、重试或修改下游。当前主下游数值答案仅支持掩码面积/交集/IoU/覆盖率，'
                  '尚无米制距离与 GSD 换算的校验分支。')
    if numeric_check and numeric_check['arithmetic_consistent_to_0_01m'] and numeric_check['within_benchmark_tolerance']:
        review = (f'模型计算出 {raw["answer"]} 米，数值与当前图的中心距离×GSD一致，且落在 benchmark 参考容差范围内。'
                  f'程序最终状态仍为 {answer["status"]}：原生数值答案不支持 unit="meter" 或 calculation.operation="dist_center_px"。'
                  '本轮未修改下游，也未修复或重试模型输出。')
    report = {
        'sample_id':SID,'question':original['question'],'upstream_validation':read(EXP/'upstream/validation.json'),
        'comparison':{
            'exp5':{'categories':old_counts,'nodes':len(old_graph['E']),'edges':len(old_graph['V']),
                    'downstream_input_tokens':old_audit['input_tokens'],'downstream_status':'context_error',
                    'downstream_model_calls':0},
            'exp6':{'categories':new_counts,'nodes':len(new_graph['E']),'edges':len(new_graph['V']),
                    'downstream_input_tokens':new_audit['input_tokens'],'downstream_status':answer['status'],
                    'downstream_model_calls':answer['model_call_count']}},
        'planner_actions':actions,'accepted_answer':answer.get('value') if accepted else None,
        'raw_model_answer':raw,'raw_final_text':final,'feedback':answer['feedback'],
        'generation':generation,'posthoc_review':review,'posthoc_numeric_check':numeric_check,'benchmark_reference':reference,
        'integrity':read(EXP/'integrity.json'),'experiment':read(EXP/'experiment.json')}
    (EXP/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    fig,axes = plt.subplots(1,3,figsize=(17,6.6))
    titles = ['Original image','Exp5: fixed full vocabulary','Exp6: Planner-requested vocabulary']
    for ax,title in zip(axes,titles):
        ax.imshow(picture);ax.axis('off');ax.set_title(title,fontsize=11)
    for ax,g in [(axes[1],old_graph),(axes[2],new_graph)]:
        for n in g['E']:
            x1,y1,x2,y2=n['bbox'];color='#f59e0b' if n['category']=='storagetank' else '#22d3ee'
            ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.4))
            ax.text(x1,max(10,y1-3),n['id']+' '+n['category'],fontsize=5.7,color='white',
                    bbox={'facecolor':color,'alpha':.85,'edgecolor':'none','pad':1})
    fig.suptitle('\n'.join(textwrap.wrap('Q0087 | '+original['question'],130)),fontsize=12,y=.99)
    comp = report['comparison']
    footer = f"Exp5: {len(old_graph['E'])} nodes / {len(old_graph['V'])} edges / {old_audit['input_tokens']:,} input tokens -> context_error"
    footer += f"\nExp6: {len(new_graph['E'])} nodes / {len(new_graph['V'])} edges / {new_audit['input_tokens']:,} input tokens -> {answer['status']}"
    footer += f'\nRaw model answer: {raw.get("answer")} {raw.get("unit", "")} | Native accepted: {accepted}. Only upstream changed; no answer repair.'
    fig.text(.02,.025,footer,fontsize=9)
    fig.tight_layout(rect=(0,.11,1,.9))
    fig.savefig(EXP/'comparison.png',dpi=170,facecolor='white');plt.close(fig)
    rows=''.join(f'<tr><td>{esc(k)}</td><td>{esc(v["categories"])}</td><td>{v["nodes"]}</td><td>{v["edges"]}</td><td>{v["downstream_input_tokens"]:,}</td><td>{esc(v["downstream_status"])}</td><td>{v["downstream_model_calls"]}</td></tr>' for k,v in comp.items())
    artifacts=['report.json','experiment.json','input_provenance.json','integrity.json','downstream/answer.json',
               'downstream/request.json','downstream/response.json','downstream/llm_final_answer.txt',
               'downstream/llm_thinking.txt','downstream/feedback.json','downstream/generation.json',
               'upstream/graph.jsonl','upstream/validation.json','upstream/traces/'+SID+'.json']
    links=' · '.join(f'<a href="{p}">{p}</a>' for p in artifacts if (EXP/p).exists())
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exp6 · Q0087 重跑</title>
<style>body{{font-family:system-ui,sans-serif;background:#eef3f8;color:#152b43;margin:0;line-height:1.65}}main{{max-width:1250px;margin:30px auto;padding:0 20px}}header{{background:#102b46;color:#fff;padding:28px;border-radius:14px}}section{{background:#fff;padding:24px;border-radius:14px;margin:22px 0}}h1{{margin:0}}h2{{font-size:21px}}table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{padding:12px;border-bottom:1px solid #d5dfeb;text-align:left}}img{{width:100%;height:auto}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f6fa;padding:16px;border-radius:8px;font-size:13px;max-height:600px;overflow:auto}}a{{color:#1764aa}}.links{{font-size:13px;overflow-wrap:anywhere}}.columns{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}@media(max-width:760px){{.columns{{grid-template-columns:1fr}}table{{display:block;overflow:auto}}}}</style>
<main><header><div>RS Agent MVP · exp6 · GPU 3 / 6</div><h1>Q0087：HBB 开放词汇改动后重跑</h1><p>{esc(original['question'])}</p></header>
<section><h2>与 exp5 对比</h2><p>同一原图、同一原始题干；真实 Planner 自行选择工具及类别。仅上游接口与提示采用本轮新版本，下游代码、提示、采样参数和 40,960 上下文保持不变。</p>
<table><thead><tr><th>实验</th><th>观测类别</th><th>节点</th><th>关系</th><th>下游输入 tokens</th><th>下游状态</th><th>下游调用</th></tr></thead><tbody>{rows}</tbody></table><p>{esc(review)}</p><a href="comparison.png">下载对比图</a><img src="comparison.png" alt="原图、exp5检测和exp6检测的对比"></section>
<section><h2>Planner 实际动作</h2><pre>{esc(json.dumps(actions,ensure_ascii=False,indent=2))}</pre></section>
<section><div class="columns"><div><h2>下游最终原文</h2><pre>{esc(final)}</pre></div><div><h2>程序反馈</h2><pre>{esc(json.dumps(answer['feedback'],ensure_ascii=False,indent=2))}</pre><h2>Benchmark 参考：仅事后对照</h2><pre>{esc(json.dumps(reference,ensure_ascii=False,indent=2))}</pre></div></div></section>
<section><h2>运行证据</h2><p>源代码在运行中保持不变：{esc(report['integrity']['source_unchanged_during_run'])}；冻结图保持不变：{esc(report['integrity']['frozen_graph_unchanged'])}。原始预测、worker 参数和日志位于 upstream/observations/。</p><p class="links">{links}</p></section></main></html>'''
    (EXP/'index.html').write_text(page)
    print(json.dumps({'comparison':comp,'raw_model_answer':raw,'review':review},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
