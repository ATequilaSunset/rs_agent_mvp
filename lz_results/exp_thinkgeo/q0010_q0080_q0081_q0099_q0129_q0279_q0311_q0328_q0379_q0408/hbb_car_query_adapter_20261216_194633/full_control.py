"""q0129 real HBB integration checks; no offline fixtures or model replay."""
from datetime import datetime
import copy,json,time
from pathlib import Path
from zoneinfo import ZoneInfo
BASE=Path(__file__).resolve().parent

def main():
    from rs_agent.cli import load_config,tool_registry
    from rs_agent.upstream_cli import configure_environment
    from rs_agent.trace import save_json,sha256
    config=load_config(BASE/"config.yaml");configure_environment(config)
    from PIL import Image
    from rs_agent.extraction import ExtractionState,validate_extractions
    from rs_agent.extraction_graph import extractions_to_graph
    from rs_agent.upstream import _call_tool,build_context
    image=(BASE/"inputs/q0129.png").resolve()
    with Image.open(image) as im:identity={"path":str(image),"sha256":sha256(image),"width":im.width,"height":im.height}
    outcomes=[];start=time.monotonic()
    with tool_registry(config) as registry:
        for name,categories in [("full_21_plus_car",json.loads((BASE.parents[3]/"configs/lae_dino_dior20_river.json").read_text())["classes"]+["car"])]:
            folder=BASE/name;folder.mkdir();state=ExtractionState(identity,policy=config.get("spatial_policy"))
            state.set_requirements([{"category":c,"attributes":["bbox"]} for c in categories])
            args={"categories":categories};counters={"external_tool_calls":0,"actions_executed":0,"processed_images":0}
            save_json(folder/"request.json",{"image":identity,"arguments":args,"requirements":state.requirements})
            t=time.monotonic();obs,ingest_categories=_call_tool("hbb_detect",args,image,registry,state,folder,counters)
            bound=copy.deepcopy(obs);bound.update(image_sha256=identity["sha256"],image_size={k:identity[k] for k in ["width","height"]})
            save_json(folder/"observation.json",bound);state.ingest_detections("obs_01",bound,folder/"observation.json",ingest_categories)
            validate_extractions(state.export(),policy=state.policy);save_json(folder/"extraction_results.json",state.export())
            # A diagnostic view of observed candidates, not a completed ReAct run.
            graph=extractions_to_graph(state.export(),policy=state.policy);save_json(folder/"diagnostic_spatial_v2_graph.json",graph)
            save_json(folder/"context.json",build_context({"sample_id":"q0129_"+name,"question":"Locate requested categories for a detector adapter check"},state,registry.capabilities(),1,[]))
            counts={c:sum(d["category"]==c for d in obs["detections"]) for c in sorted(set(d["category"] for d in obs["detections"]))}
            result={"case":name,"requested":categories,"resolved":obs["parameters"]["categories"],"query_category_mapping":obs["query_category_mapping"],
                "text_prompt":obs["text_prompt"],"category_counts":counts,"objects":len(state.objects),"searches":state.searches,
                "missing_evidence":state.missing(),"observation_and_spatial_v2_validation":"passed","counters":counters,"elapsed_seconds":time.monotonic()-t}
            save_json(folder/"result.json",result);outcomes.append(result);save_json(BASE/"full_control_progress.json",outcomes);print("RESULT",json.dumps(result),flush=True)
    save_json(BASE/"full_control_execution.json",{"finished_at":datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),"cases":outcomes,
        "elapsed_seconds":time.monotonic()-start,"scope":"HBB adapter integration on fresh real detections; not a full Planner or downstream run", "downstream_calls":0,"offline_tests":False,"historical_replay":False})

if __name__=="__main__":main()
