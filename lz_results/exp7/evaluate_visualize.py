"""Post-inference benchmark comparison; never called by the VLM runner."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import math
import re
import sys
from pathlib import Path

EXP = Path(__file__).resolve().parent
ROOT = EXP.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.spatial_graph import validate_spatial_graph


def iou(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - intersection
    return intersection / union if union > 0 else 0.0


def parsed_json(text):
    for start, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, consumed = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value, [start, start + consumed]
        except ValueError:
            pass
    return None, None


def reference_data():
    source = Path("/data/lz/Bench/ThinkGeo/RGB_non_disaster/ThinkGeoBench.json")
    record = json.loads(source.read_text())["345"]
    references = []
    current = None
    for dialog in record["dialogs"]:
        for call in dialog.get("tool_calls", []):
            function = call.get("function", {})
            if function.get("name") == "RegionAttributeDescription":
                args = function["arguments"]
                current = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", args["bbox"])]
        if dialog.get("role") == "tool" and dialog.get("name") == "RegionAttributeDescription":
            content = dialog["content"]["content"]
            references.append(dict(bbox=current, color=content.split(":", 1)[1].strip(),
                                   source="benchmark_reference_tool_dialogue"))
    return dict(file=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                question_id="345", final_gt_answer=record["gt_answer"],
                evaluation=record["evaluation"], objects=references)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    run = EXP / "vlm" / args.run_id
    responses = json.loads((run / "responses.json").read_text())
    manifest = json.loads((EXP / "inputs/manifest.json").read_text())
    width, height = manifest["image_size"]
    graph = json.loads((EXP / "hbb/graph.json").read_text())
    validate_spatial_graph(graph, width, height)
    reference = reference_data()
    target_ref = next(x for x in reference["objects"] if x["color"].lower() == "blue")
    assert target_ref["bbox"] == manifest["gt_diagnostic"]["original_bbox"]
    rows = {}
    for response in responses:
        case = response["case"]
        parsed, span = parsed_json(response.get("response_without_special_tokens", ""))
        rows[case] = dict(case=case, status=response["status"], parsed=parsed,
                          json_span=span, truncated=response.get("truncated"),
                          elapsed_seconds=response.get("elapsed_seconds"),
                          output_tokens=response.get("output_tokens"), raw_response=response.get("raw_response"),
                          raw_file=str((run / case / "response.json").relative_to(EXP)))
    direct = rows["full_image"]
    box = (direct["parsed"] or {}).get("bbox_1000")
    valid = (isinstance(box, list) and len(box) == 4 and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and 0 <= x <= 1000 for x in box)
        and box[0] < box[2] and box[1] < box[3])
    if valid:
        pixel_box = [box[0] * width / 1000, box[1] * height / 1000,
                     box[2] * width / 1000, box[3] * height / 1000]
        direct.update(bbox_pixels=pixel_box, iou_with_gt=iou(pixel_box, target_ref["bbox"]),
                      benchmark_coordinate_tolerance_pass=all(.9 * ref <= value <= 1.1 * ref
                          for value, ref in zip(pixel_box, target_ref["bbox"])))
    else:
        direct.update(bbox_pixels=None, iou_with_gt=None, benchmark_coordinate_tolerance_pass=False)
    direct["localization_iou_ge_0_5"] = bool(valid and direct["iou_with_gt"] >= .5)
    direct["reports_blue_fuselage"] = "blue" in str((direct["parsed"] or {}).get("fuselage_color", "")).lower()
    direct["task_success"] = direct["localization_iou_ge_0_5"] and direct["reports_blue_fuselage"] and not direct["truncated"]
    diagnostic = rows["gt_crop_diagnostic"]
    diagnostic["reference_color"] = "Blue"
    diagnostic["blue_predicate_correct"] = (diagnostic["parsed"] or {}).get("is_blue_fuselage") is True
    candidates = []
    for crop in manifest["candidate_crops"]:
        row = rows[crop["object_id"]]
        ref = max(reference["objects"], key=lambda x: iou(crop["original_bbox"], x["bbox"]))
        row.update(image_file=crop["file"], hbb_bbox=crop["original_bbox"],
                   crop_region=crop["crop_region_xyxy"], reference_bbox=ref["bbox"],
                   reference_color=ref["color"], hbb_iou_with_reference=iou(crop["original_bbox"], ref["bbox"]))
        value = (row["parsed"] or {}).get("is_blue_fuselage")
        row["blue_predicate_correct"] = type(value) is bool and value == (ref["color"].lower() == "blue")
        candidates.append(row)
    assert len({tuple(x["reference_bbox"]) for x in candidates}) == len(candidates)
    assert all(x["hbb_iou_with_reference"] >= .5 for x in candidates)
    selected = [x["case"] for x in candidates if (x["parsed"] or {}).get("is_blue_fuselage") is True]
    reference_target_id = next(x["case"] for x in candidates if x["reference_color"].lower() == "blue")
    old_hashes = json.loads((EXP / "source_sha256_before.json").read_text())
    changed = [path for path, digest in old_hashes.items() if
               not (ROOT / path).exists() or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest]
    input_integrity = json.loads((run / "input_integrity.json").read_text())
    report = dict(sample_id=manifest["sample_id"], question=manifest["question"], run_id=args.run_id,
                  full_image=direct, gt_crop_diagnostic=diagnostic, hbb_candidates=candidates,
                  hbb_selected_blue_ids=selected, reference_target_id=reference_target_id,
                  hbb_crop_blue_predicate_correct=sum(x["blue_predicate_correct"] for x in candidates),
                  hbb_crop_count=len(candidates), hbb_crop_task_success=selected == [reference_target_id],
                  hbb_target_bbox=next(x["hbb_bbox"] for x in candidates if x["case"] == reference_target_id),
                  reference=reference, runtime=json.loads((run / "runtime.json").read_text()),
                  runner_sha256=hashlib.sha256((run / "runner.py").read_bytes()).hexdigest(),
                  supplemental_dependencies=dict(xgrammar="0.1.18", target="runtime/python_deps",
                      purpose="Local tokenizer import check; no grammar-constrained decoding",
                      installation_scope="Project-local target; not installed into the Conda prefix"),
                  prior_runtime_attempts=[dict(run_id=p.name, log=f"runtime/qwen4_{p.name}.log")
                      for p in sorted((EXP / "vlm").glob("run_*")) if p.name != args.run_id],
                  protocol=dict(graph="spatial_v2", graph_validated=True,
                                answers="Raw VLM diagnostics; no downstream answer generation or new answer protocol"),
                  integrity=dict(inputs=input_integrity, original_protected_sources_unchanged=not changed,
                                 changed_sources=changed),
                  limitations=["One sample, one deterministic generation per input; not a benchmark accuracy estimate.",
                               "GT crop supplies location and is a diagnostic, not a localization result.",
                               "Crop color references come from the benchmark's reference tool dialogue.",
                               "The HBB observation is frozen and reused; no autonomous Planner tool-selection or downstream run.",
                               "Transformers BF16 reference inference with kernels disabled; not vLLM serving."])
    for name in ["report.json", "comparison.png", "index.html"]:
        if (EXP / name).exists():
            raise FileExistsError("Refuse to overwrite an existing experiment report: " + name)
    (EXP / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    draw(report, manifest)
    webpage(report, manifest)
    print(json.dumps({k: report[k] for k in ["hbb_selected_blue_ids", "hbb_crop_blue_predicate_correct", "hbb_crop_task_success", "integrity"]}))


def draw(report, manifest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from PIL import Image
    fig = plt.figure(figsize=(15, 12), constrained_layout=True)
    grid = fig.add_gridspec(3, 4, height_ratios=[1.7, 1, 1])
    ax = fig.add_subplot(grid[0, :3])
    ax.imshow(Image.open(EXP / "inputs/original.jpg"))
    for row in report["hbb_candidates"]:
        x1, y1, x2, y2 = row["hbb_bbox"]
        blue = row["case"] in report["hbb_selected_blue_ids"]
        ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor="cyan" if blue else "#cccccc", linewidth=2 if blue else 1))
        ax.text(x1, y1-5, row["case"], color="cyan" if blue else "white", fontsize=9,
                bbox=dict(facecolor="black", alpha=.7, edgecolor="none", pad=1))
    for box, color, style, label in [(manifest["gt_diagnostic"]["original_bbox"], "lime", "-", "Benchmark target"),
                                     (report["full_image"]["bbox_pixels"], "orange", "--", "Direct VLM prediction")]:
        if box is not None:
            x1,y1,x2,y2=box
            ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linestyle=style,linewidth=2,label=label))
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title("Full image: gray = HBB candidates; cyan = crop VLM selects blue")
    ax.axis("off")
    summary = fig.add_subplot(grid[0, 3]); summary.axis("off")
    direct=report["full_image"]
    overlap = "n/a" if direct["iou_with_gt"] is None else f'{direct["iou_with_gt"]:.3f}'
    gpu_label=report["runtime"]["physical_gpus"]
    summary.text(0,.95,f"Qwen4-35B-A3B\nTransformers reference / BF16\nGPUs {gpu_label}\n\n"
                 f'Direct image success: {direct["task_success"]}\nDirect bbox IoU: {overlap}\nBenchmark tolerance: {direct["benchmark_coordinate_tolerance_pass"]}\n\n'
                 f'GT crop says blue: {report["gt_crop_diagnostic"]["blue_predicate_correct"]}\n\n'
                 f'HBB candidates: {report["hbb_crop_count"]}\nBlue classification correct: {report["hbb_crop_blue_predicate_correct"]}/{report["hbb_crop_count"]}\nSelected: {", ".join(report["hbb_selected_blue_ids"]) or "none"}\n\n'
                 "Crops: 25% padding per side\nRaw images sent without labels\nGT comparison after inference\nSingle-question diagnostic", va="top", fontsize=11)
    cards=[(report["gt_crop_diagnostic"],manifest["gt_diagnostic"]["file"],"GT crop (location supplied)")]
    cards += [(x,x["image_file"],x["case"] + " / HBB crop") for x in report["hbb_candidates"]]
    for i,(row,path,title) in enumerate(cards):
        axis=fig.add_subplot(grid[1+i//4,i%4]);axis.imshow(Image.open(EXP/path));axis.axis("off")
        parsed=row["parsed"] or {}
        axis.set_title(f'{title}\nColor: {parsed.get("fuselage_color", "invalid")}\nBlue? {parsed.get("is_blue_fuselage", "invalid")} | Ref: {row["reference_color"]}',
                       fontsize=10,color="darkgreen" if row["blue_predicate_correct"] else "darkred",wrap=True)
    fig.suptitle("Q0345: direct visual grounding and airplane crop color recognition",fontsize=17)
    fig.savefig(EXP/"comparison.png",dpi=170,bbox_inches="tight")
    plt.close(fig)


def webpage(report, manifest):
    esc=lambda value: html.escape(str(value))
    sections=[]
    all_rows=[(report["full_image"],"inputs/original.jpg"),(report["gt_crop_diagnostic"],manifest["gt_diagnostic"]["file"])]
    all_rows += [(x,x["image_file"]) for x in report["hbb_candidates"]]
    for row,image in all_rows:
        sections.append(f'<article><h3>{esc(row["case"])}</h3><img class="crop" src="{image}"><pre>{esc(json.dumps(row["parsed"],ensure_ascii=False,indent=2))}</pre><p>{esc(row["elapsed_seconds"])} seconds / {esc(row["output_tokens"])} tokens / truncated: {esc(row["truncated"])}</p><details><summary>原始模型输出</summary><pre>{esc(row["raw_response"])}</pre></details><a href="{row["raw_file"]}">响应审计 JSON</a></article>')
    body=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Q0345 · exp7</title>
<style>body{{font-family:system-ui;max-width:1300px;margin:30px auto;padding:0 18px;background:#f5f7fa;color:#17253b}}.overview{{width:100%}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:18px}}article{{background:white;padding:20px;border-radius:12px}}.crop{{max-width:100%;height:230px;object-fit:contain}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf1f6;padding:12px;border-radius:6px}}a{{color:#1260a8}}</style>
<h1>q0345：Qwen4 整图定位与 HBB 裁剪颜色识别</h1><p>问题：{esc(manifest["question"])}</p>
<p>整图成功：<b>{report["full_image"]["task_success"]}</b>；GT 裁剪识别蓝色：<b>{report["gt_crop_diagnostic"]["blue_predicate_correct"]}</b>；HBB 候选蓝色判断：<b>{report["hbb_crop_blue_predicate_correct"]}/{report["hbb_crop_count"]}</b>；选择：<b>{esc(report["hbb_selected_blue_ids"])}</b>。</p>
<p>相同 Qwen4 BF16 参考后端，GPU {esc(report["runtime"]["physical_gpus"])}，关闭 thinking，贪心生成。裁剪每边扩展 bbox 宽/高的 25%，不附加框线或类别文字；GT 与 HBB 裁剪使用相同颜色提示。GT 仅在推理完成后评估，GT 裁剪是有位置先验的诊断组。</p>
<p>本轮冻结并复用真实 HBB 观测，仅测试视觉能力；没有运行 Planner 自主工具选择闭环或下游答案生成。结果仅针对这一道题。完整图沿用 spatial_v2 并通过共享校验。</p>
<p><a href="report.json">完整报告</a> · <a href="comparison.png">下载可视化</a> · <a href="vlm/{esc(report["run_id"])}/runtime.json">运行配置</a> · <a href="hbb/graph.json">原始 HBB 图</a></p>
<img class="overview" src="comparison.png"><h2>逐次输入与原始输出</h2><div class="cards">{"".join(sections)}</div>
<h2>完整性检查</h2><pre>{esc(json.dumps(report["integrity"],ensure_ascii=False,indent=2))}</pre></html>'''
    (EXP/"index.html").write_text(body)


if __name__ == "__main__":
    main()
