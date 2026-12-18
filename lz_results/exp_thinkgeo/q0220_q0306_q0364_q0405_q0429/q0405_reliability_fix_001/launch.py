"""Isolated real-model supervisor and GPU resource audit."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]


def now():
    return datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()


def save(name,value):
    (BASE/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def gpu():
    p = subprocess.run(['nvidia-smi','--query-gpu=index,uuid,name,memory.total,memory.used,memory.free,utilization.gpu',
                        '--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=15)
    return {'at':now(),'returncode':p.returncode,'csv':p.stdout,'stderr':p.stderr}


def main():
    command = [sys.executable,'-B','-u',str(BASE/'run_experiment.py')]
    env = {**os.environ,'PYTHONPATH':str(ROOT/'src'),'PYTHONDONTWRITEBYTECODE':'1',
           'CUDA_VISIBLE_DEVICES':'3,6,0,1,7,4','CUDA_DEVICE_ORDER':'PCI_BUS_ID'}
    audit = {'started_at':now(),'command':command,'cwd':str(ROOT),
             'CUDA_VISIBLE_DEVICES':env['CUDA_VISIBLE_DEVICES'],'scope':'q0405 upstream only; conditional GT crop'}
    save('run_command.json',audit)
    before = gpu()
    save('gpu_before.json',before)
    monitor = [before]
    started = time.monotonic()
    with (BASE/'inference.log').open('w') as log:
        p = subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save('native_process.json',{'pid':p.pid,'started_at':now(),'command':command})
        while p.poll() is None:
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                monitor.append(gpu())
                save('gpu_monitor.json',monitor)
    after = gpu()
    save('gpu_after.json',after)
    save('gpu_monitor.json',monitor+[after])
    save('execution.json',{**audit,'finished_at':now(),'returncode':p.returncode,
                           'elapsed_seconds':time.monotonic()-started})
    print('NATIVE_EXIT',p.returncode,flush=True)
    return p.returncode


if __name__=='__main__':
    raise SystemExit(main())
