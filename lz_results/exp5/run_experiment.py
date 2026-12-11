"""Three unchanged ThinkGeo questions through the current RS spatial pipeline.

Only runtime resource bindings differ. Inference reads the sanitized inputs,
never benchmark dialogs, benchmark tool traces, GT, or evaluation questions.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
DATA = Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')
PYTHON = '/data/wgq/anaconda3/envs/rs_agent/bin/python'
PORT = 18036
BASE_URL = f'http://127.0.0.1:{PORT}/v1'
GPUS = '3,6'
CHOICES = [
    ('87', 'distance_gsd', '储罐距离与 GSD 换算'),
    ('306', 'axis_direction', '两架飞机是否方向一致'),
    ('345', 'color_grounding', '定位蓝色机身飞机'),
]


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def hashes():
    paths = sorted((ROOT / 'src/rs_agent').glob('*.py'))
    paths += sorted((ROOT / 'prompts').glob('*.txt'))
    paths += sorted((ROOT / 'configs').glob('*'))
    paths += [ROOT / 'skill.md', ROOT / 'scripts/run_spatial_end_to_end.py']
    return {str(p.relative_to(ROOT)): sha(p) for p in paths if p.is_file()}


def prepare():
    import yaml
    from PIL import Image
    if (EXP / 'selection.json').exists():
        raise FileExistsError('Experiment already prepared; preserve its artifacts.')
    data = json.loads((DATA / 'ThinkGeoBench.json').read_text())
    runtime = EXP / 'runtime_inputs'
    runtime.mkdir(exist_ok=False)
    selected, inputs = [], []
    for qid, family, title in CHOICES:
        record = data[qid]
        question = next(d['content'] for d in record['dialogs'] if d['role'] == 'user')
        source = (DATA / record['files'][0]['path']).resolve(strict=True)
        destination = runtime / source.name
        shutil.copyfile(source, destination)
        with Image.open(destination) as picture:
            width, height = picture.size
        sample_id = f'thinkgeo-Q{int(qid):04d}'
        inputs.append({'sample_id': sample_id, 'image': destination.name,
                       'question': question, 'image_size': {'width': width, 'height': height}})
        selected.append({'sample_id': sample_id, 'source_id': qid, 'family': family,
                         'title_zh': title, 'question': question, 'source_image': str(source),
                         'runtime_image': str(destination), 'image_sha256': sha(source),
                         'copied_image_sha256': sha(destination), 'image_size': [width, height]})
    (runtime / 'inputs.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in inputs))
    save(EXP / 'selection.json', {
        'method': 'Purposive three-task coverage based on public questions only; not a random accuracy sample.',
        'selection_uses_gt': False, 'questions_modified': False, 'samples': selected,
        'source_annotation_sha256': sha(DATA / 'ThinkGeoBench.json'),
        'inference_whitelist': ['sample_id', 'image', 'question', 'image_size'],
        'excluded_from_inference': ['gt_answer', 'evaluation', 'assistant dialogs', 'tool calls', 'tool outputs'],
    })
    cfg = yaml.safe_load((ROOT / 'configs/spatial_v2.yaml').read_text())
    cfg.update(dataset_dir=str(runtime), output_root=str(EXP), physical_tool_gpu='6', tool_device='0')
    cfg['planner']['base_url'] = BASE_URL
    (EXP / 'exp_config.yaml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    save(EXP / 'source_sha256_before.json', hashes())
    save(EXP / 'experiment.json', {
        'created_at_utc': now(), 'dataset': str(DATA), 'gpus': [3, 6],
        'planner_gpus': [3, 6], 'physical_tool_gpu': 6, 'port': PORT,
        'graph_schema': 'spatial_v2', 'answer_schema': 'spatial_answers_v2',
        'baseline': 'Current main rs_agent.agent -> spatial_graph -> downstream.run_query',
        'algorithm_changes': False, 'prompt_changes': False, 'threshold_changes': False,
        'phase_order': ['upstream planner and tools', 'freeze graphs and stop tools', 'downstream thinking'],
        'downstream': {'mode': 'workflow', 'thinking': True, 'max_tokens': 4096, 'max_model_len': 40960},
        'retry_policy': 'No task reruns or answer repair; service startup is recorded separately.',
    })
    print('Prepared three original questions and isolated inference inputs.', flush=True)


def gpu():
    p = subprocess.run(['nvidia-smi', '-i', GPUS, '--query-gpu=index,uuid,name,memory.total,memory.used,memory.free,utilization.gpu',
                        '--format=csv,noheader'], text=True, capture_output=True, timeout=20)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout.strip()


def env(gpus=GPUS):
    return {**os.environ, 'CUDA_VISIBLE_DEVICES': gpus, 'CUDA_DEVICE_ORDER': 'PCI_BUS_ID',
            'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1', 'VLLM_WORKER_MULTIPROC_METHOD': 'spawn',
            'PYTHONPATH': str(ROOT / 'src'), 'PYTHONDONTWRITEBYTECODE': '1',
            'YOLO_CONFIG_DIR': str(ROOT / '.cache/ultralytics'),
            'MPLCONFIGDIR': str(ROOT / '.cache/matplotlib'), 'MPLBACKEND': 'Agg'}


def launch(phase, max_len, utilization, offload, reasoning):
    folder = EXP / phase
    folder.mkdir(exist_ok=True)
    if (folder / 'launch.json').exists():
        raise FileExistsError('Preserve existing launch artifacts: ' + str(folder))
    before = gpu()
    for line in before.splitlines():
        if int(line.split(',')[4].strip().split()[0]) > 500:
            raise RuntimeError('Requested GPUs are no longer idle: ' + before)
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(('127.0.0.1', PORT))
    command = [PYTHON, '-u', '-m', 'vllm.entrypoints.openai.api_server', '--model', '/data/lz/models/Qwen3-32B',
               '--served-model-name', 'qwen3-32b', '--host', '127.0.0.1', '--port', str(PORT),
               '--dtype', 'bfloat16', '--tensor-parallel-size', '2', '--max-model-len', str(max_len),
               '--max-num-seqs', '1', '--gpu-memory-utilization', str(utilization),
               '--enforce-eager', '--disable-log-requests']
    if offload:
        command += ['--cpu-offload-gb', str(offload)]
    if reasoning:
        command += ['--enable-reasoning', '--reasoning-parser', 'deepseek_r1',
                    '--middleware', 'rs_agent.vllm_compat.honor_thinking_mode']
    with (folder / 'server.log').open('wb') as log:
        p = subprocess.Popen(command, cwd=ROOT, env=env(), stdin=subprocess.DEVNULL,
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    record = {'pid': p.pid, 'command': command, 'gpus': GPUS, 'port': PORT,
              'max_model_len': max_len, 'gpu_memory_utilization': utilization,
              'cpu_offload_gb_per_gpu': offload, 'reasoning_parser': 'deepseek_r1' if reasoning else None,
              'started_at_utc': now(), 'gpu_before': before}
    save(folder / 'launch.json', record)
    print(f'{phase}: server starting, PID={p.pid}', flush=True)
    try:
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            if p.poll() is not None:
                raise RuntimeError(f'{phase} server exited: {p.returncode}; inspect {folder}/server.log')
            try:
                with urllib.request.urlopen(BASE_URL + '/models', timeout=3) as r:
                    models = json.load(r)
                if any(m['id'] == 'qwen3-32b' for m in models['data']):
                    save(folder / 'service_models.json', models)
                    print(f'{phase}: server ready', flush=True)
                    return p
            except (OSError, ValueError):
                pass
            time.sleep(3)
        raise TimeoutError('Server startup timed out')
    except BaseException:
        shutdown(p, phase)
        raise


def shutdown(p, phase):
    report = {'pid': p.pid, 'phase': phase, 'stopped_at_utc': now(), 'gpu_before': gpu()}
    if p.poll() is None:
        if os.getpgid(p.pid) != p.pid:
            raise RuntimeError('Unexpected process group; refuse to stop it')
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=45)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=15)
    time.sleep(3)
    with socket.socket() as s:
        s.settimeout(.5)
        report['port_closed'] = s.connect_ex(('127.0.0.1', PORT)) != 0
    report.update(returncode=p.returncode, gpu_after=gpu())
    save(EXP / phase / 'shutdown.json', report)
    print(f'{phase}: server stopped', flush=True)


class ExistingServer:
    """Wait for a verified detached server surviving an interrupted runner."""
    def __init__(self, pid):
        self.pid, self.returncode = pid, None

    def poll(self):
        try:
            state = Path(f'/proc/{self.pid}/stat').read_text().split(')')[-1].split()[0]
        except FileNotFoundError:
            state = 'Z'
        if state == 'Z':
            self.returncode = 0
        return self.returncode

    def wait(self, timeout):
        deadline = time.monotonic() + timeout
        while self.poll() is None:
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(str(self.pid), timeout)
            time.sleep(.25)
        return self.returncode


def adopt(phase):
    folder = EXP / phase
    record = json.loads((folder / 'launch.json').read_text())
    pid = record['pid']
    proc = Path(f'/proc/{pid}')
    command = [x.decode() for x in (proc / 'cmdline').read_bytes().split(b'\0') if x]
    if command != record['command'] or (proc / 'cwd').resolve() != ROOT:
        raise RuntimeError('Recorded server identity does not match; refuse to adopt it')
    if (proc / 'exe').resolve() != Path(PYTHON).resolve() or os.getpgid(pid) != pid:
        raise RuntimeError('Recorded server interpreter/group differs')
    variables = dict(x.split(b'=', 1) for x in (proc / 'environ').read_bytes().split(b'\0') if b'=' in x)
    if variables.get(b'CUDA_VISIBLE_DEVICES') != GPUS.encode():
        raise RuntimeError('Recorded server uses different GPUs')
    p = ExistingServer(pid)
    save(folder / 'resumed.json', {'pid': pid, 'at_utc': now(), 'identity_verified': True})
    print(f'{phase}: adopting existing server PID={pid}', flush=True)
    deadline = time.monotonic() + 900
    try:
        while time.monotonic() < deadline:
            if p.poll() is not None:
                raise RuntimeError('Adopted server exited before readiness')
            try:
                with urllib.request.urlopen(BASE_URL + '/models', timeout=3) as response:
                    models = json.load(response)
                if any(m['id'] == 'qwen3-32b' for m in models['data']):
                    save(folder / 'service_models.json', models)
                    print(f'{phase}: existing server ready', flush=True)
                    return p
            except (OSError, ValueError):
                pass
            time.sleep(3)
        raise TimeoutError('Adopted server readiness timed out')
    except BaseException:
        shutdown(p, phase)
        raise


def run(resume=False, downstream_only=False):
    if downstream_only:
        if hashes() != json.loads((EXP / 'source_sha256_before.json').read_text()):
            raise RuntimeError('Baseline source changed before downstream continuation')
        frozen = json.loads((EXP / 'frozen_upstream.json').read_text())
        if sha(EXP / 'upstream/graph.jsonl') != frozen['graph_sha256']:
            raise RuntimeError('Frozen graph changed')
        save(EXP / 'downstream_continuation.json', {'at_utc': now(), 'upstream_reused_without_rerun': True,
             'reason': 'Upstream completed; continue after service port TIME_WAIT preflight failure.'})
        print('Continuing downstream from verified frozen graphs; no upstream rerun.', flush=True)
    elif resume:
        save(EXP / 'resume.json', {'at_utc': now(), 'reason': 'User requested continuation after interruption'})
        if hashes() != json.loads((EXP / 'source_sha256_before.json').read_text()):
            raise RuntimeError('Baseline source changed before resumption')
        p = adopt('planner_upstream')
    else:
        save(EXP / 'gpu_before.json', {'at_utc': now(), 'snapshot': gpu()})
        check = subprocess.run([PYTHON, '-B', 'scripts/check_cuda.py', '--port', str(PORT),
                                '--output', str(EXP / 'cuda_check.json')], cwd=ROOT, env=env(),
                               capture_output=True, text=True, timeout=90)
        (EXP / 'cuda_check.log').write_text(check.stdout + check.stderr)
        check.check_returncode()
        p = launch('planner_upstream', 8192, .75, 4, False)
    if not downstream_only:
        try:
            command = [PYTHON, '-B', '-u', '-m', 'rs_agent.cli', 'run', '--config', str(EXP / 'exp_config.yaml'),
                       '--split', 'all', '--run-id', 'upstream']
            save(EXP / 'upstream_command.json', {'command': command, 'physical_tool_gpu': 6})
            with (EXP / 'upstream_run.log').open('w') as log:
                child = subprocess.Popen(command, cwd=ROOT, env=env('6'), stdout=log, stderr=subprocess.STDOUT)
                returncode = child.wait()
            save(EXP / 'upstream_exit.json', {'returncode': returncode, 'at_utc': now()})
            print(f'Upstream finished, exit={returncode}', flush=True)
        finally:
            shutdown(p, 'planner_upstream')
    graphs_path = EXP / 'upstream/graph.jsonl'
    statuses_path = EXP / 'upstream/sample_status.jsonl'
    if not graphs_path.exists() or not statuses_path.exists():
        raise RuntimeError('Upstream did not produce graph/status artifacts')
    graph_rows = [json.loads(x) for x in graphs_path.read_text().splitlines() if x.strip()]
    statuses = {x['sample_id']: x for x in map(json.loads, statuses_path.read_text().splitlines())}
    if not downstream_only:
        save(EXP / 'frozen_upstream.json', {'at_utc': now(), 'graph_sha256': sha(graphs_path),
                                          'sample_status_sha256': sha(statuses_path)})
    p = launch('planner_downstream', 40960, .95, 0, True)
    try:
        sys.path.insert(0, str(ROOT / 'src'))
        from rs_agent.downstream import DownstreamConfig, run_query
        config = DownstreamConfig(base_url=BASE_URL)
        summaries = []
        for row in graph_rows:
            sample_id = row['id']
            folder = EXP / 'downstream' / sample_id
            if statuses[sample_id]['execution_status'] != 'completed':
                save(folder / 'skipped.json', {'status': 'upstream_failed', 'model_call_count': 0})
                summaries.append({'sample_id': sample_id, 'status': 'upstream_failed', 'model_call_count': 0})
                continue
            payload = json.loads(row['messages'][1]['content'])
            print(f'Downstream: {sample_id}', flush=True)
            result = run_query(payload['query'], payload['TEXT'], config, sample_id=sample_id, output_dir=folder)
            summaries.append({k: result.get(k) for k in ['sample_id', 'status', 'answer_type', 'answer',
                                                         'target_ids', 'feedback', 'model_call_count']})
            save(EXP / 'downstream_summary.json', summaries)
            print(f'{sample_id}: {result["status"]}', flush=True)
    finally:
        shutdown(p, 'planner_downstream')
    before = json.loads((EXP / 'source_sha256_before.json').read_text())
    after = hashes()
    save(EXP / 'integrity.json', {'at_utc': now(), 'source_unchanged': before == after,
                                'source_sha256_after': after,
                                'frozen_graph_unchanged': sha(graphs_path) == json.loads((EXP / 'frozen_upstream.json').read_text())['graph_sha256'],
                                'gpu_after': gpu()})
    if before != after:
        raise RuntimeError('Baseline source changed during experiment')
    print('Experiment inference completed. Baseline source and frozen graphs are unchanged.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--downstream-only', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        prepare()
    else:
        try:
            run(resume=args.resume, downstream_only=args.downstream_only)
        except BaseException as error:
            save(EXP / 'execution_error.json', {'at_utc': now(), 'type': type(error).__name__, 'error': str(error)})
            raise
