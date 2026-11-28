"""Prepare a reviewable pilot plan; mask-dependent answers remain unfrozen."""

from __future__ import annotations

import csv
import hashlib
import html
import json
import math
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment


ROOT = Path(__file__).resolve().parent
SOURCE = Path('/data/lz/DIOR')
IMAGE_IDS = ['03308', '06113', '12011', '12091', '13775', '18404']
CATEGORIES_ZH = {
    'storagetank': '储罐', 'expresswayservicearea': '高速公路服务区',
    'overpass': '立交桥', 'vehicle': '车辆', 'tenniscourt': '网球场',
    'basketballcourt': '篮球场', 'baseballfield': '棒球场',
    'groundtrackfield': '田径场', 'airplane': '飞机',
}
BRANCHES = {
    'semantic': '语义属性', 'position': '空间位置：坐标',
    'area': '几何属性：掩码面积', 'distance': '度量关系：中心距离',
    'direction': '方向关系：中心相对方位',
    'orientation': '方向关系：长轴平行、垂直',
    'containment': '拓扑关系：整体包含', 'disjoint': '拓扑关系：完全相离',
    'overlap': '拓扑关系：部分重叠',
}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def save_jsonl(path, values):
    path.write_text(''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in values))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def category(raw):
    return raw.lower().replace('-', '').replace('_', '').replace(' ', '')


def bbox_iou(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1]))
    aa = (a[2] - a[0]) * (a[3] - a[1])
    ab = (b[2] - b[0]) * (b[3] - b[1])
    return intersection / (aa + ab - intersection) if aa + ab > intersection else 0


def load_scene(iid, native_splits, prior650, prior50):
    source_image = next(p for p in [SOURCE / 'JPEGImages-test' / f'{iid}.jpg',
                                   SOURCE / 'JPEGImages-trainval' / f'{iid}.jpg'] if p.is_file())
    source_hbb = SOURCE / 'Annotations/Horizontal Bounding Boxes' / f'{iid}.xml'
    source_obb = SOURCE / 'Annotations/Oriented Bounding Boxes' / f'{iid}.xml'
    annotation = ET.parse(source_hbb).getroot()
    with Image.open(source_image) as image:
        size = image.size
    assert size == (int(annotation.findtext('size/width')), int(annotation.findtext('size/height')))
    nodes = []
    for index, obj in enumerate(annotation.findall('object'), 1):
        box = [float(obj.findtext('bndbox/' + key)) for key in ['xmin', 'ymin', 'xmax', 'ymax']]
        assert 0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1]
        cat = category(obj.findtext('name'))
        nodes.append({'id': f'o{index:03d}', 'xml_object_index_1based': index,
                      'source_category': obj.findtext('name'), 'category': cat,
                      'category_zh': CATEGORIES_ZH[cat], 'bbox': box,
                      'center': [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2],
                      'orientation_status': 'unavailable'})
    oriented = []
    for index, obj in enumerate(ET.parse(source_obb).getroot().findall('object'), 1):
        rb = obj.find('robndbox')
        quad = np.array([[float(rb.findtext('x_' + corner)), float(rb.findtext('y_' + corner))]
                         for corner in ['left_top', 'right_top', 'right_bottom', 'left_bottom']])
        edges = np.roll(quad, -1, axis=0) - quad
        lengths = np.linalg.norm(edges, axis=1)
        edge = edges[int(np.argmax(lengths))]
        oriented.append({'source_obb_index_1based': index, 'category': category(obj.findtext('name')),
                         'obb_corners': quad.tolist(),
                         'envelope': [*quad.min(axis=0).tolist(), *quad.max(axis=0).tolist()],
                         'axis_orientation_deg': math.degrees(math.atan2(edge[1], edge[0])) % 180,
                         'axis_aspect_ratio': float(max(lengths) / min(lengths))})
    matches = []
    for cat in sorted({node['category'] for node in nodes}):
        hs = [n for n in nodes if n['category'] == cat]
        rs = [n for n in oriented if n['category'] == cat]
        assert len(hs) == len(rs), (iid, cat, 'HBB/OBB category count mismatch')
        costs = np.array([[1 - bbox_iou(h['bbox'], r['envelope']) for r in rs] for h in hs])
        row_indices, col_indices = linear_sum_assignment(costs)
        for hi, ri in zip(row_indices, col_indices):
            h, r = hs[hi], rs[ri]
            overlap = 1 - float(costs[hi, ri])
            alternatives = [1 - float(costs[hi, j]) for j in range(len(rs)) if j != ri]
            accepted = overlap >= .5 and (not alternatives or overlap - max(alternatives) >= .1)
            if accepted:
                h.update({key: value for key, value in r.items() if key not in ['category', 'envelope']})
                h['orientation_status'] = 'source_matched'
                h['obb_match_envelope_iou'] = overlap
            else:
                h['orientation_status'] = 'HBB_OBB_geometry_mismatch_or_ambiguous'
            matches.append({'object_id': h['id'], 'candidate_source_obb_index_1based': r['source_obb_index_1based'],
                            'envelope_iou': overlap, 'accepted': bool(accepted)})
    folder = ROOT / 'samples' / iid
    folder.mkdir(parents=True, exist_ok=True)
    for src, name in [(source_image, 'original.jpg'), (source_hbb, 'annotation_hbb.xml'), (source_obb, 'annotation_obb.xml')]:
        shutil.copyfile(src, folder / name)
    scene = {'image_id': iid, 'native_split': native_splits[iid], 'image_size': list(size),
             'in_prior_samples650': iid in prior650, 'in_prior_center50': iid in prior50,
             'image': str(source_image), 'hbb_xml': str(source_hbb), 'obb_xml': str(source_obb),
             'image_sha256': sha256(source_image), 'hbb_sha256': sha256(source_hbb),
             'obb_sha256': sha256(source_obb), 'objects': nodes,
             'obb_matching': 'category-constrained one-to-one envelope IoU matching; XML row order is not shared',
             'obb_matches': matches, 'human_review_status': 'pending'}
    save_json(folder / 'objects.json', scene)
    return scene


