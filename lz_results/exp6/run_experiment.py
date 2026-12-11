"""Rerun Q0087 with the new HBB interface and unchanged main downstream."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import runtime as rt

EXP, ROOT = rt.EXP, rt.ROOT
SID = 'thinkgeo-Q0087'


def prepare():
    import yaml
    from PIL import Image
    previous = ROOT/'lz_results/exp5'
    row = next(json.loads(line) for line in (previous/'runtime_inputs/inputs.jsonl').read_text().splitlines()
               if json.loads(line)['sample_id'] == SID)
    source = Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster/image/88.png')
    old = next(s for s in json.loads((previous/'selection.json').read_text())['samples'] if s['sample_id'] == SID)
    assert rt.sha(source) == old['image_sha256']
    inputs = EXP/'runtime_inputs'
    inputs.mkdir(exist_ok=False)
    shutil.copyfile(source, inputs/'88.png')
    with Image.open(inputs/'88.png') as picture:
        assert row['image_size'] == dict(zip(['width','height'], picture.size))
    row['image'] = '88.png'
    (inputs/'inputs.jsonl').write_text(json.dumps(row, ensure_ascii=False)+'\n')
    rt.save(EXP/'input_provenance.json', {'source_image': str(source), 'image_sha256': rt.sha(source),
             'copied_image_sha256': rt.sha(inputs/'88.png'), 'same_question_as_exp5': row['question'] == old['question'],
             'question': row['question'], 'reference_answers_or_prior_tool_outputs_used_for_inference': False,
             'inference_fields': list(row)})
    cfg = yaml.safe_load((ROOT/'configs/spatial_v2.yaml').read_text())
    cfg.update(dataset_dir=str(inputs), output_root=str(EXP), physical_tool_gpu='6', tool_device='0')
    cfg['planner']['base_url'] = rt.BASE_URL
    (EXP/'exp_config.yaml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    before = rt.hashes()
    rt.save(EXP/'source_sha256_before.json', before)
    prior = json.loads((previous/'source_sha256_before.json').read_text())
    downstream = [p for p in before if p in ['src/rs_agent/downstream.py','src/rs_agent/spatial_downstream.py',
                   'src/rs_agent/query_graph.py','src/rs_agent/spatial_graph.py','src/rs_agent/geometry.py']
                  or p.startswith('prompts/downstream')]
    assert all(before[p] == prior[p] for p in downstream)
    rt.save(EXP/'experiment.json', {'sample_id': SID, 'created_at_utc': rt.now(),
        'change_from_exp5': 'Upstream HBB categories are required and selected by the real Planner; request-local open vocabulary.',
        'new_changes_during_exp6': False, 'downstream_changed': False,
        'downstream_source_sha256': {p: before[p] for p in downstream},
        'graph_schema': 'spatial_v2', 'answer_schema': 'spatial_answers_v2',
        'gpus': [3,6], 'physical_tool_gpu': 6, 'base_url': rt.BASE_URL,
        'downstream': {'mode':'workflow','thinking':True,'max_tokens':4096,'max_model_len':40960},
        'retry_policy': 'One real upstream run and one downstream attempt; no answer repair or task retry.'})


def main():
    prepare()
    rt.save(EXP/'gpu_before.json', {'at_utc': rt.now(), 'snapshot': rt.gpu()})
    server = rt.launch('planner_upstream', 8192, .75, 4, False)
    try:
        command = [rt.PYTHON, '-B', '-u', '-m', 'rs_agent.cli', 'run', '--config', str(EXP/'exp_config.yaml'),
                   '--split', 'all', '--run-id', 'upstream']
        rt.save(EXP/'upstream_command.json', {'command': command, 'physical_tool_gpu':6})
        print('Q0087: real Planner -> tools -> spatial_v2 graph', flush=True)
        with (EXP/'upstream_run.log').open('w') as log:
            done = subprocess.run(command, cwd=ROOT, env=rt.env('6'), stdout=log, stderr=subprocess.STDOUT)
        rt.save(EXP/'upstream_exit.json', {'returncode':done.returncode})
    finally:
        rt.shutdown(server, 'planner_upstream')
    status = json.loads((EXP/'upstream/sample_status.jsonl').read_text())
    validation = json.loads((EXP/'upstream/validation.json').read_text())
    if status['execution_status'] != 'completed' or not validation['passed']:
        raise RuntimeError('Upstream failed; preserve its artifacts without retry')
    rt.save(EXP/'frozen_upstream.json', {'graph_sha256': rt.sha(EXP/'upstream/graph.jsonl'), 'at_utc':rt.now()})
    print(f'Upstream completed: {status["n_nodes"]} nodes / {status["n_edges"]} edges', flush=True)
    server = rt.launch('planner_downstream', 40960, .95, 0, True)
    try:
        sys.path.insert(0, str(ROOT/'src'))
        from rs_agent.downstream import DownstreamConfig, run_query
        record = json.loads((EXP/'upstream/graph.jsonl').read_text())
        payload = json.loads(record['messages'][1]['content'])
        rt.save(EXP/'downstream_input.json', {'sample_id':SID, **payload})
        print('Q0087: unchanged main thinking downstream', flush=True)
        result = run_query(payload['query'], payload['TEXT'], DownstreamConfig(base_url=rt.BASE_URL),
                           sample_id=SID, output_dir=EXP/'downstream')
        print('Downstream status: '+result['status'], flush=True)
    finally:
        rt.shutdown(server, 'planner_downstream')
    after = rt.hashes()
    rt.save(EXP/'integrity.json', {'source_unchanged_during_run': after == json.loads((EXP/'source_sha256_before.json').read_text()),
        'frozen_graph_unchanged': rt.sha(EXP/'upstream/graph.jsonl') == json.loads((EXP/'frozen_upstream.json').read_text())['graph_sha256'],
        'gpu_after':rt.gpu(), 'finished_at_utc':rt.now()})
    rt.save(EXP/'execution_status.json', {'status':'completed','downstream_status':result['status'],
                                        'model_call_count':result['model_call_count']})


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        rt.save(EXP/'execution_error.json', {'at_utc':rt.now(),'type':type(error).__name__,'error':str(error)})
        raise
