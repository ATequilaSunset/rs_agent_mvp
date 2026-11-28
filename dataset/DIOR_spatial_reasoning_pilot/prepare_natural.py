"""Synchronize reviewed questions and rebuild their evidence and mask requirements."""

from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from reasoning import Evaluator, InvalidCandidate, branches, expressions, required_masks
from source_io import load_scene, sha256
from task_plan import BRANCHES, IMAGE_IDS, REGION_REQUESTS, question_plan


ROOT = Path(__file__).resolve().parent
SOURCE = Path('/data/lz/DIOR')
VERSION = '0.3.0-user-question-sync'


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def save_jsonl(path, rows):
    path.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows))


def read_masks(scene, mask_ids):
    masks, records = {}, []
    for oid in sorted(mask_ids):
        path = ROOT / 'masks' / scene['image_id'] / f'{oid}.png'
        if not path.is_file():
            continue
        with Image.open(path) as image:
            if image.mode not in ['1', 'L']:
                raise ValueError(f'Mask must be a single-channel binary image: {path}')
            pixels = np.asarray(image)
        if pixels.shape != (scene['image_size'][1], scene['image_size'][0]):
            raise ValueError(f'Mask has wrong shape; no automatic resizing is performed: {path}')
        if not set(np.unique(pixels).tolist()) <= {0, 1, 255, False, True}:
            raise ValueError(f'Not an independent binary mask: {path}')
        mask = pixels != 0
        if not mask.any():
            raise ValueError(f'An empty mask cannot substitute for a missing annotation: {path}')
        masks[oid] = mask
        records.append({'object_id': oid, 'mask_path': str(path.relative_to(ROOT)),
                        'sha256': sha256(path), 'area_px2': int(mask.sum()),
                        'review_status': 'pending_explicit_human_acceptance'})
    for region in scene['supplemental_regions']:
        if region['id'] in masks:
            y, x = np.nonzero(masks[region['id']])
            bbox = [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]
            region.update({'bbox': bbox, 'center': [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2],
                           'geometry_status': 'derived_from_user_mask_pending_review'})
    scene['provided_mask_records'] = records
    return masks


def annotation_instructions(node):
    category = node['category']
    if category in ['tenniscourt', 'basketballcourt']:
        return '按比赛场地外边线围成的完整区域标注，包含边线；不包括外围缓冲区、护网和相邻步道。'
    if category == 'baseballfield':
        return '按完整比赛区域标注，包括内场和外场，不得只圈裸土内场。若场地被图像裁切或外场边界无法确定，请标记人工复核并反馈换图，不用原 HBB 矩形替代场地掩码。'
    if category == 'fenced_sports_area':
        return '沿实际围栏或围界标注完整运动场区，包含内部各球场、缓冲区和设施所占位置，允许与球场掩码重叠。虚线框仅帮助定位，不能直接作为区域边界。'
    if category == 'expresswayservicearea':
        return '按可辨认围界、道路边缘和设施界限标注服务区完整功能区域，包含内部车辆、建筑和桥端等占据的位置。不能依据预期答案扩张边界。'
    if category == 'river_corridor':
        return '沿可辨认河岸标注图内完整河道平面范围，含河床、河中沙洲及桥梁遮挡的河道段；不要把桥梁像素从河道范围扣除。仅在两侧岸线连续性能够确定时补全桥下范围，无法确定则反馈换图。虚线框不是边界真值。'
    if category == 'storagetank':
        return '标注可见罐体完整本体，排除投影、连接管道和周边地面；保持原 XML 实例粒度。'
    return '标注该实例可见本体的完整投影，排除阴影与相邻物体；跨路设施包括属于同一整体的可见桥端结构。实例或边界不能确定时反馈换图。'


