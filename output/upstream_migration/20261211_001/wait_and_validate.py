"""Wait for the user's original four GPUs, then run the new upstream once.

This queue never changes GPU selection or terminates unrelated processes.
It stops if source/input fingerprints change while waiting.
"""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PYTHON = Path('/data/wrj/sr_harness/bin/python')
GPUS = [3, 6, 2, 7]
RUN = BASE / 'real_run_001'
POLL_SECONDS = 45
LOCK = BASE / 'wait_and_validate.lock'
child = None


def now():
    return datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()


def save(phase, **details):
    value = {'phase': phase, 'updated_at': now(), 'monitor_pid': os.getpid(),
             'physical_gpus': GPUS, 'poll_seconds': POLL_SECONDS, 'output_dir': str(RUN), **details}
    temporary = BASE / 'queue_status.json.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(BASE / 'queue_status.json')
    print(json.dumps(value, ensure_ascii=False), flush=True)


def fingerprints():
    paths = [*sorted((ROOT/'src/rs_agent').glob('*.py')),
             ROOT/'prompts/planner_extraction.txt', *sorted((ROOT/'configs').glob('*')),
             *sorted((BASE/'public_inputs').rglob('*'))]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths if p.is_file()}


def cancel(signum, frame):
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
    save('cancelled', signal=signum, child_pid=child.pid if child else None)
    raise SystemExit(128 + signum)


def main():
    global child
    if RUN.exists():
        raise FileExistsError('Refuse to reuse run directory: ' + str(RUN))
    with LOCK.open('x') as lock:
        lock.write(str(os.getpid()))
    signal.signal(signal.SIGTERM, cancel)
    signal.signal(signal.SIGINT, cancel)
    baseline = fingerprints()
    (BASE/'queued_source_sha256.json').write_text(json.dumps(baseline, indent=2) + '\n')
    stable = 0
    while True:
        if fingerprints() != baseline:
            save('stopped_source_or_input_changed', reason='Requeue only after reviewing changed source/input')
            return 2
        query = subprocess.run(['nvidia-smi', '--id=' + ','.join(map(str, GPUS)),
            '--query-gpu=index,memory.used,utilization.gpu', '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=15)
        if query.returncode:
            stable = 0
            save('waiting_gpu_query', error=query.stderr.strip())
        else:
            rows = [[int(v.strip()) for v in line.split(',')] for line in query.stdout.splitlines() if line.strip()]
            ready = {r[0] for r in rows} == set(GPUS) and all(r[1] <= 128 and r[2] <= 3 for r in rows)
            stable = stable+1 if ready else 0
            save('waiting_gpus', gpu_observations=[{'index': i, 'memory_used_mib': m, 'utilization_pct': u}
                 for i, m, u in rows], consecutive_free_checks=stable, required_free_checks=2)
            if stable >= 2:
                break
        time.sleep(POLL_SECONDS)
    command = [str(PYTHON), '-u', '-B', '-m', 'rs_agent.upstream_cli', '--config',
        str(ROOT/'configs/react_extraction.yaml'), '--input-jsonl', str(BASE/'public_inputs/inputs.jsonl'),
        '--output-dir', str(RUN)]
    (BASE/'queued_command.json').write_text(json.dumps({'command': command, 'scheduled_at': now()}, indent=2) + '\n')
    env = {**os.environ, 'PYTHONPATH': str(ROOT/'src'), 'CUDA_VISIBLE_DEVICES': ','.join(map(str, GPUS)),
           'CUDA_DEVICE_ORDER': 'PCI_BUS_ID', 'PYTHONDONTWRITEBYTECODE': '1'}
    with (BASE/'real_run_001.log').open('x') as logfile:
        child = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                 stdout=logfile, stderr=subprocess.STDOUT, start_new_session=True)
        save('running', child_pid=child.pid, command=command)
        code = child.wait()
    validation = RUN/'validation.json'
    save('completed' if code == 0 else 'failed', child_pid=child.pid, exit_code=code,
         validation=json.loads(validation.read_text()) if validation.exists() else None)
    return code


if __name__ == '__main__':
    try:
        sys.exit(main())
    finally:
        # An O_EXCL failure belongs to another monitor; never remove its lock.
        if LOCK.exists() and LOCK.read_text() == str(os.getpid()):
            LOCK.unlink()
