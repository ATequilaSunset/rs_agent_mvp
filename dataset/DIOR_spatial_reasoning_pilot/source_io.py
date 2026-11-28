"""Preserve original DIOR imagery and match its separate annotation versions."""

import hashlib
import math
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment


CATEGORIES_ZH = {
    'airplane': '飞机', 'airport': '机场', 'baseballfield': '棒球场',
    'basketballcourt': '篮球场', 'bridge': '桥梁', 'chimney': '烟囱', 'dam': '水坝',
    'expresswayservicearea': '高速公路服务区', 'expresswaytollstation': '高速公路收费站',
    'golffield': '高尔夫球场', 'groundtrackfield': '田径场', 'harbor': '港口',
    'overpass': '立交桥', 'ship': '船', 'stadium': '体育场', 'storagetank': '储罐',
    'tenniscourt': '网球场', 'trainstation': '火车站', 'vehicle': '车辆', 'windmill': '风力发电机',
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def category(raw):
    return raw.lower().replace('-', '').replace('_', '').replace(' ', '')


def iou(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    aa, ab = (a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])
    union = aa + ab - intersection
    return intersection / union if union > 0 else 0


def load_scene(iid, source, destination, native_split, prior650, prior50):
    source = Path(source)
    image_path = source / ('JPEGImages-test' if native_split == 'test' else 'JPEGImages-trainval') / f'{iid}.jpg'
    hbb_path = source / 'Annotations/Horizontal Bounding Boxes' / f'{iid}.xml'
    obb_path = source / 'Annotations/Oriented Bounding Boxes' / f'{iid}.xml'
    annotation = ET.parse(hbb_path).getroot()
    with Image.open(image_path) as image:
        width, height = image.size
    assert (width, height) == (int(annotation.findtext('size/width')), int(annotation.findtext('size/height')))
    nodes = []
    for index, obj in enumerate(annotation.findall('object'), 1):
        bbox = [float(obj.findtext('bndbox/' + k)) for k in ['xmin', 'ymin', 'xmax', 'ymax']]
        assert 0 <= bbox[0] < bbox[2] <= width and 0 <= bbox[1] < bbox[3] <= height
        canonical = category(obj.findtext('name'))
        nodes.append({'id': f'o{index:03d}', 'xml_object_index_1based': index,
                      'source_category': obj.findtext('name'), 'category': canonical,
                      'category_zh': CATEGORIES_ZH[canonical], 'bbox': bbox,
                      'center': [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2],
                      'orientation_status': 'unavailable', 'axis_orientation_usable': False})
    oriented = []
    for index, obj in enumerate(ET.parse(obb_path).getroot().findall('object'), 1):
        box = obj.find('robndbox')
        quad = np.array([[float(box.findtext('x_' + c)), float(box.findtext('y_' + c))]
                         for c in ['left_top', 'right_top', 'right_bottom', 'left_bottom']])
        edges = np.roll(quad, -1, axis=0) - quad
        lengths = np.linalg.norm(edges, axis=1)
        assert min(lengths) > 0
        edge = edges[int(np.argmax(lengths))]
        oriented.append({'source_obb_index_1based': index, 'category': category(obj.findtext('name')),
                         'obb_corners': quad.tolist(),
                         'envelope': [*quad.min(axis=0).tolist(), *quad.max(axis=0).tolist()],
                         'axis_orientation_deg': math.degrees(math.atan2(edge[1], edge[0])) % 180,
                         'axis_aspect_ratio': float(max(lengths) / min(lengths))})
    matches = []
    for cat in sorted({n['category'] for n in nodes}):
        hs, rs = [n for n in nodes if n['category'] == cat], [n for n in oriented if n['category'] == cat]
        assert len(hs) == len(rs), (iid, cat, 'source HBB/OBB object-count mismatch')
        costs = np.array([[1 - iou(h['bbox'], r['envelope']) for r in rs] for h in hs])
        h_indices, r_indices = linear_sum_assignment(costs)
        for hi, ri in zip(h_indices, r_indices):
            h, r = hs[hi], rs[ri]
            overlap = 1 - float(costs[hi, ri])
            alternatives = [1 - float(costs[hi, j]) for j in range(len(rs)) if j != ri]
            accepted = overlap >= .5 and (not alternatives or overlap - max(alternatives) >= .1)
            if accepted:
                h.update({k: v for k, v in r.items() if k not in ['category', 'envelope']})
                h['orientation_status'] = 'source_matched'
                h['axis_orientation_usable'] = r['axis_aspect_ratio'] >= 1.5
                h['obb_match_envelope_iou'] = overlap
            else:
                h['orientation_status'] = 'HBB_OBB_geometry_mismatch_or_ambiguous'
            matches.append({'object_id': h['id'], 'candidate_source_obb_index_1based': r['source_obb_index_1based'],
                            'envelope_iou': overlap, 'accepted': bool(accepted)})
    folder = Path(destination) / 'samples' / iid
    folder.mkdir(parents=True, exist_ok=True)
    for src, name in [(image_path, 'original.jpg'), (hbb_path, 'annotation_hbb.xml'), (obb_path, 'annotation_obb.xml')]:
        target = folder / name
        if target.exists() and sha256(target) != sha256(src):
            raise ValueError(f'Refusing to overwrite a modified source copy: {target}')
        if not target.exists():
            shutil.copyfile(src, target)
    return {'image_id': iid, 'native_split': native_split, 'image_size': [width, height],
            'in_prior_samples650': iid in prior650, 'in_prior_center50': iid in prior50,
            'image': str(image_path), 'hbb_xml': str(hbb_path), 'obb_xml': str(obb_path),
            'image_sha256': sha256(image_path), 'hbb_sha256': sha256(hbb_path), 'obb_sha256': sha256(obb_path),
            'objects': nodes, 'supplemental_regions': [],
            'native_obb_objects': oriented,
            'obb_matching': 'category-constrained one-to-one envelope IoU; source XML row order is not shared',
            'obb_matches': matches, 'human_review_status': 'pending'}
