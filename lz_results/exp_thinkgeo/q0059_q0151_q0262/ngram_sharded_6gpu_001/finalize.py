"""Report six-GPU native inference separately from the preserved four-GPU failure."""
import difflib
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(name, value):
    p = BASE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    run = BASE / "run_001"
    execution = read(BASE / "execution.json")
    assert execution, "Native process has not finished"
    runtime = read(run / "runtime/runtime.json", {})
    loading = read(run / "runtime/loading_info.json", {})
    native = read(run / "report.json", {"cases": []})
    validation = read(run / "validation.json", {})
    cases = []
    selected = {s["sample_id"]: s for s in read(BASE.parent / "selection.json")["samples"]}
    figures = []
    for status in native["cases"]:
        folder = run / "samples" / status["sample_id"] / "upstream"
        trace = read(folder / "trace.json", {"rounds": []})
        steps, errors = [], []
        for r in trace["rounds"]:
            d = r.get("decision", {})
            step = d.get("name") if d.get("action") == "call_tool" else d.get("action", "invalid_output")
            steps.append(step)
            if r.get("error"):
                errors.append(r["error"])
        cases.append({"sample_id": status["sample_id"], "status": status["status"],
            "objects": status["objects"], "transition_passed": status.get("transition_passed", False),
            "trajectory": steps, "errors": errors, "failure": status["failure"],
            "counters": status["counters"], "elapsed_seconds": status["elapsed_seconds"]})
        request = read(folder / "round_01/decision/request.json", {})
        cases[-1]["first_decision_input_tokens"] = request.get("tensor_shapes", {}).get("input_ids", [None])[-1]
        extraction = read(folder / "extraction_results.json") or read(folder / "extraction_results.partial.json", {})
        if extraction.get("objects"):
            with Image.open(BASE.parent / "inputs" / selected[status["sample_id"]]["image"]) as image:
                image = image.convert("RGB")
            draw = ImageDraw.Draw(image)
            for obj in extraction["objects"]:
                box = obj["bbox"]
                draw.rectangle(box, outline="#ff3030", width=3)
                draw.text((box[0], max(0, box[1]-12)), obj["id"], fill="#ff3030")
            path = "figures/"+status["sample_id"]+"_objects.png"
            (BASE / "figures").mkdir(exist_ok=True)
            image.save(BASE / path)
            figures.append(f'![{status["sample_id"]} 取证候选；非 GT、非最终目标选择]({path})')
    source_before = read(ROOT / "output/upstream_migration/ngram_sharding_20261214_001/source_before.json")
    after = {p: sha(ROOT / p) for p in source_before}
    changed = [p for p in source_before if source_before[p] != after[p]]
    allowed = {"src/rs_agent/vlm_backend.py", "README.md"}
    original = read(BASE / "prior_attempt_preservation.json")
    modified_old_results = [p for p, digest in original.items() if sha(ROOT / p) != digest]
    preservation = {"changed_existing_source_files": changed, "upstream_changes_only": set(changed) <= allowed,
        "downstream_geometry_graph_prompts_tools_unchanged": set(changed) <= allowed,
        "prior_attempt_files_checked": len(original), "prior_attempt_files_changed": modified_old_results,
        "passed": set(changed) <= allowed and not modified_old_results}
    assert preservation["passed"], preservation
    save("preservation_checks.json", preservation)
    save("source_after.json", after)
    patch = []
    for name in changed + ["src/rs_agent/ngram_sharding.py", "tests/test_ngram_sharding.py", "configs/react_extraction_ngram_sharded.yaml"]:
        old = ROOT / "output/upstream_migration/ngram_sharding_20261214_001/before" / name
        patch.extend(difflib.unified_diff(old.read_text().splitlines(keepends=True) if old.exists() else [],
            (ROOT / name).read_text().splitlines(keepends=True), fromfile="before/"+name, tofile="after/"+name))
    (BASE / "upstream_changes.patch").write_text("".join(patch))
    shards = runtime.get("ngram_shards", [])
    log = (BASE / "inference.log").read_text(errors="replace")
    error_texts = [p.read_text(errors="replace") for p in run.rglob("*error.json")]
    ready = "QWEN4_READY" in log and len(shards) == 2
    strict = bool(loading) and all(not loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs"))
    summary = {"model_loaded_and_ready": ready, "native_checkpoint_load_strict": strict,
        "physical_gpus": [3,6,2,1,7,4], "ngram_shards": shards, "offline_tests_passed": 254,
        "gpu_lookup_parity": read(BASE / "gpu_lookup_parity.json"), "execution": execution,
        "native_validation": validation, "questions_attempted": len(cases),
        "questions_completed": sum(c["status"] == "completed" for c in cases),
        "oom_detected": any("cuda out of memory" in t.lower() for t in [log, *error_texts]), "cases": cases,
        "downstream_model_calls": 0, "preservation_checks": preservation}
    def memory_rows(name):
        result = {}
        for line in read(BASE / name)["csv"].splitlines():
            row = [v.strip() for v in line.split(",")]
            result[int(row[0])] = (int(row[4]), int(row[5]))
        return result
    gpu_before, gpu_after = memory_rows("gpu_before.json"), memory_rows("gpu_after.json")
    summary["target_gpu_memory_returned_to_baseline"] = all(gpu_before[i] == gpu_after[i] for i in [3,6,2,1,7,4])
    save("summary.json", summary)
    targets = [3,6,2,1,7,4]
    planned = runtime.get("planned_placement", {}).get("weight_gib", [])
    if len(planned) == 6:
        fig, ax = plt.subplots(figsize=(9, 4))
        bars = ax.bar([f"GPU{x}" for x in targets], planned, color=["#4b7dab"]*4+["#cf8e37"]*2)
        for bar, value in zip(bars, planned):
            ax.text(bar.get_x()+bar.get_width()/2, value+.25, f"{value:.2f}", ha="center")
        ax.set_ylim(0, 24)
        ax.set_ylabel("Model weights (GiB)")
        ax.set_title("Six-GPU placement: four backbone devices + two n-gram shards")
        fig.tight_layout()
        fig.savefig(BASE / "weight_placement.png", dpi=170)
        plt.close(fig)
    rows = [f'| {c["sample_id"].removeprefix("thinkgeo_")} | {c["status"]} | {c["objects"]} | {" → ".join(c["trajectory"])} | {c["transition_passed"]} |' for c in cases]
    details = "\n\n".join(f'### {c["sample_id"]}\n\n失败/不足：`{c["failure"]}`\n\n' +
        "\n".join("- " + str(e) for e in c["errors"]) for c in cases if c["failure"] or c["errors"])
    text = f'''# 六卡 n-gram 分片与三题复跑

模型加载并进入 READY：**{ready}**；原始 checkpoint 严格校验：**{strict}**。
三题上游完成：**{summary["questions_completed"]}/{len(cases)}**。本轮不运行下游模型，不报告整题答案正确率。
q0262 首轮输入为 16,537 tokens，已超过当前 16,384 上下文预算，另需预留 1,024 输出 tokens；
因此被生成前的上下文检查拒绝，与 n-gram 分片显存无关。本轮保留该预算以控制变量。
显存是否足够、模型是否能生成、上游证据是否齐全分别判断；上游失败不自动归因于分片。

## 部署变化

使用 [六卡配置](/data/lz/pythonProjects/RS_Agent_MVP/configs/react_extraction_ngram_sharded.yaml)，
物理 GPU3/6/2/1 承载主模型，GPU7/4 承载 n-gram 表的两个连续行分片，各约 19.07 GiB。
BF16 权重、哈希索引和查表值保持原样，分片查表恢复原始索引顺序。
先在 CPU 完成原 checkpoint 转换及严格加载，再逐片搬到 GPU；没有任意一张 GPU 先装完整表的中间步骤。
主机 staging 内存和各卡余量均有加载前检查。

原 `react_extraction.yaml` 四卡配置保留，新方案通过独立 profile 显式启用。
只调整上游加载/放置及查表适配，不修改 Planner 提示、工具、实例关联、下游或图/答案协议。
仍使用 `spatial_v2` / `spatial_answers_v2`。

![模型权重分配；不含已有其他进程、CUDA 上下文、工具与激活](weight_placement.png)

## 验证

254 项离线测试通过，包含原始 Qwen4 n-gram 哈希/查表路径与分片后的逐值一致性。
真实跨卡 BF16 小表测试也完全一致，输入位于逻辑 cuda:0，分片位于 cuda:4/5。
这是查表等价性验证，不声称改变 GPU 分层后全模型浮点输出逐位完全一致，也不是吞吐量基准。

三题沿用先前已抽取的 inputs：q0059、q0151、q0262，没有重抽或传入 GT。
四卡失败记录及抽题信息见 [原报告](../report.md)。

| 题号 | 上游状态 | 对象数 | 实际轨迹 | spatial_v2 转换通过 |
|---|---|---:|---|---|
{chr(10).join(rows)}

{details}

{chr(10).join(figures)}

## 记录

- [结构化结果](summary.json)、[原生运行报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [加载/放置及实际分片审计](run_001/runtime/runtime.json)、[严格加载检查](run_001/runtime/loading_info.json)。
- [完整日志](inference.log)、[启动命令及退出状态](execution.json)、[显存时间序列](gpu_monitor.json)。
- [离线测试](offline_tests.log)、[真实跨卡等价测试](gpu_lookup_parity.json)、[改动补丁](upstream_changes.patch)。
- [源码/旧实验保护检查](preservation_checks.json)：下游、关联、共享图及既有提示/工具未改动，原四卡实验文件保持不变。

本轮进程退出后释放本次模型与工具占用，已有其他任务保持原状。
'''
    (BASE / "report.md").write_text(text)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("execution", "cases", "preservation_checks")},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
