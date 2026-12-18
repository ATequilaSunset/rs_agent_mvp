from pathlib import Path
from datetime import datetime
import subprocess, os, sys, json, time, yaml
base=Path(__file__).resolve().parent
def now(): return datetime.now().astimezone().isoformat()
def save(name,data): (base/name).write_text(json.dumps(data,indent=2)+'\n')
def query(field):
    return [list(map(str.strip,line.split(','))) for line in subprocess.check_output(['nvidia-smi','--query-'+field,'--format=csv,noheader,nounits'],text=True,timeout=20).splitlines()]
def devices(): return query('gpu=index,uuid,pci.bus_id,memory.free')
def children(pid):
    pids={pid}
    for path in Path('/proc',str(pid),'task').glob('*/children'):
        try: ids=path.read_text().split()
        except OSError: continue
        for child in ids: pids.update(children(int(child)))
    return pids
gpu=yaml.safe_load((base/'config.yaml').read_text())['upstream']['physical_gpus']
assert gpu=='3,7,1,5,6,4'
dev=devices()
assert [x[0] for x in sorted(dev,key=lambda x:x[2])]==list(map(str,range(8)))
mapping={u:int(i) for i,u,b,f in dev}
save('continue_gpu_before.json',dev)
env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu,CUDA_DEVICE_ORDER='PCI_BUS_ID',PYTHONPATH=str(Path.cwd()/'src'),PYTHONDONTWRITEBYTECODE='1')
cmd=[sys.executable,'-B','-u','-m','rs_agent.upstream_cli','--config',str(base/'config.yaml'),'--input-jsonl',str(base/'inputs/inputs.jsonl'),'--output-dir',str(base/'run_003')]
finished=[c['sample_id'] for c in json.loads((base/'run_001/report.json').read_text())['cases']]
ids=[json.loads(s)['sample_id'] for s in (base/'inputs/inputs.jsonl').read_text().splitlines()]
assert finished==ids[:6] and len(ids)==12 and not (base/'run_003').exists()
for sid in ids[6:]:cmd.extend(['--sample-id',sid])
audit=dict(start=now(),command=cmd,cwd=str(Path.cwd()),physical_gpus=gpu)
start=time.monotonic()
with (base/'continue_inference.log').open('x') as log, (base/'continue_gpu_monitor.jsonl').open('x') as monitor:
    p=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT)
    audit['pid']=p.pid
    save('continue_execution.json',audit)
    print(audit,flush=True)
    while p.poll() is None:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                pids=children(p.pid)
                usage=[dict(pid=int(pid),gpu=mapping[u],MiB=int(m)) for u,pid,m in query('compute-apps=gpu_uuid,pid,used_memory') if int(pid) in pids]
                print(json.dumps(dict(at=now(),usage=usage)),file=monitor,flush=True)
            except Exception as error: print(json.dumps(dict(at=now(),error=str(error))),file=monitor,flush=True)
audit.update(end=now(),elapsed_seconds=time.monotonic()-start,returncode=p.returncode)
save('continue_execution.json',audit)
print(audit)
save('continue_gpu_after.json',devices())
sys.exit(p.returncode)
