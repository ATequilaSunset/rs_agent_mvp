"""Repeat exp1's runtime settings on only the two exp2 questions."""
import datetime,json,os,pathlib,socket,subprocess,sys,time,urllib.request,signal
exp=pathlib.Path(__file__).resolve().parent
root=exp.parents[2]
prior=json.loads((root/'lz_results/exp1/planner/launch.json').read_text())
out=exp/'planner';out.mkdir(exist_ok=False)
assert prior['gpus']=='4,5' and prior['port']==18004
with socket.socket() as s:s.bind(('127.0.0.1',prior['port']))
def gpu():
 return subprocess.check_output(['nvidia-smi','-i','4,5','--query-gpu=index,memory.used,memory.free','--format=csv,noheader'],text=True)
before=gpu()
assert all(int(line.split(',')[1].strip().split()[0])<500 for line in before.splitlines()),before
env={**os.environ,'CUDA_VISIBLE_DEVICES':'4,5','CUDA_DEVICE_ORDER':'PCI_BUS_ID','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','VLLM_WORKER_MULTIPROC_METHOD':'spawn','PYTHONPATH':str(root/'src'),'PYTHONDONTWRITEBYTECODE':'1'}
cmd=prior['command']
assert cmd[0]==sys.executable and cmd[cmd.index('--port')+1]=='18004'
with (out/'server.log').open('wb') as log:
 p=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,cwd=root)
launch={**prior,'pid':p.pid,'log_path':str(out/'server.log'),'started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'gpu_before':before}
(out/'launch.json').write_text(json.dumps(launch,indent=2)+'\n')
print('Planner launched',p.pid,flush=True)
code=1
try:
 deadline=time.monotonic()+600
 while time.monotonic()<deadline:
  if p.poll() is not None:raise RuntimeError('Planner exited: '+str(p.returncode))
  try:
   with urllib.request.urlopen('http://127.0.0.1:18004/v1/models',timeout=3) as res: models=json.load(res)
   assert any(x['id']=='qwen3-32b' for x in models['data'])
   (out/'service_models.json').write_text(json.dumps(models,indent=2)+'\n')
   print('Planner ready',flush=True);break
  except Exception:time.sleep(5)
 else:raise RuntimeError('Planner readiness timeout')
 tool_env={**env,'CUDA_VISIBLE_DEVICES':'5','YOLO_CONFIG_DIR':str(root/'.cache/ultralytics'),'MPLCONFIGDIR':str(root/'.cache/matplotlib'),'MPLBACKEND':'Agg'}
 args=[sys.executable,'-u','-m','rs_agent.cli','run','--config',str(exp/'exp_config.yaml'),'--split','all','--run-id','upstream']
 with (exp/'upstream_run.log').open('w') as log:
  run=subprocess.Popen(args,cwd=root,env=tool_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  assert run.stdout
  for line in run.stdout:
   log.write(line);log.flush();print(line,end='',flush=True)
  code=run.wait()
finally:
 gpu_before=gpu()
 if p.poll() is None:
  assert os.getpgid(p.pid)==p.pid
  os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=45)
  except subprocess.TimeoutExpired:
   os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=15)
 time.sleep(2)
 with socket.socket() as s:
  s.settimeout(.3);closed=s.connect_ex(('127.0.0.1',18004))!=0
 report={'pid':p.pid,'port':18004,'gpus':'4,5','port_closed':closed,'gpu_before':gpu_before,'gpu_after':gpu(),'stopped_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'batch_exit_code':code}
 (out/'shutdown.json').write_text(json.dumps(report,indent=2)+'\n')
 print('Planner shutdown:',json.dumps(report),flush=True)
raise SystemExit(code)
