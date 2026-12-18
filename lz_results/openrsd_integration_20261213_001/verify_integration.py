"""Real OpenRSD/registry/upstream smoke; scripted acquisition, no Qwen4 or QA."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from PIL import Image, ImageDraw
from rs_agent.cli import load_config, tool_registry
from rs_agent.extraction_graph import extractions_to_graph
from rs_agent.spatial_graph import validate_spatial_graph
from rs_agent.trace import save_json
from rs_agent.upstream import run_upstream

BASE = Path(__file__).resolve().parent
INPUTS = ROOT / "lz_results/exp_thinkgeo/q0051_q0193_q0297_q0420_q0432/inputs"


class ScriptedAcquisition:
    """Controlled tool contract test, intentionally not an LLM Planner."""
    def __init__(self, category):
        self.category = category

    def decide(self, context, output):
        req = [{"category": self.category, "attributes": ["bbox", "axis_orientation_deg"]}]
        if context["budget"]["used"] == 0:
            cap = context["tools"]["obb_detect"]
            assert cap["required_arguments"] == ["categories"]
            assert cap["vocabulary_mode"] == "cached_text_prompts" and cap["open_vocabulary"] is False
            return {"requirements": req, "action": "call_tool", "name": "obb_detect",
                    "arguments": {"categories": [self.category]}, "evidence_sufficient": False,
                    "reason": "Controlled integration smoke: acquire OBB candidates and axes"}
        return {"requirements": req, "action": "finish", "evidence_sufficient": True,
                "reason": "Controlled integration smoke: verify recorded evidence only"}


def visualize(image, observation, output):
    with Image.open(image) as im:
        im = im.convert("RGB")
    draw = ImageDraw.Draw(im)
    for det in observation["detections"]:
        points = [tuple(p) for p in det["obb_corners"]]
        draw.line(points + [points[0]], fill="#ff3030", width=3)
        x, y = det["bbox"][:2]
        draw.text((max(0, x), max(0, y-14)),
                  f'{det["category"]} {det["confidence"]:.3f} axis={det["axis_orientation_deg"]:.2f}', fill="#ff3030")
    im.save(output)


def main():
    config = load_config(ROOT / "configs/react_extraction.yaml")
    # Test process exposes physical GPU6 only; equivalent native tool device is 0.
    assert os.environ.get("CUDA_VISIBLE_DEVICES") == "6"
    config["tool_device"] = "0"
    save_json(BASE / "resolved_test_config.json", {**config, "test_scope": "upstream integration smoke; scripted decisions",
        "planner_called": False, "downstream_model_called": False})
    originals = {x["sample_id"].split("_")[-1]: x for x in
                 map(json.loads, (INPUTS / "inputs.jsonl").read_text().splitlines())}
    results, first = [], None
    with tool_registry(config) as registry:
        save_json(BASE / "tool_capabilities.json", registry.capabilities())
        for qid, category in (("q0193", "airplane"), ("q0420", "ship")):
            image = INPUTS / originals[qid]["image"]
            sample = {"sample_id": qid + "_obb_smoke", "image": str(image),
                      "question": f"Extract all {category} candidates and their undirected long-axis orientations."}
            save_json(BASE / qid / "test_scope.json", {"original_request": originals[qid],
                "controlled_request": sample, "original_question_answered": False,
                "planner": "scripted acquisition", "physical_gpu": 6})
            status, extraction = run_upstream(sample, ScriptedAcquisition(category), registry, BASE / qid / "upstream")
            assert status["status"] == "completed", status
            graph = extractions_to_graph(extraction)
            validate_spatial_graph(graph, extraction["image"]["width"], extraction["image"]["height"])
            save_json(BASE / qid / "graph.json", graph)
            observation = json.loads((BASE / qid / "upstream/round_01/raw_tool_observation.json").read_text())
            visualize(image, observation, BASE / qid / "detections.png")
            assert observation["detections"] and all(d["category"] == category for d in observation["detections"])
            if first is None:
                first = observation
            results.append({"qid": qid, "categories": [category], "detections": len(observation["detections"]),
                "scores": [d["confidence"] for d in observation["detections"]],
                "axes_deg": [d["axis_orientation_deg"] for d in observation["detections"]],
                "controlled_upstream_status": status["status"], "spatial_v2_valid": True,
                "worker_inference_seconds": json.loads(Path(observation["raw_predictions_file"]).read_text())["inference_seconds"]})
            print(json.dumps(results[-1]), flush=True)
        image = INPUTS / originals["q0193"]["image"]
        repeated = registry.call("obb_detect", str(image), {"categories": ["airplane"]}, BASE / "repeat_airplane")
        assert repeated["detections"] == first["detections"], "Seed reset did not reproduce detections after class switching"
        save_json(BASE / "repeat_airplane/observation.json", repeated)
        mixed = registry.call("obb_detect", str(image), {"categories": ["ship", "airplane"]}, BASE / "mixed_vocabulary")
        assert mixed["raw_names"] == {"0": "ship", "1": "airplane"}
        assert all(d["category"] == mixed["category_mapping"][str(d["raw_class_id"])] for d in mixed["detections"])
        save_json(BASE / "mixed_vocabulary/observation.json", mixed)
        empty = registry.call("obb_detect", str(image), {"categories": ["airplane"], "conf": 1.0}, BASE / "empty_valid_request")
        assert empty["status"] == "ok" and empty["detections"] == []
        save_json(BASE / "empty_valid_request/observation.json", empty)
        rejected = []
        for arguments in ({}, {"categories": ["swimming pool"]}, {"categories": ["airplane"], "imgsz": 800}):
            try:
                registry.call("obb_detect", str(image), arguments, BASE / "should_not_execute")
            except ValueError as error:
                rejected.append({"arguments": arguments, "expected_error": str(error)})
            else:
                raise AssertionError(f"Invalid arguments were accepted: {arguments}")
        save_json(BASE / "rejected_arguments.json", rejected)
        summary = {"cases": results, "repeat_after_class_switch_identical": True,
            "mixed_vocabulary_mapping_valid": True, "empty_valid_request_distinct_from_error": True,
            "worker_reused": first["worker_log"] == repeated["worker_log"] == mixed["worker_log"],
            "invalid_arguments_rejected": len(rejected), "planner_called": False, "downstream_model_called": False,
            "original_questions_answered": False, "physical_gpu": 6}
        save_json(BASE / "integration_summary.json", summary)
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
