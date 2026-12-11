"""Resume only the uncommitted suffix of exp1; preserve all committed results."""
from pathlib import Path
import json
import shutil
import time
from datetime import datetime, timezone

from rs_agent.cli import load_config, tool_registry, write_report
from rs_agent.data import load_inputs
from rs_agent.agent import run_sample
from rs_agent.planner import Planner
from rs_agent.spatial_graph import SYSTEM_TEMPLATE
from rs_agent.validation import validate_run
from rs_agent.trace import save_json, save_jsonl

exp=Path(__file__).resolve().parent
run=exp/"upstream"
config=load_config(exp/"exp_config.yaml")
inputs=load_inputs(config["dataset_dir"],allow_prepared_fields=True)
saved_cfg=json.loads((run/"run_config.json").read_text())
assert saved_cfg["input_ids"]==[x["sample_id"] for x in inputs]
def read(name):
    return [json.loads(l) for l in (run/name).read_text().splitlines()]
graphs=read("graph.jsonl"); statuses=read("sample_status.jsonl"); measurements=read("measured_nodes.jsonl")
prefix=[s["sample_id"] for s in inputs[:len(graphs)]]
assert [x["id"] for x in graphs]==[x["sample_id"] for x in statuses]==[x["sample_id"] for x in measurements]==prefix
archive=exp/"interrupted_attempt_01"
archive.mkdir(exist_ok=False)
for sample in inputs[len(graphs):]:
    sid=sample["sample_id"]
    for rel in [Path("traces")/(sid+".json"),Path("observations")/sid]:
        path=run/rel
        if path.exists():
            dest=archive/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.move(str(path),str(dest))
save_json(archive/"interruption.json",{"committed_questions":len(graphs),"remaining":[x["sample_id"] for x in inputs[len(graphs):]],
    "initial_exit_code":143,"reason":"execution session terminated before SR28 committed; not a model/perception outcome",
    "resumed_at_utc":datetime.now(timezone.utc).isoformat()})
prompt=Path(config["planner_prompt"]).read_text()+"\n\n工具skill说明：\n"+Path(config["skill_path"]).read_text()
start=time.monotonic()
with tool_registry(config) as registry:
    caps=registry.capabilities()
    original_caps=json.loads((run/"tool_capabilities.json").read_text())
    assert caps==original_caps, "Tool capabilities changed since initial batch"
    planner=Planner(config["planner"])
    planner.client.models.list()
    for i,sample in enumerate(inputs[len(graphs):],len(graphs)+1):
        record,status,measured=run_sample(sample,planner,registry,caps,config,run,SYSTEM_TEMPLATE,prompt)
        graphs.append(record);statuses.append(status);measurements.append(measured)
        save_jsonl(run/"graph.jsonl",graphs)
        save_jsonl(run/"sample_status.jsonl",statuses)
        save_jsonl(run/"measured_nodes.jsonl",measurements)
        write_report(run,statuses)
        print(json.dumps({"progress":f"{i}/{len(inputs)}",**status},ensure_ascii=False),flush=True)
report=write_report(run,statuses)
report["resumed_after_interruption"]=True
report["resume_wall_seconds"]=round(time.monotonic()-start,3)
validation=validate_run(run,config["dataset_dir"],config["reference_graph"])
report["validation_passed"]=validation["passed"]
save_json(run/"report.json",report)
print(json.dumps({"report":report,"validation":validation},ensure_ascii=False,indent=2),flush=True)
raise SystemExit(0 if report["failed"]==0 and validation["passed"] else 1)
