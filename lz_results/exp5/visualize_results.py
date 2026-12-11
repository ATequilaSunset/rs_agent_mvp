"""Render real saved observations and model outputs; never repair an answer."""
from __future__ import annotations

import base64
import collections
import html
import json
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from PIL import Image

EXP = Path(__file__).resolve().parent


def read(path, default=None):
    return json.loads(Path(path).read_text()) if Path(path).exists() else default


def esc(x):
    return html.escape(str(x))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    visual = EXP / 'visuals'
    visual.mkdir(exist_ok=True)
    selections = read(EXP / 'selection.json')['samples']
    graphs = {x['id']: json.loads(x['messages'][1]['content'])['TEXT'] for x in
              map(json.loads, (EXP / 'upstream/graph.jsonl').read_text().splitlines())}
    statuses = {x['sample_id']: x for x in
                map(json.loads, (EXP / 'upstream/sample_status.jsonl').read_text().splitlines())}
    reference = read(EXP / 'posthoc_reference.json', {})
    audit = read(EXP / 'posthoc_audit.json', {})
    cards, summary, thumbs = [], [], []
    total_usage = collections.Counter()
    for sample in selections:
        sid = sample['sample_id']
        graph, status = graphs[sid], statuses[sid]
        folder = EXP / 'downstream' / sid
        answer = read(folder / 'answer.json', read(folder / 'skipped.json', {}))
        generation = read(folder / 'generation.json', {})
        trace = read(EXP / 'upstream/traces' / (sid + '.json'), {})
        final_path = folder / 'llm_final_answer.txt'
        raw_final = final_path.read_text() if final_path.exists() else ''
        accepted = answer.get('status') == 'answered'
        selected = set(answer.get('object_ids') or []) if accepted else set()
        cited = set(answer.get('reference_ids') or [])
        for e in answer.get('evidence', []):
            cited.update([e['object_id']] if e['kind'] == 'node' else [e['source'], e['target']])
        observed = graph['E']
        picture = Image.open(sample['runtime_image']).convert('RGB')
        width, height = picture.size
        fig, axes = plt.subplots(1, 2, figsize=(14, 6.7))
        for ax in axes:
            ax.imshow(picture)
            ax.set_xlim(0, width)
            ax.set_ylim(height, 0)
            ax.axis('off')
        axes[0].set_title('Original image / public inference input', fontsize=11)
        axes[1].set_title('Actual graph objects / saved model evidence', fontsize=11)
        mime = 'image/png' if Path(sample['runtime_image']).suffix == '.png' else 'image/jpeg'
        encoded = base64.b64encode(Path(sample['runtime_image']).read_bytes()).decode()
        svg = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(sid)} saved spatial graph">',
               f'<image width="{width}" height="{height}" href="data:{mime};base64,{encoded}"/>', '<g class="boxes">']
        line = max(width, height) / 350
        for node in observed:
            nid = node['id']
            color = '#16a34a' if nid in selected else '#f59e0b' if nid in cited else '#22d3ee'
            x1, y1, x2, y2 = node['bbox']
            axes[1].add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=1.5))
            label = nid + ' ' + node['category']
            axes[1].text(x1, max(10, y1-3), label, color='white', fontsize=6.5,
                         bbox={'facecolor': color, 'alpha': .8, 'pad': 1, 'edgecolor': 'none'})
            tip = esc(json.dumps(node, ensure_ascii=False))
            svg.append(f'<g><title>{tip}</title><rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" fill="none" stroke="{color}" stroke-width="{line}"/>')
            quad = node.get('attributes', {}).get('obb_corners')
            if quad:
                axes[1].add_patch(Polygon(quad, fill=False, edgecolor=color, linewidth=1, linestyle='--'))
                points = ' '.join(f'{p[0]},{p[1]}' for p in quad)
                svg.append(f'<polygon points="{points}" fill="none" stroke="{color}" stroke-width="{line/2}" stroke-dasharray="5 4"/>')
            svg.append(f'<text class="node-label" x="{x1}" y="{max(15,y1-4)}" font-size="{max(width,height)/55}" fill="{color}" stroke="#111827" stroke-width="1" paint-order="stroke">{esc(label)}</text></g>')
        svg.append('</g></svg>')
        figure_title = sid + ' | ' + sample['question']
        fig.suptitle('\n'.join(textwrap.wrap(figure_title, 102)), fontsize=11, y=.99)
        outcome = answer.get('value') if accepted else None
        if accepted and answer.get('answer_type') == 'objects':
            outcome = answer.get('target_ids')
        details = f"Upstream: {status['execution_status']} | Tools: {', '.join(status['tool_calls'])} | Graph: {len(observed)} nodes / {len(graph['V'])} edges"
        details += f"\nDownstream: {answer.get('status')} | Accepted value: {outcome} | Green: accepted participants; amber: cited; cyan: other observations"
        review_labels = {'thinkgeo-Q0087': 'UNANSWERED: context budget exceeded; no downstream model call.',
                         'thinkgeo-Q0306': 'INCORRECT: model says yes; benchmark says no. Undirected axes do not determine nose heading.',
                         'thinkgeo-Q0345': 'UNANSWERED: graph contains no fuselage color measurements.'}
        details += '\nBenchmark review: ' + review_labels.get(sid, 'Pending')
        fig.text(.02, .025, details, fontsize=8)
        fig.tight_layout(rect=(0,.095,1,.93))
        png = visual / (sid + '.png')
        fig.savefig(png, dpi=160, facecolor='white')
        plt.close(fig)
        (visual / (sid + '.svg')).write_text(''.join(svg))
        thumbs.append(png)
        calls = []
        for r in trace.get('rounds', []):
            action = r.get('action')
            usage = (r.get('planner_response') or {}).get('usage') or {}
            for key in ['prompt_tokens', 'completion_tokens', 'total_tokens']:
                total_usage[key] += usage.get(key, 0)
            calls.append({'round': r['round'], 'action': action, 'error': r.get('error'), 'usage': usage,
                          'observation': r.get('tool_observation_file')})
        usage = generation.get('usage') or {}
        for key in ['prompt_tokens', 'completion_tokens', 'total_tokens']:
            total_usage[key] += usage.get(key, 0)
        row = {'sample_id': sid, 'question': sample['question'], 'title_zh': sample['title_zh'],
               'upstream_status': status['execution_status'], 'tools': status['tool_calls'],
               'nodes': len(observed), 'edges': len(graph['V']), 'upstream_seconds': status['elapsed_seconds'],
               'planner_model_calls': len(trace.get('rounds', [])), 'downstream_status': answer.get('status'),
               'downstream_model_calls': answer.get('model_call_count', 0),
               'accepted_value': outcome, 'raw_model_answer': answer.get('raw_answer'),
               'reason': answer.get('reason'), 'feedback': answer.get('feedback'),
               'downstream_usage': usage, 'downstream_seconds': generation.get('elapsed_seconds'),
               'posthoc_review': audit.get(sid), 'benchmark_reference': reference.get(sid)}
        summary.append(row)
        review_record = audit.get(sid, {})
        chips = f'<span>{esc(status["execution_status"])}</span><span>{esc(answer.get("status"))}</span><span>{len(observed)} 节点 · {len(graph["V"])} 边</span><span>{esc(review_record.get("verdict", "待复核"))}</span>'
        artifact_names = ['answer.json','feedback.json','request.json','response.json','llm_final_answer.txt','llm_thinking.txt','generation.json']
        links = ' · '.join(f'<a href="downstream/{sid}/{n}">{n}</a>' for n in artifact_names if (folder/n).exists())
        links += f' · <a href="upstream/traces/{sid}.json">上游完整轨迹</a> · <a href="visuals/{sid}.png">下载 PNG</a>'
        reference_html = esc(json.dumps(reference.get(sid, {}), ensure_ascii=False, indent=2))
        review = esc(json.dumps(audit.get(sid, {}), ensure_ascii=False, indent=2))
        raw = esc(raw_final or json.dumps(answer, ensure_ascii=False, indent=2))
        cards.append(f'''<article id="{sid}"><div class="eyebrow">{sid} / {esc(sample['title_zh'])}</div>
<h2>{esc(sample['question'])}</h2><div class="chips">{chips}</div>
<p>工具顺序：{esc(' → '.join(status['tool_calls']))}；上游 {status['elapsed_seconds']:.1f}s；下游 {float(generation.get('elapsed_seconds') or 0):.1f}s。</p>
<div class="toolbar"><label><input type="checkbox" checked onchange="this.closest('article').classList.toggle('hide-boxes',!this.checked)">显示观测框</label>
<label><input type="checkbox" checked onchange="this.closest('article').classList.toggle('hide-labels',!this.checked)">显示节点 ID</label></div>
<div class="scene">{''.join(svg)}</div><p class="legend">青色：其他真实观测；橙色：模型引用；绿色：校验通过答案的参与对象。悬停框可查看节点属性。框代表模型观测，不是真值。</p>
<div class="columns"><section><h3>模型最终原文</h3><pre>{raw}</pre></section><section><h3>独立实验复核</h3><pre>{review}</pre><h3>程序反馈</h3><pre>{esc(json.dumps(answer.get('feedback',[]),ensure_ascii=False,indent=2))}</pre></section></div>
<details><summary>Planner 逐轮动作与用量</summary><pre>{esc(json.dumps(calls,ensure_ascii=False,indent=2))}</pre></details>
<details><summary>事后对照的 benchmark 参考（未进入推理）</summary><pre>{reference_html}</pre></details><p class="artifacts">{links}</p></article>''')
    report = {'dataset': str(Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')), 'sample_count': len(summary),
              'selection': 'Purposive coverage of three question types, not random or representative accuracy estimation.',
              'upstream_completed': sum(r['upstream_status']=='completed' for r in summary),
              'downstream_status_counts': dict(collections.Counter(r['downstream_status'] for r in summary)),
              'planner_model_calls': sum(r['planner_model_calls'] for r in summary),
              'downstream_model_calls': sum(r['downstream_model_calls'] for r in summary),
              'llm_usage_total': dict(total_usage), 'samples': summary,
              'posthoc_benchmark_outcomes': dict(collections.Counter((r.get('posthoc_review') or {}).get('benchmark_outcome', 'unreviewed') for r in summary)),
              'validation': read(EXP / 'upstream/validation.json'), 'integrity': read(EXP / 'integrity.json'),
              'accuracy_claim': 'No aggregate accuracy claim; graph consistency does not certify question semantics or detection completeness.'}
    write(EXP / 'report.json', report)
    tiles=[]
    for p in thumbs:
        im=Image.open(p).convert('RGB'); im.thumbnail((1400, 700)); tiles.append(im.copy())
    contact=Image.new('RGB',(max(t.width for t in tiles),sum(t.height for t in tiles)), 'white')
    y=0
    for im in tiles: contact.paste(im,(0,y)); y+=im.height
    contact.save(visual/'overview.jpg', quality=94)
    rows=''.join(f'<tr><td><a href="#{r["sample_id"]}">{r["sample_id"]}</a></td><td>{esc(r["title_zh"])}</td><td>{esc(" → ".join(r["tools"]))}</td><td>{esc(r["downstream_status"])}</td><td>{esc(r["accepted_value"])}</td><td>{esc((r.get("posthoc_review") or {}).get("verdict"))}</td></tr>' for r in summary)
    page=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exp5 · ThinkGeo 三题真实实验</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#edf2f7;color:#13243a;font-family:system-ui,sans-serif;line-height:1.65}}main{{max-width:1240px;margin:auto;padding:32px 20px}}header{{background:#10273e;color:white;padding:35px;border-radius:18px}}h1{{margin:0;font-size:32px}}h2{{font-size:21px;line-height:1.5}}h3{{font-size:17px}}a{{color:#1764a8}}header a{{color:#9bddff}}article,.intro{{background:white;margin:24px 0;padding:26px;border:1px solid #d9e2eb;border-radius:16px}}.eyebrow{{color:#19716a;font-weight:700;letter-spacing:.03em}}.chips{{display:flex;gap:9px;flex-wrap:wrap}}.chips span{{background:#e8f0f8;border-radius:7px;padding:4px 10px;font-size:13px}}.scene{{background:#12202f;border-radius:10px;overflow:hidden}}svg{{display:block;width:100%;max-height:780px}}.toolbar{{display:flex;gap:25px;margin:15px 0}}.hide-boxes .boxes{{display:none}}.hide-labels .node-label{{display:none}}.legend{{font-size:13px;color:#52657b}}.columns{{display:grid;grid-template-columns:1fr 1fr;gap:22px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f6fa;border:1px solid #dce5ee;border-radius:9px;padding:15px;font-size:13px;max-height:520px;overflow:auto}}table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{padding:12px;border-bottom:1px solid #dae3ed;text-align:left}}details{{margin:12px 0}}summary{{cursor:pointer;font-weight:600}}.artifacts{{font-size:12px;overflow-wrap:anywhere}}@media(max-width:750px){{.columns{{grid-template-columns:1fr}}main{{padding:12px}}article{{padding:16px}}table{{display:block;overflow:auto}}}}</style></head><body><main>
<header><div>RS Agent MVP · lz_results/exp5</div><h1>ThinkGeo 三题真实实验</h1><p>当前主架构 · GPU 3 / 6 · spatial_v2 → spatial_answers_v2</p><a href="visuals/overview.jpg">查看三题 PNG 汇总图</a> · <a href="report.json">完整实验报告 JSON</a> · <a href="selection.json">题目选择与来源</a> · <a href="integrity.json">代码与冻结图完整性</a></header>
<section class="intro"><p>按三种公开题型定向抽取，题干保持原文。使用真实 Planner → 感知工具 → 确定性构图 → 独立 thinking 下游；未修改算法、提示或阈值，未重试题目或修复答案。Benchmark 答案、历史工具输出及评价问题未进入推理。</p>
<p>上游完成 {report['upstream_completed']}/3；下游状态 {esc(report['downstream_status_counts'])}。Planner {report['planner_model_calls']} 次模型调用，下游 {report['downstream_model_calls']} 次。事后基准复核：{esc(report['posthoc_benchmark_outcomes'])}。本次没有正确完整作答的样本：方向题虽通过图内校验，但结论与 benchmark 参考相反；另两题未作答。三题不用于估计整体准确率。</p>
<table><thead><tr><th>题号</th><th>题型</th><th>真实工具</th><th>下游状态</th><th>程序接受值</th><th>基准复核</th></tr></thead><tbody>{rows}</tbody></table></section>{''.join(cards)}
<p>基线代码与提示是否保持不变：{esc((report['integrity'] or {}).get('source_unchanged'))}；冻结图是否保持不变：{esc((report['integrity'] or {}).get('frozen_graph_unchanged'))}。GPU 服务启动、日志与关闭记录见 planner_upstream / planner_downstream。</p></main></body></html>'''
    (EXP/'index.html').write_text(page)
    print(json.dumps({k:report[k] for k in ['sample_count','upstream_completed','downstream_status_counts','planner_model_calls','downstream_model_calls','llm_usage_total']},ensure_ascii=False,indent=2))
    print(EXP/'index.html')


if __name__=='__main__':
    main()
