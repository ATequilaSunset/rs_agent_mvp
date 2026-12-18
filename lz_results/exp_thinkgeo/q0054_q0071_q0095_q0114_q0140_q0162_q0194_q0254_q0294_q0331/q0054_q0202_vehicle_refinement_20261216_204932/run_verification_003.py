"""Fresh nullable-schema diagnostic plus native three-case acceptance on one model."""
import copy,json,math,shutil,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent

def main():
    from rs_agent.cli import load_config,tool_registry
    from rs_agent.upstream_cli import configure_environment,read_public_inputs,run_samples
    from rs_agent.trace import save_json,sha256
    config=load_config(BASE/"config.yaml");configure_environment(config)
    from PIL import Image
    from rs_agent.vlm_backend import Qwen4Backend
    with Qwen4Backend(config["upstream"]["backend"],BASE/"runtime_run_003") as backend:
        probe=BASE/"schema_probe_003";probe.mkdir()
        image=next((BASE/"inputs/images").glob("q0202.*"))
        with tool_registry(config) as registry:
            obs=registry.call("hbb_detect",str(image),{},probe/"hbb_tool")
            save_json(probe/"hbb_observation.json",obs)
        vehicles=[d for d in obs["detections"] if d["category"]=="vehicle"]
        if vehicles:
            det=max(vehicles,key=lambda d:(d["bbox"][2]-d["bbox"][0])*(d["bbox"][3]-d["bbox"][1]))
            x1,y1,x2,y2=det["bbox"];dx,dy=(x2-x1)*.25,(y2-y1)*.25
            with Image.open(image) as im:
                region=[max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),min(im.width,math.ceil(x2+dx)),min(im.height,math.ceil(y2+dy))]
                im.convert("RGB").crop(region).save(probe/"crop.png")
            save_json(probe/"binding.json",{"image":str(image),"image_sha256":sha256(image),"fresh_detection":det,"crop_region_xyxy":region,"selection":"largest fresh vehicle bbox by area, not GT"})
            old=sorted((BASE/"run_002/samples/thinkgeo_q0202/upstream").glob("round_*/perception/*/generation/request.json"))[0]
            previous=json.loads(old.read_text());schema_a=previous["output_schema"];schema_b=copy.deepcopy(schema_a)
            schema_b["properties"]["vehicle_type"]["type"]=["string","null"]
            outputs=[]
            for name,schema in [("enum_without_type",schema_a),("enum_with_explicit_type",schema_b)]:
                result=backend.generate(previous["system_prompt"],previous["user_prompt"],probe/"crop.png",probe/name,
                    purpose="perceive_vehicle_refinement",max_tokens=1024,output_schema=schema)
                outputs.append({"condition":name,"response":result})
                print("FRESH_SCHEMA_PROBE",json.dumps(outputs[-1]),flush=True)
            save_json(probe/"comparison.json",{"scope":"two fresh model calls, same freshly detected crop and identical prompt; only output-schema type declaration differs; no historical responses supplied","outputs":outputs})
        status=run_samples(config,read_public_inputs(BASE/"inputs/inputs.jsonl"),BASE/"run_003",backend=backend)
    shutil.copytree(BASE/"runtime_run_003",BASE/"run_003/runtime")
    return status

if __name__=="__main__":raise SystemExit(main())
