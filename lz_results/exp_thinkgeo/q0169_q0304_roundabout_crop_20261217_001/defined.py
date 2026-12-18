"""Fresh, separately recorded crop-only follow-up. Adds a definition to the original detection prompt."""
from run import base,root,configure_environment,Qwen4Backend,MultimodalPlanner,ExtractionState,now,sha256,save_json
import json, os, sys, yaml, traceback
from pathlib import Path
from PIL import Image
definition=(
    "For this aerial detection task, a roundabout is a road junction where multiple approach roads "
    "connect to a circular roadway around a central island. Traffic circles and mini-roundabouts count. "
    "Use visible road geometry; signs, lane markings and traffic rules need not be verified. "
    "For each such junction draw a tight bounding box around the entire circular roadway including the island, "
    "excluding the approach roads. If none is visible, return an empty detections array. "
)
class DefinedDetector(Qwen4Backend):
    def generate(self,system,prompt,image_path,output_dir,**kwargs):
        assert kwargs['purpose']=='perceive_detection'
        return super().generate(system,definition+prompt,image_path,output_dir,**kwargs)
if __name__=='__main__':
    out=base/'definition_001'
    out.mkdir()
    config=yaml.safe_load((base/'config.yaml').read_text())
    configure_environment(config)
    cfg=config['upstream']
    cases=json.loads((base/'plan.json').read_text())['cases']
    audit=dict(start=now(),pid=os.getpid(),definition=definition,config=config,results={})
    save_json(out/'execution.json',audit)
    with DefinedDetector(cfg['backend'],out/'runtime') as backend:
        planner=MultimodalPlanner(backend,root/cfg['prompt_path'],perception_tokens=cfg['perception_tokens'])
        for q,s in cases.items():
            path=Path(s['crop'])
            assert sha256(path)==s['crop_sha256']
            with Image.open(path) as im:
                state=ExtractionState(dict(path=str(path),sha256=sha256(path),width=im.width,height=im.height))
            state.set_requirements([dict(category='roundabout',attributes=['bbox','center'])])
            planner.start_sample()
            counts=dict(vision_generation_requests=0,processed_images=0)
            case=q+'_crop'
            print(now(),case,flush=True)
            try:
                result=planner.perceive(state,dict(mode='detect',categories=['roundabout']),out/case,counts)
                result['missing_evidence']=state.missing()
                result['original_boxes']=[[v+s['roi_xyxy'][i%2] for i,v in enumerate(obj['bbox'])] for obj in state.objects]
            except Exception as e:
                traceback.print_exc()
                result=dict(error=repr(e))
            audit['results'][case]=dict(**result,**counts,usage=planner.usage(),finished=now())
            print(audit['results'][case],flush=True)
            save_json(out/'execution.json',audit)
    audit['end']=now()
    save_json(out/'execution.json',audit)
    print('DONE',now())
