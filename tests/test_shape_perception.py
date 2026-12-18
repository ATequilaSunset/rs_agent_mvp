"""Synthetic regressions for open-category segmentation and audited shape facts."""
import copy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import numpy as np

from test_extraction_upstream import Fixture, SyntheticRegistry, decision, det
from test_sam3 import fixture as sam3_fixture, hbb_result
from rs_agent.cli import load_config
from rs_agent.downstream import decode_response, prepare_query_graph
from rs_agent.extraction import category_name, validate_extractions
from rs_agent.extraction_graph import extractions_to_graph
from rs_agent.multimodal_planner import MultimodalPlanner
from rs_agent.sam3_backend import resolve_planner_sam3_arguments, resolve_sam3_arguments
from rs_agent.spatial_graph import validate_spatial_graph
from rs_agent.trace import save_json, sha256
from rs_agent.upstream import check_decision, check_perception
from rs_agent.upstream_cli import run_samples, validate_upstream_run

RAW_POOL = 'above-ground swimming pool'
POOL = 'above_ground_swimming_pool'
REQ = [{'category': POOL, 'attributes': ['bbox', 'shape']}]
PROMPT = Path(__file__).resolve().parents[1] / 'prompts/planner_extraction.txt'


class AuditedShapeBackend:
    """Deterministic fixtures with genuine crop files and saved generation records."""
    audit_files_required = True

    def __init__(self, config=None, output=None, *, value='oval'):
        self.usage = {'backend_generation_requests': 0, 'input_tokens': 0, 'output_tokens': 0}
        self.value, self.calls = value, []

    def __enter__(self): return self
    def __exit__(self, *exc): pass

    def generate(self, system, prompt, image, output, **kwargs):
        self.usage['backend_generation_requests'] += 1
        self.calls.append({'image': str(image), 'prompt': prompt, **kwargs})
        if kwargs['purpose'] == 'perceive_attributes':
            response = {'attributes': {'shape': self.value}, 'visual_evidence': 'Synthetic visible-outline fixture'}
        else:
            ctx = json.loads(prompt)
            objects = ctx['extraction_results']['objects']
            if not objects:
                response = decision('call_tool', REQ, name='hbb_detect', arguments={'categories': [RAW_POOL]})
            elif ctx['missing_evidence']:
                response = decision('perceive', REQ, arguments={'mode': 'attributes',
                    'object_ids': [o['id'] for o in objects], 'attributes': ['shape'],
                    'fallback_reason': 'No tool returns intrinsic shape labels'})
            else:
                response = decision('finish', REQ)
        output = Path(output)
        output.mkdir(parents=True)
        save_json(output / 'request.json', {'image_path': str(image), 'image_sha256': sha256(image), **kwargs})
        save_json(output / 'response.json', {'complete': True, 'content': json.dumps(response)})
        return response