def make_requests(scenes, plans):
    requests = []
    for iid in IMAGE_IDS:
        scene = scenes[iid]
        used = sorted({oid for plan in plans if plan['image_id'] == iid and not plan.get('clarification_required') for oid in plan['required_mask_ids']})
        nodes = {node['id']: node for node in scene['objects'] + scene['supplemental_regions']}
        for oid in used:
            node = nodes[oid]
            region = oid.startswith('r')
            requests.append({'image_id': iid, 'object_id': oid, 'category': node['category'],
                             'category_zh': node['category_zh'],
                             'annotation_kind': 'supplemental_region' if region else 'original_XML_instance',
                             'mask_kind': 'functional_region' if node['category'] in ['expresswayservicearea', 'fenced_sports_area', 'river_corridor'] else 'object_footprint',
                             'description': node.get('description', node['category_zh']),
                             'bbox_hint_only': node.get('bbox_hint_only', node.get('bbox')),
                             'image': f'samples/{iid}/original.jpg', 'suggested_mask_path': f'masks/{iid}/{oid}.png',
                             'status': 'provided_pending_review' if (ROOT / 'masks' / iid / f'{oid}.png').is_file() else 'awaiting_user_annotation',
                             'instructions': annotation_instructions(node),
                             'used_by_task_ids': [p['task_id'] for p in plans if p['image_id'] == iid and oid in p['required_mask_ids']]})
    return requests


def write_guides_and_review(scenes, questions, requests, answers):
    answer_by_id = {answer['task_id']: answer for answer in answers}
    mask_count = Counter(r['image_id'] for r in requests)
    waiting = sum(q['answer_status'] == 'awaiting_user_masks' for q in questions)
    review = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
              '<meta name="viewport" content="width=device-width,initial-scale=1">',
              '<title>DIOR 用户修订题目复核</title>',
              '<style>body{font:16px/1.7 sans-serif;max-width:1180px;margin:28px auto;padding:0 20px;color:#222}img{max-width:800px;width:100%;height:auto}table{border-collapse:collapse;width:100%;margin:14px 0}td,th{padding:9px;border:1px solid #ccc;text-align:left;vertical-align:top}details{padding:10px;background:#f6f7f8;margin:14px 0}.pending{color:#9b5000}.status{background:#eef5ff;padding:14px}code,pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>',
              '<h1>DIOR 用户修订题目复核</h1>',
              f'<p class="status">{len(questions)} 道题、{len(scenes)} 张原图，保留原题号。{len(answers)} 道有计算答案草稿，{waiting} 道待掩码。题面按用户修改保留，答案与标注仍待人工复核。</p>',
              '<p>题面使用类别、极值位置及一层关系定位，不使用内部对象编号。所有类型采用同一层级的分支标签，不区分主要或辅助分支。定位题返回边界框。</p>',
              '<p><strong>本页默认展示未添加标注的原图，模型输入也只引用这些原图。</strong>编号、辅助框和区域位置提示仅在下方折叠的人工标注图中出现，不属于题面或模型输入。</p>',
              '<p><a href="inputs.jsonl">原图＋问题输入</a> · <a href="questions_modified.jsonl">用户修订题目及同步字段</a> · <a href="revision_report.json">本次同步记录</a> · <a href="mask_requests.csv">掩码标注清单</a> · <a href="archive/before_user_question_sync_v0_2/review.html">修订前自然语言草案</a></p>',
              '<p>区域虚线框仅是位置提示，面积和拓扑关系均不能用提示框代替真实掩码。“横跨河道”还需检验桥轴线穿过河道、两端位于岸外，不能只按部分重叠判定。</p>']
    for iid in IMAGE_IDS:
        scene = scenes[iid]
        wanted = {r['object_id'] for r in requests if r['image_id'] == iid}
        width, height = scene['image_size']
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
               f'<image href="original.jpg" width="{width}" height="{height}"/>']
        for node in scene['objects'] + scene['supplemental_regions']:
            region = node['id'].startswith('r')
            box = node.get('bbox_hint_only') if region else node['bbox']
            if box is None:
                continue
            x1, y1, x2, y2 = box
            color = '#ff70dc' if region else '#00ffff' if node['id'] in wanted else '#ffd166'
            dashed = ' stroke-dasharray="8 5"' if region else ''
            label = html.escape(node['id'] + ' ' + node['category_zh'] + ('（位置提示）' if region else ''))
            svg.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" fill="none" stroke="{color}" stroke-width="2"{dashed}/>')
            svg.append(f'<text x="{x1}" y="{max(16,y1-4)}" fill="{color}" stroke="#111" stroke-width="3" paint-order="stroke" font-size="14">{label}</text>')
        svg.append('</svg>')
        (ROOT / 'samples' / iid / 'annotation_guide.svg').write_text('\n'.join(svg))
        review.append(f'<section><h2>{iid} · 原生 {scene["native_split"]} · 需 {mask_count[iid]} 个掩码</h2>')
        review.append(f'<a href="samples/{iid}/original.jpg"><img class="original-image" src="samples/{iid}/original.jpg" alt="{iid} 未添加标注的 DIOR 原图"></a>')
        review.append(f'<details class="annotation-only"><summary>仅供人工标注：对象编号与区域位置提示</summary><p>此图不作为模型输入。青色为需掩码对象，粉色虚线为待补区域的位置提示。</p><img loading="lazy" src="samples/{iid}/annotation_guide.svg" alt="人工标注定位图"></details>')
        review.append('<table><tr><th>题号</th><th>题目</th><th>分支</th><th>答案形式／状态</th></tr>')
        for question in [q for q in questions if q['image_id'] == iid]:
            status = {'awaiting_user_masks': '待掩码', 'computed_draft_pending_review': '答案草稿，待复核', 'requires_revision': '需换图或修订', 'awaiting_user_clarification': '待澄清'}[question['answer_status']]
            tags = '、'.join(BRANCHES[b] for b in question['branches'])
            review.append(f'<tr><td>{question["task_id"]}</td><td>{html.escape(question["question"])}</td><td>{tags}</td><td>{question["answer_kind"]}<br><span class="pending">{status}</span></td></tr>')
        review.append('</table>')
        for question in [q for q in questions if q['image_id'] == iid and q['task_id'] in answer_by_id]:
            answer = html.escape(json.dumps(answer_by_id[question['task_id']]['answer'], ensure_ascii=False))
            review.append(f'<details><summary>{question["task_id"]} 离线答案草稿（待人工复核）</summary><pre>{answer}</pre></details>')
        review.append('</section>')
    review.append('</html>')
    (ROOT / 'review.html').write_text('\n'.join(review))


