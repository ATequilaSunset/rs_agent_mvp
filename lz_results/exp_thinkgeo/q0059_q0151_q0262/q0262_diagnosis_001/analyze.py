"""Offline q0262 diagnosis: request audit and CPU-only processor measurements.

No model weights, CUDA forward, tool calls, architecture edits or original
experiment overwrites. GT is read only for this post-run diagnostic report.
"""
from collections import Counter
import gc
import hashlib
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
RUN = BASE.parent / "ngram_sharded_6gpu_001/run_001"
CASE = RUN / "samples/thinkgeo_q0262/upstream"
os.environ.update(CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1",
    HF_HOME=str(ROOT / ".cache/upstream-hf"), HF_MODULES_CACHE=str(ROOT / ".cache/upstream-hf/modules"),
    TOKENIZERS_PARALLELISM="false", MPLCONFIGDIR=str(ROOT / ".cache/matplotlib"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / ".cache/upstream-python"))


def save(name, value):
    p = BASE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    from PIL import Image, ImageDraw
    import torch
    from transformers import AutoProcessor
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    protected = {str(p.relative_to(ROOT)): sha(p) for p in [
        *sorted((ROOT / "src/rs_agent").glob("*.py")),
        *sorted((ROOT / "prompts").glob("*.txt")),
        *sorted((ROOT / "configs").glob("*.yaml")), *sorted(CASE.rglob("*.json"))]}
    torch.set_num_threads(8)
    requests = []
    model_path = Path("/data/Qwen4-35B-A3B")
    model_cfg = json.loads((model_path / "config.json").read_text())
    for file in sorted(CASE.glob("round_*/decision/request.json")):
        d = json.loads(file.read_text())
        ids = d["input_token_ids"][0]
        visual = ids.count(model_cfg["image_token_id"])
        requests.append({"round": file.parent.parent.name, "input_tokens": len(ids),
            "image_tokens": visual, "other_tokens": len(ids)-visual, "output_reserve": d["max_new_tokens"],
            "total_required": len(ids)+d["max_new_tokens"], "budget": 16384,
            "over_budget": len(ids)+d["max_new_tokens"]-16384})
    first = json.loads((CASE / "round_01/decision/request.json").read_text())
    source = Path(first["image_path"])
    processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True, local_files_only=True)
    controls = []
    for longest in (None, 4096, 3072, 2048):
        with Image.open(source) as image:
            image = image.convert("RGB")
        if longest:
            image.thumbnail((longest, longest), Image.Resampling.LANCZOS)
        size = list(image.size)
        messages = [{"role": "system", "content": first["system_prompt"]}, {"role": "user", "content": [
            {"type": "image", "image": image}, {"type": "text", "text": first["user_prompt"]}]}]
        inputs = processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt", enable_thinking=False, reasoning_effort="off")
        ids = inputs["input_ids"][0].tolist()
        visual = ids.count(model_cfg["image_token_id"])
        row = {"planner_preview_longest_edge": longest, "presented_size": size,
            "image_grid_thw": inputs["image_grid_thw"].tolist(), "input_tokens": len(ids),
            "image_tokens": visual, "other_tokens": len(ids)-visual, "output_reserve": 1024,
            "total_required": len(ids)+1024, "budget": 16384,
            "passes_first_round_budget_only": len(ids)+1024 <= 16384,
            "headroom_tokens": 16384-len(ids)-1024, "model_generation_performed": False}
        if longest is None:
            assert ids == first["input_token_ids"][0], "Cannot reproduce archived first-round tokens"
            row["archived_input_ids_exact_match"] = True
        controls.append(row)
        save("processor_controls.json", controls)
        print(json.dumps(row), flush=True)
        del inputs, ids, image
        gc.collect()
    save("round_token_audit.json", requests)
    (BASE / "figures").mkdir(exist_ok=True)
    with Image.open(source) as image:
        preview = image.convert("RGB")
    preview.thumbnail((1536, 1536))
    draw = ImageDraw.Draw(preview)
    middle = preview.height//2
    draw.line([(0, middle), (preview.width, middle)], fill="#ff3030", width=4)
    draw.text((12, 12), "UPPER HALF", fill="#ff3030")
    draw.text((12, middle+10), "LOWER HALF; original dividing y=1536", fill="#ff3030")
    preview.save(BASE / "figures/image_halves.png")
    labels = ["Original", "4096 preview", "3072 preview", "2048 preview"]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = range(len(controls))
    visual = [c["image_tokens"] for c in controls]
    text = [c["other_tokens"] for c in controls]
    ax.bar(x, visual, color="#4a79ac", label="Image tokens")
    ax.bar(x, text, bottom=visual, color="#de9c49", label="Other input tokens")
    ax.bar(x, [1024]*len(controls), bottom=[a+b for a,b in zip(visual,text)], color="#8aaf81", label="Output reserve")
    ax.axhline(16384, color="#bb2222", linestyle="--", label="Harness budget: 16384")
    for i, c in enumerate(controls):
        ax.text(i, c["total_required"]+130, str(c["total_required"]), ha="center")
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("Tokens")
    ax.set_title("q0262: CPU-only preprocessing controls; no model generation")
    ax.set_ylim(0, 21000)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(BASE / "figures/token_budget.png", dpi=170)
    plt.close(fig)
    unchanged = all(sha(ROOT / name) == digest for name, digest in protected.items())
    assert unchanged
    save("preservation.json", {"checked_files": len(protected), "passed": unchanged,
        "architecture_changed": False, "historical_run_changed": False,
        "model_generation_performed": False, "gpu_used": False})
    save("summary.json", {"root_cause": "Image token expansion exceeds harness context budget before model generation",
        "rounds": requests, "processor_controls": controls,
        "actual_model_generations": 0, "actual_tool_calls": 0, "graph_or_answer_generated": False,
        "secondary_issue": "Nonretryable unchanged context-budget failures consume acquisition slots and add error history",
        "reference_for_diagnosis_only": {"upper_pool_count": 4, "lower_pool_count": 1,
            "source": "/data/lz/Bench/ThinkGeo/RGB_non_disaster/ThinkGeoBench.json#262",
            "not_an_actual_harness_result": True}})


if __name__ == "__main__":
    main()