class OpenSam3Tests(Fixture):
    def guidance(self):
        hbb = hbb_result()
        hbb['detections'][0]['category'] = POOL
        hbb['detections'][0]['bbox'][0] = .123456789
        hbb['detections'].append({**hbb['detections'][0], 'source_id': 'hbb_detect:1'})
        return hbb

    def test_raw_and_canonical_category_bind_every_original_box(self):
        hbb = self.guidance()
        original = copy.deepcopy(hbb)
        raw = resolve_planner_sam3_arguments({'categories': [RAW_POOL]}, [hbb])
        canonical = resolve_sam3_arguments({'categories': [POOL]}, [hbb])
        self.assertEqual(raw, canonical)
        self.assertEqual(raw['categories'], [POOL])
        self.assertEqual(len(raw['box_prompts']), 2)
        self.assertEqual(raw['box_prompts'][0]['bbox'][0], .123456789)
        self.assertEqual(hbb, original)
        corrupt = copy.deepcopy(raw)
        corrupt['box_prompts'][0]['bbox'][0] = .12
        with self.assertRaises(ValueError):
            resolve_sam3_arguments(corrupt, [hbb])
        with self.assertRaises(ValueError):
            resolve_sam3_arguments({'categories': [RAW_POOL, POOL]}, [hbb])
        with self.assertRaises(ValueError):
            resolve_sam3_arguments({'categories': [RAW_POOL]}, [hbb, {**hbb, 'detections': []}])

    def test_novel_category_reaches_worker_with_text_and_all_hbb_boxes(self):
        with patch('rs_agent.sam3_backend.JsonLineWorker') as start:
            backend = sam3_fixture(self.root)
            cap = backend.capabilities()
            self.assertTrue(cap['open_vocabulary'])
            self.assertNotIn(POOL, cap['supported_categories'])
            start.assert_not_called()
            args = resolve_sam3_arguments({'categories': [RAW_POOL]}, [self.guidance()])
            prompts = backend.build_prompts(args, 4, 3)
            self.assertEqual(prompts[0]['text'], 'above ground swimming pool')
            self.assertEqual(len(prompts[0]['boxes']), 2)
            folder = self.root / 'native_call'
            folder.mkdir()
            mask = folder / 'mask.npz'
            np.savez_compressed(mask, mask=np.ones((3, 4), dtype=np.uint8))
            raw = {'image_size': {'width': 4, 'height': 3}, 'prompts': prompts,
                   'detections': [det('s', POOL, [0, 0, 4, 3], confidence=.8,
                                      mask_path=str(mask), mask_area_px=12)]}
            worker = Mock(log_path=folder / 'worker.log')
            worker.request.side_effect = [{}, raw]
            start.return_value = worker
            self.addCleanup(backend.close)
            result = backend.call(self.image, 4, 3, args, folder)
            self.assertEqual(result['detections'][0]['category'], POOL)
            self.assertEqual(worker.request.call_args_list[1].args[1]['prompts'], prompts)
            with self.assertRaises(ValueError):
                resolve_sam3_arguments({'categories': [RAW_POOL]}, [])
            with self.assertRaises(ValueError):
                backend.parameters({**args, 'categories': ['pool . ship']})


