"""Two independent local Qwen4 detections per scene. No QA, old responses or planner decisions."""
from pathlib import Path
import sys, json, traceback, datetime, os, yaml
from PIL import Image
base=Path(__file__).resolve().parent
root=base.parents[2]
sys.path.insert(0,str(root/'src'))
from rs_agent.trace import save_json,sha256
from rs_agent.upstream_cli import configure_environment
from rs_agent.vlm_backend import Qwen4Backend
from rs_agent.multimodal_planner import MultimodalPlanner
from rs_agent.extraction import ExtractionState

source=base.parent/'q0169_q0300_q0304_q0387_requirements_retest_20261217_001'
def now():
    return datetime.datetime.now().astimezone().isoformat()
def prepare():
    expected=json.loads((source/'selection.json').read_text())['images_sha256']
    plan={}
    for q,(cx,cy) in [('q0169',(470,574)),('q0304',(444,490))]:
        src=source/'inputs/images'/(q+'.png')
        assert sha256(src)==expected['thinkgeo_'+q]
        roi=[cx-288,cy-288,cx+288,cy+288]
        dest=base/(q+'_crop.png')
        with Image.open(src) as im:
            assert im.mode=='RGB' and im.width>=roi[2] and im.height>=roi[3] and min(roi)>=0
            tile=im.crop(roi)
            tile.save(dest)
            with Image.open(dest) as written:
                assert tile.tobytes()==written.tobytes()
            plan[q]=dict(original=str(src),original_size=im.size,original_sha256=sha256(src),
                        crop=str(dest),crop_sha256=sha256(dest),roi_xyxy=roi,manual_island_center=[cx,cy])
    save_json(base/'plan.json',dict(prepared=now(),cases=plan,
        assessment='Inspect all boxes on original frame for visible island and junction. Report offset from manual island center. Distinguish center island from full circulatory roadway.'))
    (base/'config.yaml').write_bytes((source/'config.yaml').read_bytes())

def run(out):
    out.mkdir()
    config=yaml.safe_load((base/'config.yaml').read_text())
    configure_environment(config)
    cfg=config['upstream']
    samples=json.loads((base/'plan.json').read_text())['cases']
    info=dict(start=now(),pid=os.getpid(),config=config,results={},source_sha256={
        f:sha256(root/'src/rs_agent'/f) for f in ('vlm_backend.py','multimodal_planner.py','extraction.py','structured_generation.py')})
    save_json(out/'execution.json',info)
    with Qwen4Backend(cfg['backend'],out/'runtime') as backend:
        planner=MultimodalPlanner(backend,root/cfg['prompt_path'],perception_tokens=cfg['perception_tokens'])
        for mode in ['crop','original']:
            for q,s in samples.items():
                case=q+'_'+mode
                path=Path(s[mode])
                assert sha256(path)==s[mode+'_sha256']
                with Image.open(path) as im:
                    state=ExtractionState(dict(path=str(path),sha256=sha256(path),width=im.width,height=im.height))
                state.set_requirements([dict(category='roundabout',attributes=['bbox','center'])])
                planner.start_sample()
                counts=dict(vision_generation_requests=0,processed_images=0)
                print(now(),case,flush=True)
                try:
                    result=planner.perceive(state,dict(mode='detect',categories=['roundabout']),out/case,counts)
                    result['missing_evidence']=state.missing()
                    offset=s['roi_xyxy'][:2] if mode=='crop' else [0,0]
                    result['original_boxes']=[[v+offset[i%2] for i,v in enumerate(obj['bbox'])] for obj in state.objects]
                except Exception as e:
                    traceback.print_exc()
                    result=dict(error=repr(e))
                info['results'][case]=dict(**result,**counts,usage=planner.usage(),finished=now())
                print(info['results'][case],flush=True)
                save_json(out/'execution.json',info)
    info['end']=now()
    save_json(out/'execution.json',info)
    print('DONE',now())
if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare()
    else:
        assert sys.argv[1].startswith('run_') and sys.argv[1].isalnum()==False and Path(sys.argv[1]).name==sys.argv[1]
        run(base/sys.argv[1])
