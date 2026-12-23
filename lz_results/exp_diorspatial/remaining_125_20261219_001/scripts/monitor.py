"""Drive the existing local session, snapshot this run's evidence and update its report."""
import sys, os, time, json, hashlib, subprocess, shutil, fcntl, traceback
from pathlib import Path as P
from datetime import datetime
root=P(__file__).resolve().parents[1]
os.chdir(root)
session=P('../resident')
lock=open('monitor.lock','a')
fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
def get(path):
    return json.loads(P(path).read_text())
def put(path,data):
    p=P(path);t=p.with_suffix('.writing')
    t.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    t.replace(p)
def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')
def log(*s):print(timestamp(),*s,flush=True)
sel=get('selection.json')
batches=sel['batches']
by={s['question_id']:s for s in sel['samples']}
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def commit(src,dst):
    if not dst.exists():
        tmp=dst.with_suffix('.copying')
        shutil.copyfile(src,tmp)
        tmp.replace(dst)
    assert sha(src)==sha(dst),str(dst)
def update():
    state=get(session/'status.json')
    current=state.get('batch')
    done=[];archived=[];pending=[];errors=[]
    for batch,ids in batches.items():
        b=P('..')/batch
        if not b.exists():
            pending.append(batch)
            continue
        if (b/'execution.json').is_file():
            archived.append(batch)
            val=get(b/'run_001/validation.json')
            if not val['passed']:errors.append([batch,val['errors']])
        for k in ids:
            row=by[k]
            u=b/'run_001/samples'/row['sample_id']/'upstream'
            d=P(k)
            if not (u/'request.json').exists():continue
            if not d.exists():
                d.mkdir()
            if not (d/'input.json').is_file():
                assert get(u/'request.json')['question']==row['question']
                img=P(row['image']).name
                assert sha(b/k/img)==row['sha256']==get(u/'request.json')['image']['sha256']
                commit(b/k/img,d/img)
                commit(b/k/'input.json',d/'input.json')
                (d/'upstream').symlink_to(os.path.relpath(u,d),target_is_directory=True)
            if not (u/'status.json').is_file():
                # Only capture the state after a finished round, while no later round has finished.
                if (u/'trace.json').is_file():
                    tr=get(u/'trace.json')
                    rr=tr['rounds'][-1]
                    snap=d/f"round_{rr['round']:02d}.json"
                    if rr.get('execution')=='observed' and not snap.exists() and (u/'extraction_results.partial.json').stat().st_mtime_ns<=(u/'trace.json').stat().st_mtime_ns:
                        payload=get(u/'extraction_results.partial.json')
                        if get(u/'trace.json')==tr:
                            put(snap,payload)
                continue
            if not (d/'status.json').exists():
                status=get(u/'status.json')
                if status['status']=='completed':
                    g=u.parent/'transition/graph.json'
                    if not g.is_file():continue
                    commit(g,d/'graph.json')
                fn='extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json'
                assert not status['downstream_called']
                for file in (fn,'trace.json','status.json'):commit(u/file,d/file)
                log('CASE',k,status['status'],status['objects'],status['elapsed_seconds'])
            done.append(k)
    if pending and not current and state['phase']=='ready' and not (session/'request.json').exists() and not (session/'current.json').exists():
        prev=state.get('last') or {}
        if prev.get('error'):
            errors.append(prev)
        elif len(archived)+len(pending)==len(batches):
            name=pending[0]
            if sha(sel['source'])!=sel['sha256']:raise RuntimeError('Public inputs changed')
            log('SUBMIT',name)
            subprocess.run([sys.executable,str(session/'session.py'),'submit',name,*batches[name]],check=True)
    if state['phase']=='error' or state['phase']=='stopped':errors.append(state)
    if (state.get('last') or {}).get('error'):errors.append(state['last'])
    put('progress.json',dict(updated=timestamp(),pid=os.getpid(),session_pid=state['pid'],phase=state['phase'],active=current,finished=len(done),total=len(by),cases=done,closed_batches=archived,pending=pending,errors=errors))
    return len(done),len(archived),len(done)==len(by) and len(archived)==len(batches),str(errors)
last=None
while True:
    try:
        n,m,end,err=update()
        code=P('scripts/report.py')
        signature=(n,m,[(p.name,p.stat().st_mtime_ns) for p in sorted(P('scripts').glob('*')) if p.is_file()])
        if code.is_file() and P('scripts/report.ready').exists() and last!=signature:
            result=subprocess.run([sys.executable,'-B',str(code)])
            if not result.returncode:last=signature
            else:log('Report update failed',result.returncode)
        if end and last==signature:
            log('COMPLETE',n,m)
            break
    except Exception:
        traceback.print_exc()
    time.sleep(10)
