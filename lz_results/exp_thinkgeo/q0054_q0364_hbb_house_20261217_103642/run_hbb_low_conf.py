"""Fresh low-confidence diagnostic; the production default remains 0.2."""
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
os.environ.update(CUDA_VISIBLE_DEVICES="6", CUDA_DEVICE_ORDER="PCI_BUS_ID", PYTHONDONTWRITEBYTECODE="1")
sys.path.insert(0, str(ROOT / "src"))


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    from rs_agent.cli import load_config, tool_registry
    from PIL import Image
    config = load_config(BASE / "config.yaml")
    config["tool_device"] = "0"
    run = BASE / "run_002_low_conf"
    run.mkdir(exist_ok=False)
    save(run / "config.json", config)
    source_paths = [*sorted((ROOT / "src/rs_agent").glob("*.py")), ROOT/"prompts/planner_extraction.txt",
                    ROOT/"configs/lae_dino_dior20_river.json"]
    save(run / "source_sha256.json", {str(p.relative_to(ROOT)): sha(p) for p in source_paths})
    started = time.monotonic()
    save(run / "execution.json", {"started_at": now(), "pid": os.getpid(), "physical_gpu": "6",
                                   "planner_called": False, "downstream_called": False})
    results = []
    with tool_registry(config) as registry:
        capability = registry.capabilities()["hbb_detect"]
        save(run / "hbb_capability.json", capability)
        print("HBB_CAPABILITY", json.dumps({"classes": capability["fixed_parameters"]["categories"],
              "supported_categories": capability["supported_categories"]}), flush=True)
        for qid in ["q0054", "q0364"]:
            image = BASE / "inputs/images" / (qid + ".png")
            case = run / qid
            case.mkdir()
            with Image.open(image) as im:
                size = [im.width, im.height]
            request = {"image": str(image), "image_sha256": sha(image), "image_size": size,
                       "arguments": {"conf": 0.02}, "vocabulary_version": capability["vocabulary_version"]}
            save(case / "request.json", request)
            print("HBB_START", qid, flush=True)
            obs = registry.call("hbb_detect", str(image), {"conf": 0.02}, case / "tool")
            save(case / "observation.json", obs)
            raw = json.loads(Path(obs["raw_predictions_file"]).read_text())
            labels = {int(k) for k, name in obs["raw_names"].items() if name == "house"}
            scores = [score for label, score in zip(raw["predictions"]["labels"], raw["predictions"]["scores"])
                      if label in labels]
            houses = [d for d in obs["detections"] if d["category"] == "house"]
            entry = {"sample_id": "thinkgeo_" + qid, "image_sha256": request["image_sha256"],
                     "retained_counts": dict(Counter(d["category"] for d in obs["detections"])),
                     "house_count": len(houses), "house_confidences": [d["confidence"] for d in houses],
                     "raw_house_predictions": len(scores), "raw_house_max_score": max(scores) if scores else None,
                     "raw_house_scores_descending": sorted(scores, reverse=True),
                     "confidence_threshold": obs["parameters"]["conf"],
                     "full_vocabulary_count": len(obs["parameters"]["categories"]),
                     "house_label_ids": sorted(labels), "status": obs["status"],
                     "image_unchanged": sha(image) == request["image_sha256"]}
            results.append(entry)
            save(case / "summary.json", entry)
            save(run / "summary.json", {"cases": results, "planner_called": False, "downstream_called": False})
            print("HBB_RESULT", json.dumps(entry), flush=True)
    save(run / "execution.json", {"finished_at": now(), "pid": os.getpid(), "physical_gpu": "6",
        "elapsed_seconds": time.monotonic()-started, "planner_called": False, "downstream_called": False,
        "calls": len(results)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
