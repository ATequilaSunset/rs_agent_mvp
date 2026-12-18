"""One real HBB call, original q0129 pixels, car prompt, unchanged defaults."""
from datetime import datetime
import json
from pathlib import Path
import time
import traceback
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent


def main():
    from rs_agent.cli import load_config,tool_registry
    from rs_agent.upstream_cli import configure_environment
    from rs_agent.trace import save_json,sha256
    config=load_config(BASE/'config.yaml');configure_environment(config)
    out=BASE/'q0129_hbb_car_only';out.mkdir(exist_ok=False)
    image=BASE/'inputs/images/q0129.png'
    start=time.monotonic()
    request={'started_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
             'image':str(image),'image_sha256':sha256(image),'arguments':{'categories':['car']},
             'tool_device':config['tool_device'],'physical_tool_gpu':config['physical_tool_gpu'],
             'full_original_image':True,'cropped':False,'qwen_model_called':False}
    save_json(out/'request.json',request)
    try:
        with tool_registry(config) as registry:
            observation=registry.call('hbb_detect',str(image),request['arguments'],out/'tool')
            save_json(out/'observation.json',observation)
        save_json(out/'execution.json',{**request,'status':'completed',
            'detections':len(observation['detections']),'elapsed_seconds':time.monotonic()-start,
            'tool_calls':1,'downstream_model_calls':0,'offline_tests':False,'historical_response_replay':False})
        print('HBB_CAR_ONLY_COMPLETED',len(observation['detections']),flush=True)
    except BaseException as error:
        save_json(out/'execution.json',{**request,'status':'error','error':repr(error),
            'traceback':traceback.format_exc(),'elapsed_seconds':time.monotonic()-start})
        raise


if __name__=='__main__':main()
