"""Prepare a fixed 32-case HUMAN review package; never request model inference."""
import ast
import csv
import hashlib
import html
import json
import re
import shutil
import textwrap
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path('/data/lz/pythonProjects/RS_Agent_MVP')
OUT = Path(__file__).resolve().parent
GOLD = Path('/data/lz/DIOR/samples_650/gold_category/test')
EXCLUDED = {'12995', '16924', '17147', '18001', '15776', '18609', '19996'}
CONTROLS = {'15114', '19503', '23416', '13993', '20702', '21994'}
PRIOR_FOCUSED = EXCLUDED | CONTROLS
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def literal(path, name):
    for node in ast.parse(Path(path).read_text(encoding='utf-8')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(name)


DISPLAY = literal(ROOT / 'src/rs_agent/graph_io.py', 'DIOR_CATEGORY_ZH')


def xml_nodes(path):
    root = ET.parse(path).getroot()
    nodes = []
    for index, obj in enumerate(root.findall('object'), 1):
        box = [float(obj.findtext('bndbox/' + k)) for k in ['xmin', 'ymin', 'xmax', 'ymax']]
        box = [int(v) if v.is_integer() else v for v in box]
        nodes.append({'id': f'o{index:03d}', 'category': obj.findtext('name').strip(), 'bbox': box,
                      'xml_object_index_1based': index})
    return nodes, {'width': int(root.findtext('size/width')), 'height': int(root.findtext('size/height'))}


def match(nodes, target):
    return [n['id'] for n in nodes if n['category'] == target['category'] and n['bbox'] == target['bbox']]


def annotate(image, nodes, references, targets):
    # Image pixels remain in original.jpg. This is a separate annotation overlay.
    scale = 3 if len(nodes) > 50 else 2
    annotated = image.resize((image.width * scale, image.height * scale))
    draw = ImageDraw.Draw(annotated)
    font = ImageFont.truetype(FONT, 11 * scale)
    for node in sorted(nodes, key=lambda n: n['id'] in set(references + targets)):
        color = '#ffd43b' if node['id'] in references else '#22f28b' if node['id'] in targets else '#45c9ff'
        box = [v * scale for v in node['bbox']]
        draw.rectangle(box, outline=color, width=(3 if node['id'] in references + targets else 1) * scale)
        label = node['id'] + ' ' + DISPLAY.get(node['category'], node['category'])
        bounds = draw.textbbox((0, 0), label, font=font)
        tw, th = bounds[2] + 4 * scale, bounds[3] - bounds[1] + 4 * scale
        x = max(0, min(box[0], annotated.width - tw))
        y = max(0, box[1] - th)
        draw.rectangle((x, y, x + tw, y + th), fill='#101820')
        draw.text((x + 2 * scale, y - bounds[1] + 2 * scale), label, font=font, fill=color)
    return annotated


def render_review(image, overlay, row, path):
    width = 1000
    font = ImageFont.truetype(FONT, 23)
    small = ImageFont.truetype(FONT, 19)
    lines = textwrap.wrap(row['question'], width=68)
    header = 108 + 32 * len(lines)
    panel_height = round(image.height / image.width * width)
    canvas = Image.new('RGB', (width * 2, header + panel_height + 48), '#f4f6f8')
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 12), f"{row['sequence']:02d} | {row['image_id']} | {row['cohort_label']} | XML 全对象 {row['object_count']} 个", font=font, fill='#17212b')
    for i, line in enumerate(lines):
        draw.text((20, 46 + i * 32), line, font=font, fill='#17212b')
    draw.text((20, header - 34), '左：原图；右：全部 XML 框。黄色=标注参照物，绿色=标注答案，蓝色=其他对象。', font=small, fill='#283b4c')
    canvas.paste(image.resize((width, panel_height)), (0, header))
    canvas.paste(overlay.resize((width, panel_height)), (width, header))
    draw.text((20, header + panel_height + 9), '这是人工核验图，不是模型预测。对象 ID 按 XML 顺序生成，可能与历史检测图不同。', font=small, fill='#283b4c')
    canvas.save(path)


