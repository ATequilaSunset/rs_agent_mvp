"""Tool-level SAM3 integration check using the fresh run's real HBB observation.
This is not a Planner action and never changes its extraction results or graph.
"""
import json
from pathlib import Path
import traceback
from rs_agent.cli import load_config
from rs_agent.upstream_cli import configure_environment
from rs_agent.sam3_backend import Sam3Backend, resolve_planner_sam3_arguments
from rs_agent.trace import save_json, sha256

BASE=Path(__file__).resolve().parent
UP=BASE/'run_001/samples/thinkgeo_q0393/upstream'
OUT=BASE/'sam3_tool_probe'


def main():
    assert not OUT.exists()
    OUT.mkdir()
    req=json.loads((UP/'request.json').read_text())
    observations=[(p,json.loads(p.read_text())) for p in sorted(UP.glob('round_*/observation.json'))]
    # Native Planner execution, when present, already exercises the same adapter.
    actual=[(p,b) for p,b in observations if b['tool']=='segment_objects']
    if actual:
        p,b=actual[-1]
        save_json(OUT/'report.json',{'source':'native Planner action; no extra model call',
            'observation':str(p),'observation_sha256':sha256(p),'status':b['status'],'detections':len(b['detections'])})
        print('SAM3 entry already verified by native action')
        return
    hbb=[(p,b) for p,b in observations if b['tool']=='hbb_detect']
    assert hbb, 'No fresh native HBB observation is available'
    p,guidance=hbb[-1]
    assert guidance['status']=='ok' and guidance['image_sha256']==req['image']['sha256']
    assert sha256(req['image']['path'])==req['image']['sha256']
    arguments={'categories':['above-ground swimming pool']}
    resolved=resolve_planner_sam3_arguments(arguments,[guidance])
    save_json(OUT/'request.json',{'scope':'fixed tool integration probe outside Planner trajectory',
        'hbb_observation':str(p),'hbb_observation_sha256':sha256(p),
        'raw_planner_style_arguments':arguments,'resolved_arguments':resolved,'physical_gpu':6})
    config=load_config('configs/react_extraction.yaml')
    configure_environment(config)
    backend=Sam3Backend(config['segmentation'],device=config['tool_device'])
    try:
        result=backend.call(req['image']['path'],req['image']['width'],req['image']['height'],resolved,OUT/'tool')
        save_json(OUT/'observation.json',result)
        save_json(OUT/'report.json',{'source':'fixed tool probe; not added to native upstream state',
            'status':result['status'],'canonical_categories':resolved['categories'],
            'bound_hbb_boxes':len(resolved['box_prompts']),'detections':len(result['detections']),
            'original_hbb_unchanged':sha256(p)==json.loads((OUT/'request.json').read_text())['hbb_observation_sha256']})
        print(json.dumps(json.loads((OUT/'report.json').read_text()),ensure_ascii=False),flush=True)
    except Exception as error:
        save_json(OUT/'error.json',{'error':repr(error),'traceback':traceback.format_exc()})
        raise
    finally:
        backend.close()


if __name__=='__main__':main()