def node(scenes, iid, oid):
    return next(n for n in scenes[iid]['objects'] if n['id'] == oid)


def distance(scenes, iid, a, b):
    return math.dist(node(scenes, iid, a)['center'], node(scenes, iid, b)['center'])


def direction_matches(a, b, direction):
    dx, dy = a[0] - b[0], a[1] - b[1]
    return all({'left': dx < 0, 'right': dx > 0, 'above': dy < 0, 'below': dy > 0}[d]
               for d in direction.split('+'))


def compute_answer(task, scenes):
    iid, op = task['image_id'], task['operator']
    params, nodes = task['parameters'], scenes[task['image_id']]['objects']
    lookup = {n['id']: n for n in nodes}
    evidence = {'operator': op, 'parameters': params, 'source': 'original HBB/OBB XML'}
    if op == 'read_category':
        answer = {'category': lookup[params['object_id']]['category']}
    elif op == 'filter_category':
        answer = {'target_ids': [n['id'] for n in nodes if n['category'] == params['category']]}
    elif op == 'count_categories':
        answer = {'count': len({n['category'] for n in nodes})}
    elif op == 'read_center':
        answer = {'center': lookup[params['object_id']]['center']}
    elif op == 'read_bbox':
        answer = {'bbox': lookup[params['object_id']]['bbox']}
    elif op == 'center_x_interval':
        answer = {'target_ids': [n['id'] for n in nodes if n['category'] == params['category']
                                and params['minimum_x'] <= n['center'][0] <= params['maximum_x']]}
    elif op == 'center_distance':
        value = distance(scenes, iid, params['a'], params['b'])
        answer = {'distance_px': round(value, 2)}
        evidence['unrounded_distance_px'] = value
    elif op in ['rank_distance', 'directional_rank_distance']:
        reference = lookup[params['reference_id']]
        candidates = [n for n in nodes if n['category'] == params['category'] and n['id'] != reference['id']]
        if op == 'directional_rank_distance':
            candidates = [n for n in candidates if direction_matches(n['center'], reference['center'], params['direction'])]
        values = sorted([(distance(scenes, iid, n['id'], reference['id']), n['id']) for n in candidates],
                        reverse=params['rank'] == 'farthest')
        assert len(values) > params['k'], (task['task_id'], 'ranking must actually reject a candidate')
        cutoff_gap = abs(values[params['k'] - 1][0] - values[params['k']][0])
        assert cutoff_gap >= 10, (task['task_id'], cutoff_gap)
        answer = {'target_ids': [oid for _, oid in values[:params['k']]]}
        evidence.update({'candidate_distances_px': values, 'cutoff_gap_px': cutoff_gap})
    elif op in ['direction_boolean', 'filter_direction', 'count_direction']:
        reference = lookup[params['reference_id']]
        candidates = ([lookup[params['subject_id']]] if op == 'direction_boolean' else
                      [n for n in nodes if n['category'] == params['category'] and n['id'] != reference['id']])
        selected = [n['id'] for n in candidates if direction_matches(n['center'], reference['center'], params['direction'])]
        answer = ({'value': bool(selected)} if op == 'direction_boolean' else
                  {'count': len(selected)} if op == 'count_direction' else {'target_ids': selected})
    elif op in ['axis_boolean', 'directional_parallel_filter']:
        reference = lookup[params['reference_id']]
        candidates = ([lookup[params['subject_id']]] if op == 'axis_boolean' else
                      [n for n in nodes if n['category'] == params['category'] and n['id'] != reference['id']
                       and direction_matches(n['center'], reference['center'], params['direction'])])
        selected, angles = [], []
        assert reference['orientation_status'] == 'source_matched' and reference['axis_aspect_ratio'] >= 1.5
        for n in candidates:
            assert n['orientation_status'] == 'source_matched' and n['axis_aspect_ratio'] >= 1.5
            difference = abs(n['axis_orientation_deg'] - reference['axis_orientation_deg'])
            difference = min(difference, 180 - difference)
            positive = difference <= 10 if params['relation'] == 'parallel' else abs(90 - difference) <= 10
            angles.append({'object_id': n['id'], 'undirected_angle_difference_deg': difference})
            if positive:
                selected.append(n['id'])
        answer = {'value': bool(selected)} if op == 'axis_boolean' else {'target_ids': selected}
        evidence['angle_differences'] = angles
    else:
        raise ValueError(op)
    return {'task_id': task['task_id'], 'image_id': iid, 'answer': answer,
            'status': 'source_annotation_computed_draft', 'human_review_status': 'pending', 'evidence': evidence}


