"""Question-directed HBB requests and saved upstream provenance, without models."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from hbb_fixtures import synthetic_hbb
from rs_agent.agent import run_sample
from rs_agent.spatial_graph import SYSTEM_TEMPLATE
from rs_agent.trace import save_json, save_jsonl
from rs_agent.validation import validate_run


class Planner:
    def __init__(self, actions):
        self.actions = iter(actions)

    def next_action(self, messages):
        action = next(self.actions)
        return {'messages': copy.deepcopy(messages)}, {'id': 'synthetic-planner', 'choices': [
            {'message': {'content': json.dumps(action)}}]}, action, None


def call(categories):
    return {'action': 'call_tool', 'name': 'hbb_detect', 'arguments': {'categories': categories}}


FINISH = {'action': 'finish', 'scope': {'categories': []}}
CAPS = {'hbb_detect': {'open_vocabulary': True, 'supported_categories': ['vehicle', 'storagetank']}}
CONFIG = {'graph_mode': 'spatial_v2', 'stop_on_error': True}


class HBBPlannerTests(unittest.TestCase):
    def test_missing_categories_is_rejected_before_registry_execution(self):
        registry = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            sample = {'sample_id': 'missing', 'question': '储罐在哪里？', 'image': 'unused.png',
                      'image_size': {'width': 30, 'height': 20}}
            _, status, _ = run_sample(sample, Planner([{'action': 'call_tool', 'name': 'hbb_detect', 'arguments': {}}]),
                                      registry, CAPS, CONFIG, tmp, SYSTEM_TEMPLATE, 'synthetic')
            self.assertEqual(status['execution_status'], 'failed')
            self.assertIn('requires categories', status['error'])
            registry.call.assert_not_called()

    def test_finish_counts_only_requested_categories_of_the_latest_hbb_call(self):
        for calls in ([call(['storagetank'])], [call(['vehicle']), call(['storagetank'])]):
            with self.subTest(calls=calls), tempfile.TemporaryDirectory() as tmp:
                sample = {'sample_id': 'coverage', 'question': '车辆和储罐之间的距离？', 'image': 'unused.png',
                          'image_size': {'width': 30, 'height': 20}}
                registry = Mock()
                registry.call.side_effect = lambda name, image, args, folder: synthetic_hbb([], args, folder, sample['image_size'])
                _, status, _ = run_sample(sample, Planner([*calls, FINISH]), registry, CAPS, CONFIG,
                                          tmp, SYSTEM_TEMPLATE, 'synthetic')
                self.assertEqual(status['execution_status'], 'failed')
                self.assertIn("['vehicle']", status['error'])

    def test_novel_category_reaches_spatial_v2_and_request_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public = root/'public'
            public.mkdir()
            (public/'image.png').write_bytes(b'synthetic fixture only')
            sample = {'sample_id': 'novel', 'question': 'Locate the parking lot.', 'image': 'image.png',
                      'image_size': {'width': 30, 'height': 20}}
            save_jsonl(public/'inputs.jsonl', [sample])
            sample['image'] = str(public/'image.png')
            registry = Mock()
            registry.call.side_effect = lambda name, image, args, folder: synthetic_hbb([
                {'category': 'parking_lot', 'confidence': .9, 'bbox': [1, 2, 25, 18]}], args, folder, sample['image_size'])
            output = root/'run'
            record, status, measured = run_sample(sample, Planner([call(['parking lot']), FINISH]), registry,
                                                  CAPS, CONFIG, output, SYSTEM_TEMPLATE, 'synthetic')
            self.assertEqual(status['execution_status'], 'completed', status)
            graph = json.loads(record['messages'][1]['content'])['TEXT']
            self.assertEqual(graph['schema_version'], 'spatial_v2')
            self.assertEqual(graph['E'][0]['category'], 'parking_lot')
            save_json(output/'run_config.json', {**CONFIG, 'split': 'all', 'input_ids': ['novel']})
            save_jsonl(output/'graph.jsonl', [record])
            save_jsonl(output/'sample_status.jsonl', [status])
            save_jsonl(output/'measured_nodes.jsonl', [measured])
            audit = validate_run(output, public, 'unused')
            self.assertTrue(audit['passed'], audit)
            obs_path = output/'observations/novel/round_01/observation.json'
            original = json.loads(obs_path.read_text())
            for field, value in [('raw_names', {'0': 'vehicle'}),
                                 ('parameters', {'categories': ['vehicle'], 'conf': .2, 'max_det': 300})]:
                changed = copy.deepcopy(original)
                changed[field] = value
                save_json(obs_path, changed)
                audit = validate_run(output, public, 'unused')
                self.assertFalse(audit['passed'])
                self.assertTrue(any('invalid HBB request vocabulary' in e for e in audit['errors']), audit)


if __name__ == '__main__':
    unittest.main()