def build_html(rows):
    cards = []
    for row in rows:
        esc = html.escape
        flags = '；'.join(row['review_flags']) or '常规核对原图、对象框、参照物及答案。'
        sid = row['sample_id']
        cards.append(f'''<article class="case" data-id="{sid}" data-cohort="{row['cohort']}" data-flags="{esc(flags)}">
<h2>{row['sequence']:02d} · {row['image_id']} <small>{row['cohort_label']}</small></h2>
<p class="query">{esc(row['question'])}</p>
<p>{esc(row['group_label'])} · 全部对象 {row['object_count']} · 候选类别对象 {row['candidate_count_excluding_reference']} · {esc(row['distance_label'])} {row['top_k']} 个</p>
<p class="flags">核查提示：{esc(flags)}</p>
<a href="cases/{sid}/review.png" target="_blank"><img loading="lazy" src="cases/{sid}/review.png" alt="{row['image_id']} 原图与完整标注"></a>
<p><a href="cases/{sid}/original.jpg" target="_blank">原图</a> · <a href="cases/{sid}/gt_annotations.png" target="_blank">完整标注大图</a> · <a href="cases/{sid}/annotation.xml">XML</a> · <a href="cases/{sid}/source_task.json">原问题和答案 JSON</a> · <a href="cases/{sid}/review_metadata.json">复核信息</a></p>
<details><summary>标注参照物、答案与判定规则（仅供人工核对）</summary><pre>{esc(json.dumps({'reference':row['landmark'],'reference_XML_ids':row['reference_xml_ids'],'answer':row['answer'],'answer_XML_ids_in_answer_order':row['answer_xml_ids'],'selection_rule':row['selection_rule']},ensure_ascii=False,indent=2))}</pre></details>
<label>复核结论 <select class="decision"><option value="pending">待核查</option><option value="pass">通过</option><option value="needs_fix">需修正</option><option value="uncertain">存在歧义</option></select></label>
<textarea class="notes" placeholder="记录漏标、框错、参照物歧义、答案或排序问题；不要直接改源文件。"></textarea>
</article>''')
    template = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>32 题人工复核</title>
