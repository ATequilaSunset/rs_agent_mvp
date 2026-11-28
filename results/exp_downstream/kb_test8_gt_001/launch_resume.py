"""Detach the five unstarted requests; do not reissue any existing attempt."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
launch_path=HERE/'resume_launch.json'
if launch_path.exists():
    raise FileExistsError('Resume launcher already used; inspect its recorded process')
with (HERE/'resume_run.log').open('ab',buffering=0) as log:
    child=subprocess.Popen(['/data/wgq/anaconda3/envs/rs_agent/bin/python','-u',
        str(ROOT/'scripts/run_kb_gt_test8.py'),'--resume-unstarted'],cwd=ROOT,
        stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
launch={'pid':child.pid,'started_at_utc':datetime.now(timezone.utc).isoformat(),
    'detached':True,'command':'scripts/run_kb_gt_test8.py --resume-unstarted',
    'log_path':str(HERE/'resume_run.log'),'policy':'skip every existing attempt; do not retry interrupted A19503'}
launch_path.write_text(json.dumps(launch,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(launch,ensure_ascii=False,indent=2))