def tasks():
    result = []
    def add(tid, iid, question, branch, operator, parameters, masks=(), answer_type='target_ids', combo=False):
        result.append({'task_id': tid, 'image_id': iid, 'question': question,
                       'primary_branch': branch, 'task_kind': 'combination' if combo else 'diagnostic',
                       'operator': operator, 'parameters': parameters,
                       'required_masks': [{'image_id': iid, 'object_id': oid} for oid in masks],
                       'answer_type': answer_type, 'answer_status': 'awaiting_user_masks' if masks else 'source_annotation_computed_draft',
                       'human_review_status': 'pending', 'difficulty': 'basic'})

    add('S01', '13775', '对象 o001 是什么类别？', 'semantic', 'read_category', {'object_id': 'o001'}, answer_type='category')
    add('S02', '12091', '列出图中所有已标注网球场的对象编号。', 'semantic', 'filter_category', {'category': 'tenniscourt'})
    add('S03', '12011', '对象清单中一共有几种不同类别？', 'semantic', 'count_categories', {}, answer_type='count')
    add('P01', '13775', '给出对象 o002 的中心像素坐标。', 'position', 'read_center', {'object_id': 'o002'}, answer_type='center')
    add('P02', '12011', '给出对象 o004 的水平边界框坐标，按 xmin、ymin、xmax、ymax 排列。', 'position', 'read_bbox', {'object_id': 'o004'}, answer_type='bbox')
    add('P03', '12091', '列出中心横坐标在 300 至 400 像素之间（含端点）的已标注网球场编号。', 'position', 'center_x_interval', {'category': 'tenniscourt', 'minimum_x': 300, 'maximum_x': 400})
    add('A01', '03308', '对象 o001 的掩码面积是多少平方像素？', 'area', 'mask_area', {'object_id': 'o001'}, ['o001'], 'area_px2')
    add('A02', '03308', '对象 o001 的掩码面积是否大于对象 o002？', 'area', 'compare_mask_area', {'a': 'o001', 'b': 'o002'}, ['o001', 'o002'], 'boolean')
    add('A03', '03308', '哪座已标注储罐的掩码面积最大？', 'area', 'largest_mask_area', {'category': 'storagetank'}, ['o001', 'o002'])
    add('D01', '13775', '对象 o001 与 o004 的中心欧氏距离是多少像素？保留两位小数。', 'distance', 'center_distance', {'a': 'o001', 'b': 'o004'}, answer_type='distance_px')
    add('D02', '12091', '找到距离对象 o008 中心最近的一块已标注网球场。', 'distance', 'rank_distance', {'reference_id': 'o008', 'category': 'tenniscourt', 'rank': 'nearest', 'k': 1})
    add('D03', '13775', '找到距离对象 o003 中心最远的两架已标注飞机，按从远到近排列。', 'distance', 'rank_distance', {'reference_id': 'o003', 'category': 'airplane', 'rank': 'farthest', 'k': 2})
    add('F01', '13775', '对象 o004 的中心是否位于对象 o001 的右侧？', 'direction', 'direction_boolean', {'subject_id': 'o004', 'reference_id': 'o001', 'direction': 'right'}, answer_type='boolean')
    add('F02', '12011', '列出那块田径场上方的所有已标注棒球场编号。', 'direction', 'filter_direction', {'reference_id': 'o004', 'category': 'baseballfield', 'direction': 'above'})
    add('F03', '13775', '对象 o002 左上方有几架其他已标注飞机？', 'direction', 'count_direction', {'reference_id': 'o002', 'category': 'airplane', 'direction': 'left+above'}, answer_type='count')
    add('O01', '12091', '对象 o002 与 o003 的长轴是否平行？', 'orientation', 'axis_boolean', {'subject_id': 'o002', 'reference_id': 'o003', 'relation': 'parallel'}, answer_type='boolean')
    add('O02', '12091', '对象 o001 与 o004 的长轴是否垂直？', 'orientation', 'axis_boolean', {'subject_id': 'o001', 'reference_id': 'o004', 'relation': 'perpendicular'}, answer_type='boolean')
    add('O03', '12091', '对象 o001 与 o002 的长轴是否平行？', 'orientation', 'axis_boolean', {'subject_id': 'o001', 'reference_id': 'o002', 'relation': 'parallel'}, answer_type='boolean')
    add('T01', '18404', '对象 o001 的整个掩码是否包含在服务区 o004 的完整区域内？', 'containment', 'mask_containment_boolean', {'subject_id': 'o001', 'container_id': 'o004'}, ['o001', 'o004'], 'boolean')
    add('T02', '18404', '列出整个掩码都位于服务区 o005 完整区域内的已标注车辆编号。', 'containment', 'mask_containment_filter', {'container_id': 'o005', 'category': 'vehicle'}, ['o001', 'o002', 'o003', 'o005'])
    add('T03', '18404', '整个掩码都位于服务区 o004 完整区域内的已标注车辆有几辆？', 'containment', 'mask_containment_count', {'container_id': 'o004', 'category': 'vehicle'}, ['o001', 'o002', 'o003', 'o004'], 'count')
    add('J01', '03308', '对象 o001 与 o002 的掩码是否完全相离？', 'disjoint', 'mask_disjoint_boolean', {'a': 'o001', 'b': 'o002'}, ['o001', 'o002'], 'boolean')
    add('J02', '18404', '列出与服务区 o004 完整区域完全相离的已标注车辆编号。', 'disjoint', 'mask_disjoint_filter', {'reference_id': 'o004', 'category': 'vehicle'}, ['o001', 'o002', 'o003', 'o004'])
    add('J03', '12091', '与那块篮球场完全相离的已标注网球场有几块？', 'disjoint', 'mask_disjoint_count', {'reference_id': 'o001', 'category': 'tenniscourt'}, [f'o{i:03d}' for i in range(1, 8)], 'count')
    add('V01', '06113', '立交桥 o003 与服务区 o001 的区域是否部分重叠（相交且互不完全包含）？', 'overlap', 'mask_partial_overlap_boolean', {'a': 'o003', 'b': 'o001'}, ['o001', 'o003'], 'boolean')
    add('V02', '06113', '立交桥 o003 与服务区 o002 的区域是否部分重叠（相交且互不完全包含）？', 'overlap', 'mask_partial_overlap_boolean', {'a': 'o003', 'b': 'o002'}, ['o002', 'o003'], 'boolean')
    add('V03', '06113', '列出与立交桥 o003 部分重叠、且互不完全包含的已标注服务区编号。', 'overlap', 'mask_partial_overlap_filter', {'reference_id': 'o003', 'category': 'expresswayservicearea'}, ['o001', 'o002', 'o003'])
    add('C01', '13775', '找到对象 o003 右上方最近的一架其他已标注飞机。', ['direction', 'distance'], 'directional_rank_distance', {'reference_id': 'o003', 'category': 'airplane', 'direction': 'right+above', 'rank': 'nearest', 'k': 1}, combo=True)
    add('C02', '12091', '找到那块篮球场右侧最远的两块已标注网球场，按从远到近排列。', ['direction', 'distance'], 'directional_rank_distance', {'reference_id': 'o001', 'category': 'tenniscourt', 'direction': 'right', 'rank': 'farthest', 'k': 2}, combo=True)
    add('C03', '12091', '对象 o008 右侧的所有已标注网球场，掩码面积总和是多少平方像素？', ['direction', 'area'], 'directional_mask_area_sum', {'reference_id': 'o008', 'category': 'tenniscourt', 'direction': 'right'}, [f'o{i:03d}' for i in range(2, 8)], 'area_px2', combo=True)
    add('C04', '12091', '中心距离对象 o008 不超过 380 像素的所有已标注网球场，掩码面积总和是多少平方像素？', ['distance', 'area'], 'radius_mask_area_sum', {'reference_id': 'o008', 'category': 'tenniscourt', 'radius_px': 380}, [f'o{i:03d}' for i in range(2, 8)], 'area_px2', combo=True)
    add('C05', '12091', '列出对象 o002 右侧、且长轴与 o002 平行的所有已标注网球场编号。', ['direction', 'orientation'], 'directional_parallel_filter', {'reference_id': 'o002', 'category': 'tenniscourt', 'direction': 'right', 'relation': 'parallel'}, combo=True)
    add('C06', '18404', '整个掩码位于服务区 o004 内的已标注车辆中，哪辆车的中心距离服务区 o005 的中心最近？', ['containment', 'distance'], 'contained_nearest', {'container_id': 'o004', 'reference_id': 'o005', 'category': 'vehicle'}, ['o001', 'o002', 'o003', 'o004'], combo=True)
    add('C07', '18404', '整个掩码位于服务区 o004 内的已标注车辆中，哪辆车的掩码面积最大？', ['containment', 'area'], 'contained_largest_mask_area', {'container_id': 'o004', 'category': 'vehicle'}, ['o001', 'o002', 'o003', 'o004'], combo=True)
    add('C08', '06113', '与立交桥 o003 部分重叠、且中心位于它上方的已标注服务区有几处？', ['overlap', 'direction'], 'directional_partial_overlap_count', {'reference_id': 'o003', 'category': 'expresswayservicearea', 'direction': 'above'}, ['o001', 'o002', 'o003'], 'count', combo=True)
    add('C09', '18404', '列出中心位于服务区 o005 上方、且整个掩码与该服务区完全相离的已标注车辆编号。', ['disjoint', 'direction'], 'directional_disjoint_filter', {'reference_id': 'o005', 'category': 'vehicle', 'direction': 'above'}, ['o001', 'o002', 'o003', 'o005'], combo=True)
    return result


