#!/usr/bin/env python3
"""Prepare an isolated four-image GT-HBB input diagnostic for Exp9.

Read every XML annotation object, not task answer labels. Build native spatial_v2
with the HBB observation slot as an explicitly documented annotation adapter.
No model, no detector, no OBB/mask synthesis, no changes to the frozen predictions.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from rs_agent.categories import canonical_category
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph

FROZEN = ROOT / 'dataset/DIOR_unified_spatial/benchmark_77/versions/fixed_20261208_001'
HISTORICAL = ROOT / 'dataset/DIOR_center_relative_50/full_graphs.jsonl'
OUT = ROOT / 'dataset/DIOR_unified_spatial/gt_hbb_smoke4_20261208_001'
XML_ROOT = Path('/data/lz/DIOR/Annotations/Horizontal Bounding Boxes')
EXPECTED = ['dior-center-11896', 'dior-center-12011', 'dior-center-12091', 'dior-center-12129']
ZH_TO_CANONICAL = {'棒球场':'baseballfield','网球场':'tenniscourt','田径场':'groundtrackfield',
                   '篮球场':'basketballcourt','车':'vehicle','船':'ship'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def write_rows(path, rows):
    path.write_text(''.join(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n' for row in rows), encoding='utf-8')


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def parse_annotation(path, image_id, image_size):
    annotation = ET.parse(path).getroot()
    assert annotation.findtext('filename') == image_id + '.jpg'
    assert {k:int(annotation.findtext('size/'+k)) for k in ('width','height')} == image_size
    detections, mapping = [], {}
    for index, obj in enumerate(annotation.findall('object'), 1):
        raw = obj.findtext('name')
        category = canonical_category(raw)
        assert not category.startswith('unmapped:'), raw
        bbox = [float(obj.findtext('bndbox/'+k)) for k in ('xmin','ymin','xmax','ymax')]
        assert 0 <= bbox[0] < bbox[2] <= image_size['width'] and 0 <= bbox[1] < bbox[3] <= image_size['height']
        graph_id = f'o{index:03d}'
        source_id = f'gt_xml:{image_id}:{graph_id}'
        # The graph protocol requires a numeric confidence. 1.0 is an annotation
        # adapter sentinel, not a model probability, documented in metadata.
        detections.append({'category':category,'bbox':bbox,'source_id':source_id,'confidence':1.0})
        mapping[source_id] = {'xml_object_index_1based':index,'xml_label':raw,'graph_id':graph_id,'bbox':bbox}
    assert detections
    return detections, mapping


def main():
    assert not OUT.exists(), f'Refuse overwrite: {OUT}'
    manifest_src = json.loads((FROZEN/'manifest.json').read_text())
    assert manifest_src['status'] == 'frozen'
    for file,field in [('queries.jsonl','queries_sha256'),('images.jsonl','images_sha256'),('graphs.jsonl','graphs_sha256')]:
        assert sha(FROZEN/file) == manifest_src[field]
    code_hashes = manifest_src['config_and_code_sha256']
    assert all(sha(ROOT/k) == v for k,v in code_hashes.items())
    query_lines = (FROZEN/'queries.jsonl').read_text(encoding='utf-8').splitlines(keepends=True)[:4]
    queries = [json.loads(line) for line in query_lines]
    assert [q['sample_id'] for q in queries] == EXPECTED and not any(q['requires_masks'] for q in queries)
    source_images = {r['image_id']:r for r in read_rows(FROZEN/'images.jsonl')}
    historical = {r['id']:json.loads(r['messages'][1]['content'])['TEXT']['E'] for r in read_rows(HISTORICAL) if r['id'] in EXPECTED}
    graphs, image_rows, audits = [], [], []
    for q in queries:
        iid, sid = q['image_id'], q['sample_id']
        image = source_images[iid]
        assert sha(ROOT/image['image_path']) == image['image_sha256']
        xml_path = XML_ROOT/f'{iid}.xml'
        xml_sha256 = sha(xml_path)
        size = image['image_size']
        detections, mapping = parse_annotation(xml_path, iid, size)
        # Same native producer as the prediction run. No tool is actually run;
        # only HBB geometry is represented via the protocol's hbb_detect slot.
        nodes = spatial_nodes([{'tool':'hbb_detect', 'status':'ok', 'detections':detections}],
                              iou_threshold=manifest_src['fusion_iou_threshold'])
        assert len(nodes) == len(detections)
        for n in nodes:
            [measurement] = n['measurements']
            original = mapping[measurement['detection']['source_id']]
            # Restore XML order/IDs, to align with the historical complete E.
            n['id'] = original['graph_id']
        nodes.sort(key=lambda n: int(n['id'][1:]))
        g = build_spatial_graph(nodes, policy=manifest_src['spatial_policy'],
                                measurement_sources=['hbb_detect'], image_size=size,
                                iou_threshold=manifest_src['fusion_iou_threshold'])
        g['metadata'].update(scope='all_xml_annotated_objects',
            upstream_coverage='complete_annotation_objects_not_certified_scene_truth',
            input_kind='gt_hbb_annotation_diagnostic',
            annotation_source={'dataset':'DIOR','path':str(xml_path),'sha256':xml_sha256,
                               'object_order':'complete original XML traversal'},
            detector_executed=False,
            confidence_semantics='1.0 annotation adapter sentinel, not detector probability',
            measurement_source_semantics='hbb_detect protocol slot represents only XML HBB annotations in this diagnostic; no detector observation')
        validate_spatial_graph(g, width=size['width'], height=size['height'])
        assert len(g['E']) == len(historical[sid])
        for node, old in zip(g['E'], historical[sid]):
            assert node['id'] == old['id'] and node['category'] == ZH_TO_CANONICAL[old['category']]
            assert node['bbox'] == old['bbox'] and node['center'] == old['center']
            assert node['attributes']['axis_status'] == 'missing' and 'area_px2' not in node['attributes'] and 'obb_corners' not in node['attributes']
            assert node['provenance']['source_id'] in mapping
        relations = Counter(e['relation'] for e in g['V'])
        assert set(relations) <= {'left','right','above','below','dist_center_px','dist_box_px'}
        assert sha(xml_path) == xml_sha256
        graphs.append({'image_id':iid,'TEXT':g})
        image_rows.append(image)
        audits.append({'image_id':iid,'sample_id':sid,'annotation_path':str(xml_path),'annotation_sha256':xml_sha256,
                       'annotation_object_count':len(detections),'graph_node_count':len(g['E']),'graph_edge_count':len(g['V']),
                       'node_categories':dict(Counter(n['category'] for n in g['E'])),
                       'relation_types':dict(relations),'historical_full_E_exact_match':True,
                       'annotation_id_mapping':list(mapping.values())})
    assert all(sha(ROOT/k) == v for k,v in code_hashes.items())
    OUT.mkdir(parents=True, exist_ok=False)
    write_rows(OUT/'graphs.jsonl', graphs)
    (OUT/'queries.jsonl').write_text(''.join(query_lines), encoding='utf-8')
    write_rows(OUT/'images.jsonl', image_rows)
    write_json(OUT/'annotation_audit.json', audits)
    write_json(OUT/'manifest.json', {'status':'diagnostic_frozen','version_id':OUT.name,
        'input_kind':'gt_hbb_annotation_diagnostic','created_at_utc':datetime.now(timezone.utc).isoformat(),
        'graph_schema':'spatial_v2','graph_count':4,'image_count':4,'query_count':4,
        'image_ids':[g['image_id'] for g in graphs], 'sample_ids':EXPECTED,
        'graphs_sha256':sha(OUT/'graphs.jsonl'),'queries_sha256':sha(OUT/'queries.jsonl'),
        'images_sha256':sha(OUT/'images.jsonl'),'annotation_audit_sha256':sha(OUT/'annotation_audit.json'),
        'source_frozen_manifest_path':str(FROZEN/'manifest.json'),'source_frozen_manifest_sha256':sha(FROZEN/'manifest.json'),
        'source_full_graphs_for_E_comparison':str(HISTORICAL),'source_full_graphs_sha256':sha(HISTORICAL),
        'annotation_files_sha256':{a['annotation_path']:a['annotation_sha256'] for a in audits},
        'config_and_code_sha256':code_hashes,'preparer_sha256':sha(Path(__file__)),
        'spatial_policy':manifest_src['spatial_policy'],'fusion_iou_threshold':manifest_src['fusion_iou_threshold'],
        'measurement_sources':['hbb_detect'],
        'measurement_source_semantics':'Native HBB protocol adapter carrying every original XML HBB; never actual detector observations. Confidence=1.0 required numeric annotation adapter sentinel only.',
        'query_specific_gold_read':False,'detector_executed':False,'model_inference_performed':False,
        'scope':'GT-HBB downstream-only diagnostic. Do not substitute for predicted fixed benchmark77. No OBB or mask attributes/relations invented.',
        'total_graph_nodes':sum(a['graph_node_count'] for a in audits),'total_graph_edges':sum(a['graph_edge_count'] for a in audits),
        'per_image':[ {k:v for k,v in a.items() if k!='annotation_id_mapping'} for a in audits ]})
    print(json.dumps({'output':str(OUT),'graphs':4,'queries':4,'total_E':sum(len(g['TEXT']['E']) for g in graphs),
                      'total_V':sum(len(g['TEXT']['V']) for g in graphs),'per_image':[(g['image_id'],len(g['TEXT']['E']),len(g['TEXT']['V'])) for g in graphs]}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
