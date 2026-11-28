"""Replace user-rejected 18404 with reviewed 18001; preserve prior package."""
import copy
import csv
import hashlib
import importlib.util
import json
import shutil
import sys
import textwrap
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True

OUT = Path(__file__).resolve().parent
PRIOR = OUT.parent / 'kb_test32_review_001'
ROOT = OUT.parents[2]
VERSION = 'kb_test32_review_002-v1'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def main():
    if (OUT / 'selection.json').exists():
        raise FileExistsError('New selection already exists; do not overwrite.')
    old_hashes = {str(p.relative_to(PRIOR)): sha(p) for p in PRIOR.rglob('*') if p.is_file()}
    spec = importlib.util.spec_from_file_location('prior_review_renderer', PRIOR / 'build_review.py')
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)
    renderer.OUT = OUT
    old_rows = [json.loads(line) for line in (PRIOR / 'cases.jsonl').read_text().splitlines() if line.strip()]
    old_by_id = {r['image_id']: r for r in old_rows}
    assert '18404' in old_by_id and '18001' not in old_by_id
    image_ids = sorted((set(old_by_id) - {'18404'}) | {'18001'}, key=int)
    assert len(image_ids) == 32
    control_ids = sorted({r['image_id'] for r in old_rows if r['cohort'] == 'seen_control'} | {'18001'}, key=int)
    excluded = sorted((set(read(PRIOR / 'selection.json')['excluded_image_ids']) - {'18001'}) | {'18404'}, key=int)
    selection = copy.deepcopy(read(PRIOR / 'selection.json'))
    selection.update(selection_version=VERSION, created_at_utc=datetime.now(timezone.utc).isoformat(),
                     supersedes={'selection':str(PRIOR / 'selection.json'), 'sha256':sha(PRIOR / 'selection.json')},
                     policy='User rejected 18404 for an unsuitable spatial question involving a reference area containing a vehicle. Replace only that case with 18001, selected for matching nearest/top-1/multiple-class/directional strata and clear original annotations; not selected by model accuracy.',
                     sample_ids=['dior-' + i + '-distance_top_k' for i in image_ids], image_ids=image_ids,
                     seen_control_image_ids=control_ids, excluded_image_ids=excluded,
                     new_focused_case_count=25, seen_control_count=7)
    selection['source_gold_sha256'] = {k:v for k,v in selection['source_gold_sha256'].items() if Path(k).stem != '18404'}
    gold_path = renderer.GOLD / 'multiple_objects_multiple_classes/18001.json'
    selection['source_gold_sha256'][str(gold_path)] = sha(gold_path)
    save(OUT / 'selection.json', selection)
    audit_file = OUT / 'replacement_18001_audit.json'
    if not audit_file.exists():
        shutil.copy2('/tmp/kb_test32_replacement_18001_audit.json', audit_file)
    replacement_audit = read(audit_file)
    assert replacement_audit['image_id'] == '18001' and replacement_audit['oracle_order_matches_gold'] and replacement_audit['projector_supported']
    data = read(gold_path)
    image_path = Path(data['sources']['original_image'])
    xml_path = Path(data['sources']['annotation'])
    nodes, xml_size = renderer.xml_nodes(xml_path)
    reference_ids = renderer.match(nodes, data['landmark'])
    answer_ids = [renderer.match(nodes, a) for a in data['answer']['objects']]
    assert len(reference_ids) == 1 and all(len(a) == 1 for a in answer_ids)
    image = Image.open(image_path).convert('RGB')
    actual_size = {'width':image.width, 'height':image.height}
    assert actual_size == data['image_size'] == xml_size
    sample_id = 'dior-18001-distance_top_k'
    flags = ['替换 18404 补入，待人工复核；原图与全部 XML 对象保留',
             '已见诊断用例（exp5 及前八题 GT 对照），后续效果与 25 题分开报告']
    new_row = {'sequence':image_ids.index('18001') + 1, 'sample_id':sample_id, 'image_id':'18001',
               'cohort':'seen_control', 'cohort_label':'已见诊断对照', 'historical_end_to_end_exposure':True,
               'group':'multiple_objects_multiple_classes', 'group_label':'多类别',
               'question':data['question'], 'object_count':len(nodes),
               'candidate_count_excluding_reference':sum(n['category'] == data['selection_rule']['candidate_category'] and n['id'] not in reference_ids for n in nodes),
               'distance':'nearest', 'distance_label':'最近', 'top_k':1, 'directional':True,
               'landmark':data['landmark'], 'reference_xml_ids':reference_ids, 'answer':data['answer'],
               'answer_xml_ids':[ids[0] for ids in answer_ids], 'selection_rule':data['selection_rule'],
               'actual_image_size':actual_size, 'xml_size':xml_size, 'review_flags':flags,
               'source_gold':str(gold_path), 'source_image':str(image_path), 'source_xml':str(xml_path),
               'offline_geometry_audit':replacement_audit,
               'source_sha256':{'gold':sha(gold_path), 'image':sha(image_path), 'xml':sha(xml_path)},
               'all_xml_objects_preserved':True, 'image_pixels_modified':False, 'model_prediction':None,
               'manual_review_status':'pending', 'review_image':f'cases/{sample_id}/review.png'}
    rows = []
    for seq, image_id in enumerate(image_ids, 1):
        if image_id == '18001':
            row = new_row
            case = OUT / 'cases' / sample_id
            case.mkdir(parents=True)
            shutil.copy2(gold_path, case / 'source_task.json')
            shutil.copy2(xml_path, case / 'annotation.xml')
            shutil.copy2(image_path, case / 'original.jpg')
            save(case / 'all_xml_objects.json', nodes)
            save(case / 'review_metadata.json', row)
            overlay = renderer.annotate(image, nodes, reference_ids, row['answer_xml_ids'])
            overlay.save(case / 'gt_annotations.png')
            renderer.render_review(image, overlay, row, case / 'review.png')
        else:
            row = read(PRIOR / 'cases' / old_by_id[image_id]['sample_id'] / 'review_metadata.json')
            row['review_flags'] = [flag.replace('与 26 题分开报告', '与 25 题分开报告') for flag in row['review_flags']]
            assert row['sequence'] == seq, 'Preserved case numbering must remain unchanged.'
            shutil.copytree(PRIOR / 'cases' / row['sample_id'], OUT / 'cases' / row['sample_id'])
            save(OUT / 'cases' / row['sample_id'] / 'review_metadata.json', row)
        rows.append(row)
    (OUT / 'cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n' for r in rows),encoding='utf-8')
    source_hashes = {str(path):sha(path) for r in rows for path in [Path(r[k]) for k in ['source_gold','source_image','source_xml']]}
    save(OUT / 'source_integrity.json', {'all_sources_unchanged':all(sha(k)==v for k,v in source_hashes.items()),'source_sha256':source_hashes})
    old_audit = read(PRIOR / 'geometry_audit.json')
    old_audit['rows'] = sorted([r for r in old_audit['rows'] if r['image_id'] != '18404'] + [replacement_audit],key=lambda r:int(r['image_id']))
    old_audit['selection_excluded_image_ids'] = excluded
    old_audit['projector_supported_count'] = sum(r['projector_supported'] for r in old_audit['rows'])
    save(OUT / 'geometry_audit.json',old_audit)
    stats = {'case_count':32,'cohort_counts':dict(Counter(r['cohort'] for r in rows)),
             'group_counts':dict(Counter(r['group_label'] for r in rows)),
             'distance_counts':dict(Counter(r['distance_label'] for r in rows)),
             'top_k_counts':dict(Counter(r['top_k'] for r in rows)),
             'directional_counts':dict(Counter(str(r['directional']) for r in rows)),
             'object_count_range':[min(r['object_count'] for r in rows),max(r['object_count'] for r in rows)],
             'all_xml_objects_total':sum(r['object_count'] for r in rows),'model_calls':0,
             'existing_projector_supported_count':old_audit['projector_supported_count'],
             'existing_projector_unsupported_image_ids':[r['image_id'] for r in old_audit['rows'] if not r['projector_supported']],
             'offline_oracle_order_matches_gold_count':sum(r['oracle_order_matches_gold'] for r in old_audit['rows'])}
    save(OUT / 'statistics.json',stats)
    with (PRIOR / 'review_checklist.csv').open(encoding='utf-8-sig',newline='') as f:
        reader = csv.DictReader(f); headers = reader.fieldnames; previous_csv = {r['图号']:r for r in reader}
    with (OUT / 'review_checklist.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=headers);writer.writeheader()
        for r in rows:
            if r['image_id'] != '18001':
                retained = previous_csv[r['image_id']]
                retained['核查提示'] = retained['核查提示'].replace('与 26 题分开报告', '与 25 题分开报告')
                writer.writerow(retained)
                continue
            sid=r['sample_id']
            values=[r['sequence'],r['image_id'],r['group_label'],r['cohort_label'],r['question'],r['object_count'],r['candidate_count_excluding_reference'],','.join(r['reference_xml_ids']),json.dumps(r['answer_xml_ids'],ensure_ascii=False),json.dumps(r['answer']['objects'],ensure_ascii=False),r['selection_rule']['distance_metric'],'；'.join(r['review_flags']),'','','','','待核查','',f'cases/{sid}/original.jpg',f'cases/{sid}/gt_annotations.png',f'cases/{sid}/source_task.json',f'cases/{sid}/annotation.xml']
            writer.writerow(dict(zip(headers,values)))
    renderer.build_html(rows)
    page = (OUT / 'index.html').read_text(encoding='utf-8')
    page = page.replace('26 个未做专项下游对照的样本 + 6 个已见诊断对照','25 个未做专项下游对照的样本 + 7 个已见诊断对照')
    page = page.replace('26 个未做专项对照','25 个未做专项对照').replace('6 个已见对照','7 个已见对照')
    page = page.replace('与 26 题分开报告','与 25 题分开报告')
    page = page.replace('dior-kb-test32-review-001-v1','dior-kb-test32-review-002-v1').replace('kb_test32_review_001-v1',VERSION)
    page = page.replace('<h1>32 题下游知识库实验：人工复核包</h1>','<h1>32 题下游知识库实验：人工复核包 v002</h1><p>本版移出 18404，补入 18001；其余 31 题保留。18001 待人工复核。</p>')
    (OUT / 'index.html').write_text(page,encoding='utf-8')
    for offset in range(0,32,8):
        sheet=Image.new('RGB',(1440,4*860+60),'#eff3f7');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype(renderer.FONT,20)
        draw.text((16,12),f'32题人工复核 v002 {offset+1}–{offset+8}：黄=参照，绿=标注答案，蓝=其他 XML 对象',font=font,fill='#17212b')
        for j,r in enumerate(rows[offset:offset+8]):
            x,y=(j%2)*720,60+(j//2)*860
            im=Image.open(OUT/'cases'/r['sample_id']/'gt_annotations.png').convert('RGB');im.thumbnail((700,700));sheet.paste(im,(x+10,y))
            draw.text((x+10,y+706),f"{r['sequence']:02d} | {r['image_id']} | {r['cohort_label']} | {r['object_count']} 个对象",font=font,fill='#17212b')
            for k,line in enumerate(textwrap.wrap(r['question'],width=31)):draw.text((x+10,y+736+k*28),line,font=font,fill='#17212b')
        sheet.save(OUT/f'overview_{offset//8+1:02d}.jpg',quality=94)
    save(OUT/'change_log.json',{'previous_package':str(PRIOR),'current_package':str(OUT),'removed':{'image_id':'18404','reason':'用户人工复核：最下方服务区内部有车，用整个服务区框外的上方提问不自然，不适合本轮知识库效果对照。','classification':'question_design_unsuitable','source_deleted':False},'added':{'image_id':'18001','question':new_row['question'],'selection_basis':'Matches removed case strata: multiple classes, nearest, top-1, directional; reference clear and no target contained inside reference. Not selected by historical model outcome.','historical_seen_control':True,'manual_review_status':'pending'},'retained_case_count':31,'other_flagged_cases_automatically_removed':False,'case_count':32,'inference_performed':False})
    table='\n'.join(f"| {r['sequence']} | [{r['image_id']}]({r['review_image']}) | {r['cohort_label']} | {r['object_count']} | {r['question']} |" for r in rows)
    readme=f'''# 32 题人工复核包 v002

本版按用户要求移出 **18404**，补入 **18001**；总数仍为 32，其他 31 题的原图、标注、问题与答案保持原样，批次分组说明同步更新。旧版 [kb_test32_review_001](../kb_test32_review_001/README.md) 完整保留，正式选择请以本版 [selection.json](selection.json) 为准。

入口：[图文复核页面](index.html)、[CSV 复核表](review_checklist.csv)、[变更记录](change_log.json)。总览：[1–8](overview_01.jpg)、[9–16](overview_02.jpg)、[17–24](overview_03.jpg)、[25–32](overview_04.jpg)。

## 本次替换

- 移出 18404：最下方服务区内部有车，但原问题按整个服务区框外的“上方”选车，问法不自然。移出原因是题目设计适用性，不认定为已经证实的车辆漏标。
- 补入 18001：**找到最上方那个篮球场下方最近的一块网球场。** 原图 6 对象（4 网球场、2 篮球场）全部保留；参照篮球场中心 y=295，另一处 y=492，极值明显。合格候选到参照框距离为 115.6244 和 197.6765 像素，排序差距约 82.0521 像素。标注答案为 o004。以上答案/参照数据仅供人工检查和离线评分，不能输入模型作答案提示。
- 18001 已参与历史 exp5 及八题对照，归为已见诊断对照，待人工复核。本次选择依据题型分层匹配与标注可检查性，没有按模型答题结果选样。
- 其他已指出问题的样本保持原样，本次只替换 18404，不自动修订问题或标注。原 CSV 中其余 31 题的人工填写字段逐项保留；浏览器页面的本地暂存与页面地址相关，应下载导出记录保存。

## 分布与口径

25 题未做专项下游对照，7 个已见诊断对照；全部样本仍曾参加历史端到端实验，不是严格未见测试集。最近/最远各 16；top-k=1/2/3 为 15/8/9；多类别/同类别为 22/10；带方位/不限方位为 30/2。全部 420 个 XML 对象保留，23416 仍完整保留顶部船只。原图片字节、XML、任务 JSON 均未修改。

图中黄色是标注参照物、绿色是标注答案、蓝色是其他 XML 对象；均为人工复核材料，不是模型预测。本阶段未运行 LLM，也未修改知识库或推理实现。

当前精简 V 解析器支持 28/32；13993、16177、16269、19031 仍需语法/类别适配。后续人工复核仍需检查其他已指出的标注与题意问题，不能把离线计算匹配 gold 当作图像语义全部正确。

## 32 道问题

| 序号 | 图号与对照图 | 历史使用 | 全部对象数 | 原始问题 |
|---|---|---|---:|---|
{table}
'''
    (OUT/'README.md').write_text(readme,encoding='utf-8')
    after_hashes={str(p.relative_to(PRIOR)):sha(p) for p in PRIOR.rglob('*') if p.is_file()}
    assert after_hashes==old_hashes,'Prior package was modified.'
    save(OUT/'prior_package_integrity.json',{'prior_package':str(PRIOR),'before_after_identical':True,'file_count':len(old_hashes),'sha256':old_hashes})
    save(OUT/'manifest.json',{'package_version':VERSION,'selection_sha256':sha(OUT/'selection.json'),'supersedes':str(PRIOR),
         'case_count':32,'knowledge_base_version':'v0.1.0','knowledge_base_changed':False,'inference_performed':False,
         'human_review_status':'pending','statistics':stats,'artifact_sha256':{str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}})
    print(json.dumps(stats,ensure_ascii=False))


if __name__=='__main__':
    main()