class ShapeTests(Fixture):
    def pool_state(self, *, two=False, mask=False):
        req = copy.deepcopy(REQ)
        if mask:
            req[0]['attributes'] += ['mask', 'area_px2']
        self.state.set_requirements(req)
        detections = [det(category=POOL)]
        if two:
            detections.append(det('d1', POOL, [50, 30, 70, 50]))
        self.observe(detections=detections, categories=[POOL])

    def acquire(self, backend=None, *, directory='perception', ids=None):
        backend = backend or AuditedShapeBackend()
        args = {'mode': 'attributes', 'object_ids': ids or [o['id'] for o in self.state.objects],
                'attributes': ['shape'], 'fallback_reason': 'No shape-label tool'}
        check_perception(args, self.state, {'hbb_detect': {'provided_attributes': ['bbox']},
            'segment_objects': {'provided_attributes': ['mask', 'area_px2']}})
        planner = MultimodalPlanner(backend, PROMPT, perception_tokens=1024)
        summary = planner.perceive(self.state, args, self.root / directory,
            {'vision_generation_requests': 0, 'processed_images': 0})
        return summary, backend

    def test_audited_shapes_for_all_candidates_survive_existing_graph_and_citation(self):
        self.pool_state(two=True)
        result, backend = self.acquire()
        self.assertEqual(result['successful'], ['o001', 'o002'])
        self.assertFalse(self.state.missing())
        self.assertEqual(len(backend.calls), 2)
        self.assertTrue(all(c['max_tokens'] == 1024 for c in backend.calls))
        graph = extractions_to_graph(self.state.export())
        self.assertEqual(graph['schema_version'], 'spatial_v2')
        self.assertEqual([e['attributes']['shape'] for e in graph['E']], ['oval', 'oval'])
        self.assertTrue(graph['E'][0]['provenance']['attribute_sources']['shape'])
        response = {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({
            'answer_type': 'objects', 'answer': ['o001'], 'evidence': [{'kind': 'node', 'object_id': 'o001',
                'attribute': 'attributes.shape', 'value': 'oval'}], 'reason': 'Synthetic shape citation'})}}]}
        self.assertEqual(decode_response(response, prepare_query_graph('Synthetic fixture', graph))['status'], 'answered')
        # The saved raw generation and exact image crop remain required sources.
        path = Path(backend.calls[0]['image'])
        from PIL import Image
        Image.new('RGB', (30, 30), 'black').save(path)
        with self.assertRaises(ValueError):
            validate_extractions(self.state.export())

    def test_invalid_shape_labels_never_commit_an_attribute_observation(self):
        self.pool_state()
        for i, value in enumerate(['round', 'oval or circular', '', ['oval']]):
            result, _ = self.acquire(AuditedShapeBackend(value=value), directory=f'invalid{i}')
            self.assertEqual(result['failed'][0]['object_id'], 'o001')
            self.assertEqual(len(self.state.observations), 1)
            self.assertTrue(self.state.missing())

    def test_null_and_conflicting_shapes_cannot_complete(self):
        self.pool_state()
        self.acquire(AuditedShapeBackend(value=None), directory='unknown')
        self.assertTrue(self.state.missing())
        self.acquire(directory='oval')
        self.assertFalse(self.state.missing())
        self.acquire(AuditedShapeBackend(value='circular'), directory='conflict')
        self.assertEqual(self.state.objects[0]['attribute_status']['shape'], 'conflict')
        with self.assertRaises(ValueError):
            extractions_to_graph(self.state.export())

    def test_shape_never_fills_masks_and_unrelated_color_stays_rejected(self):
        self.pool_state(mask=True)
        self.acquire()
        self.assertEqual({x['attribute'] for x in self.state.missing()}, {'mask', 'area_px2'})
        with self.assertRaises(ValueError):
            check_decision(decision('finish', self.state.requirements), self.state)
        with self.assertRaises(ValueError):
            check_perception({'mode': 'attributes', 'object_ids': ['o001'], 'attributes': ['color'],
                'fallback_reason': 'shape requested'}, self.state, {})

    def test_shared_graph_validator_rejects_invalid_shape_extensions(self):
        self.pool_state()
        self.acquire()
        graph = extractions_to_graph(self.state.export())
        graph['E'][0]['attributes']['shape'] = 'unknown'
        with self.assertRaises(ValueError):
            validate_spatial_graph(graph)

    def test_full_shape_entry_finishes_without_unneeded_masks_or_downstream(self):
        config = load_config(PROMPT.parents[1] / 'configs/react_extraction.yaml')
        class Registry(SyntheticRegistry):
            def __enter__(self): return self
            def __exit__(self, *exc): pass
        output = self.root / 'entry'
        with patch.dict(os.environ), patch('rs_agent.vlm_backend.Qwen4Backend', AuditedShapeBackend), \
             patch('rs_agent.upstream_cli.tool_registry', return_value=Registry(self.image, [det(category=POOL)])):
            self.assertEqual(run_samples(config, [self.sample], output), 0)
        self.assertTrue(validate_upstream_run(output)['passed'])
        status = json.loads((output / 'report.json').read_text())['cases'][0]
        self.assertEqual(status['counters']['acquisition_slots_used'], 2)
        self.assertEqual(status['counters']['vision_generation_requests'], 1)
        self.assertFalse(status['downstream_called'])
        upstream = output / 'samples/synthetic/upstream'
        context = json.loads((upstream / 'round_01/context.json').read_text())
        self.assertIn('shape', context['self_perception']['provided_attributes'])
        extraction = json.loads((upstream / 'extraction_results.json').read_text())
        self.assertEqual(extraction['objects'][0]['attributes']['shape'], 'oval')
        self.assertNotIn('area_px2', extraction['objects'][0]['attributes'])
        self.assertEqual(category_name(RAW_POOL), POOL)


if __name__ == '__main__':
    unittest.main()
