#!/usr/bin/env python3
"""Prepare an isolated HBB-only diagnostic from the frozen stage-1 HBB observations.

CPU-only; no gold, new detections, planner, or inference. The observation-backed
native graph is built afresh, not filtered from the three-source graph. All
HBB detections and their original geometry/source assignments remain intact.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from wrj_scripts import prepare_exp8_unified as base
import yaml

FROZEN = ROOT / 'dataset/DIOR_unified_spatial/benchmark_77/versions/fixed_20261208_001'
OUT = ROOT / 'dataset/DIOR_unified_spatial/hbb_only_smoke4_20261208_001'
EXPECTED = ['dior-center-11896', 'dior-center-12011', 'dior-center-12091', 'dior-center-12129']
TOOL = 'hbb_detect'


def require(valid, message):
    if not valid:
        raise ValueError(message)


def main():
    if OUT.exists():
        raise FileExistsError(f'Refusing to overwrite diagnostic: {OUT}')
    manifest_path = FROZEN / 'manifest.json'
    collection_path = FROZEN / 'collection_manifest.json'
    frozen = base.read_json(manifest_path)
    collection = base.read_json(collection_path)
    plan = base.read_json(FROZEN / 'plan.json')
    frozen_hash = base.sha256(manifest_path)
    collection_hash = base.sha256(collection_path)
    require(frozen.get('status') == 'frozen' and collection.get('status') == 'collected'
            and frozen.get('version_id') == collection.get('version_id') == FROZEN.name
            and frozen.get('gold_read') is False and collection.get('gold_read') is False
            and not collection.get('image_errors'), 'Expected complete, no-gold frozen source')
    require(collection_hash == frozen['collection_manifest_sha256'], 'Frozen collection manifest digest differs')
    for key, file in [('queries_sha256','queries.jsonl'), ('images_sha256','images.jsonl'),
                      ('graphs_sha256','graphs.jsonl')]:
        require(base.sha256(FROZEN / file) == frozen[key], f'Frozen {file} digest differs')
    for key, file in [('queries_sha256','queries.jsonl'), ('images_sha256','images.jsonl'),
                      ('capabilities_sha256','capabilities.json'), ('plan_sha256','plan.json'),
                      ('config_snapshot_sha256','spatial_v2.yaml')]:
        require(base.sha256(FROZEN / file) == collection[key], f'Collection {file} digest differs')
    code_hashes = base.source_hashes()
    require(code_hashes == frozen['config_and_code_sha256'] == collection['config_and_code_sha256']
            == plan['config_and_code_sha256'], 'Native code and config hashes differ from frozen source')
    require(collection['config_snapshot_sha256'] == base.sha256(base.CONFIG), 'Live config differs from frozen snapshot')
    require(collection['preparer_sha256'] == frozen['preparer_sha256'] == base.sha256(Path(base.__file__)),
            'Original producer script digest differs')
    cfg = yaml.safe_load((FROZEN / 'spatial_v2.yaml').read_text(encoding='utf-8'))
    for key in ('fusion_iou_threshold', 'spatial_policy'):
        require(collection[key] == frozen[key] == cfg[key], f'Frozen graph policy differs: {key}')
    require(collection['tool_order'] == list(base.TOOLS) and collection['fixed_arguments'] == base.FIXED_ARGUMENTS,
            'Frozen collection tool call configuration differs')
    capabilities = base.read_json(FROZEN / 'capabilities.json')
    require(set(capabilities) == set(base.TOOLS), 'Frozen tool capability coverage differs')
    queries = base.read_rows(FROZEN / 'queries.jsonl')[:4]
    query_lines = (FROZEN / 'queries.jsonl').read_text(encoding='utf-8').splitlines(keepends=True)[:4]
    require([q['sample_id'] for q in queries] == EXPECTED and not any(q['requires_masks'] for q in queries),
            'Wrong public query subset')
    images = {i['image_id']: i for i in base.read_rows(FROZEN / 'images.jsonl')}
    source_per_image = {i['image_id']: i for i in collection['observations']}
    require(len(source_per_image) == len(collection['observations']) == len(images) == collection['image_count']
            and set(images) == set(source_per_image), 'Frozen collection/image coverage mismatch')
    graphs, image_rows, audits = [], [], []
    all_obs_hashes, all_artifact_hashes = {}, {}
    for q in queries:
        iid, sid = q['image_id'], q['sample_id']
        image = images[iid]
        item = source_per_image[iid]
        require(item['image_sha256'] == image['image_sha256'] and item['tools'] == list(base.TOOLS),
                f'Collection image identity or tool coverage mismatch: {iid}')
        image_path = (ROOT / image['image_path']).resolve(strict=True)
        require(base.sha256(image_path) == image['image_sha256'], f'Image digest differs: {iid}')
        obs_path = FROZEN / 'observations' / iid / (TOOL + '.json')
        rel = base.relative_to(obs_path, FROZEN)
        require(rel in item['files_sha256'], f'Missing HBB observation digest: {iid}')
        obs_hash = item['files_sha256'][rel]
        artifact_prefix = f'observations/{iid}/artifacts/{TOOL}/'
        artifacts = {k:v for k,v in item['files_sha256'].items() if k.startswith(artifact_prefix)}
        require(bool(artifacts), f'Missing HBB artifact trace: {iid}')
        base.check_file_hashes(FROZEN, {rel:obs_hash, **artifacts})
        obs = base.read_json(obs_path)
        base.verify_observation(image, TOOL, obs, capabilities[TOOL])
        nodes = spatial_nodes([obs], collection['fusion_iou_threshold'])
        graph = build_spatial_graph(nodes, policy=collection['spatial_policy'], measurement_sources=[TOOL],
                                    image_size=image['image_size'], iou_threshold=collection['fusion_iou_threshold'])
        validate_spatial_graph(graph, image['image_size']['width'], image['image_size']['height'])
        raw_by_id = {d['source_id']:d for d in obs['detections']}
        require(len(graph['E']) == len(raw_by_id), f'HBB graph dropped/duplicated detections: {iid}')
        used_ids = set()
        for node in graph['E']:
            source = node['provenance']['source_id']
            detection = raw_by_id[source]
            require(node['category'] == detection['category'] and node['bbox'] == detection['bbox']
                    and node['attributes']['confidence'] == detection['confidence'], f'Changed HBB geometry: {iid}/{source}')
            require(node['attributes']['axis_status'] == 'missing'
                    and 'area_px2' not in node['attributes'] and 'obb_corners' not in node['attributes'],
                    f'Invented mask or OBB attributes: {iid}/{source}')
            require(source not in used_ids, f'Duplicate HBB node source: {iid}/{source}')
            used_ids.add(source)
        relations = Counter(e['relation'] for e in graph['V'])
        require(set(relations) <= {'left','right','above','below','dist_center_px','dist_box_px'},
                f'Invented mask or OBB relation: {iid}')
        base.check_file_hashes(FROZEN, {rel:obs_hash, **artifacts})
        all_obs_hashes[rel] = obs_hash
        all_artifact_hashes.update(artifacts)
        graphs.append({'image_id':iid, 'TEXT':graph})
        image_rows.append(image)
        audits.append({'image_id':iid, 'sample_id':sid, 'image_sha256':image['image_sha256'],
                       'source_observation_relative_path':rel, 'source_observation_sha256':obs_hash,
                       'source_artifacts_sha256':artifacts, 'source_model_sha256':obs['model_sha256'],
                       'source_parameters':obs['parameters'], 'hbb_detection_count':len(obs['detections']),
                       'graph_node_count':len(graph['E']), 'graph_edge_count':len(graph['V']),
                       'node_categories':dict(Counter(n['category'] for n in graph['E'])),
                       'relation_types':dict(relations), 'complete_original_hbb_detections_preserved':True})
    require(base.source_hashes() == code_hashes and base.sha256(manifest_path) == frozen_hash
            and base.sha256(collection_path) == collection_hash, 'Frozen source changed during construction')
    # No output files exist until each selected graph has been validated.
    OUT.mkdir(parents=True, exist_ok=False)
    base.immutable_write(OUT / 'graphs.jsonl', base.jsonl_text(graphs))
    base.immutable_write(OUT / 'queries.jsonl', ''.join(query_lines))
    base.immutable_write(OUT / 'images.jsonl', base.jsonl_text(image_rows))
    base.immutable_write(OUT / 'observation_audit.json', base.json_text(audits))
    manifest = {
        'status':'diagnostic_frozen', 'version_id':OUT.name, 'input_kind':'hbb_only_prediction_diagnostic',
        'created_at_utc':base.utc(), 'graph_schema':'spatial_v2', 'graph_count':4, 'image_count':4, 'query_count':4,
        'image_ids':[r['image_id'] for r in graphs], 'sample_ids':EXPECTED,
        'graphs_sha256':base.sha256(OUT/'graphs.jsonl'), 'queries_sha256':base.sha256(OUT/'queries.jsonl'),
        'images_sha256':base.sha256(OUT/'images.jsonl'), 'observation_audit_sha256':base.sha256(OUT/'observation_audit.json'),
        'source_frozen_manifest_path':str(manifest_path), 'source_frozen_manifest_sha256':frozen_hash,
        'source_collection_manifest_path':str(collection_path), 'source_collection_manifest_sha256':collection_hash,
        'source_hbb_observations_sha256':all_obs_hashes, 'source_hbb_artifacts_sha256':all_artifact_hashes,
        'config_and_code_sha256':code_hashes, 'preparer_sha256':base.sha256(Path(__file__)),
        'measurement_sources':[TOOL], 'spatial_policy':collection['spatial_policy'],
        'fusion_iou_threshold':collection['fusion_iou_threshold'], 'hbb_fixed_arguments':collection['fixed_arguments'][TOOL],
        'gold_read':False, 'query_specific_gold_read':False, 'detector_executed':False, 'planner_executed':False,
        'model_inference_performed':False,
        'scope':'CPU-only HBB prediction diagnostic. Native graphs rebuilt from all detections in the frozen original HBB observation; no filtering of the existing fused graph, new detector, live Planner, annotation/answer access, or invented OBB/mask. Not a full benchmark77 or live planner result.',
        'total_graph_nodes':sum(a['graph_node_count'] for a in audits),
        'total_graph_edges':sum(a['graph_edge_count'] for a in audits), 'per_image':audits,
    }
    base.immutable_write(OUT / 'manifest.json', base.json_text(manifest))
    print(base.json_text({'output':str(OUT), 'graphs':4, 'queries':4, 'total_E':manifest['total_graph_nodes'],
                          'total_V':manifest['total_graph_edges'],
                          'per_image':[(g['image_id'],len(g['TEXT']['E']),len(g['TEXT']['V'])) for g in graphs]}), end='')


if __name__ == '__main__':
    main()
