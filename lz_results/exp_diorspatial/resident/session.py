"""Serial, local-only DIOR jobs. Run from the workspace root."""
import sys, os, re, json, time, fcntl, shutil, traceback, contextlib
from pathlib import Path
from datetime import datetime
base = Path(__file__).resolve().parent
source = Path('/data/lz/Bench/DIOR_Spatial77_20261217/inputs.jsonl')
def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')
def write(path,data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)
def validate(name,ids):
    if not re.fullmatch('batch_[A-Za-z0-9_-]{1,65}',name) or not 1<=len(ids)<=10 or len(set(ids))!=len(ids):
        raise ValueError('use a unique batch_ name and 1 to 10 distinct IDs')
    if any(not re.fullmatch('(?:SR|C)[0-9]{2}|center-[0-9]{5}',i) for i in ids):
        raise ValueError('invalid ID')
    return ['dior-'+i if i.startswith('center-') else 'dior-spatial-'+i for i in ids]
def state(phase,**fields):
    write(base/'status.json',dict(pid=os.getpid(),phase=phase,updated=now(),**fields))
def serve():
    import rs_agent.upstream_cli as upstream
    from rs_agent.cli import load_config,tool_registry
    from rs_agent.trace import sha256
    lock=open(base/'session.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    state('loading')
    config=load_config('configs/react_extraction_zoom_thinking.yaml')
    upstream.configure_environment(config)
    from rs_agent.vlm_backend import Qwen4Backend
    files=list(Path('src/rs_agent').glob('*.py'))+[Path(config['upstream']['prompt_path'])]
    before={p:sha256(p) for p in files}
    with Qwen4Backend(config['upstream']['backend'],base/'runtime') as backend,tool_registry(config) as registry:
        # run_samples owns each planner, while this process owns the tool and Qwen sessions.
        upstream.tool_registry=lambda cfg: contextlib.nullcontext(registry)
        last=None
        while True:
            state('ready',last=last)
            while not (base/'request.json').exists():
                time.sleep(2)
                if (base/'stop').exists():
                    state('stopping')
                    return
            req=base/'current.json'
            (base/'request.json').replace(req)
            name=None
            try:
                job=json.loads(req.read_text())
                name,ids=job['name'],job['ids']
                keys=validate(name,ids)
                if any(sha256(p)!=v for p,v in before.items()):
                    raise RuntimeError('Workspace has changed since loading. Restart for updated source.')
                samples={s['sample_id']:s for s in upstream.read_public_inputs(source)}
                inputs=[samples[k] for k in keys]
                dest=base.parent/name
                dest.mkdir()
                rows={r['sample_id']:(ix,r) for ix,r in enumerate(map(json.loads,source.read_text().splitlines()),1)}
                selection=[]
                for code,s in zip(ids,inputs):
                    ix,r=rows[s['sample_id']]
                    sub=dest/code
                    sub.mkdir()
                    img=sub/Path(s['image']).name
                    shutil.copyfile(s['image'],img)
                    write(sub/'input.json',dict(r,image=img.name))
                    selection.append(dict(question_id=code,inputs_line=ix,sha256=sha256(img),**r))
                write(dest/'selection.json',dict(source=str(source),samples=selection))
                state('running',batch=name,ids=ids)
                start=now()
                registry._hbb_observation=registry._hbb_image=registry._hbb_image_sha256=None
                print('START',start,name,ids,flush=True)
                with open(dest/'inference.log','x',buffering=1) as log,contextlib.redirect_stdout(log):
                    result=upstream.run_samples(config,inputs,dest/'run_001',backend=backend)
                for code,k in zip(ids,keys):
                    src=dest/'run_001/samples'/k/'upstream'
                    for f in ('status.json','trace.json','extraction_results.json' if (src/'extraction_results.json').is_file() else 'extraction_results.partial.json'):
                        shutil.copyfile(src/f,dest/code/f)
                shutil.copyfile(base/'runtime/runtime.json',dest/'runtime.json')
                last=dict(batch=name,result=result,start=start,end=now(),pid=os.getpid())
                write(dest/'execution.json',last)
            except Exception as e:
                traceback.print_exc()
                last=dict(batch=name,error=repr(e),end=now())
            print('DONE',last,flush=True)
            req.replace(base/'last_request.json')
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='submit':
        name,*ids=sys.argv[2:]
        keys=validate(name,ids)
        assert set(keys)<={json.loads(row)['sample_id'] for row in source.read_text().splitlines()}
        if (base.parent/name).exists() or (base/'request.json').exists():
            raise FileExistsError('Batch exists or queue occupied')
        pending=base/('pending-'+str(os.getpid()))
        write(pending,dict(name=name,ids=ids))
        os.link(pending,base/'request.json')
        pending.unlink()
        print('Queued',name,ids)
    elif cmd=='serve':
        try:
            serve()
        except BaseException:
            state('error',exception=traceback.format_exc())
            raise
        state('stopped')
    elif cmd=='status':
        print((base/'status.json').read_text())
    elif cmd=='stop':
        (base/'stop').touch()
    else:
        raise ValueError(cmd)
