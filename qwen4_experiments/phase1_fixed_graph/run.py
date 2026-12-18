"""Qwen4 phase 1. Only public questions and fixed predicted graphs enter inference."""
import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from rs_agent.spatial_graph import make_spatial_record, validate_spatial_graph
from rs_agent.downstream import DownstreamConfig, run_query
from rs_agent.qwen4_downstream import load_text_tokenizer, standalone_client, text_ids
from wrj_scripts.run_landmark_roles_experiment import perform_live, preflight
from wrj_scripts.run_landmark_experiment import sha256, read_rows
from wrj_scripts.landmark_pipeline import read_record

FIXED = ROOT / "dataset/DIOR_unified_spatial/benchmark_77/versions/fixed_20261208_001"
COMMON = ROOT / "wrj_experiments/common_config.json"
ROLES = ROOT / "wrj_experiments/exp7_landmark_roles/experiment.json"
EXP = ROOT / "wrj_experiments/exp9_spatial_roles/experiment.json"
ARCHIVE = HERE / "run_001"
OUT = HERE / "run_smoke"
# Deliberately selected regression cases. Scores do not estimate population accuracy.
SMOKE = tuple("dior-center-" + n for n in ("15624", "11896", "21589", "12223", "12011", "12091", "14511"))


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    temp = p.with_suffix(p.suffix + ".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(p)


def public_inputs(selected=SMOKE):
    if selected is not None and (not selected or len(set(selected)) != len(selected)):
        raise ValueError("Select a nonempty list of distinct sample IDs")
    frozen = load(FIXED / "manifest.json")
    assert frozen["status"] == "frozen"
    for key in ("graphs", "queries", "images"):
        assert sha256(FIXED / (key + ".jsonl")) == frozen[key + "_sha256"]
    graphs = {g["image_id"]:g for g in read_rows(FIXED / "graphs.jsonl")}
    images = {g["image_id"]:g for g in read_rows(FIXED / "images.jsonl")}
    queries = read_rows(FIXED / "queries.jsonl")
    assert len(queries) == 77 and len(graphs) == 55 and set(images) == set(graphs)
    tasks = []
    for q in queries:
        iid, sid = q["image_id"], q["sample_id"]
        if selected is not None and sid not in selected:
            continue
        validate_spatial_graph(graphs[iid]["TEXT"])
        record = make_spatial_record(sid, q["query"], graphs[iid]["TEXT"])
        tasks.append(({**q, "image": images[iid]["image_path"], "image_sha256":images[iid]["image_sha256"],
                       "graph_source": str((FIXED / "graphs.jsonl").relative_to(ROOT))}, record))
    sources = []
    if selected is None or any(s.startswith("thinkgeo_") for s in selected):
        sources = sorted((ROOT / "lz_results/exp_thinkgeo").rglob("graph.jsonl"))
        sources += [ROOT / "output/upstream_migration/20261211_001/real_run_001/graph.jsonl",
                    ROOT / "output/qwen4_downstream/q0087_e2e_001/acquisition/graph.jsonl"]
    extra = {}
    for source in sources:
        for record in read_rows(source):
            sid = record["id"]
            if selected is not None and sid not in selected:
                continue
            req = load(source.parent / "samples" / sid / "upstream/request.json")
            payload = read_record(record)
            assert req["question"] == payload["query"] and req["sample_id"] == sid
            if sid in extra:
                assert sid == "thinkgeo_q0087" and "q0087_e2e_001" in str(source)
            extra[sid] = ({"sample_id":sid, "source_dataset":"thinkgeo", "query":payload["query"],
                           "image_id": sid.split("_")[-1], "image":req["image"]["path"],
                           "image_sha256":req["image"]["sha256"], "graph_source":str(source.relative_to(ROOT))},record)
    tasks += [extra[k] for k in sorted(extra)]
    indexed = {q["sample_id"]:(q, record) for q, record in tasks}
    if selected is None:
        assert len(extra) == 14 and len(indexed) == 91
        return tasks
    if set(selected) != set(indexed):
        raise ValueError(f"Unknown sample IDs: {sorted(set(selected)-set(indexed))}")
    return [indexed[sid] for sid in selected]


def setup(out, selected=SMOKE, replay=False):
    if out.resolve() == ARCHIVE.resolve():
        raise ValueError("run_001 is the read-only baseline")
    if replay and (selected is None or any(not s.startswith("dior-") for s in selected)):
        raise ValueError("Replay supports a DIOR subset only")
    common, roles = load(COMMON), load(ROLES)
    settings = {k:common[k] for k in ("max_model_len", "landmark_max_tokens", "answer_max_tokens")}
    settings.update(max_nodes=roles["max_nodes"], max_edges=roles["max_edges"], route_policy="adaptive")
    thresholds = {k:load(EXP)[k] for k in ("bbox_iou_threshold", "distance_absolute_tolerance_px")}
    tasks = public_inputs(selected)
    sources = {ROOT / q["graph_source"] for q, _ in tasks}
    sources.update([COMMON, ROLES, EXP, ROOT / common["profile"], ROOT / "configs/react_extraction.yaml",
                    FIXED / "manifest.json", FIXED / "queries.jsonl", FIXED / "images.jsonl", Path(__file__).resolve()])
    for name in ("landmark_pipeline", "landmark_roles_pipeline", "landmark_roles_query",
                 "run_landmark_roles_experiment", "exp8_benchmark_scoring"):
        sources.add(ROOT / ("wrj_scripts/" + name + ".py"))
    for name in ("downstream", "qwen4_downstream", "spatial_downstream", "spatial_graph", "query_graph", "vlm_backend"):
        sources.add(ROOT / ("src/rs_agent/" + name + ".py"))
    sources.update((ROOT/"prompts").glob("downstream_spatial*.txt"))
    if replay:
        for sid in selected:
            folder = ARCHIVE/"samples"/sid
            sources.add(folder/"terminal.json")
            sources.update(folder.glob("0*_*/request.json"))
            sources.update(folder.glob("0*_*/response.json"))
    meta = {"model_config":common, "routing":settings, "thresholds":thresholds,
            "selection":list(selected) if selected is not None else "full",
            "execution":"replay_run_001" if replay else "live",
            "dior":"existing adaptive landmark pipeline", "thinkgeo":"existing full-graph workflow",
            "gold_read_during_inference":False, "automatic_retries":0,
            "source_hashes": {str(p.relative_to(ROOT)):sha256(p) for p in sorted(sources)},
            "samples":[q for q, _ in tasks]}
    path = out / "manifest.json"
    if path.exists():
        if load(path) != meta:
            raise RuntimeError("Refusing to resume with changed inputs, program or configuration")
    else:
        if out.exists() and any(out.iterdir()):
            raise FileExistsError(out)
        save(path,meta)
        for q,record in tasks:
            save(out/"inputs"/(q["sample_id"]+".json"),record)
    return meta, tasks


class ReplayClient:
    """Replay only when the entire request, including graph and sampling options, matches."""
    def __init__(self, cfg):
        self.tokenizer = load_text_tokenizer(cfg.tokenizer_path, cfg.profile)
        self.requests = []

    def select(self, sid):
        self.requests = sorted((ARCHIVE/"samples"/sid).glob("0*_*/request.json"))

    def __call__(self, request):
        if not self.requests or load(self.requests[0]) != request:
            raise ValueError("No matching archived request. Replay cannot generate new answers.")
        return load(self.requests.pop(0).with_name("response.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare",action="store_true")
    ap.add_argument("--run",default=OUT.name)
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--samples", nargs="+", metavar="ID", help="Custom subset instead of the seven regression cases")
    scope.add_argument("--full", action="store_true", help="Explicitly select all 91 tasks")
    ap.add_argument("--replay", action="store_true", help="Reuse exact run_001 DIOR responses without inference")
    args = ap.parse_args()
    out = (HERE/args.run).resolve()
    if out.parent != HERE or not out.name.startswith("run_"):
        ap.error("Provide a new run_* subdirectory name")
    selected = None if args.full else args.samples or SMOKE
    meta,tasks = setup(out, selected, args.replay)
    print("INPUTS",Counter(q["source_dataset"] for q,_ in tasks), flush=True)
    if args.prepare:
        return
    common,settings = meta["model_config"],meta["routing"]
    cfg = DownstreamConfig(**{k:common[k] for k in ("model","thinking","seed","temperature","top_p","max_model_len","tokenizer_path")},
                           profile=str(ROOT/common["profile"]),max_tokens=common["answer_max_tokens"]).validate()
    pending = []
    for q,r in tasks:
        folder = out/"samples"/q["sample_id"]
        if (folder/"terminal.json").exists():
            continue
        if folder.exists():
            raise RuntimeError(f"Interrupted attempt in {folder}. Inspect artifacts before resuming.")
        assert load(out/"inputs"/(q["sample_id"]+".json")) == r
        pending.append((q,r))
    if not pending:
        return
    now = lambda: datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    session = (nullcontext(ReplayClient(cfg)) if args.replay
               else standalone_client(cfg.profile,out/("runtime_"+str(time.time_ns())),cfg.max_model_len,cfg.tokenizer_path))
    with session as client:
        counter = lambda m:len(text_ids(client.tokenizer,m,cfg.thinking))
        for i,(q,record) in enumerate(pending,1):
            sid = q["sample_id"]
            print(now(),"START",i,len(pending),sid,flush=True)
            folder=out/"samples"/sid
            started = time.monotonic()
            if q["source_dataset"]=="thinkgeo":
                payload = read_record(record)
                result=run_query(payload["query"], payload["TEXT"], cfg, sample_id=sid, client=client,output_dir=folder)
                g=load(folder/"generation.json")
                log=[dict(stage="answer",status=g["status"],usage=g.get("usage"),finish_reason=g.get("finish_reason"),
                          elapsed_seconds=g.get("elapsed_seconds"))] if g["model_called"] else []
                terminal=dict(sample_id=sid,route="workflow",status=result["status"],answer=result["answer"],
                              actual_completion_attempts=log)
            else:
                plan=preflight([record],counter,settings)
                if args.replay:
                    client.select(sid)
                res=perform_live([record],plan,counter,settings,common,client,out)[0]
                if args.replay and client.requests:
                    raise RuntimeError(f"Replay did not consume the archived requests for {sid}: {res.get('error')}")
                terminal={k:v for k,v in res.items() if k not in ("steps","TEXT_star")}
            terminal.update(execution=meta["execution"],ended_at_utc=now(),elapsed_seconds=round(time.monotonic()-started,3))
            save(folder/"terminal.json",terminal)
            print(now(),"END",sid,terminal["status"],terminal["elapsed_seconds"],"s",flush=True)
            if terminal["status"] in ("api_error","generation_error","pipeline_error","configuration_error"):
                raise RuntimeError(f"Infrastructure or pipeline failure. Inspect {folder}")
    print("DONE",round(time.monotonic()-start,2),flush=True)


if __name__=="__main__":
    main()