def main():
    global IMAGE_IDS
    plans = question_plan()
    IMAGE_IDS = list(dict.fromkeys(plan['image_id'] for plan in plans))
    user_source = ROOT / 'questions_modified.jsonl'
    user_source_hash = sha256(user_source) if user_source.is_file() else None
    native_splits = {}
    for split in ['train', 'val', 'test']:
        for iid in (SOURCE / 'ImageSets/Main' / f'{split}.txt').read_text().splitlines():
            assert iid not in native_splits
            native_splits[iid] = split
    with (SOURCE / 'samples_650/images_category/classification.csv').open(encoding='utf-8-sig') as stream:
        prior650 = {row['image_id'] for row in csv.DictReader(stream)}
    prior50 = {json.loads(line)['sample_id'].split('-')[-1]
               for line in (ROOT.parent / 'DIOR_center_relative_50/inputs.jsonl').read_text().splitlines()}
    scenes = {iid: load_scene(iid, SOURCE, ROOT, native_splits[iid], prior650, prior50) for iid in IMAGE_IDS}
    for iid, additions in REGION_REQUESTS.items():
        if iid not in scenes:
            continue
        categories = {e['category'] for p in plans if p['image_id'] == iid
                      for e in expressions(p['expression']) if e['op'] == 'category'}
        scenes[iid]['supplemental_regions'] = [dict(node, bbox=None, center=None,
            geometry_status='awaiting_user_mask_no_GT_geometry_assigned') for node in additions if node['category'] in categories]
    assert len({p['task_id'] for p in plans}) == len(plans)
    questions = []
    for plan in plans:
        assert not re.search(r'\b[or]\d{3}\b', plan['question']), plan['task_id']
        plan['sample_id'] = f'dior-spatial-{plan["task_id"]}'
        plan['branches'] = [name for name in BRANCHES if name in branches(plan['expression'])]
        assert plan['branches'], plan['task_id']
        if not plan.get('clarification_required'):
            assert plan['question'].count('？') + plan['question'].count('?') <= 1, plan['task_id']
        plan['required_mask_ids'] = sorted(required_masks(plan['expression'], scenes[plan['image_id']]))
    requests = make_requests(scenes, plans)
    masks = {iid: read_masks(scenes[iid], {r['object_id'] for r in requests if r['image_id'] == iid}) for iid in IMAGE_IDS}
    answers, failures = [], []
    for plan in plans:
        iid = plan['image_id']
        missing = [oid for oid in plan['required_mask_ids'] if oid not in masks[iid]]
        if plan.get('clarification_required'):
            status = 'awaiting_user_clarification'
        elif missing:
            status = 'awaiting_user_masks'
        else:
            evaluator = Evaluator(scenes[iid], masks[iid])
            try:
                answer = evaluator.evaluate(plan['expression'])
                if 'expected_target_count' in plan and len(answer.get('bboxes', [])) != plan['expected_target_count']:
                    raise InvalidCandidate('The singular localization question does not resolve to exactly one target')
            except InvalidCandidate as error:
                status = 'requires_revision'
                failures.append({'task_id': plan['task_id'], 'reason': str(error)})
            else:
                status = 'computed_draft_pending_review'
                answers.append({'task_id': plan['task_id'], 'sample_id': plan['sample_id'], 'image_id': iid,
                                'answer': answer, 'status': 'computed_draft_pending_review',
                                'answer_source': 'source_XML_and_user_masks' if plan['required_mask_ids'] else 'source_XML',
                                'human_review_status': 'pending', 'evidence': evaluator.trace})
        questions.append({key: plan[key] for key in ['task_id', 'sample_id', 'image_id', 'question', 'branches', 'answer_kind']} |
                         {'task_kind': 'multi_branch_combination', 'answer_status': status,
                          'human_review_status': 'pending', 'question_review_status': 'user_revised',
                          'requires_masks': bool(plan['required_mask_ids'])})
        if plan.get('clarification_required'):
            questions[-1]['clarification_reason'] = plan['clarification_required']
    inputs = [{'sample_id': q['sample_id'], 'image': f'samples/{q["image_id"]}/original.jpg',
               'question': q['question']} for q in questions if q['answer_status'] not in ['awaiting_user_clarification', 'requires_revision']]
    if user_source_hash is not None and sha256(user_source) != user_source_hash:
        raise RuntimeError('User questions changed during regeneration; refusing to overwrite concurrent edits')
    save_jsonl(ROOT / 'inputs.jsonl', inputs)
    save_jsonl(ROOT / 'questions_draft.jsonl', questions)
    if (ROOT / 'question_revision_rules.json').is_file():
        save_jsonl(ROOT / 'questions_modified.jsonl', questions)
    save_jsonl(ROOT / 'private_plan.jsonl', plans)
    save_jsonl(ROOT / 'ground_truth_draft.jsonl', answers)
    save_json(ROOT / 'pending_answers.json', {'pending': [{'task_id': p['task_id'], 'image_id': p['image_id'],
               'missing_mask_ids': [oid for oid in p['required_mask_ids'] if oid not in masks[p['image_id']]]}
               for p in plans if not p.get('clarification_required') and any(oid not in masks[p['image_id']] for oid in p['required_mask_ids'])],
               'awaiting_user_clarification': [{'task_id': p['task_id'], 'reason': p['clarification_required']}
                                              for p in plans if p.get('clarification_required')],
               'requires_revision': failures})
    for iid, scene in scenes.items():
        save_json(ROOT / 'samples' / iid / 'objects.json', scene)

    supplemental = [node for scene in scenes.values() for node in scene['supplemental_regions']]
    region_categories = sorted({node['category'] for node in supplemental})
    mask_contract = {
        'dataset_version': VERSION, 'source': 'user-provided independent object/region masks',
        'required_mask_count': len(requests), 'required_mask_image_count': len({r['image_id'] for r in requests}),
        'supplemental_region_count': len(supplemental), 'new_region_categories': region_categories,
        'preferred_encoding': 'single-channel binary PNG, original width/height, 0 background and 1 or 255 foreground',
        'other_formats': 'RLE/polygons may be supplied; a format-specific importer must be aligned before use',
        'area_definition': 'foreground-pixel count, square pixels; court extent is its complete playing boundary',
        'regions': 'complete functional/projected regions, including internal objects or occluding bridge pixels; masks may overlap',
        'guide_boxes': 'localization hints only; never use them as masks, GT region bboxes, areas or topological truth',
        'source_example_12746': 'format example only; excluded from all GT',
        'ambiguity': 'unclear boundaries, instance granularity, occlusion or non-supported intended relations require correction or scene replacement',
        'requests': requests,
    }
    save_json(ROOT / 'mask_requests.json', mask_contract)
    save_json(ROOT / 'mask_manifest_template.json', {'status': 'awaiting_user_masks', 'masks': [
        {'image_id': r['image_id'], 'object_id': r['object_id'], 'mask_path': r['suggested_mask_path'],
         'annotation_status': r['status'], 'review_notes': ''} for r in requests]})
    fieldnames = ['image_id', 'object_id', 'category_zh', 'annotation_kind', 'description',
                  'bbox_hint_only', 'suggested_mask_path', 'instructions']
    with (ROOT / 'mask_requests.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for request in requests:
            writer.writerow({k: json.dumps(request[k], ensure_ascii=False) if k == 'bbox_hint_only' else request[k] for k in fieldnames})
    for iid in {r['image_id'] for r in requests}:
        (ROOT / 'masks' / iid).mkdir(parents=True, exist_ok=True)
    with (ROOT / 'review_checklist.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        fields = ['task_id', 'image_id', 'question', 'branches', 'answer_status', 'human_review_status', 'review_notes']
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for q in questions:
            writer.writerow({**{k: q[k] for k in fields if k not in ['branches', 'review_notes']},
                             'branches': '、'.join(BRANCHES[b] for b in q['branches']), 'review_notes': ''})

    design = {
        'version': VERSION, 'status': 'preparation_draft_not_a_completed_benchmark',
        'question_count': len(questions), 'unique_image_count': len(scenes),
        'questions_per_image': dict(Counter(q['image_id'] for q in questions)),
        'question_design': 'user-reviewed natural-language questions; one question per item; no fixed image/task quota or automatic replacement of deletions',
        'branches': BRANCHES, 'branch_label_policy': 'flat labels inferred from actual binding, filtering and answer operations; no primary/auxiliary distinction',
        'public_input_contract': 'inputs.jsonl contains only sample_id, an unannotated source image path, and a natural-language question',
        'private_identifiers': 'oNNN/rNNN are offline annotation IDs only; not shown in question text or overlaid on model-input images',
        'reference_design': 'unique category, clear extrema/corner, one layer of relational binding or a verified common axis; every binding is checked against annotations',
        'object_scope': 'questions concern visible relevant instances in the raw image; original XML is retained in full. Any answer-changing missing label requires supplementation or scene replacement, not an implicit annotated-only scope',
        'coordinates': 'original HBB pixel coordinates, x right/y down; no source index conversion; centers from HBB midpoint',
        'supplemental_geometry': 'no geometry before real masks; derive bbox from mask nonzero pixel extents (exclusive max edge), then use its bbox midpoint',
        'directions': 'center half-planes; diagonal directions combine strict x/y comparisons; exactly equal x/y supports a single-axis direction',
        'distance': 'Euclidean center-to-center; rank unrounded values; numeric distance answers use two decimals by the dataset answer convention',
        'orientation': 'GT OBB long axis modulo 180; tolerance 10 degrees; individual aspect ratio at least 1.5. A verified category consensus may use matched members with ratios at least 1.4 and spread at most 5 degrees. Symmetric two-object relations may compare the unordered native OBB pair without assigning unreliable HBB-to-OBB identities',
        'area': 'count foreground pixels of human-reviewed independent masks; square-pixel units; court areas follow playing outer lines including the boundary line',
        'topology': {'containment': 'all foreground pixels of the object lie in the complete region',
                     'disjoint': 'no foreground intersection; exclude touching/near-touching cases',
                     'partial_overlap': 'positive intersection with foreground of both regions outside the other',
                     'intersection_area': 'count common foreground pixels',
                     'spanning': 'a reliable bridge centerline passes through a continuous corridor interval and both bridge ends lie outside its banks; stronger than partial overlap alone',
                     'outside': 'the entire object footprint is outside the complete region, preserving the disjoint interpretation',
                     'complete_regions': 'functional regions may include internal objects and bridge-covered projected ground; do not force exclusive semantic labels'},
        'selection_margins_not_relation_definitions': {'reference_extremum_gap_px': 20, 'direction_axis_margin_px': 8,
                     'distance_cutoff': 'max(10px, 5% of boundary distance)', 'area_top_two_relative_gap': .2,
                     'topology_clear_gap_or_interior_margin_px': 3},
        'answer_policy': 'localization returns bbox lists (ordered only when requested); other tasks return numbers, direction labels, counts or booleans. Offline trace may retain IDs for correspondence',
        'ambiguity_policy': 'reject ambiguous references, empty targets, tied/near-tied selections and unclear boundaries; legitimate false Boolean answers remain valid',
        'finalization': 'mask-dependent truths remain pending. Actual masks may require revising/replacing proposed scenes. Every question needs human review',
        'evaluation_integration': 'deferred; upstream/downstream agent code and existing experimental results are outside this change',
        'legacy_archive': 'archive/id_based_v0_1',
        'user_revision_archive': 'archive/before_user_question_sync_v0_2',
        'authoritative_question_source': 'questions_modified.jsonl; semantic rules in question_revision_rules.json and user_revisions.py',
        'feedback_rules': json.loads((ROOT/'question_revision_rules.json').read_text())['feedback_rules'] if (ROOT/'question_revision_rules.json').is_file() else [],
    }
    save_json(ROOT / 'design.json', design)
    save_json(ROOT / 'source_selection.json', {
        'selected_image_ids': IMAGE_IDS, 'source_images_preserved_byte_for_byte': True,
        'visual_screening_status': 'assistant-screened candidates; human review pending',
        'new_region_categories': mask_contract['new_region_categories'],
        'notes': {'06113': 'Retained question now uses only center direction; removed overlap question is not reconstructed.',
                  '12011': 'Largest-baseball-field task requires full field masks; original infield-sized HBB areas are not area truth.',
                  '12091': 'Rightmost tennis-court peers are close in x but share the same axis and give invariant vehicle-axis answers.',
                  '12301': 'Compare scattered vehicle axes against the verified common axis of all four courts.',
                  '06967': 'Complete river corridor must follow recognizable banks, including the bridge-covered channel; replace if its limits are unclear.',
                  '07674': 'River task still needs masks; two-bridge parallelism uses the unordered native OBB category pair, not a forced per-instance identity match.'},
        'scenes': [{k: v for k, v in scene.items() if k not in ['objects', 'supplemental_regions']} for scene in scenes.values()],
    })
    write_guides_and_review(scenes, questions, requests, answers)
    write_revision_report(scenes, plans, questions, requests, answers)
    report = validate(scenes, questions, inputs, requests, answers)
    save_json(ROOT / 'validation.json', report)
    active_files = [p for p in sorted(ROOT.rglob('*')) if p.is_file()
                    and not {'archive', 'masks', '__pycache__'} & set(p.relative_to(ROOT).parts)
                    and p.name != 'manifest.json']
    mask_files = [ROOT / r['suggested_mask_path'] for r in requests if (ROOT / r['suggested_mask_path']).is_file()]
    save_json(ROOT / 'manifest.json', {
        'version': VERSION, 'status': 'preparation_draft_not_a_completed_benchmark',
        'question_count': len(questions), 'unique_image_count': len(scenes), 'combination_count': len(questions),
        'input_sample_count': len(inputs),
        'branch_counts': dict(Counter(b for q in questions for b in q['branches'])),
        'computed_answer_draft_count': len(answers),
        'awaiting_mask_answer_count': sum(q['answer_status'] == 'awaiting_user_masks' for q in questions),
        'requires_revision_answer_count': sum(q['answer_status'] == 'requires_revision' for q in questions),
        'awaiting_clarification_answer_count': sum(q['answer_status'] == 'awaiting_user_clarification' for q in questions),
        'required_mask_count': len(requests), 'required_mask_image_count': len({r['image_id'] for r in requests}),
        'provided_mask_count': len(mask_files), 'supplemental_region_count': len(supplemental),
        'all_human_review_status': 'pending', 'legacy_archive': 'archive/id_based_v0_1',
        'files': {str(p.relative_to(ROOT)): sha256(p) for p in active_files + mask_files},
    })
    print(json.dumps({k: report[k] for k in ['status', 'question_count', 'unique_image_count',
                     'computed_answer_drafts', 'awaiting_mask_answers', 'requires_revision_answers',
                     'required_masks', 'mask_images']}, ensure_ascii=False))


def write_revision_report(scenes, plans, questions, requests, answers):
    rules_path = ROOT / 'question_revision_rules.json'
    if not rules_path.is_file():
        return
    rules = json.loads(rules_path.read_text())
    snapshot = ROOT / 'archive/before_user_question_sync_v0_2'
    assert sha256(ROOT / rules['source_snapshot']) == rules['source_snapshot_sha256']
    old_questions = {q['task_id']: q for q in map(json.loads, (snapshot/'questions_draft.jsonl').read_text().splitlines())}
    user_questions = {q['task_id']: q for q in map(json.loads, (snapshot/'questions_modified.jsonl').read_text().splitlines())}
    old_plans = {p['task_id']: p for p in map(json.loads, (snapshot/'private_plan.jsonl').read_text().splitlines())}
    old_requests = json.loads((snapshot/'mask_requests.json').read_text())['requests']
    old_mask_keys = {(r['image_id'], r['object_id']) for r in old_requests}
    new_mask_keys = {(r['image_id'], r['object_id']) for r in requests}
    plan_map = {p['task_id']: p for p in plans}
    changes = []
    for question in questions:
        tid = question['task_id']
        expected_text = rules['canonical_question_overrides'].get(tid, user_questions.get(tid, {}).get('question'))
        assert question['question'] == expected_text, ('Unexpected user wording change', tid)
        old = old_questions.get(tid, {})
        old_plan = old_plans.get(tid, {})
        fields = [field for field in ['question', 'branches', 'answer_kind', 'answer_status', 'requires_masks', 'image_id']
                  if old.get(field) != question.get(field)]
        expression_changed = old_plan.get('expression') != plan_map[tid]['expression']
        if fields or expression_changed:
            changes.append({'task_id': tid, 'changed_fields': fields,
                            'user_review_question': user_questions.get(tid, {}).get('question'),
                            'synchronized_question': question['question'],
                            'question_text_change_explicitly_confirmed': tid in rules['canonical_question_overrides'],
                            'old_branches': old.get('branches'), 'new_branches': question['branches'],
                            'old_answer_kind': old.get('answer_kind'), 'new_answer_kind': question['answer_kind'],
                            'old_answer_status': old.get('answer_status'), 'new_answer_status': question['answer_status'],
                            'expression_changed': expression_changed,
                            'old_required_masks': old_plan.get('required_mask_ids', []),
                            'new_required_masks': plan_map[tid]['required_mask_ids']})
    active_branches = {branch for question in questions for branch in question['branches']}
    active_axis_relations = {e.get('relation', 'parallel') for plan in plans for e in expressions(plan['expression'])
                             if e['op'] in ['filter_axis', 'boolean_axis', 'pairwise_native_axis']}
    save_json(ROOT / 'revision_report.json', {
        'version': VERSION, 'source_file': rules['source_file'], 'source_snapshot': rules['source_snapshot'],
        'source_snapshot_sha256': rules['source_snapshot_sha256'], 'user_decisions': rules['decisions'],
        'question_count_before': len(old_questions), 'question_count_after': len(questions),
        'image_count_before': len({q['image_id'] for q in old_questions.values()}), 'image_count_after': len(scenes),
        'deleted_task_ids': rules['decisions']['delete_task_ids'],
        'task_ids_preserved_without_renumbering': True,
        'removed_input_image_ids': sorted({q['image_id'] for q in old_questions.values()}-set(scenes)),
        'user_question_text_preserved_except_explicitly_confirmed_corrections': True,
        'confirmed_question_corrections': rules['canonical_question_overrides'],
        'mask_count_before': len(old_mask_keys), 'mask_count_after': len(new_mask_keys),
        'added_mask_requests': [{'image_id': iid, 'object_id': oid} for iid, oid in sorted(new_mask_keys-old_mask_keys)],
        'removed_mask_requests': [{'image_id': iid, 'object_id': oid} for iid, oid in sorted(old_mask_keys-new_mask_keys)],
        'all_original_images_and_XMLs_unchanged': True,
        'semantic_interpretations': rules['interpretations'],
        'geometry_evidence_policies': {
            'SR07': '横跨 uses bank-to-bank bridge-centerline crossing, not partial overlap alone; masks still required.',
            'SR10': 'The two native bridge OBB axes differ by about 1.47 degrees. Symmetric comparison does not assert an uncertain HBB-to-OBB identity mapping.',
            'SR14': 'The rightmost tennis-court x-gap is 7px; near peers share exactly the same 90-degree axis and produce identical relations for every candidate vehicle.',
            'SR17': 'All four matched court axes form a consensus (spread about 0.52 degrees); a group-only minimum aspect ratio of 1.4 is documented, while the individual-axis threshold remains 1.5.',
            'SR12': 'Full baseball playing-region masks are required; HBB/infield areas are not substituted.'},
        'branch_counts': dict(Counter(branch for question in questions for branch in question['branches'])),
        'uncovered_branches': [branch for branch in BRANCHES if branch not in active_branches],
        'active_axis_relation_subtypes': sorted(active_axis_relations),
        'coverage_notes': ['用户修改后，当前朝向题均为平行比较，垂直子关系暂无保留题目；本次只同步用户修订，不自动补题。'] if 'perpendicular' not in active_axis_relations else [],
        'computed_answer_count': len(answers),
        'changes': changes,
    })


def validate(scenes, questions, inputs, requests, answers):
    assert len(scenes) == len({q['image_id'] for q in questions})
    assert set(scenes) == set(IMAGE_IDS)
    assert len({q['task_id'] for q in questions}) == len(questions)
    ready = {q['task_id'] for q in questions if q['answer_status'] == 'computed_draft_pending_review'}
    waiting = sum(q['answer_status'] == 'awaiting_user_masks' for q in questions)
    revising = sum(q['answer_status'] == 'requires_revision' for q in questions)
    clarifying = sum(q['answer_status'] == 'awaiting_user_clarification' for q in questions)
    assert ready == {a['task_id'] for a in answers}
    assert len(ready) + waiting + revising + clarifying == len(questions)
    assert all(a['human_review_status'] == 'pending' for a in answers)
    for row in inputs:
        assert set(row) == {'sample_id', 'image', 'question'}
        assert not re.search(r'\b[or]\d{3}\b', row['question'])
        assert row['image'].endswith('/original.jpg') and (ROOT / row['image']).is_file()
    assert {row['sample_id'] for row in inputs} == {q['sample_id'] for q in questions if q['answer_status'] not in ['requires_revision', 'awaiting_user_clarification']}
    question_by_sample = {q['sample_id']: q['question'] for q in questions}
    assert all(row['question'] == question_by_sample[row['sample_id']] for row in inputs)
    for iid, scene in scenes.items():
        folder = ROOT / 'samples' / iid
        assert sha256(folder / 'original.jpg') == scene['image_sha256'] == sha256(scene['image'])
        assert sha256(folder / 'annotation_hbb.xml') == scene['hbb_sha256']
        assert sha256(folder / 'annotation_obb.xml') == scene['obb_sha256']
        assert len({n['id'] for n in scene['objects']}) == len(scene['objects'])
        for region in scene['supplemental_regions']:
            if region['geometry_status'].startswith('awaiting'):
                assert region['bbox'] is None and region['center'] is None
    assert all(q['branches'] and 'primary_branch' not in q for q in questions)
    assert all(q['question'].count('？') + q['question'].count('?') <= 1 for q in questions if q['answer_status'] != 'awaiting_user_clarification')
    assert len({(r['image_id'], r['object_id']) for r in requests}) == len(requests)
    page = (ROOT / 'review.html').read_text()
    assert page.count('class="original-image"') == len(scenes)
    assert page.count('class="annotation-only"') == len(scenes)
    for section in page.split('<section>')[1:]:
        assert section.index('class="original-image"') < section.index('class="annotation-only"')
        assert 'annotation_guide.svg' not in section[:section.index('class="annotation-only"')]
    status = ('preparation_contains_candidates_requiring_revision' if revising else
              'awaiting_user_clarification' if clarifying else 'passed_preparation_checks_human_review_pending')
    supplemental = [node for scene in scenes.values() for node in scene['supplemental_regions']]
    return {'status': status, 'version': VERSION,
            'question_count': len(questions), 'unique_image_count': len(scenes),
            'computed_answer_drafts': len(answers), 'awaiting_mask_answers': waiting,
            'requires_revision_answers': revising,
            'awaiting_clarification_answers': clarifying,
            'required_masks': len(requests), 'mask_images': dict(Counter(r['image_id'] for r in requests)),
            'new_regions': len(supplemental), 'new_region_categories': sorted({node['category'] for node in supplemental}),
            'original_XML_objects_preserved': sum(len(s['objects']) for s in scenes.values()),
            'all_public_questions_have_natural_references': True,
            'model_input_private_ID_or_overlay_leakage': False,
            'supplemental_hint_boxes_used_as_GT': False,
            'human_review': 'pending',
            'limits': 'No area/topology answer is finalized without real masks; source labels and visual completeness still need per-question human review.'}


if __name__ == '__main__':
    main()
