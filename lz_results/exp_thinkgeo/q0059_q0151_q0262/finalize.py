"""Summarize the real startup failure; never fabricate question inference."""
import hashlib
import json
import math
from pathlib import Path
import struct

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


def load(name):
    return json.loads((BASE / name).read_text())


def save(name, value):
    path = BASE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    selection, execution, before_gpu = load("selection.json"), load("execution.json"), load("gpu_before.json")
    error = load("run_001/error.json")
    assert execution["returncode"] != 0 and "GPU 3 lacks memory" in error["error"]
    assert not (BASE / "run_001/samples").exists(), "Unexpected inference artifacts: review rather than overwrite summary"
    # Inspect only safetensors headers, not tensor payloads or model predictions.
    model = Path("/data/Qwen4-35B-A3B")
    index = json.loads((model / "model.safetensors.index.json").read_text())["weight_map"]
    members = {k: f for k, f in index.items() if ".ngram_embedding.shard_" in k and k.endswith(".weight")}
    headers = {}
    for filename in set(members.values()):
        with (model / filename).open("rb") as stream:
            size = struct.unpack("<Q", stream.read(8))[0]
            headers[filename] = json.loads(stream.read(size))
    count = sum(math.prod(headers[f][k]["shape"]) for k, f in members.items())
    weight_gib = count * 2 / 2**30
    reserve_gib = .25
    needed = weight_gib + reserve_gib
    save("ngram_memory_requirement.json", {"checkpoint_shard_count": len(members), "parameter_count": count,
        "runtime_dtype": "bfloat16", "runtime_weight_gib": weight_gib, "configured_reserve_gib": reserve_gib,
        "required_free_gib": needed, "metadata_only": True,
        "note": "Current reference runtime merges the checkpoint's 128 ngram shards into one embedding placed on logical cuda:3 (physical GPU7)."})
    gpu = {}
    for line in before_gpu["csv"].splitlines():
        i, uuid, name, total, used, free, utilization = [x.strip() for x in line.split(",")]
        gpu[int(i)] = {"physical_gpu": int(i), "uuid": uuid, "total_mib": int(total), "used_mib": int(used),
                       "free_mib": int(free), "utilization_percent": int(utilization)}
    config = load("run_001/config.json")
    cases = []
    translations = {
        "thinkgeo_q0059": "给定地面采样距离（GSD）为每像素 0.2621 米，估计图像中最长船舶的长度（米）。假设所有船舶均水平停靠，即与 x 轴平行。最终结果四舍五入到最接近的整数。",
        "thinkgeo_q0151": "图像中最小的汽车是什么颜色？",
        "thinkgeo_q0262": "对于这幅尺寸为 4592×3072 的图像，上半部分和下半部分哪一半的游泳池更多？"}
    save("translations.json", translations)
    canvas = Image.new("RGB", (1380, 540), "white")
    draw = ImageDraw.Draw(canvas)
    for i, sample in enumerate(selection["samples"]):
        cases.append({"sample_id": sample["sample_id"], "execution_status": "blocked_model_startup",
            "native_upstream_status": None, "inference_started": False, "planner_requests": 0,
            "tool_calls": 0, "graph_generated": False, "answer_generated": False,
            "cause": error["error"], "shared_batch_attempt": "run_001"})
        with Image.open(BASE / "inputs" / sample["image"]) as source:
            thumbnail = source.convert("RGB")
        thumbnail.thumbnail((440, 440))
        x = i * 460 + (460-thumbnail.width)//2
        canvas.paste(thumbnail, (x, 45+(440-thumbnail.height)//2))
        draw.text((i*460+20, 12), sample["sample_id"], fill="black")
        draw.text((i*460+20, 495), "Not inferred: Qwen4 startup memory check failed", fill="#bb2222")
    (BASE / "figures").mkdir(exist_ok=True)
    canvas.save(BASE / "figures/selected_originals.png")
    targets = [3, 6, 2, 7]
    free_gib = [gpu[i]["free_mib"] / 1024 for i in targets]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    positions = range(4)
    bars = ax.bar(positions, free_gib, color=["#4979a8"]*3+["#ca604e"], width=.62)
    ax.axhline(needed, linestyle="--", color="#b82828", label=f"GPU7 n-gram + reserve: {needed:.2f} GiB")
    for bar, value in zip(bars, free_gib):
        ax.text(bar.get_x()+bar.get_width()/2, value+.4, f"{value:.2f}", ha="center")
    ax.set_xticks(list(positions), [f"GPU{i}" for i in targets])
    ax.set_ylim(0, 43)
    ax.set_ylabel("Free VRAM (GiB)")
    ax.set_title("Current four-GPU configuration: per-device memory bottleneck")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(BASE / "figures/free_vram.png", dpi=170)
    plt.close(fig)
    old = load("provenance/source_before.json")
    after = {p: digest(ROOT / p) for p in old}
    save("provenance/source_after.json", after)
    integrity = {"checked_files": len(old), "passed": old == after,
                 "changed": [p for p in old if old[p] != after[p]]}
    save("source_integrity.json", integrity)
    assert integrity["passed"]
    summary = {"experiment_date": "2026-12-14", "batch_attempts": 1,
        "selected_questions": len(cases), "questions_inferred": 0, "blocked_before_inference": len(cases),
        "conclusion": "Current unmodified four-GPU deployment cannot start under the observed memory occupancy.",
        "failure_stage": "Qwen4 placement preflight before checkpoint loading", "runtime_error": error["error"],
        "physical_gpu_mapping": targets, "bottleneck_logical_device": 3, "bottleneck_physical_gpu": 7,
        "gpu7_free_gib_before_launch": gpu[7]["free_mib"]/1024,
        "ngram_weight_gib": weight_gib, "configured_reserve_gib": reserve_gib,
        "gpu7_required_free_gib": needed, "gpu7_shortfall_gib": needed-gpu[7]["free_mib"]/1024,
        "native_config_modified": False, "architecture_source_unchanged": integrity["passed"],
        "downstream_model_calls": 0, "cases": cases}
    save("summary.json", summary)
    rows = [f'| {c["sample_id"].removeprefix("thinkgeo_")} | 模型启动阻塞 | 0 | 0 | 未生成 |' for c in cases]
    gpu_rows = [f'| {i} | {gpu[i]["used_mib"]/1024:.2f} | {gpu[i]["free_mib"]/1024:.2f} | {gpu[i]["utilization_percent"]}% |' for i in targets]
    details = []
    for sample in selection["samples"]:
        sid = sample["sample_id"]
        details.append(f'### {sid.removeprefix("thinkgeo_")}\n\n{sample["question"]}\n\n中文：{translations[sid]}\n\n![{sid} 原图](inputs/{sample["image"]})\n')
    report = f'''# 三题真实启动测试：当前显存占用条件

**结论：当前未修改的四卡配置不能启动 Qwen4，本次三道题均未进入推理。**
本次于 {execution["started_at"]} 沿用原 `configs/react_extraction.yaml` 和物理 GPU3/6/2/7 实际启动一次三题批次。
进程在 {execution["elapsed_seconds"]:.2f} 秒后以退出码 {execution["returncode"]} 结束。
失败发生于 `qwen4_placement` 的显存预检查，早于正式 checkpoint 加载、Planner 生成和任何工具调用。
没有发生实际权重分配阶段的 CUDA OOM；程序提前拒绝了当前放置方案。

```text
RuntimeError: GPU 3 lacks memory for its weights and activation headroom
```

报错中的 GPU3 是进程内逻辑编号。`CUDA_VISIBLE_DEVICES=3,6,2,7`，因此它对应的是**物理 GPU7**。

## 为什么利用率为 0 仍然不能运行

利用率表示采样窗口内的计算活动，显存占用表示已被进程持有的内存。已有进程即使暂时不计算，也不会自动释放显存。
当前四卡映射把解码器等权重分配到前三张卡，把 n-gram embedding 单独放在第四张卡。
该 embedding 在当前 BF16 运行时约为 **{weight_gib:.2f} GiB**，程序另要求 256 MiB 余量，合计至少 **{needed:.2f} GiB**。
启动前物理 GPU7 只有 **{gpu[7]["free_mib"]/1024:.2f} GiB** 空闲，少约 **{needed-gpu[7]["free_mib"]/1024:.2f} GiB**。
四张卡剩余显存相加不能替代这一个设备上的放置要求。

| 物理 GPU | 已用显存 GiB | 空闲显存 GiB | 启动前利用率 |
|---|---:|---:|---:|
{chr(10).join(gpu_rows)}

![显存余量与 GPU7 要求](figures/free_vram.png)

## 抽题及结果

从当前与 vis 对齐的 92 题中排除初始路径扫描在当前题库内识别的 {selection["dataset_count"]-selection["eligible_count"]} 个已测题号，对剩余 {selection["eligible_count"]} 题均匀无放回抽取 3 题；
seed={selection["seed_decimal"]}，不按工具类别、题目难度或结果重抽。输入仅含 question、原图、ID 和尺寸；
完整题库快照只归档，GT/参考轨迹没有传给模型。初始排除扫描仅取路径首个题号，对多题目录存在漏计；
随后按历史 status.sample_id 完整复核，确认本次三题均未测过，没有重抽。详见
[selection.json](selection.json)、[历史题号复核](historical_selection_audit.json)。

| 题号 | 执行状态 | Planner 请求 | 工具调用 | extraction / 图 / 答案 |
|---|---|---:|---:|---|
{chr(10).join(rows)}

三题共享一次模型启动失败，并非分别做题后答错。没有用单工具烟测或手写结果代替 Planner 输出；
无法据此判断这三题的取证质量、OpenRSD 参数选择或最终正确率。
下游模型没有调用，没有生成任何新图或答案；后续新运行仍沿用 `spatial_v2` / `spatial_answers_v2`。

![本次三道题原图预览；没有检测结果](figures/selected_originals.png)

{chr(10).join(details)}
## 复核材料与后续条件

- [实际启动命令与时间](execution.json)、[完整运行日志](inference.log)、[原生错误及调用栈](run_001/error.json)。
- [显存启动前快照](gpu_before.json)、[运行监测](gpu_monitor.json)、[退出后快照](gpu_after.json)。
- [checkpoint 元数据计算的 embedding 大小](ngram_memory_requirement.json)、[结构化结论](summary.json)。
- [源码及配置完整性](source_integrity.json)：本轮核对 {integrity["checked_files"]} 个文件，全部保持不变。

保持现有四卡部署方案时，需要让物理 GPU7 的实际可用显存达到至少约 {needed:.2f} GiB（当前还差约 {needed-gpu[7]["free_mib"]/1024:.2f} GiB），并考虑 CUDA 上下文开销；
最好待该卡接近空闲后复跑同一份 inputs，避免重新抽题改变对照。
若要在当前占用条件下继续运行，则需要另做上游模型放置/卸载方案的独立迭代。
本轮没有清理其他进程、改动模型放置策略、模型权重、上游/下游实现或历史实验产物。
'''
    (BASE / "report.md").write_text(report)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