<style>body{font:16px/1.65 system-ui,sans-serif;background:#edf2f7;color:#17212b;margin:0}main,header{max-width:1500px;margin:auto;padding:20px}.case{background:white;margin:24px 0;padding:22px;border-radius:12px;border:1px solid #cbd5e1}h2{margin:0}.query{font-size:21px;font-weight:600}.flags{background:#fff8df;padding:8px}small{font-size:14px;color:#526879}img{width:100%;height:auto}a{color:#1263aa}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7fa;padding:15px}textarea{box-sizing:border-box;width:100%;min-height:70px;margin-top:12px}select,button,input{font:inherit;padding:7px;margin:5px}nav{position:sticky;top:0;background:#e7eef8;padding:10px;z-index:1}label{display:inline-block}</style>
<header><h1>32 题下游知识库实验：人工复核包</h1><p>26 个未做专项下游对照的样本 + 6 个已见诊断对照。全部 39 题曾参与历史端到端实验，这不是完全未见测试集。</p>
<p>全部图片和 XML 对象保留；23416 没有删船。本包没有模型预测、没有调用 LLM。黄色=标注参照物，绿色=标注答案，蓝色=其他对象。答案及参照物标签仅供人工复核，不应进入模型输入。</p>
<p>先检查所有相关对象是否标全、框是否准确，再检查问题能否唯一确定参照物、方向与距离口径、答案及并列处理。浏览器暂存依赖本机，完成后请下载复核记录 JSON。</p></header>
<nav><input id="search" placeholder="搜索图号、问题、核查提示"><select id="filter"><option value="all">全部 32 题</option><option value="pending">待核查</option><option value="new_focused">26 个未做专项对照</option><option value="seen_control">6 个已见对照</option></select><button id="export">下载复核记录 JSON</button><span id="progress"></span></nav><main>__CARDS__</main>
<script>
const KEY='dior-kb-test32-review-001-v1';let saved={};try{saved=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
const cases=[...document.querySelectorAll('.case')];
function records(){return cases.map(el=>({sample_id:el.dataset.id,decision:el.querySelector('.decision').value,notes:el.querySelector('.notes').value}))}
function update(){const q=document.getElementById('search').value.trim().toLowerCase(),f=document.getElementById('filter').value;for(const el of cases){el.hidden=!(el.textContent.toLowerCase().includes(q)&&(f==='all'||(f==='pending'?el.querySelector('.decision').value==='pending':el.dataset.cohort===f)))}document.getElementById('progress').textContent=`已处理 ${records().filter(x=>x.decision!=='pending').length}/32`}
function persist(){const data=Object.fromEntries(records().map(r=>[r.sample_id,r]));try{localStorage.setItem(KEY,JSON.stringify(data))}catch(e){}update()}
for(const el of cases){const r=saved[el.dataset.id];if(r){el.querySelector('.decision').value=r.decision||'pending';el.querySelector('.notes').value=r.notes||''}el.querySelector('.decision').addEventListener('change',persist);el.querySelector('.notes').addEventListener('input',persist)}
document.getElementById('search').addEventListener('input',update);document.getElementById('filter').addEventListener('change',update);
document.getElementById('export').onclick=()=>{const blob=new Blob([JSON.stringify({selection_version:'kb_test32_review_001-v1',exported_at:new Date().toISOString(),records:records()},null,2)],{type:'application/json;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='manual_review_results.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};update();
</script></html>'''
    (OUT / 'index.html').write_text(template.replace('__CARDS__', '\n'.join(cards)), encoding='utf-8')


def main():
    if (OUT / 'selection.json').exists():
        raise FileExistsError('Selection is already frozen; use a new output directory.')
    source_files = sorted(GOLD.glob('multiple_objects*/*.json'), key=lambda p: int(p.stem))
    assert len(source_files) == 39
    selected = [p for p in source_files if p.stem not in EXCLUDED]
    assert len(selected) == 32 and len([p for p in selected if p.stem not in PRIOR_FOCUSED]) == 26
    # Freeze membership BEFORE reading answer content or performing any geometric audit.
    save(OUT / 'selection.json', {
        'selection_version': 'kb_test32_review_001-v1', 'status': 'fixed_candidate_membership_pending_human_review',
        'created_at_utc': datetime.now(timezone.utc).isoformat(), 'source_split': 'test', 'pool_size': 39,
        'policy': 'All 26 cases outside prior focused downstream experiments; add six explicitly seen diagnostic controls. No selection by model outcomes or annotation-answer agreement.',
        'sample_ids': ['dior-' + p.stem + '-distance_top_k' for p in selected],
        'image_ids': [p.stem for p in selected], 'seen_control_image_ids': sorted(CONTROLS),
        'excluded_image_ids': sorted(EXCLUDED), 'all_cases_have_historical_end_to_end_exposure': True,
        'new_focused_case_count': 26, 'seen_control_count': 6,
        'inference_performed': False, 'source_files_modified': False,
        'gold_usage': 'Source annotation answers, landmark labels and rules are included ONLY in the offline human-review package, never in model messages.',
        'planned_input': 'Original-image complete XML objects, no object deletion; query-related candidate-to-reference V projection only after syntax and annotation review. This stage does not create inference requests.',
        'source_gold_sha256': {str(p): sha(p) for p in selected}})
    meta = {x['image_id']: x for x in json.loads((ROOT / 'dataset/DIOR_650/manifest.json').read_text())['samples']}
    audit_path = Path('/tmp/kb_test32_geometry_audit.json')
    audit = json.loads(audit_path.read_text(encoding='utf-8'))
    assert {r['image_id'] for r in audit['rows']} == {p.stem for p in selected}
    shutil.copy2(audit_path, OUT / 'geometry_audit.json')
    audit_rows = {r['image_id']: r for r in audit['rows']}
    rows = []
    all_sources = {}
    for seq, p in enumerate(selected, 1):
        data = json.loads(p.read_text(encoding='utf-8'))
        image_id = p.stem
        sample_id = 'dior-' + image_id + '-distance_top_k'
        case = OUT / 'cases' / sample_id
        case.mkdir(parents=True)
        image_path = Path(data['sources']['original_image'])
        xml_path = Path(data['sources']['annotation'])
        nodes, xml_size = xml_nodes(xml_path)
        image = Image.open(image_path).convert('RGB')
        references = match(nodes, data['landmark'])
        answers = [match(nodes, obj) for obj in data['answer']['objects']]
        flags = []
        if len(nodes) >= 15: flags.append(f'密集标注：{len(nodes)} 个对象，注意漏标和遮挡')
        if '并列' in data['question']: flags.append('问题含显式并列条件，当前投影器需核查语法支持')
        if image_id in {'13993', '19031'}: flags.append('无方位限制：标注采用中心到中心距离；当前投影器需核查语法支持')
        if image_id in {'16269', '18404'}: flags.append('当前投影器的高速公路原始 XML 类别映射未覆盖，正式运行前需适配')
        if image_id == '19665': flags.append('151 对象、148 辆候选车；第 3/4 名距离仅差约 0.0263 像素，需重点检查标注精度')
        if image_id == '23416': flags.append('完整 19 个 XML 对象，未删除顶部船；旧检测图节点数和 ID 不同')
        if image_id in CONTROLS: flags.append('已见诊断用例，后续效果应与 26 题分开报告')
        if len(references) != 1 or any(len(ids) != 1 for ids in answers): flags.append('标注参照物或答案与 XML 无法唯一精确对应')
        actual_size = {'width': image.width, 'height': image.height}
        if xml_size != actual_size or data['image_size'] != actual_size: flags.append('XML、任务 JSON 或实际图像尺寸不一致')
        candidates = [n for n in nodes if n['category'] == data['selection_rule']['candidate_category'] and n['id'] not in references]
        row = {'sequence': seq, 'sample_id': sample_id, 'image_id': image_id,
               'cohort': 'seen_control' if image_id in CONTROLS else 'new_focused',
               'cohort_label': '已见诊断对照' if image_id in CONTROLS else '未做专项下游对照',
               'historical_end_to_end_exposure': True, 'group': p.parent.name,
               'group_label': '多类别' if p.parent.name == 'multiple_objects_multiple_classes' else '同类别',
               'question': data['question'], 'object_count': len(nodes), 'candidate_count_excluding_reference': len(candidates),
               'distance': meta[image_id]['distance'], 'distance_label': '最近' if meta[image_id]['distance'] == 'nearest' else '最远',
               'top_k': data['selection_rule']['top_k'], 'directional': meta[image_id]['directional'],
               'landmark': data['landmark'], 'reference_xml_ids': references,
               'answer': data['answer'], 'answer_xml_ids': [ids[0] if len(ids) == 1 else ids for ids in answers],
               'selection_rule': data['selection_rule'], 'actual_image_size': actual_size, 'xml_size': xml_size,
               'review_flags': flags, 'source_gold': str(p), 'source_image': str(image_path), 'source_xml': str(xml_path),
               'offline_geometry_audit': audit_rows[image_id],
               'source_sha256': {'gold': sha(p), 'image': sha(image_path), 'xml': sha(xml_path)},
               'all_xml_objects_preserved': True, 'image_pixels_modified': False, 'model_prediction': None,
               'manual_review_status': 'pending', 'review_image': f'cases/{sample_id}/review.png'}
        for path in [p, image_path, xml_path]: all_sources[str(path)] = sha(path)
        shutil.copy2(p, case / 'source_task.json')
        shutil.copy2(xml_path, case / 'annotation.xml')
        shutil.copy2(image_path, case / 'original.jpg')
        save(case / 'all_xml_objects.json', nodes)
        save(case / 'review_metadata.json', row)
        overlay = annotate(image, nodes, references, [n for ids in answers for n in ids])
        overlay.save(case / 'gt_annotations.png')
        render_review(image, overlay, row, case / 'review.png')
        rows.append(row)
    (OUT / 'cases.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n' for r in rows), encoding='utf-8')
    save(OUT / 'source_integrity.json', {'all_sources_unchanged': all(sha(p) == h for p, h in all_sources.items()), 'source_sha256': all_sources})
    stats = {'case_count': len(rows), 'cohort_counts': dict(Counter(r['cohort'] for r in rows)),
             'group_counts': dict(Counter(r['group_label'] for r in rows)), 'distance_counts': dict(Counter(r['distance_label'] for r in rows)),
             'top_k_counts': dict(Counter(r['top_k'] for r in rows)), 'directional_counts': dict(Counter(str(r['directional']) for r in rows)),
             'object_count_range': [min(r['object_count'] for r in rows), max(r['object_count'] for r in rows)],
             'all_xml_objects_total': sum(r['object_count'] for r in rows), 'model_calls': 0,
             'existing_projector_supported_count': audit['projector_supported_count'],
             'existing_projector_unsupported_image_ids': [r['image_id'] for r in audit['rows'] if not r['projector_supported']],
             'offline_oracle_order_matches_gold_count': audit['oracle_order_matches_gold_count']}
    save(OUT / 'statistics.json', stats)
    headers = ['序号', '图号', '样本分组', '历史使用', '问题', 'XML对象数', '候选类别对象数_排除参照', '参照物XML_ID', '答案XML_ID_按标注顺序', '正确答案框', '距离口径', '核查提示', '原图检查', 'XML完整性检查', '问题与参照物检查', '答案与排序检查', '复核结论', '备注', '原图', '完整标注图', '原始JSON', '原始XML']
    with (OUT / 'review_checklist.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f); writer.writerow(headers)
        for r in rows:
            sid = r['sample_id']
            writer.writerow([r['sequence'], r['image_id'], r['group_label'], r['cohort_label'], r['question'], r['object_count'], r['candidate_count_excluding_reference'], ','.join(r['reference_xml_ids']), json.dumps(r['answer_xml_ids'], ensure_ascii=False), json.dumps(r['answer']['objects'], ensure_ascii=False), r['selection_rule']['distance_metric'], '；'.join(r['review_flags']), '', '', '', '', '待核查', '', f'cases/{sid}/original.jpg', f'cases/{sid}/gt_annotations.png', f'cases/{sid}/source_task.json', f'cases/{sid}/annotation.xml'])
    build_html(rows)
    for offset in range(0, 32, 8):
        sheet = Image.new('RGB', (1440, 4 * 860 + 60), '#eff3f7')
        draw = ImageDraw.Draw(sheet);font = ImageFont.truetype(FONT, 20)
        draw.text((16, 12), f'32题人工复核 {offset + 1}–{offset + 8}：黄=参照，绿=标注答案，蓝=其他 XML 对象', font=font, fill='#17212b')
        for j, r in enumerate(rows[offset:offset + 8]):
            x, y = (j % 2) * 720, 60 + (j // 2) * 860
            im = Image.open(OUT / 'cases' / r['sample_id'] / 'gt_annotations.png').convert('RGB')
            im.thumbnail((700, 700))
            sheet.paste(im, (x + 10, y))
            caption = f"{r['sequence']:02d} | {r['image_id']} | {r['cohort_label']} | {r['object_count']} 个对象"
            draw.text((x + 10, y + 706), caption, font=font, fill='#17212b')
            for k, line in enumerate(textwrap.wrap(r['question'], width=31)):
                draw.text((x + 10, y + 736 + k * 28), line, font=font, fill='#17212b')
        sheet.save(OUT / f'overview_{offset // 8 + 1:02d}.jpg', quality=94)
    table = '\n'.join(f"| {r['sequence']} | [{r['image_id']}]({r['review_image']}) | {r['cohort_label']} | {r['object_count']} | {r['question']} |" for r in rows)
    readme = f'''# 32 题下游知识库实验：人工复核包

当前阶段仅选题并制作人工核验材料，未运行 LLM，未修改知识库、投影器、原图、XML 或任务 JSON。

入口：[图文复核页面](index.html)、[可填写的 CSV 清单](review_checklist.csv)。总览：[1–8](overview_01.jpg)、[9–16](overview_02.jpg)、[17–24](overview_03.jpg)、[25–32](overview_04.jpg)。页面支持搜索、复核标记和导出 JSON；浏览器本地暂存需下载后保存，CSV 初始结论全部为待核查。

## 选择依据与历史使用

来源为 `gold_category/test` 两个多目标组中全部 39 道有正确标注的题，每题一张不同图片。保留全部 26 道未参加既往专项下游实验的题，再加 6 个已见诊断对照：13993、15114、19503、20702、21994、23416。排除 12995、15776、16924、17147、18001、18609、19996；这些均已参加专项实验，本次不重复简单对照。

全部 39 题曾参与历史 dior39 端到端评估。因此“未做专项下游对照”不等于完全未见。后续报告应分开统计 26 题与 6 个已见对照，并报告全部 32 题；不能将这批样本描述为严格未见测试集。

样本成员在读取答案进行几何自检之前固定，未依据模型正确性、答案匹配结果或投影器是否支持来删题。来源与 ID 清单在 [selection.json](selection.json)，统计在 [statistics.json](statistics.json)。复核后如需替换问题或修正标注，应另存版本并保留变更原因。

## 输入与复核口径

每题保留原始图片字节、完整 XML 的全部对象、原始问题与答案 JSON。23416 使用完整 19 个 XML 对象，没有删除顶部船。19665 保留全部 151 个对象。人工复核图黄色为标注参照物、绿色为标注答案、蓝色为其他对象；这是标注辅助图，不是模型预测。ID 按 XML 顺序生成，可能与旧检测图不同。

`source_task.json`、答案框、参照物标签和 selection_rule 仅用于人工复核与后续离线评分，不应作为 TEXT 的场景标签或提示输入模型。后续输入应从完整 XML 构建 E/V；采用精简 V 时保留全部 E 和全部目标类别候选到参照物的所需关系，不按答案、方位或 top-k 预筛候选。本阶段没有生成推理请求。

逐题检查：原图是否正确且清晰；相关对象是否漏标/错标/框错；问题是否唯一指定参照物；方向是否遵守中心相对参照框边界的定义；距离采用该题规定的口径；答案数量、排序和并列规则是否明确。13993、19031 的无方位题规定中心到中心距离，不能套用有方位题的中心到框距离。16177 含显式并列条件。当前投影器的语法覆盖需独立核查，不能把不支持语法混算成 LLM 推理错误。

每题 `cases/<sample_id>/` 包含 `original.jpg`、`annotation.xml`、`source_task.json`、`all_xml_objects.json`、`review_metadata.json`、`gt_annotations.png`、`review.png`。人工复核阶段不修改这些来源快照。

## 32 道问题

| 序号 | 图号与标注图 | 历史使用 | 全部对象数 | 原始问题 |
|---|---|---|---:|---|
{table}
'''
    (OUT / 'README.md').write_text(readme, encoding='utf-8')
    with (OUT / 'README.md').open('a', encoding='utf-8') as f:
        f.write('\n## 离线自检与正式运行前待办\n\n32 题的参照物和答案框均精确存在原 XML；逐题依 selection_rule 计算的目标集合、顺序均与 gold 匹配。这是标注一致性检查，不是 LLM 实验结果，也不替代人工确认漏标或图像语义。详见 [geometry_audit.json](geometry_audit.json)。\n\n现有精简 V 解析器支持 27/32 题。13993、19031 的参照前缀，16177 的括号并列条款，以及 16269、18404 的高速公路 XML 类别映射需要适配后才能正式运行；本次未修改这些实现。保留全部 32 题，不把输入适配失败当作 LLM 错误。19665 的第 3/4 名距离差仅约 0.0263 像素，应重点人工核查。\n')
    save(OUT / 'manifest.json', {'package_version': 'kb_test32_review_001-v1', 'selection_sha256': sha(OUT / 'selection.json'),
         'case_count': 32, 'knowledge_base_version': 'v0.1.0', 'knowledge_base_changed': False,
         'inference_performed': False, 'human_review_status': 'pending', 'statistics': stats,
         'artifact_sha256': {str(p.relative_to(OUT)): sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name != 'manifest.json'}})
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
