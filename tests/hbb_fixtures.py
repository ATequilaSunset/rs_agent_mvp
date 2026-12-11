"""Synthetic HBB artifacts for upstream trace/provenance integration tests."""
from pathlib import Path

from rs_agent.lae_dino import HBB_PLANNER_CONTRACT, hbb_parameters, hbb_vocabulary, normalize_predictions
from rs_agent.trace import save_json


def synthetic_hbb(detections, arguments, folder, size):
    parameters = hbb_parameters(arguments)
    vocabulary = hbb_vocabulary(parameters['categories'])
    labels = list(vocabulary['category_mapping'].values())
    raw = {'labels': [labels.index(d['category']) for d in detections],
           'scores': [d['confidence'] for d in detections], 'bboxes': [d['bbox'] for d in detections]}
    save_json(Path(folder) / 'raw_predictions.json',
              {'classes': parameters['categories'], 'image_size': size, 'predictions': raw})
    return {'tool': 'hbb_detect', 'backend': 'lae_dino', 'status': 'ok',
            'image_size': size, 'model_path': 'synthetic-test-only', 'model_sha256': '0' * 64,
            'parameters': parameters, 'vocabulary_mode': 'open_vocabulary',
            'hbb_planner_contract': HBB_PLANNER_CONTRACT, **vocabulary,
            'supported_categories': sorted(set(labels)),
            'detections': normalize_predictions(raw, parameters['categories'], size['width'], size['height'],
                                               parameters['conf'], parameters['max_det'], vocabulary['category_mapping'])}
