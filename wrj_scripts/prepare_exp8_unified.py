#!/usr/bin/env python3
"""Prepare a question-independent, image-level Spatial_v2 dataset for Exp8.

Preparation/inventory/build are CPU-only and never read answers, private plans,
source annotations, or run tools. --collect is the only explicit GPU operation.
It executes one fixed HBB→OBB→HBB-guided SAM3 sequence per unique image, stores
raw observations and immutable provenance, and does not invoke a planner/LLM.
No past question-dependent graphs are considered complete unified results.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.trace import sha256, save_json, save_jsonl

PILOT = ROOT / "dataset/DIOR_spatial_reasoning_pilot"
DATASET = ROOT / "dataset/DIOR_unified_spatial"
CONFIG = ROOT / "configs/spatial_v2.yaml"
TOOLS = ("hbb_detect", "obb_detect", "segment_objects")
FIXED_ARGUMENTS = {"hbb_detect": {"conf": .2, "max_det": 300},
                   "obb_detect": {"conf": .25, "imgsz": 1024, "max_det": 300}}
CODE_FILES = ("configs/spatial_v2.yaml", "src/rs_agent/spatial_graph.py",
              "src/rs_agent/geometry.py", "src/rs_agent/categories.py",
              "src/rs_agent/tools.py", "src/rs_agent/lae_dino.py",
              "src/rs_agent/lae_worker.py", "src/rs_agent/sam3_backend.py",
              "src/rs_agent/sam3_worker.py")


def utc():
    return datetime.now(timezone.utc).isoformat()


def read_rows(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def relative_to(path, base):
    """Paths in manifests are relative to a fixed root, never question IDs."""
    return Path(path).resolve().relative_to(Path(base).resolve()).as_posix()


def immutable_write(path, data):
    path = Path(path)
    payload = data if isinstance(data, bytes) else data.encode("utf-8")
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload:
            raise FileExistsError(f"Refusing to change existing dataset file: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(payload)


def json_text(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def jsonl_text(rows):
    return "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows)


def source_hashes():
    return {p: sha256(ROOT / p) for p in CODE_FILES}


def public_inputs(pilot=PILOT):
    """Use revised public question text, inputs.jsonl only for image linkage."""
    from PIL import Image

    pilot = Path(pilot).resolve()
    source = read_rows(pilot / "questions_modified.jsonl")
    images_public = read_rows(pilot / "inputs.jsonl")
    public = {r["sample_id"]: r for r in images_public}
    if len(public) != len(images_public) or len(source) != 27 or len(public) != 27:
        raise ValueError("Expected 27 unique Pilot public queries")
    queries, seen, images = [], set(), {}
    for item in source:
        sid, iid, tid = item["sample_id"], item["image_id"], item["task_id"]
        if sid in seen or sid not in public or not re.fullmatch(r"\d{5}", iid) or sid != f"dior-spatial-{tid}":
            raise ValueError(f"Invalid question/image linkage for {sid}")
        seen.add(sid)
        expected_path = (pilot / "samples" / iid / "original.jpg").resolve(strict=True)
        image_path = (pilot / public[sid]["image"]).resolve(strict=True)
        if image_path != expected_path or not image_path.is_relative_to(pilot):
            raise ValueError(f"Public image path mismatch for {sid}")
        # The current review file is the canonical question revision; the old
        # runtime input text can differ. Do NOT copy its stale question.
        query = item["question"]
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Empty question: {sid}")
        queries.append({"sample_id": sid, "task_id": tid, "image_id": iid,
                        "query": query, "answer_kind": item["answer_kind"],
                        "requires_masks": item["requires_masks"]})
        if iid not in images:
            with Image.open(image_path) as img:
                w, h = img.size
            if min(w, h) <= 0:
                raise ValueError(f"Invalid image size: {image_path}")
            images[iid] = {"image_id": iid, "image_path": relative_to(image_path, ROOT),
                           "image_sha256": sha256(image_path), "image_size": {"width": w, "height": h}}
    if seen != set(public) or len(images) != 14:
        raise ValueError("Expected exactly 14 image IDs, and complete public input coverage")
    return queries, list(sorted(images.values(), key=lambda r:r["image_id"]))


def prepare(dataset=DATASET):
    dataset = Path(dataset)
    queries, images = public_inputs()
    immutable_write(dataset / "queries.jsonl", jsonl_text(queries))
    immutable_write(dataset / "images.jsonl", jsonl_text(images))
    # Only stable content here: repeated preparation must be byte-identical.
    plan = {"protocol": "exp8_unified_image_graph_v1", "status": "prepared_no_inference",
            "query_count": len(queries), "image_count": len(images), "tool_order": list(TOOLS),
            "fixed_arguments": FIXED_ARGUMENTS,
            "segmentation_policy": "all categories observed by fixed HBB, all matching HBB boxes, no query access; empty HBB is unavailable guidance",
            "config": relative_to(CONFIG, ROOT), "config_and_code_sha256": source_hashes(),
            "public_input_sha256": {name: sha256(PILOT / name) for name in ("questions_modified.jsonl", "inputs.jsonl")},
            "queries_sha256": sha256(dataset / "queries.jsonl"),
            "images_sha256": sha256(dataset / "images.jsonl"),
            "gold_read": False, "upstream_inference_performed": False,
            "note": "Root files describe the requested dataset, NOT a frozen graph dataset. Only versions/<id>/manifest.json status=frozen qualifies."}
    immutable_write(dataset / "plan.json", json_text(plan))
    return plan


def inventory(dataset=DATASET):
    """Audit already saved query-specific graphs; never combine/upload them."""
    dataset = Path(dataset)
    queries = read_rows(dataset / "queries.jsonl")
    images = read_rows(dataset / "images.jsonl")
    id_to_image = {x["sample_id"]: x["image_id"] for x in queries}
    entries = defaultdict(list)
    sources = sorted(set(ROOT.glob("lz_results/exp*/upstream/graph.jsonl")) |
                     set(ROOT.glob("lz_results/exp*/refinement_*/upstream/graph.jsonl")))
    revisions = Counter()
    for path in sources:
        for row in read_rows(path):
            iid = id_to_image.get(row.get("id"))
            if iid is None:
                continue
            graph = json.loads(row["messages"][1]["content"])["TEXT"]
            if graph.get("schema_version") != "spatial_v2":
                continue
            metadata = graph["metadata"]
            tools = [x for x in metadata.get("measurement_sources", []) if x in TOOLS]
            revisions[str(metadata.get("graph_revision"))] += 1
            entries[iid].append({"sample_id": row["id"], "path": relative_to(path, ROOT),
                                 "tools": tools, "nodes": len(graph["E"]), "edges": len(graph["V"]),
                                 "graph_revision": metadata.get("graph_revision"),
                                 "spatial_policy": metadata.get("policy")})
    result_rows=[]
    for image in images:
        iid = image["image_id"]
        union = sorted({tool for x in entries[iid] for tool in x["tools"]}, key=TOOLS.index)
        result_rows.append({"image_id": iid, "recorded_tool_union": union,
                            "missing_tool_records": [t for t in TOOLS if t not in union],
                            "historical_graphs": entries[iid], "eligible_for_fixed_exp8": False})
    report={"status": "inventory_only", "images": result_rows,
            "historical_tool_union_coverage": {t:sum(t in x["recorded_tool_union"] for x in result_rows) for t in TOOLS},
            "images_with_three_source_records":sum(len(x["recorded_tool_union"])==3 for x in result_rows),
            "historical_graph_revisions":dict(revisions), "frozen_graphs_created": 0,
            "note":"Coverage is historical union of per-query records, not consistent three-tool inference on a frozen image. Do not reuse as fixed observations without separately validated provenance."}
    immutable_write(dataset / "inventory.json", json_text(report))
    return report


def version_path(dataset, version_id):
    if not isinstance(version_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", version_id):
        raise ValueError("Expected an explicit unique --version-id")
    root = (Path(dataset)/"versions").resolve()
    out = (root/version_id).resolve()
    if out.parent != root:
        raise ValueError("Unsafe graph dataset version path")
    return out


def verify_public(root, plan):
    for key,file in (("queries_sha256","queries.jsonl"),("images_sha256","images.jsonl")):
        if sha256(root/file) != plan[key]:
            raise ValueError(f"Prepared metadata changed: {file}")
    for image in read_rows(root/"images.jsonl"):
        path=(ROOT/image["image_path"]).resolve(strict=True)
        if sha256(path)!=image["image_sha256"]:
            raise ValueError(f"Source image changed: {image['image_id']}")


def verify_observation(image, tool, obs, capability, *, hbb=None):
    """Verify tool identity, snapshot model and parameters before fusion."""
    if (obs.get("tool") != tool or obs.get("status") != "ok" or obs.get("image_size") != image["image_size"]
            or not isinstance(obs.get("detections"), list) or obs.get("backend") != capability.get("backend")):
        raise ValueError(f"Invalid observation/tool status: {tool}")
    for k in ("model_path", "model_sha256", "config_sha256", "vocabulary_sha256", "bpe_sha256", "fixed_parameters"):
        if k in capability and obs.get(k) != capability[k]:
            raise ValueError(f"Tool capability disagrees with observation: {tool}/{k}")
    if not re.fullmatch(r"[0-9a-f]{64}", str(obs.get("model_sha256"))):
        raise ValueError(f"Missing real checkpoint digest: {tool}")
    ids = [d["source_id"] for d in obs["detections"]]
    if len(ids) != len(set(ids)) or any(not isinstance(i, str) or not i for i in ids):
        raise ValueError(f"Duplicate/invalid source IDs in {tool}")
    if tool in FIXED_ARGUMENTS and obs.get("parameters") != FIXED_ARGUMENTS[tool]:
        raise ValueError(f"Unexpected fixed parameters in {tool}")
    if tool == "segment_objects":
        from rs_agent.sam3_backend import validate_box_prompt_sources
        if not hbb:
            raise ValueError("Segmentation must use the same image HBB observation")
        categories = sorted({d["category"] for d in hbb["detections"]})
        params = obs.get("parameters", {})
        if params.get("categories") != categories or not categories:
            raise ValueError("Segmentation category scope differs from all HBB categories")
        validate_box_prompt_sources(params.get("box_prompts"), [hbb], categories)
        guide = obs.get("hbb_guidance", {})
        if (guide.get("source_tool") != "hbb_detect" or guide.get("image_sha256") != image["image_sha256"]
                or guide.get("model_sha256") != hbb["model_sha256"]
                or guide.get("source_ids") != [b["source_id"] for b in params["box_prompts"]]):
            raise ValueError("SAM3 guidance provenance differs from saved HBB")


def register_observations(version, image, observations):
    """Hash raw observations and masks inside the new version (not old runs)."""
    group=version/"observations"/image["image_id"]
    files={}
    for obs in observations:
        filename=group/(obs["tool"]+".json")
        save_json(filename, obs)
        files[relative_to(filename, version)]=sha256(filename)
        artifact_root=group/"artifacts"/obs["tool"]
        for path in sorted(artifact_root.glob("**/*")):
            if path.is_file():
                files[relative_to(path, version)]=sha256(path)
        for detection in obs.get("detections", []):
            if detection.get("mask_path"):
                p=Path(detection["mask_path"]).resolve(strict=True)
                rel=relative_to(p, version)
                if rel not in files:
                    raise ValueError("Saved mask is not an artifact in this version/tool")
    return files


def collect(dataset, version_id, device):
    """Only explicitly requested real device collection. Never invoked by prepare."""
    if not isinstance(device, str) or not re.fullmatch(r"(?:cuda:)?\d+", device):
        raise ValueError("--collect requires an explicit CUDA --device (e.g. 0)")
    # ToolRegistry expects a numeric YOLO device while the workers interpret
    # that as cuda:<n>. CUDA_VISIBLE_DEVICES is respected by child processes.
    device = device.removeprefix("cuda:")
    import os
    from rs_agent.cli import load_config
    from rs_agent.tools import ToolRegistry

    dataset=Path(dataset)
    prepared=read_json(dataset/"plan.json")
    verify_public(dataset,prepared)
    if prepared["config_and_code_sha256"]!=source_hashes():
        raise ValueError("Current graph producer/config differs from prepared plan; create a new reviewed dataset")
    config=load_config(CONFIG)
    images=read_rows(dataset/"images.jsonl")
    version=version_path(dataset,version_id)
    version.mkdir(parents=True,exist_ok=False)
    for name in ("queries.jsonl","images.jsonl","plan.json"):
        immutable_write(version/name,(dataset/name).read_bytes())
    immutable_write(version/"spatial_v2.yaml",CONFIG.read_bytes())
    manifest={"version_id":version_id,"status":"collecting","created_at_utc":utc(),
              "image_count":len(images),"query_count":prepared["query_count"],"tool_order":list(TOOLS),
              "fixed_arguments":FIXED_ARGUMENTS,"device":device,"cuda_visible_devices":os.getenv("CUDA_VISIBLE_DEVICES"),
              "config_and_code_sha256":source_hashes(),"preparer_sha256":sha256(Path(__file__)),"plan_sha256":sha256(version/"plan.json"),
              "queries_sha256":sha256(version/"queries.jsonl"),"images_sha256":sha256(version/"images.jsonl"),
              "config_snapshot_sha256":sha256(version/"spatial_v2.yaml"),"fusion_iou_threshold":config["fusion_iou_threshold"],
              "spatial_policy":config["spatial_policy"],"observations":[],"image_errors":[],"gold_read":False}
    save_json(version/"collection_manifest.json",manifest)
    try:
        with ToolRegistry(config["weights_dir"],device=device,hbb=config["hbb"],segmentation=config["segmentation"]) as registry:
            capabilities=registry.capabilities()
            if set(capabilities) != set(TOOLS) or capabilities["segment_objects"].get("backend")!="sam3":
                raise ValueError("Unexpected fixed tool capabilities; SAM3 is required")
            save_json(version/"capabilities.json",capabilities)
            manifest["capabilities_sha256"]=sha256(version/"capabilities.json")
            for image in images:
                iid=image["image_id"]; image_path=ROOT/image["image_path"]
                observations=[]
                try:
                    if sha256(image_path)!=image["image_sha256"]:
                        raise ValueError("Image changed before collection")
                    for tool in TOOLS:
                        artifact_dir=version/"observations"/iid/"artifacts"/tool
                        artifact_dir.mkdir(parents=True,exist_ok=False)
                        if tool=="segment_objects":
                            hbb=observations[0]
                            categories=sorted({d["category"] for d in hbb["detections"]})
                            if not categories:
                                raise ValueError("HBB returned no boxes; SAM3 cannot obtain valid guidance")
                            if not set(categories) <= set(capabilities[tool]["supported_categories"]):
                                raise ValueError("HBB detections include unsupported SAM3 categories; cannot silently discard them")
                            arguments={"categories":categories}
                        else:
                            arguments=FIXED_ARGUMENTS[tool].copy()
                        obs=registry.call(tool,str(image_path),arguments,artifact_dir)
                        # Persist immediately (also on later tool failure).
                        save_json(version/"observations"/iid/(tool+".json"),obs)
                        observations.append(obs)
                        verify_observation(image,tool,obs,capabilities[tool],hbb=observations[0] if tool=="segment_objects" else None)
                    if sha256(image_path)!=image["image_sha256"]:
                        raise ValueError("Image changed during collection")
                    files=register_observations(version,image,observations)
                    manifest["observations"].append({"image_id":iid,"image_sha256":image["image_sha256"],
                                                     "tools":list(TOOLS),"files_sha256":files})
                    print(f"{iid}: HBB/OBB/SAM3 observations saved",flush=True)
                except Exception as exc:
                    manifest["image_errors"].append({"image_id":iid,"error":f"{type(exc).__name__}: {exc}",
                                                     "saved_tools":[x.get("tool") for x in observations]})
                    print(f"{iid}: incomplete ({exc})",file=sys.stderr,flush=True)
                save_json(version/"collection_manifest.json",manifest)
    except BaseException as exc:
        manifest.update(status="collection_failed",error=f"{type(exc).__name__}: {exc}",finished_at_utc=utc())
        save_json(version/"collection_manifest.json",manifest)
        raise
    manifest.update(status="collected" if len(manifest["observations"])==len(images) and not manifest["image_errors"] else "collection_incomplete",
                    finished_at_utc=utc())
    save_json(version/"collection_manifest.json",manifest)
    if manifest["status"]!="collected":
        raise RuntimeError("Incomplete observation set; no frozen dataset can be built from this version")
    return manifest


def check_file_hashes(base, hashes):
    for name,expected in hashes.items():
        p=(base/name).resolve(strict=True)
        if not p.is_relative_to(base.resolve()) or sha256(p)!=expected:
            raise ValueError(f"Frozen observation artifact mismatch: {name}")


def build(dataset, version_id):
    """CPU-only fusion/validation from one complete collection, no model calls."""
    from rs_agent.spatial_graph import spatial_nodes, build_spatial_graph, validate_spatial_graph
    import yaml

    version=version_path(dataset,version_id)
    if (version/"manifest.json").exists() or (version/"graphs.jsonl").exists():
        raise FileExistsError("Graph version already written; never overwrite a frozen dataset")
    collection=read_json(version/"collection_manifest.json")
    if (collection.get("status")!="collected" or collection.get("version_id")!=version_id
            or collection.get("tool_order")!=list(TOOLS) or collection.get("fixed_arguments")!=FIXED_ARGUMENTS
            or collection.get("gold_read") is not False or collection.get("image_errors")):
        raise ValueError("Only a complete fixed three-tool collection is eligible for fusion")
    plan=read_json(version/"plan.json")
    if (plan["config_and_code_sha256"]!=source_hashes() or collection["config_and_code_sha256"]!=source_hashes()
            or collection["config_snapshot_sha256"]!=sha256(version/"spatial_v2.yaml")
            or collection["config_snapshot_sha256"]!=sha256(CONFIG)
            or collection["preparer_sha256"]!=sha256(Path(__file__))
            or collection["plan_sha256"]!=sha256(version/"plan.json")):
        raise ValueError("Collection/graph producer config changed; do not reinterpret frozen observations")
    fixed_config=yaml.safe_load((version/"spatial_v2.yaml").read_text(encoding="utf-8"))
    if any(collection[k]!=fixed_config[k] for k in ("fusion_iou_threshold","spatial_policy")):
        raise ValueError("Collection policy must match immutable configuration snapshot")
    verify_public(version,plan)
    for key,file in (("queries_sha256","queries.jsonl"),("images_sha256","images.jsonl"),("capabilities_sha256","capabilities.json")):
        if collection[key]!=sha256(version/file):
            raise ValueError(f"Collection snapshot changed: {file}")
    capabilities=read_json(version/"capabilities.json")
    if set(capabilities)!=set(TOOLS):
        raise ValueError("Missing required tool capability")
    images=read_rows(version/"images.jsonl"); queries=read_rows(version/"queries.jsonl")
    per_image={x["image_id"]:x for x in collection["observations"]}
    if (len(per_image)!=len(collection["observations"]) or set(per_image)!={x["image_id"] for x in images}
            or len(images)!=collection["image_count"] or len(queries)!=collection["query_count"]):
        raise ValueError("Collection does not cover exactly the frozen image/query set")
    graph_rows=[]
    for image in images:
        iid=image["image_id"]; item=per_image[iid]
        if item["image_sha256"]!=image["image_sha256"] or item["tools"]!=list(TOOLS):
            raise ValueError(f"Collection image/source mismatch {iid}")
        hashes=item["files_sha256"]
        check_file_hashes(version,hashes)
        observations=[]
        for tool in TOOLS:
            p=version/"observations"/iid/(tool+".json")
            if relative_to(p,version) not in hashes:
                raise ValueError(f"Unhashed observation file {p}")
            obs=read_json(p)
            verify_observation(image,tool,obs,capabilities[tool],hbb=observations[0] if tool=="segment_objects" else None)
            for detection in obs["detections"]:
                if tool=="segment_objects":
                    if not detection.get("mask_path") or relative_to(detection["mask_path"],version) not in hashes:
                        raise ValueError("Unhashed segmentation mask")
            observations.append(obs)
        nodes=spatial_nodes(observations, collection["fusion_iou_threshold"])
        graph=build_spatial_graph(nodes,policy=collection["spatial_policy"],measurement_sources=list(TOOLS),
                                  image_size=image["image_size"],iou_threshold=collection["fusion_iou_threshold"])
        validate_spatial_graph(graph,image["image_size"]["width"],image["image_size"]["height"])
        graph_rows.append({"image_id":iid,"TEXT":graph})
    immutable_write(version/"graphs.jsonl",jsonl_text(graph_rows))
    manifest={"status":"frozen","version_id":version_id,"created_at_utc":utc(),
              "graph_schema":"spatial_v2","graph_count":len(graph_rows),"image_count":len(images),"query_count":len(queries),
              "graphs_sha256":sha256(version/"graphs.jsonl"),"queries_sha256":sha256(version/"queries.jsonl"),
              "images_sha256":sha256(version/"images.jsonl"),"collection_manifest_sha256":sha256(version/"collection_manifest.json"),
              "config_and_code_sha256":source_hashes(),"preparer_sha256":sha256(Path(__file__)),"measurement_sources":list(TOOLS),
              "spatial_policy":collection["spatial_policy"],"fusion_iou_threshold":collection["fusion_iou_threshold"],
              "image_ids":[x["image_id"] for x in graph_rows],"gold_read":False,
              "scope":"predicted observations; tools executed for all images; observation does not certify category/instance coverage; original-image geometry from existing spatial_v2 producer"}
    immutable_write(version/"manifest.json",json_text(manifest))
    return manifest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare",action="store_true",help="Write immutable public query/image preparation files (no GPU)")
    parser.add_argument("--inventory",action="store_true",help="Audit historical query-dependent graph source coverage (no GPU)")
    parser.add_argument("--collect",action="store_true",help="Execute real fixed upstream tools, explicit GPU and version required")
    parser.add_argument("--build",action="store_true",help="CPU-only fusion of one complete fixed collection")
    parser.add_argument("--version-id",help="Unique collection version directory name")
    parser.add_argument("--device",help="Explicit logical CUDA device; only with --collect")
    args=parser.parse_args(argv)
    if not any((args.prepare,args.inventory,args.collect,args.build)):
        parser.error("Choose at least one explicit operation")
    if args.collect and (args.device is None or args.version_id is None):
        parser.error("--collect requires --device and --version-id")
    if args.build and args.version_id is None:
        parser.error("--build requires --version-id")
    if not args.collect and args.device is not None:
        parser.error("--device only accepted for --collect")
    if args.prepare:
        print(json.dumps(prepare(),ensure_ascii=False,indent=2))
    if args.inventory:
        report=inventory();print(json.dumps({k:v for k,v in report.items() if k!="images"},ensure_ascii=False,indent=2))
    if args.collect:
        print(json.dumps(collect(DATASET,args.version_id,args.device),ensure_ascii=False,indent=2))
    if args.build:
        print(json.dumps(build(DATASET,args.version_id),ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    sys.exit(main())
