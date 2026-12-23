"""Time one unchanged downstream_cli.execute_record call per sample after shared model load."""
import datetime
import hashlib
import json
from pathlib import Path
import sys
import time
from rs_agent import downstream_cli as cli

root = Path(__file__).resolve().parent
run = root / sys.argv[1]
input_file = root / (sys.argv[2] if len(sys.argv)>2 else 'inputs.jsonl')
def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def event(name, **detail):
    with (root/(run.name+'_time.jsonl')).open('a', encoding='utf-8') as log:
        log.write(json.dumps(dict(time=now(), event=name, **detail),ensure_ascii=False)+'\n')

original = cli.execute_record
def timed(*args, **kwargs):
    key=kwargs['sample_id']
    event('start',sample_id=key)
    start=time.perf_counter()
    result=original(*args,**kwargs)
    elapsed=time.perf_counter()-start
    stages={s['stage']:s['elapsed_seconds'] for s in result['steps'] if s['model_called']}
    event('finish',sample_id=key,status=result['status'],elapsed_s=elapsed,model_s=sum(stages.values()),stages=stages,folder=str(kwargs['output_dir'].relative_to(root)))
    return result

if __name__=='__main__':
    cli.execute_record=timed
    config=cli.DownstreamConfig(condition="D_graph_board", profile=str(root/'profile.yaml'), thinking=False,
        seed=42,temperature=0.0,max_tokens=2048,locator_max_tokens=1024,max_model_len=40960).validate()
    records=cli._load_inputs(input_file) if input_file.name!="variant.jsonl" else []
    variant=cli._load_inputs(root/"variant.jsonl")
    cli._reserve_output(run)
    files=[*Path('src/rs_agent').rglob('*.py'),*Path('knowledge_base/downstream').glob('*.md'),*Path('prompts').glob('downstream_spatial*.txt'),root/'profile.yaml',Path(__file__)]
    meta=dict(variant_sha256=sha(root/"variant.jsonl"),input=input_file.name,sha256=sha(input_file),sample_ids=[x['sample_id'] for x in records],
              source_sha256={str(f):sha(f) for f in files})
    (root/(run.name+'_launch.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
    event('load_start')
    with cli.standalone_client(config.profile, run/'runtime',config.max_model_len,config.tokenizer_path) as client:
        event('loaded')
        if records:
            destination = run/"originals"
            destination.mkdir()
            summary,_=cli.run_records(records,[None]*len(records),"live",config,destination,client,conditions=[config.condition])
            event("originals_done",status_counts=summary["status_counts"])
        event("variant_start")
        summary,_=cli.run_records(variant,[None],"live",config,run/"variant",client,conditions=[config.condition])
    event("end",variant_status=summary["status_counts"])
