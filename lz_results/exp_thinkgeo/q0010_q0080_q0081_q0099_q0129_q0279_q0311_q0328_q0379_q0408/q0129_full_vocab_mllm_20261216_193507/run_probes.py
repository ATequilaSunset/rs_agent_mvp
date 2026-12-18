"""Real q0129 detector probes. No planner loop, answer selection or replay."""
from datetime import datetime
import copy
import json
from pathlib import Path
import time
import traceback
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent

def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()

def main():
    from rs_agent.cli import load_config, tool_registry
    from rs_agent.upstream_cli import configure_environment
    from rs_agent.trace import save_json, sha256
    config=load_config(BASE/"config.yaml")
    configure_environment(config)
    from PIL import Image
    from rs_agent.extraction import ExtractionState, validate_extractions
    from rs_agent.extraction_graph import extractions_to_graph
    from rs_agent.multimodal_planner import MultimodalPlanner
    from rs_agent.vlm_backend import Qwen4Backend
    image=BASE/"inputs/q0129.png"
    with Image.open(image) as im: identity={"path":str(image),"sha256":sha256(image),"width":im.width,"height":im.height}
    classes=json.loads((BASE/"inputs/hbb_full_vocabulary.json").read_text())["classes"]
    start=time.monotonic();results=[]
    def save_state(state, folder):
        extraction=state.export();validate_extractions(extraction,policy=state.policy)
        save_json(folder/"extraction_results.json",extraction)
        graph=extractions_to_graph(extraction,policy=state.policy)
        save_json(folder/"transition/graph.json",graph)
        return len(graph["E"])
    with tool_registry(config) as registry:
        for name,categories in [("hbb_full_21",classes),("hbb_full_21_plus_car",classes+["car"])]:
            folder=BASE/name;folder.mkdir();t=time.monotonic()
            request={"condition":name,"started_at":now(),"image":identity,"arguments":{"categories":categories},
                "qwen_called":False,"full_image":True,"tool_device":config["tool_device"],"physical_tool_gpu":config["physical_tool_gpu"]}
            save_json(folder/"request.json",request)
            try:
                observation=registry.call("hbb_detect",str(image),request["arguments"],folder/"tool")
                save_json(folder/"raw_observation.json",observation)
                bound=copy.deepcopy(observation);bound.update(image_sha256=identity["sha256"],image_size={k:identity[k] for k in ["width","height"]})
                save_json(folder/"observation.json",bound)
                state=ExtractionState(identity,policy=config.get("spatial_policy"))
                state.ingest_detections("obs_01",bound,folder/"observation.json",categories)
                entities=save_state(state,folder)
                counts={c:sum(d["category"]==c for d in observation["detections"]) for c in sorted({d["category"] for d in observation["detections"]})}
                result={"condition":name,"status":"completed","detections":len(observation["detections"]),"category_counts":counts,"graph_entities":entities,"elapsed_seconds":time.monotonic()-t}
            except Exception as error:
                result={"condition":name,"status":"error","error":repr(error),"traceback":traceback.format_exc(),"elapsed_seconds":time.monotonic()-t}
            save_json(folder/"execution.json",result);results.append(result);save_json(BASE/"progress.json",results);print("PROBE_RESULT",json.dumps(result),flush=True)
    folder=BASE/"mllm_car_independent";folder.mkdir();t=time.monotonic()
    args={"mode":"detect","categories":["car"],"fallback_reason":"Standalone detector capability probe requested by user; no HBB observations supplied"}
    save_json(folder/"request.json",{"started_at":now(),"image":identity,"arguments":args,"external_tools_called":0,
        "mllm_input":"Full original image and car-localization prompt only; no original QA spatial/color filters, no GT, no HBB output",
        "execution":"Direct existing perceive operator, outside ReAct fallback gate; no fabricated tool attempts", "max_new_tokens":4096})
    try:
        with Qwen4Backend(config["upstream"]["backend"],BASE/"runtime") as backend:
            planner=MultimodalPlanner(backend,config["upstream"]["prompt_path"],perception_tokens=4096)
            state=ExtractionState(identity,policy=config.get("spatial_policy"));state.set_requirements([{"category":"car","attributes":["bbox"]}])
            counters={"vision_generation_requests":0,"processed_images":0}
            result=planner.perceive(state,args,folder/"perception",counters)
            entities=save_state(state,folder)
            metrics={**counters,**planner.usage()}
        result={"condition":"mllm_car_independent","status":"completed","detections":result["detections"],
            "graph_entities":entities,"usage":metrics,"external_tool_calls":0,"elapsed_seconds":time.monotonic()-t}
    except Exception as error:
        result={"condition":"mllm_car_independent","status":"error","error":repr(error),"traceback":traceback.format_exc(),"elapsed_seconds":time.monotonic()-t}
    save_json(folder/"execution.json",result);results.append(result);save_json(BASE/"progress.json",results);print("PROBE_RESULT",json.dumps(result),flush=True)
    final={"started_at":now(),"results":results,"all_executed_without_error":all(v["status"]=="completed" for v in results),
        "elapsed_seconds":time.monotonic()-start,"downstream_calls":0,"production_code_changes":False,"historical_response_replay":False}
    save_json(BASE/"execution.json",final)
    return 0 if final["all_executed_without_error"] else 1

if __name__=="__main__":raise SystemExit(main())
