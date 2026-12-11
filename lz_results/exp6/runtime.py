"""Experiment-local GPU service lifecycle, reused from the verified exp5 launcher."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.request
EXP=Path(__file__).resolve().parent
ROOT=EXP.parents[1]
PYTHON='/data/wgq/anaconda3/envs/rs_agent/bin/python'
PORT=18036
BASE_URL=f'http://127.0.0.1:{PORT}/v1'
GPUS='3,6'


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
