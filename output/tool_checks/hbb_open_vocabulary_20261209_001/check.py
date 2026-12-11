"""Real HBB-only acceptance: explicit categories, novel concept, worker reuse.

No Planner/downstream model is run. Historical validation writes are intercepted
so archived experiments remain byte-for-byte unchanged.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
sys.path.insert(0, str(ROOT/'src'))
os.environ.update(CUDA_VISIBLE_DEVICES='6', CUDA_DEVICE_ORDER='PCI_BUS_ID',
                  PYTHONDONTWRITEBYTECODE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
from PIL import Image
from rs_agent.cli import load_config, tool_registry
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from rs_agent.trace import save_json
from rs_agent.validation import validate_run


def gpu():
    return subprocess.check_output(['nvidia-smi', '-i', '3,6', '--query-gpu=index,memory.used,memory.free',
                                    '--format=csv,noheader'], text=True).strip()


def main():
    config = load_config(ROOT/'configs/spatial_v2.yaml')
    report = {'mode': 'real_tool_only', 'planner_calls': 0, 'downstream_calls': 0,
              'physical_gpu': 6, 'gpu_before': gpu(), 'cases': []}
    jobs = [('storage_tanks', '/data/lz/Bench/ThinkGeo/RGB_non_disaster/image/88.png', ['storage tank']),
            ('novel_parking_lot', '/data/lz/Bench/ThinkGeo/RGB_non_disaster/image/P0261.png', ['parking lot'])]
    try:
        with tool_registry(config) as registry:
            try:
                registry.call('hbb_detect', jobs[0][1], {}, OUT/'missing_categories')
            except ValueError:
                assert registry._hbb._worker is None
                report['missing_categories_rejected_before_worker_start'] = True
            else:
                raise AssertionError('Missing categories were accepted')
            worker_pids = []
            for name, image, categories in jobs:
                folder = OUT/name
                if (folder/'observation.json').exists():
                    raise FileExistsError(folder)
                obs = registry.call('hbb_detect', image, {'categories': categories}, folder)
                save_json(folder/'observation.json', obs)
                worker_pids.append(registry._hbb._worker._process.pid)
                with Image.open(image) as picture:
                    width, height = picture.size
                graph = build_spatial_graph(spatial_nodes([obs]), measurement_sources=['hbb_detect'],
                                            image_size={'width': width, 'height': height})
                validate_spatial_graph(graph, width, height)
                save_json(folder/'graph.json', graph)
                assert list(obs['raw_names'].values()) == categories
                assert all(d['category'] in obs['category_mapping'].values() for d in obs['detections'])
                row = {'name': name, 'image': image, 'image_sha256': hashlib.sha256(Path(image).read_bytes()).hexdigest(),
                       'requested_categories': categories, 'text_prompt': obs['text_prompt'],
                       'raw_names': obs['raw_names'], 'category_mapping': obs['category_mapping'],
                       'detections': len(obs['detections']), 'nodes': len(graph['E']), 'edges': len(graph['V']),
                       'detected_categories': sorted({d['category'] for d in obs['detections']}),
                       'worker_pid': worker_pids[-1], 'native_graph_valid': True}
                if name == 'storage_tanks':
                    assert row['detected_categories'] == ['storagetank']
                    assert row['detections'] == 2
                report['cases'].append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
            report['worker_reused_across_different_vocabularies'] = len(set(worker_pids)) == 1
            assert report['worker_reused_across_different_vocabularies']
        archived = ROOT/'lz_results/exp5/upstream'
        before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in archived.rglob('*') if p.is_file()}
        with patch.object(Path, 'write_text', autospec=True) as blocked_write:
            historical = validate_run(archived, ROOT/'lz_results/exp5/runtime_inputs', ROOT/'output/full.jsonl')
        assert all(c.args[0] == archived/'validation.json' for c in blocked_write.call_args_list)
        assert all(hashlib.sha256(p.read_bytes()).hexdigest() == value for p, value in before.items())
        report['historical_exp5_validation_passed'] = historical['passed']
        report['historical_exp5_files_unchanged'] = True
        save_json(OUT/'historical_validation.json', historical)
        assert historical['passed'], historical
        report['passed'] = True
    finally:
        report['gpu_after'] = gpu()
        save_json(OUT/'report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
