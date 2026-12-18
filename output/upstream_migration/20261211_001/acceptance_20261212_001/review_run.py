"""Post-run analysis only; never supplies labels or reference boxes to models."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
RUN = BASE.parent / 'real_run_001'
ROOT = BASE.parents[3]
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image
from scipy.optimize import linear_sum_assignment

from rs_agent.geometry import _iou
from rs_agent.upstream_cli import validate_upstream_run


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def match(objects, references):
    overlaps = [[_iou(obj['bbox'], ref['bbox']) for ref in references] for obj in objects]
    rows, cols = linear_sum_assignment(overlaps, maximize=True)
    return [{'object_id': objects[i]['id'], 'reference_index': int(j), 'bbox_iou': overlaps[i][j],
             'predicted_color': objects[i]['attributes'].get('fuselage_color'),
             'reference_color': references[j].get('color')} for i, j in zip(rows, cols)]


def overview(sid, extraction):
    fig, ax = plt.subplots(figsize=(10, 8))
    with Image.open(extraction['image']['path']) as im:
        ax.imshow(im)
    for obj in extraction['objects']:
        box = obj['bbox']
        label = obj['id']
        color = obj['attributes'].get('fuselage_color')
        label += ' | ' + color if color else ' | storage tank'
        stroke = '#1987ff' if color == 'blue' else '#ffcc33'
        ax.add_patch(Rectangle((box[0], box[1]), box[2]-box[0], box[3]-box[1], fill=False,
                               edgecolor=stroke, linewidth=1.8))
        ax.text(box[0], max(0, box[1]-5), label, fontsize=9, color='white',
                bbox={'facecolor': '#14202f', 'alpha': .9, 'pad': 3, 'edgecolor': 'none'})
    ax.set_title(sid + ' | all extracted candidates; labels are model predictions', fontsize=12)
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(BASE / (sid + '_objects.png'), dpi=180, bbox_inches='tight')
    plt.close(fig)


def main():
    validation = validate_upstream_run(RUN)
    assert validation['passed'], validation
    report = read(RUN/'report.json')
    runtime = read(RUN/'runtime/runtime.json')
    reference_path = Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster/ThinkGeoBench.json')
    references = read(reference_path)
    results = []
    for case in report['cases']:
        sid = case['sample_id']
        folder = RUN/'samples'/sid
        extraction = read(folder/'upstream/extraction_results.json')
        graph = read(folder/'transition/graph.json')
        trace = read(folder/'upstream/trace.json')
        raw_requests = list((folder/'upstream').glob('round_*/**/request.json'))
        raw_responses = list((folder/'upstream').glob('round_*/**/response.json'))
        assert len(raw_requests) == case['counters']['backend_generation_requests'] == len(raw_responses)
        assert all(read(p)['complete'] for p in raw_responses)
        assert not case['downstream_called']
        key = str(int(sid.rsplit('q', 1)[1]))
        reference = references[key]
        assert reference['dialogs'][0]['content'] == read(folder/'upstream/request.json')['question']
        original = reference_path.parent/reference['files'][0]['path']
        assert digest(original) == extraction['image']['sha256']
        result = {'sample_id': sid, 'status': case['status'], 'counters': case['counters'],
                  'elapsed_seconds': case['elapsed_seconds'], 'objects': len(extraction['objects']),
                  'graph_relations': len(graph['V']), 'actions': [r['decision'] for r in trace['rounds']],
                  'raw_requests_verified': len(raw_requests), 'all_candidates_preserved': len(graph['E']) == len(extraction['objects'])}
        if key == '87':
            boxes = []
            for dialog in reference['dialogs']:
                if dialog.get('role') == 'tool' and dialog.get('name') == 'TextToBbox':
                    boxes = [list(ast.literal_eval('('+s+')')) for s in re.findall(r'\(([^()]*)\)', dialog['content']['content'])]
            result['reference_matching'] = match(extraction['objects'], [{'bbox': b} for b in boxes])
            edge = next(e for e in graph['V'] if e['relation'] == 'dist_center_px')
            result['offline_numeric_diagnostic'] = {'source': 'existing transition dist_center_px edge',
                'distance_px': edge['value'], 'gsd_m_per_pixel': .6, 'distance_m': edge['value']*.6,
                'benchmark_reference_m': 108.0, 'benchmark_tolerance_m': [97.2, 118.8],
                'within_benchmark_tolerance': 97.2 <= edge['value']*.6 <= 118.8,
                'is_downstream_model_answer': False}
        else:
            colored_boxes, pending = [], None
            for dialog in reference['dialogs']:
                for call in dialog.get('tool_calls', []):
                    function = call['function']
                    if function['name'] == 'RegionAttributeDescription':
                        pending = list(ast.literal_eval(function['arguments']['bbox']))
                if dialog.get('role') == 'tool' and dialog.get('name') == 'RegionAttributeDescription':
                    colored_boxes.append({'bbox': pending, 'color': dialog['content']['content'].split(':', 1)[1].strip().lower()})
            matches = match(extraction['objects'], colored_boxes)
            result['reference_matching'] = matches
            result['reference_color_matches'] = sum(m['predicted_color'] == m['reference_color'] and m['bbox_iou'] >= .5 for m in matches)
            result['color_counts'] = dict(Counter(o['attributes']['fuselage_color'] for o in extraction['objects']))
            result['blue_attribute_object_ids'] = [o['id'] for o in extraction['objects'] if o['attributes']['fuselage_color'] == 'blue']
            fig, axes = plt.subplots(2, 4, figsize=(12, 7))
            for ax, obj in zip(axes.flat, extraction['objects']):
                crop = folder/'upstream/round_02/perception'/obj['id']/'crop.png'
                with Image.open(crop) as im:
                    ax.imshow(im)
                ax.set_title(obj['id']+' | predicted: '+obj['attributes']['fuselage_color'])
                ax.axis('off')
            axes.flat[-1].axis('off')
            axes.flat[-1].text(.05, .6, 'Actual VLM crop inputs\n\n25% padding per side\n7 separate visual generations\n1 acquisition action\nNo GT boxes in model inputs', va='center', fontsize=11)
            fig.suptitle('q0345 | every HBB candidate received color perception', fontsize=14)
            fig.tight_layout()
            fig.savefig(BASE/'q0345_color_crops.png', dpi=180, bbox_inches='tight')
            plt.close(fig)
        overview(sid, extraction)
        results.append(result)
    before = read(BASE.parent/'source_before.json')
    protected = [p for p in before if p.startswith('prompts/downstream') or p in {
        'src/rs_agent/downstream.py', 'src/rs_agent/spatial_downstream.py', 'src/rs_agent/downstream_cli.py',
        'src/rs_agent/query_graph.py', 'src/rs_agent/graph_io.py', 'configs/spatial_v2.yaml'}]
    assert all(digest(ROOT/p) == before[p] for p in protected)
    audit = {'scope': 'real upstream acquisition and deterministic spatial_v2 transition',
             'run_dir': str(RUN), 'physical_gpus': runtime['physical_gpus'], 'backend': runtime['backend'],
             'model_load_seconds': runtime['load_seconds'], 'validation': validation, 'cases': results,
             'reference_used_only_after_inference': True, 'reference_file': str(reference_path),
             'reference_sha256': digest(reference_path), 'reference_scope': 'benchmark reference tool trajectories; not new independent image annotations',
             'frozen_downstream_source_unchanged': True, 'downstream_model_calls': 0,
             'source_files_currently_match_run': all(digest(ROOT/p) == h for p, h in read(RUN/'source_sha256.json').items()),
             'limitations': ['Two selected samples only.', 'No final downstream LLM answer generated.',
                             'SAM3, OBB, fallback detection, three-action boundary and failures were not exercised by this successful real run.']}
    (BASE/'acceptance.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({'validation': validation, 'cases': [{k:v for k,v in r.items() if k != 'actions'} for r in results]}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
