"""Finish the interrupted run's standard integrity checks for its six finalized cases."""
from pathlib import Path
import json,hashlib
from rs_agent.upstream_cli import validate_upstream_run
root=Path(__file__).resolve().parent
r=root/'run_001'
def read(p):return json.loads((r/p).read_text())
def save(p,val):
 with (r/p).open('x') as f:json.dump(val,f,indent=2);f.write('\n')
before=read('downstream_before.json')
assert len(read('report.json')['cases'])==6
assert all((r/'samples'/s['sample_id']/'upstream/status.json').exists() for s in read('report.json')['cases'])
ok=all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==sha for p,sha in before.items())
save('downstream_integrity.json',dict(passed=ok,scope='checked after interrupted process exit'))
assert ok
v=validate_upstream_run(r)
print(v)
save('validation.json',v)
assert v['passed']