def main():
    native_splits = {}
    for split in ['train', 'val', 'test']:
        for iid in (SOURCE / 'ImageSets/Main' / f'{split}.txt').read_text().splitlines():
            assert iid not in native_splits
            native_splits[iid] = split
    with (SOURCE / 'samples_650/images_category/classification.csv').open(encoding='utf-8-sig') as stream:
        prior650 = {row['image_id'] for row in csv.DictReader(stream)}
    prior50 = {json.loads(line)['sample_id'].split('-')[-1]
               for line in (ROOT.parent / 'DIOR_center_relative_50/inputs.jsonl').read_text().splitlines()}
    scenes = {iid: load_scene(iid, native_splits, prior650, prior50) for iid in IMAGE_IDS}
    questions = tasks()
    gold = [compute_answer(task, scenes) for task in questions if not task['required_masks']]
    assert len(questions) == 36 and len(gold) == 18
    branch_counts = Counter(task['primary_branch'] for task in questions if task['task_kind'] == 'diagnostic')
    assert branch_counts == {branch: 3 for branch in BRANCHES}
    save_jsonl(ROOT / 'questions_draft.jsonl', questions)
    save_jsonl(ROOT / 'ground_truth_draft.jsonl', gold)

    required = sorted({(mask['image_id'], mask['object_id']) for task in questions for mask in task['required_masks']})
    requests = []
    for iid, oid in required:
        obj = node(scenes, iid, oid)
        cat = obj['category']
        kind = 'functional_region' if cat == 'expresswayservicearea' else 'object_footprint'
        if cat in ['tenniscourt', 'basketballcourt']:
            instructions = '按比赛场地外边线围成的完整区域标注，包含边线；外围缓冲区、护网、相邻步道不计入。'
        elif cat == 'expresswayservicearea':
            instructions = '按可辨认的围界、道路或设施边界标注服务区完整区域，包含区域内车辆、建筑等对象所占位置；允许与独立对象掩码重叠。不能依据题目预期答案扩张边界。'
        elif cat == 'storagetank':
            instructions = '标注该罐体可见本体的完整投影，排除阴影、连接管道和周边地面；保持原 XML 的实例粒度。'
        else:
            instructions = '标注该实例可见本体的完整投影，排除阴影和相邻对象，不推测不可见轮廓；若实例或边界无法确定，反馈换图。'
        requests.append({'image_id': iid, 'object_id': oid, 'category': cat, 'category_zh': obj['category_zh'],
                         'bbox_hint_only': obj['bbox'], 'mask_kind': kind,
                         'image': f'samples/{iid}/original.jpg',
                         'suggested_mask_path': f'masks/{iid}/{oid}.png',
                         'status': 'awaiting_user_annotation', 'instructions': instructions,
                         'used_by_task_ids': [q['task_id'] for q in questions if any(
                             m['image_id'] == iid and m['object_id'] == oid for m in q['required_masks'])]})
    assert len(requests) == 17
    contract = {'annotation_source': 'user-provided independent instance/region masks',
                'required_shape': 'same height and width as original image; no resizing or image generation',
                'preferred_encoding': 'single-channel binary PNG, 0=background and 1 or 255=foreground',
                'alternative_encodings': 'RLE or polygons are acceptable if original pixel coordinates and instance IDs are retained; importer to be aligned when supplied',
                'mask_area': 'count foreground pixels, in square pixels',
                'overlap': 'independent masks may overlap; do not merge them into an exclusive class-ID image',
                'missing_mask': 'missing data; never an all-background negative label',
                'human_review': 'all submitted masks and final questions need per-instance/per-question review',
                'example_12746': 'format example only; explicitly excluded from ground truth',
                'requests': requests}
    save_json(ROOT / 'mask_requests.json', contract)
    save_json(ROOT / 'mask_manifest_template.json', {'status': 'awaiting_user_masks', 'masks': [
        {'image_id': r['image_id'], 'object_id': r['object_id'], 'mask_path': r['suggested_mask_path'],
         'annotation_status': 'pending', 'review_notes': ''} for r in requests]})
    with (ROOT / 'mask_requests.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=['image_id', 'object_id', 'category_zh', 'mask_kind', 'bbox_hint_only', 'suggested_mask_path', 'instructions'])
        writer.writeheader()
        for request in requests:
            writer.writerow({key: json.dumps(request[key], ensure_ascii=False) if key == 'bbox_hint_only' else request[key] for key in writer.fieldnames})
    for iid in {r['image_id'] for r in requests}:
        (ROOT / 'masks' / iid).mkdir(parents=True, exist_ok=True)

    design = {'status': 'preparation_draft_not_a_completed_benchmark', 'planned_task_count': 36,
              'diagnostic_per_branch': 3, 'combination_task_count': 9, 'branches': BRANCHES,
              'scope': 'single-image, basic difficulty; high-quality question preparation before downstream/upstream evaluation',
              'semantic_diagnostics': 'category reading/filtering/entity-binding baselines with provided GT; not visual recognition measurements',
              'object_scope': 'all original XML objects are retained; questions refer to annotated objects in this scene only',
              'coordinates': 'original HBB pixels; x right, y down; centers from (xmin+xmax)/2 and (ymin+ymax)/2',
              'direction': 'strict center comparisons; cardinal directions are half-planes; diagonals are conjunctions',
              'distance': 'unrounded Euclidean HBB-center distance; round only when question requests a numeric answer',
              'orientation': {'source': 'longest edge of matched GT OBB, modulo 180 degrees', 'parallel_tolerance_deg': 10,
                              'perpendicular_tolerance_deg': 10, 'minimum_axis_aspect_ratio': 1.5,
                              'policy': 'exclude near-square or ambiguous axes and borderline angles; no head/tail inference'},
              'area': 'foreground-pixel count of human-reviewed independent masks; court extent is the playing boundary',
              'topology': {'containment': 'every foreground pixel of A lies in complete region B; proper containment; choose clear interior margins',
                           'disjoint': 'no shared foreground pixels and a clear separating gap; touching/borderline cases excluded',
                           'partial_overlap': 'positive intersection, with pixels of A outside B and pixels of B outside A',
                           'source_policy': 'derive from independently annotated masks; HBB intersection is candidate screening only'},
              'ambiguity_policy': 'reject missing/ambiguous references, empty target tasks, ties, severe occlusion or unclear region boundaries; valid false Boolean answers remain admissible',
              'mask_dependent_tasks': 'do not assign answers before masks arrive; revise or replace candidates if real masks do not support the intended diagnostic',
              'area_selection': 'rank/comparison questions need clear area differences after masks arrive; never infer area truth from bounding boxes',
              'reused_images': 'multiple questions may share a scene; preserve scene IDs for any later image-grouped evaluation split',
              'evaluation_integration': 'deferred; no agent code, existing datasets or existing experimental results are changed'}
    save_json(ROOT / 'design.json', design)
    save_json(ROOT / 'source_selection.json', {
        'selected_image_ids': IMAGE_IDS,
        'visual_screening': 'assistant inspected the original images; final human review remains pending',
        'mask_scene_notes': {'03308': 'Two large, separated tanks; clear size difference. Mask areas remain unknown.',
                             '12091': 'One complete basketball court and six tennis courts; use playing boundaries.',
                             '18404': 'Two service areas and three annotated vehicles; containment/disjoint truth awaits complete region masks.',
                             '06113': 'Two service areas linked by a crossing structure; partial overlap is a candidate requiring independent region-mask confirmation.'},
        'rejected_or_deprioritized': {'06232': 'Adjacent rotated courts: HBB overlap does not establish court overlap.',
                                     '01800': 'Adjacent courts, plus occlusion; not adopted as positive overlap evidence.',
                                     '10766': 'Multiple court markings and tree occlusion complicate the basic pilot.',
                                     '00261': 'Tanks have vegetation/occlusion near boundaries; clearer 03308 preferred.',
                                     '03590': 'Lower contrast; clearer service-area scene preferred.'},
        'overlap_screening': {'source_xml_count': 23463, 'box_intersection_is_not_ground_truth': True},
        'scenes': [{key: value for key, value in scene.items() if key != 'objects'} for scene in scenes.values()]})

    review = ['<!doctype html><meta charset="utf-8"><title>DIOR 首批题目制作草案</title>',
              '<style>body{font:16px/1.6 sans-serif;max-width:1100px;margin:32px auto;padding:0 20px}svg{max-width:800px;width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{padding:8px;border:1px solid #ccc;text-align:left}.pending{color:#9b5000}code{font-size:14px}</style>',
              '<h1>DIOR 首批题目制作草案</h1><p>36 道题，6 张图片；18 道已有 XML 计算答案草稿，18 道等待用户提供掩码。全部题目尚待人工复核。这不是已完成的数据集。</p>',
              '<p>需补 4 张图中 17 个独立掩码。青色框标出需要掩码的对象；框只用于定位，不作为面积或拓扑真值。06113 的部分重叠仅为候选，必须由真实区域掩码验证。</p>',
              '<p><a href="mask_requests.csv">掩码清单 CSV</a> · <a href="mask_requests.json">标注要求 JSON</a> · <a href="questions_draft.jsonl">36 道题草案</a></p>']
    for iid, scene in scenes.items():
        wanted = {r['object_id'] for r in requests if r['image_id'] == iid}
        svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800">', '<image href="original.jpg" width="800" height="800"/>']
        for obj in scene['objects']:
            x1, y1, x2, y2 = obj['bbox']
            color = '#00ffff' if obj['id'] in wanted else '#ffd166'
            label = html.escape(obj['id'] + ' ' + obj['category_zh'])
            svg.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" fill="none" stroke="{color}" stroke-width="2"/>')
            svg.append(f'<text x="{x1}" y="{max(15,y1-4)}" fill="{color}" stroke="#111" stroke-width="3" paint-order="stroke" font-size="14">{label}</text>')
        svg.append('</svg>')
        (ROOT / 'samples' / iid / 'annotation_guide.svg').write_text('\n'.join(svg))
        review.append(f'<h2>{iid}（原生 {scene["native_split"]}，{len(scene["objects"])} 个 XML 对象，需 {len(wanted)} 个掩码）</h2>')
        review.append(f'<object data="samples/{iid}/annotation_guide.svg" type="image/svg+xml" width="800" height="800"></object>')
        review.append('<table><tr><th>题号</th><th>问题</th><th>状态</th></tr>')
        for task in [q for q in questions if q['image_id'] == iid]:
            status = '待掩码、待复核' if task['required_masks'] else 'XML 答案草稿、待复核'
            review.append(f'<tr><td>{task["task_id"]}</td><td>{html.escape(task["question"])}</td><td class="pending">{status}</td></tr>')
        review.append('</table>')
    (ROOT / 'review.html').write_text('\n'.join(review))
    files = [p for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name != 'manifest.json' and 'masks' not in p.relative_to(ROOT).parts]
    save_json(ROOT / 'manifest.json', {'status': 'preparation_draft_not_a_completed_benchmark',
              'question_count': len(questions), 'unique_image_count': len(scenes),
              'diagnostic_branch_counts': dict(branch_counts), 'combination_count': 9,
              'source_computed_answer_draft_count': len(gold), 'awaiting_mask_answer_count': len(questions)-len(gold),
              'required_mask_count': len(requests), 'required_mask_image_count': len({r['image_id'] for r in requests}),
              'all_human_review_status': 'pending', 'created_by': 'prepare.py',
              'files': {str(p.relative_to(ROOT)): sha256(p) for p in files}})
    print(json.dumps({'questions': len(questions), 'source_answer_drafts': len(gold),
                      'mask_dependent_questions': len(questions)-len(gold), 'masks_requested': len(requests),
                      'mask_images': sorted({r['image_id'] for r in requests}), 'output': str(ROOT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
