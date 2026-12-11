"""Detached, owned-service Twenty-image selected-tool diagnostic run; leave unrelated GPUs/processes alone."""
from pathlib import Path
import datetime,json,os,socket,subprocess,sys,time,urllib.request
ROOT=Path('/data/lz/pythonProjects/RS_Agent_MVP'); HERE=Path(__file__).resolve().parent
PY='/data/wgq/anaconda3/envs/rs_agent/bin/python'; RUN='expanded20_20261208_001'; ENV={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
def save(name,value):
    path=HERE/name; temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');temp.replace(path)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def state(status,**kwargs):save('status.json',{'status':status,'updated_at_utc':now(),'run_id':RUN,**kwargs});print(now(),status,kwargs,flush=True)
def gpu():return subprocess.check_output(['nvidia-smi','-i','4,5','--query-gpu=index,memory.used,memory.free','--format=csv,noheader,nounits'],text=True)
owned=None; rc=1
try:
    state('checking_resources'); before=gpu(); save('gpu_before.json',{'output':before})
    gpu_rows=[tuple(map(int,line.split(','))) for line in before.splitlines() if line.strip()]; assert len(gpu_rows)==2 and {r[0] for r in gpu_rows}=={4,5} and all(r[1]<100 for r in gpu_rows),f'GPU 4 or 5 is not idle: {before}'
    with socket.socket() as s:s.bind(('127.0.0.1',18000))
    if (ROOT/'wrj_results/exp9_spatial_roles'/RUN).exists():raise FileExistsError(RUN)
    state('starting_service')
    with (HERE/'service_start.log').open('w') as f:
        subprocess.run([PY,'scripts/start_planner.py','--gpus','4,5','--port','18000','--max-model-len','40960','--gpu-memory-utilization','0.95','--reasoning-parser','deepseek_r1'],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT,check=True)
    launch=json.loads((ROOT/'output/planner/launch.json').read_text()); owned=launch['pid'];save('service_launch.json',launch)
    state('waiting_for_service',service_pid=owned)
    deadline=time.monotonic()+900
    while True:
        try:
            with urllib.request.urlopen('http://127.0.0.1:18000/v1/models',timeout=5) as resp: models=json.load(resp)
            model=next(m for m in models['data'] if m['id']=='qwen3-32b')
            assert model.get('max_model_len',40960)>=40960;save('service_models.json',models);break
        except (OSError,StopIteration):
            stat=Path(f'/proc/{owned}/stat')
            if not stat.exists() or stat.read_text().split(') ')[-1].split()[0]=='Z':raise RuntimeError('Owned planner exited before readiness')
            if time.monotonic()>deadline:raise TimeoutError('Owned planner not ready after 900s')
            time.sleep(5)
    state('running_smoke',service_pid=owned,limit=20)
    with (HERE/'run.log').open('w') as f:
        rc=subprocess.run([PY,'-u','wrj_scripts/run_exp9_expanded20_diagnostic.py','--run-id',RUN],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT).returncode
    (HERE/'run_exit_code').write_text(str(rc)+'\n');state('inference_finished',returncode=rc)
except BaseException as exc:
    state('error',error=f'{type(exc).__name__}: {exc}');rc=1
finally:
    if owned is not None:
        try:
            active=json.loads((ROOT/'output/planner/launch.json').read_text())
            if active.get('pid')!=owned:raise RuntimeError('Planner ownership changed; refusing stop')
            with (HERE/'service_release.log').open('w') as f:
                stop=subprocess.run([PY,'scripts/stop_planner.py'],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT)
            report=ROOT/'output/planner/shutdown.json'
            if report.exists():save('service_shutdown.json',json.loads(report.read_text()))
            if stop.returncode:raise RuntimeError(f'Stop returned {stop.returncode}')
        except BaseException as exc:
            state('cleanup_error',error=f'{type(exc).__name__}: {exc}');rc=1
    if rc==0:
        try:
            state('analyzing_saved_outputs')
            with (HERE/'analysis.log').open('w') as f:
                subprocess.run([PY,'-u',str(HERE/'analyze_saved.py')],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT,check=True)
            state('rendering_saved_outputs')
            with (HERE/'visualization.log').open('w') as f:
                subprocess.run([PY,'-u',str(HERE/'render_visualizations.py')],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT,check=True)
        except BaseException as exc:
            state('analysis_error',error=f'{type(exc).__name__}: {exc}');rc=1
    state('completed' if rc==0 else 'failed',returncode=rc)
    (HERE/'exit_code').write_text(str(rc)+'\n')
sys.exit(rc)
