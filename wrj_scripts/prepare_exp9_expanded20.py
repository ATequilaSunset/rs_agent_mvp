#!/usr/bin/env python3
"""Freeze 20 selected task-tool prediction graphs from the original cached observations.

No GT, inference, planner, or detection; selected native observations are rebuilt
rather than graph-filtering the three-source baseline. The sole SR12 measurement
projection keeps original baseballfield SAM3 detections unchanged, after full
raw observation/guidance validation. Required but unavailable measurements remain
missing and cannot be manufactured from boxes or unrelated masks.
"""
from __future__ import annotations

import copy
import json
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
OUT = ROOT / 'dataset/DIOR_unified_spatial/expanded20_20261208_001'
# Explicit selected samples in their original public frozen order, not answer order.
HBB_IMAGE_IDS = ['12938','12995','14431','14525','15347','16236','17617',
                 '18655','18673','23241','20496','22071','22570']
PILOT_TASKS = ['SR02','SR08','SR10','SR12','SR15','SR17','SR28']
EXPECTED = ['dior-center-'+i for i in HBB_IMAGE_IDS] + ['dior-spatial-'+t for t in PILOT_TASKS]
SAMPLE_IDS = EXPECTED
SOURCE_TOOL_SELECTION = {
    **{i:['hbb_detect'] for i in HBB_IMAGE_IDS},
    '03308':['hbb_detect','segment_objects'],
    '06967':['hbb_detect','obb_detect'],
    '07674':['hbb_detect','obb_detect'],
    '12011':['hbb_detect','segment_objects'],
    '12129':['hbb_detect','segment_objects'],
    '12301':['obb_detect'],
    '17162':['obb_detect'],
}
TASK_FAMILIES = {
    **{i:'hbb' for i in HBB_IMAGE_IDS},
    '03308':'sam3','06967':'sam3','07674':'obb','12011':'sam3',
    '12129':'sam3','12301':'obb','17162':'obb',
}
MASK_CATEGORIES = {'03308':{'storagetank'}, '12011':{'baseballfield'}, '12129':{'ship'}}
SOURCE_SEGMENTATION_CATEGORY_PROJECTION = {'12011':['baseballfield']}
REQUESTED_UNAVAILABLE = {
    '06967':{'task_id':'SR08','tool':'segment_objects','required_categories':['bridge','river_corridor'],
             'reason':'Frozen HBB contains only dam guidance and cached SAM3 covers only dam; relevant bridge/river-corridor masks unavailable. OBB supplies detected bridge geometry but not mask area. No unrelated mask or fabricated overlap supplied.'},
    '07674':{'task_id':'SR10','tool':'obb_detect','required_measurement':'bridge long axes',
             'reason':'Frozen OBB call succeeded but returned zero detections; HBB bridge boxes are retained without invented axes.'},
}


def require(valid, message):
    if not valid:
        raise ValueError(message)


def project_selected_observation(iid, obs):
    """Do not mutate source observation; keep only task-relevant cached masks in SR12.

    This is a projection of saved detections, NOT an invocation of the original
    SAM3 parameters with a narrower category list. Preserve the original source
    ids, mask paths, raw box-prompt/guidance parameters, and all measurement values.
    """
    wanted = SOURCE_SEGMENTATION_CATEGORY_PROJECTION.get(iid)
    if obs['tool'] != 'segment_objects' or wanted is None:
        return obs
    projected = copy.deepcopy(obs)
    projected['detections'] = [d for d in projected['detections'] if d['category'] in wanted]
    return projected


