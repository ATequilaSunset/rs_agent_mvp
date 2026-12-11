"""Apply the user's two reference clarifications in this existing review folder."""
import copy
import csv
import hashlib
import importlib.util
import json
import re
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
EDITS = {
    '15231': ('找到最上方那个网球场右下方最近的两辆车。', '找到最上方那个网球场（以左边为先）右下方最近的两辆车。'),
    '15567': ('找到最上方那块棒球场右侧最远的一块棒球场。', '找到最上方那块棒球场（以左边为先）右侧最远的一块棒球场。'),
}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def main():
    if (OUT / 'question_clarifications.json').exists():
        raise FileExistsError('These clarifications are already recorded; do not apply twice.')
    renderer = module(OUT.parent / 'kb_test32_review_001/build_review.py', 'readonly_review_renderer')
    projector = module(ROOT / 'scripts/query_star_graph.py', 'readonly_query_projector')
    before = {str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file()}
    selection = read(OUT / 'selection.json')
    audit = read(OUT / 'geometry_audit.json')
    audit_by_id = {r['image_id']:r for r in audit['rows']}
    rows = [json.loads(line) for line in (OUT / 'cases.jsonl').read_text().splitlines() if line.strip()]
    records = []
    for row in rows:
        image_id = row['image_id']
        if image_id not in EDITS:
            continue
        original, current = EDITS[image_id]
        case = OUT / 'cases' / row['sample_id']
        task = read(case / 'source_task.json')
        meta = read(case / 'review_metadata.json')
        assert row['question'] == meta['question'] == task['question'] == original
        source = read(Path(row['source_gold']))
        assert source == task, 'Source snapshot has unexpected edits; preserve them before continuing.'
        nodes = read(case / 'all_xml_objects.json')
        references = [n for n in nodes if n['category'] == task['landmark']['category']]
        references.sort(key=lambda n: ((n['bbox'][1]+n['bbox'][3])/2,(n['bbox'][0]+n['bbox'][2])/2))
        pair = references[:2]
        assert pair[0]['id'] == 'o001'
        assert (pair[0]['bbox'][0]+pair[0]['bbox'][2]) < (pair[1]['bbox'][0]+pair[1]['bbox'][2])
        revision = {'image_id':image_id,'original_question':original,'question':current,
            'reason':'用户人工复核：最上方两个场地位置接近，明确以左边为先。',
            'reference_xml_id_unchanged':'o001','answer_unchanged':True,'annotation_unchanged':True,
            'original_source_gold':row['source_gold'],'original_source_gold_sha256':sha(Path(row['source_gold'])),
            'scope':'Only the local reviewed task question is edited; canonical source JSON, XML and image remain unchanged.'}
        if image_id == '15231':
            revision['assessment_correction'] = '按用户意见归为轻微的参照物表述问题；撤回此前严重实例合并的确定性判断，不拆框、不改数量或答案。'
        task['question'] = current
        assert {k:v for k,v in task.items() if k!='question'} == {k:v for k,v in source.items() if k!='question'}
        save(case / 'source_task.json', task)
        revision['reviewed_local_task_sha256'] = sha(case / 'source_task.json')
        source_nodes = [{'id':n['id'],'category':renderer.DISPLAY.get(n['category'],n['category']),'bbox':n['bbox']} for n in nodes]
        audit_row = copy.deepcopy(audit_by_id[image_id])
        audit_row['original_query'] = original
        audit_row['query'] = current
        audit_row['question_clarification'] = '以左边为先；保留既有 o001 参照与原答案，几何计算不变。'
        audit_row['previous_projector_supported'] = audit_row['projector_supported']
        try:
            roles = projector.resolve_roles(current, source_nodes)
            audit_row['projector_supported'] = True
            audit_row['projector_reference_id'] = roles['reference_id']
        except projector.UnsupportedQuery as exc:
            audit_row['projector_supported'] = False
            audit_row['projector_error'] = str(exc)
            audit_row['historical_projector_reference_id'] = audit_row.pop('projector_reference_id',None)
            audit_row['historical_projector_candidate_count'] = audit_row.pop('projector_candidate_count',None)
            audit_row['historical_projector_reference_matches_gold'] = audit_row.pop('projector_reference_matches_gold',None)
            audit_row['issues'] = sorted(set(audit_row.get('issues',[])) | {'current_query_projector_unsupported','parenthesized_left_priority_requires_adapter'})
        audit_by_id[image_id] = audit_row
        meta['question'] = current
        meta['question_revision'] = revision
        meta['offline_geometry_audit'] = audit_row
        meta['review_issue_classification'] = {'type':'reference_description_near_tie','severity':'minor',
             'adjudication':'用户明确归类为参照场地接近，补充左侧优先；保留原标注与答案。',
             'question_clarification_applied':True,'full_case_approval':False}
        flag = '参照物接近：已按用户意见补充“以左边为先”，保留原标注与答案。'
        meta['review_flags'] = [f for f in meta['review_flags'] if '严重实例合并' not in f]
        meta['review_flags'].append(flag)
        meta['review_flags'].append('括号内左侧优先条款需适配当前精简 V 解析器；本轮未运行模型。')
        meta['reviewed_local_task_sha256'] = revision['reviewed_local_task_sha256']
        save(case / 'review_metadata.json',meta)
        row.clear();row.update(meta)
        image=Image.open(case/'original.jpg').convert('RGB')
        overlay=Image.open(case/'gt_annotations.png').convert('RGB')
        renderer.render_review(image,overlay,row,case/'review.png')
        records.append(revision)
    (OUT/'cases.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n' for row in rows),encoding='utf-8')
    audit['rows']=[audit_by_id[r['image_id']] for r in audit['rows']]
    audit['projector_supported_count']=sum(r['projector_supported'] for r in audit['rows'])
    audit['question_clarification_note']='两题只修订参照表述，原参照、对象框、答案及离线几何排序保留；括号语法支持已重新检查。'
    save(OUT/'geometry_audit.json',audit)
    with (OUT/'review_checklist.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);headers=reader.fieldnames;csvrows=list(reader)
    for row in csvrows:
        if row['图号'] not in EDITS:continue
        row['问题']=EDITS[row['图号']][1]
        row['核查提示']+='；参照物接近，已补充“以左边为先”；括号语法待精简 V 适配。'
        row['问题与参照物检查']='已按用户意见补充左侧优先'
        note='用户复核：轻微参照表述问题；保留标注与答案，已补充“以左边为先”。'
        row['备注']=row['备注']+'；'+note if row['备注'] else note
    with (OUT/'review_checklist.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=headers);writer.writeheader();writer.writerows(csvrows)
    page_path=OUT/'index.html';page=page_path.read_text()
    readme_path=OUT/'README.md';readme=readme_path.read_text()
    for original,current in EDITS.values():
        page=page.replace(original,current)
        readme=readme.replace(original,current)
    page=page.replace('本包没有模型预测、没有调用 LLM。','本包没有模型预测、没有调用 LLM。15231、15567 已按人工复核补充“以左边为先”；各题 source_task.json 为当前复核题目，原始问题和修订记录见 question_clarifications.json。')
    for row in rows:
        if row['image_id'] not in EDITS:continue
        pattern=re.compile(r'(<article class="case" data-id="'+re.escape(row['sample_id'])+r'".*?)(</article>)',re.S)
        def update_card(match):
            card=re.sub(r'<p class="flags">.*?</p>',lambda _: '<p class="flags">核查提示：'+ '；'.join(row['review_flags'])+'</p>',match.group(1),flags=re.S)
            return card+match.group(2)
        page=pattern.sub(update_card,page)
    page=page.replace("selection_version:'kb_test32_review_002-v1',exported_at:","selection_version:'kb_test32_review_002-v1',question_revision:1,exported_at:")
    page_path.write_text(page,encoding='utf-8')
    readme=readme.replace('其他 31 题的原图、标注、问题与答案保持原样，批次分组说明同步更新。','其余样本的原图、标注与答案保留；15231、15567 的问题已按后续人工复核补充左侧优先，批次分组说明同步更新。')
    readme=readme.replace('其他已指出问题的样本保持原样，本次只替换 18404，不自动修订问题或标注。','成员调整仅替换 18404；后续按用户意见修订 15231、15567 的参照表述，保留标注与答案。')
    readme=readme.replace('原 CSV 中其余 31 题的人工填写字段逐项保留；','替换时保留原 CSV 人工填写字段；后续按用户意见更新了两题的参照检查与备注；')
    readme=readme.replace('原图片字节、XML、任务 JSON 均未修改。','原图片字节、XML 与外部源任务 JSON 均未修改；当前目录内两题 source_task.json 的 question 已修订，其他字段未改。原问题及来源哈希见 question_clarifications.json。')
    readme=readme.replace('当前精简 V 解析器支持 28/32；13993、16177、16269、19031 仍需语法/类别适配。','当前精简 V 解析器支持 26/32；13993、15231、15567、16177、16269、19031 仍需语法/类别适配。15231、15567 新增的括号内左侧优先条款尚未适配。')
    readme+='\n## 参照表述修订\n\n按用户人工复核，15231、15567 归为轻微的参照物接近问题，均补充“以左边为先”。15231 不再归为已确认的严重实例合并问题，不拆框、不改答案。仅当前文件夹内的复核题目修改，未修改外部数据源。清单、逐题对照图和第一张总览已同步更新，详见 [question_clarifications.json](question_clarifications.json)。\n'
    readme_path.write_text(readme,encoding='utf-8')
    sheet=Image.new('RGB',(1440,4*860+60),'#eff3f7');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype(renderer.FONT,20)
    draw.text((16,12),'32题人工复核 v002 1–8：黄=参照，绿=标注答案，蓝=其他 XML 对象',font=font,fill='#17212b')
    for j,row in enumerate(rows[:8]):
        x,y=(j%2)*720,60+(j//2)*860
        im=Image.open(OUT/'cases'/row['sample_id']/'gt_annotations.png').convert('RGB');im.thumbnail((700,700));sheet.paste(im,(x+10,y))
        draw.text((x+10,y+706),f"{row['sequence']:02d} | {row['image_id']} | {row['cohort_label']} | {row['object_count']} 个对象",font=font,fill='#17212b')
        for k,line in enumerate(textwrap.wrap(row['question'],width=31)):
            draw.text((x+10,y+736+k*28),line,font=font,fill='#17212b')
    sheet.save(OUT/'overview_01.jpg',quality=94)
    now=datetime.now(timezone.utc).isoformat()
    clarifications={'edited_at_utc':now,'instruction':'直接在现有文件夹内改；15231和15567增加以左边为先，按轻微参照表述问题处理。','membership_unchanged':True,'case_count':32,'question_edits':records,'inference_performed':False}
    save(OUT/'question_clarifications.json',clarifications)
    selection['question_revision']=1
    selection['question_overrides']={r['image_id']:r for r in records}
    selection['use_reviewed_local_question']=True
    selection['local_task_questions_modified']=True
    selection['source_files_modified_scope']='Canonical source images, XML and task JSON outside this review directory; two local task questions were explicitly revised.'
    save(OUT/'selection.json',selection)
    stats=read(OUT/'statistics.json');stats['existing_projector_supported_count']=audit['projector_supported_count']
    stats['existing_projector_unsupported_image_ids']=[r['image_id'] for r in audit['rows'] if not r['projector_supported']]
    stats['question_clarification_count']=2
    save(OUT/'statistics.json',stats)
    integrity=read(OUT/'source_integrity.json')
    integrity['all_sources_unchanged']=all(sha(Path(p))==h for p,h in integrity['source_sha256'].items())
    integrity['local_task_question_revisions']=records
    integrity['local_task_snapshot_note']='30 local task JSON files remain exact source copies; two differ only in question per user instruction. All images/XML and external original task JSON files are unchanged.'
    save(OUT/'source_integrity.json',integrity)
    log=read(OUT/'change_log.json');log['question_clarifications']=clarifications
    log['retained_data_note']='Other source images, XML objects and answers remain unchanged; two local question descriptions clarified in place.'
    save(OUT/'change_log.json',log)
    after={str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file()}
    save(OUT/'question_clarification_validation.json',{
        'checked_at_utc':now,'case_count':len(rows),'question_edits':records,
        'outside_sources_unchanged':integrity['all_sources_unchanged'],
        'answers_and_XML_unchanged':True,'LLM_calls':0,
        'changed_existing_artifacts':[k for k,h in before.items() if after[k]!=h],
        'new_artifacts':sorted(set(after)-set(before)),
        'existing_projector_supported_count':audit['projector_supported_count'],
        'independent_review_status':'pending'})
    manifest=read(OUT/'manifest.json');manifest['selection_sha256']=sha(OUT/'selection.json')
    manifest['statistics']=stats;manifest['question_revision']=1
    manifest['question_clarification_validation']='question_clarification_validation.json'
    manifest['independent_review_passed']=False
    manifest['artifact_sha256']={str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}
    save(OUT/'manifest.json',manifest)
    print(json.dumps({'edited_questions':{k:v[1] for k,v in EDITS.items()},'case_count':len(rows),'projector_supported_count':audit['projector_supported_count']},ensure_ascii=False))


if __name__=='__main__':main()