def raw_observation(image, item, tool, capabilities, hbb=None):
    iid = image['image_id']
    obs_path = FROZEN / 'observations' / iid / (tool+'.json')
    rel = base.relative_to(obs_path, FROZEN)
    require(rel in item['files_sha256'], f'Missing {tool} observation digest: {iid}')
    obs_hash = item['files_sha256'][rel]
    artifact_prefix = f'observations/{iid}/artifacts/{tool}/'
    artifacts = {k:v for k,v in item['files_sha256'].items() if k.startswith(artifact_prefix)}
    if tool != 'obb_detect':
        require(bool(artifacts), f'Missing {tool} artifact trace: {iid}')
    base.check_file_hashes(FROZEN, {rel:obs_hash, **artifacts})
    obs = base.read_json(obs_path)
    base.verify_observation(image, tool, obs, capabilities[tool], hbb=hbb)
    for d in obs['detections']:
        if tool == 'segment_objects':
            require(d.get('mask_path') and base.relative_to(d['mask_path'], FROZEN) in artifacts,
                    f'Missing hashed original segmentation mask: {iid}')
    return obs, rel, obs_hash, artifacts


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
    for key in ('fusion_iou_threshold','spatial_policy'):
        require(collection[key] == frozen[key] == cfg[key], f'Frozen graph policy differs: {key}')
    require(collection['tool_order'] == list(base.TOOLS) and collection['fixed_arguments'] == base.FIXED_ARGUMENTS,
            'Frozen collection tool call configuration differs')
    capabilities = base.read_json(FROZEN / 'capabilities.json')
    require(set(capabilities) == set(base.TOOLS), 'Frozen tool capability coverage differs')
    queries = [q for q in base.read_rows(FROZEN / 'queries.jsonl') if q['sample_id'] in EXPECTED]
    query_lines = [line for line in (FROZEN / 'queries.jsonl').read_text(encoding='utf-8').splitlines(keepends=True)
                   if line.strip() and json.loads(line)['sample_id'] in EXPECTED]
    require([q['sample_id'] for q in queries] == EXPECTED, 'Wrong public query subset or order')
    require([q['image_id'] for q in queries] == list(SOURCE_TOOL_SELECTION),
            'Wrong public image order or duplicated image or tool selection')
    require(Counter(q['source_dataset'] for q in queries) == {'center50':13,'pilot27':7},
            'Expected 13 Center50 and 7 Pilot27 public queries')
    require(all(q['requires_masks'] == (TASK_FAMILIES[q['image_id']] == 'sam3') for q in queries),
            'Selected task family differs from query measurement requirements')
    require(all(('segment_objects' in SOURCE_TOOL_SELECTION[q['image_id']])
                == (q['requires_masks'] and q['image_id'] != '06967') for q in queries),
            'Incorrect mask source allocation')
    require(len(queries) == len(set(q['image_id'] for q in queries)) == 20, 'Expects exactly 20 distinct images')
    images = {i['image_id']:i for i in base.read_rows(FROZEN / 'images.jsonl')}
    source_per_image = {i['image_id']:i for i in collection['observations']}
    require(len(source_per_image) == len(collection['observations']) == len(images) == collection['image_count']
            and set(images) == set(source_per_image), 'Frozen collection/image coverage mismatch')
    graphs, image_rows, audits = [], [], []
    all_obs_hashes, all_artifact_hashes = {}, {}
    excluded_observation_audit = {}
    for iid, tools in SOURCE_TOOL_SELECTION.items():
        image = images[iid]
        item = source_per_image[iid]
        require(item['image_sha256'] == image['image_sha256'] and item['tools'] == list(base.TOOLS),
                f'Collection image identity or tool coverage mismatch: {iid}')
        image_path = (ROOT / image['image_path']).resolve(strict=True)
        require(base.sha256(image_path) == image['image_sha256'], f'Image digest differs: {iid}')
        observations, obs_hashes, artifact_hashes, source_summaries = [], {}, {}, []
        hbb = None
        for tool in tools:
            obs, rel, obs_hash, artifacts = raw_observation(image, item, tool, capabilities, hbb=hbb)
            if tool == 'hbb_detect':
                hbb = obs
            selected = project_selected_observation(iid, obs)
            if tool == 'segment_objects':
                require({d['category'] for d in selected['detections']} == MASK_CATEGORIES[iid],
                        f'Projected SAM3 categories differ from task scope: {iid}')
                if iid not in SOURCE_SEGMENTATION_CATEGORY_PROJECTION:
                    require(set(obs['parameters']['categories']) == MASK_CATEGORIES[iid],
                            f'Raw SAM3 categories differ from task scope: {iid}')
                else:
                    require(set(obs['parameters']['categories']) > MASK_CATEGORIES[iid]
                            and selected['detections'] == [d for d in obs['detections']
                                                           if d['category'] in MASK_CATEGORIES[iid]],
                            f'SR12 mask projection not exact: {iid}')
            observations.append(selected)
            obs_hashes[rel] = obs_hash
            artifact_hashes.update(artifacts)
            source_summaries.append({'tool':tool,'source_observation_relative_path':rel,
                                     'source_observation_sha256':obs_hash,'source_artifacts_sha256':artifacts,
                                     'source_model_sha256':obs['model_sha256'],'source_parameters':obs['parameters'],
                                     'source_detection_count':len(obs['detections']),
                                     'source_categories':dict(Counter(d['category'] for d in obs['detections'])),
                                     'selected_detection_count':len(selected['detections']),
                                     'selected_categories':dict(Counter(d['category'] for d in selected['detections'])),
                                     'category_projection':SOURCE_SEGMENTATION_CATEGORY_PROJECTION.get(iid)
                                         if tool == 'segment_objects' else None,
                                     'selected_source_ids':[d['source_id'] for d in selected['detections']],
                                     'omitted_source_ids':[d['source_id'] for d in obs['detections']
                                                           if d['source_id'] not in {x['source_id'] for x in selected['detections']}],
                                     'source_observation_unmodified':True})
        # Verify unavailable measurement evidence explicitly; omitted irrelevant SAM3
        # remains outside the graph and selected provenance digest sets.
        if iid == '06967':
            require({d['category'] for d in hbb['detections']} == {'dam'}, 'SR08 HBB guide scope changed')
            excluded, rel, digest, artifacts = raw_observation(image, item, 'segment_objects', capabilities, hbb=hbb)
            require(set(excluded['parameters']['categories']) == {'dam'}
                    and {d['category'] for d in excluded['detections']} == {'dam'},
                    'SR08 required masks are not actually absent')
            require(any(d['category'] == 'bridge' for o in observations if o['tool']=='obb_detect'
                        for d in o['detections']), 'SR08 bridge OBB geometry absent')
            excluded_observation_audit[iid] = {'tool':'segment_objects','source_observation_relative_path':rel,
                                              'source_observation_sha256':digest,'source_artifacts_sha256':artifacts,
                                              'source_categories':dict(Counter(d['category'] for d in excluded['detections'])),
                                              'selected_for_graph':False,'reason':REQUESTED_UNAVAILABLE[iid]['reason']}
            base.check_file_hashes(FROZEN, {rel:digest, **artifacts})
        if iid == '07674':
            require(any(d['category'] == 'bridge' for d in hbb['detections'])
                    and next(o for o in observations if o['tool']=='obb_detect')['detections'] == [],
                    'SR10 OBB-empty coverage condition changed')
        nodes = spatial_nodes(observations, collection['fusion_iou_threshold'])
        graph = build_spatial_graph(nodes, policy=collection['spatial_policy'], measurement_sources=tools,
                                    image_size=image['image_size'], iou_threshold=collection['fusion_iou_threshold'])
        validate_spatial_graph(graph, image['image_size']['width'], image['image_size']['height'])
        require(graph['metadata']['measurement_sources'] == tools, 'Graph tool provenance differs')
        raw_by_id = {(o['tool'],d['source_id']):d for o in observations for d in o['detections']}
        used_ids = set()
        for node in graph['E']:
            source_names = []
            for m in node['provenance']['measurements']:
                source = (m['tool'],m['source_id'])
                require(source not in used_ids, f'Duplicate measurement source: {iid}/{source}')
                detection = raw_by_id[source]
                require(node['category'] == detection['category'] and m['bbox'] == detection['bbox']
                        and m['confidence'] == detection['confidence'], f'Changed raw measurement geometry: {iid}/{source}')
                used_ids.add(source)
                source_names.append(m['tool'])
            attrs = node['attributes']
            require(('area_px2' in attrs) == ('segment_objects' in source_names),
                    f'Absent mask or invented mask area: {iid}/{node["id"]}')
            if 'obb_detect' not in source_names:
                require(attrs['axis_status'] == 'missing' and 'obb_corners' not in attrs,
                        f'Invented OBB geometry: {iid}/{node["id"]}')
        require(used_ids == set(raw_by_id), f'Graph dropped selected raw source measurements: {iid}')
        relations = Counter(e['relation'] for e in graph['V'])
        if iid in ('06967','07674'):
            require(not any('area_px2' in n['attributes'] for n in graph['E']), 'Invented missing SAM3 measurement')
        if iid == '07674':
            require(not any(n['attributes']['axis_status'] == 'valid' for n in graph['E'])
                    and 'axis_angle_difference' not in relations, 'Invented unavailable OBB axes')
        base.check_file_hashes(FROZEN, {**obs_hashes, **artifact_hashes})
        all_obs_hashes.update(obs_hashes)
        all_artifact_hashes.update(artifact_hashes)
        graphs.append({'image_id':iid,'TEXT':graph})
        image_rows.append(image)
        audits.append({'image_id':iid,'sample_ids':[q['sample_id'] for q in queries if q['image_id']==iid],
                       'image_sha256':image['image_sha256'],'task_family':TASK_FAMILIES[iid],
                       'source_tools':tools,'sources':source_summaries,
                       'graph_node_count':len(graph['E']),'graph_edge_count':len(graph['V']),
                       'node_categories':dict(Counter(n['category'] for n in graph['E'])),
                       'relation_types':dict(relations),'complete_selected_source_detections_preserved':True,
                       'requested_unavailable':REQUESTED_UNAVAILABLE.get(iid),
                       'excluded_observation':excluded_observation_audit.get(iid)})
    require(base.source_hashes() == code_hashes and base.sha256(manifest_path) == frozen_hash
            and base.sha256(collection_path) == collection_hash, 'Frozen source changed during construction')
    OUT.mkdir(parents=True, exist_ok=False)
    base.immutable_write(OUT/'graphs.jsonl',base.jsonl_text(graphs))
    base.immutable_write(OUT/'queries.jsonl',''.join(query_lines))
    base.immutable_write(OUT/'images.jsonl',base.jsonl_text(image_rows))
    base.immutable_write(OUT/'observation_audit.json',base.json_text(audits))
    manifest = {
        'status':'diagnostic_frozen','version_id':OUT.name,'input_kind':'task_tool_selected_expanded_prediction_diagnostic',
        'created_at_utc':base.utc(),'graph_schema':'spatial_v2','graph_count':len(graphs),
        'image_count':len(image_rows),'query_count':len(queries),'image_ids':[r['image_id'] for r in graphs],
        'sample_ids':EXPECTED,'task_ids':[q['task_id'] for q in queries],
        'graphs_sha256':base.sha256(OUT/'graphs.jsonl'),'queries_sha256':base.sha256(OUT/'queries.jsonl'),
        'images_sha256':base.sha256(OUT/'images.jsonl'),'observation_audit_sha256':base.sha256(OUT/'observation_audit.json'),
        'source_frozen_manifest_path':str(manifest_path),'source_frozen_manifest_sha256':frozen_hash,
        'source_collection_manifest_path':str(collection_path),'source_collection_manifest_sha256':collection_hash,
        'source_tool_selection':SOURCE_TOOL_SELECTION,'source_observations_sha256':all_obs_hashes,
        'source_artifacts_sha256':all_artifact_hashes,'source_segmentation_category_projection':SOURCE_SEGMENTATION_CATEGORY_PROJECTION,
        'requested_unavailable':REQUESTED_UNAVAILABLE,'excluded_observation_audit':excluded_observation_audit,
        'task_families':TASK_FAMILIES,'task_family_counts':dict(Counter(TASK_FAMILIES.values())),
        'selection_note':'13 Center50 HBB tasks span larger/medium/smaller graphs; seven unseen Pilot27 questions cover 3 OBB and 4 SAM3 task families including missing measurements. All 20 selected image ids within this batch are distinct. 03308,12011,12129 were observed in previous diagnostics but tasks SR02,SR12,SR15 are new. Selection based on public query and cached measurement availability/complexity, not GT or model outcomes.',
        'config_and_code_sha256':code_hashes,'preparer_sha256':base.sha256(Path(__file__)),
        'measurement_sources':list(base.TOOLS),'spatial_policy':collection['spatial_policy'],
        'fusion_iou_threshold':collection['fusion_iou_threshold'],'fixed_arguments':collection['fixed_arguments'],
        'gold_read':False,'query_specific_gold_read':False,'detector_executed':False,'planner_executed':False,
        'model_inference_performed':False,
        'scope':'CPU-only cached task-tool-selected native prediction graphs. Retain every selected raw measurement with native geometry, not a graph slice of the unified graph. Only SR12 projects existing SAM3 detections by task-required baseballfield category, without changing the original raw observation or any measurement. SR08 and SR10 have explicitly unavailable relevant measurements; no fabricated mask/angle geometry. No new detection, live Planner, model inference or annotation/answer access.',
        'total_graph_nodes':sum(a['graph_node_count'] for a in audits),
        'total_graph_edges':sum(a['graph_edge_count'] for a in audits),'per_image':audits,
    }
    base.immutable_write(OUT/'manifest.json',base.json_text(manifest))
    print(base.json_text({'output':str(OUT),'graphs':len(graphs),'queries':len(queries),
                          'task_families':manifest['task_family_counts'],
                          'total_E':manifest['total_graph_nodes'],'total_V':manifest['total_graph_edges'],
                          'per_image':[(g['image_id'],len(g['TEXT']['E']),len(g['TEXT']['V'])) for g in graphs]}),end='')


if __name__ == '__main__':
    main()
