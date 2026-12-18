"""Audit the controlled 1024-pixel decision-preview upstream experiment."""
from collections import Counter
import csv
import difflib
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(name, value):
    p = BASE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    run = BASE / "run_001"
    case = run / "samples/thinkgeo_q0262"
    upstream = case / "upstream"
    execution = read(BASE / "execution.json")
    assert execution, "Wait for native execution to finish"
    runtime = read(run / "runtime/runtime.json", {})
    status = read(upstream / "status.json", {})
    trace = read(upstream / "trace.json", {"rounds": []})
    validation = read(run / "validation.json", {})
    extraction = read(upstream / "extraction_results.json") or read(upstream / "extraction_results.partial.json", {})
    original = BASE / "inputs/images/q0262.jpg"
    original_hash = sha(original)
    decisions, tool_checks, trajectory, errors = [], [], [], []
    for r in trace["rounds"]:
        d = r.get("decision", {})
        trajectory.append(d.get("name") if d.get("action") == "call_tool" else d.get("action", "invalid_output"))
        if r.get("error"):
            errors.append(r["error"])
    for path in sorted(upstream.glob("round_*/decision/request.json")):
        d = read(path)
        ids = d["input_token_ids"][0]
        decisions.append({"round": path.parent.parent.name, "input_tokens": len(ids),
            "image_tokens": ids.count(248056), "output_reserve": d["max_new_tokens"],
            "total_required": len(ids)+d["max_new_tokens"], "budget": 16384,
            "image_preprocessing": d.get("image_preprocessing"), "request_image_size": d["image_size"]})
        assert d["image_sha256"] == original_hash
        assert d["image_preprocessing"]["original_image_size"] == [4592, 3072]
        assert d["image_preprocessing"]["presented_image_size"] == [1024, 685]
        assert sha(d["image_preprocessing"]["preview_file"]) == d["image_preprocessing"]["preview_sha256"]
    for path in sorted(upstream.glob("round_*/tool/worker_request.json")):
        d = read(path)
        item = {"path": str(path), "image": d.get("image"), "image_size": d.get("image_size")}
        assert d.get("image_size") == {"width": 4592, "height": 3072}
        assert sha(Path(d["image"])) == original_hash
        tool_checks.append(item)
    objects = []
    pool_counts = Counter()
    for obj in extraction.get("objects", []):
        box = obj["bbox"]
        cx, cy = (box[0]+box[2])/2, (box[1]+box[3])/2
        region = "upper" if cy < 1536 else "lower"
        objects.append({"id": obj["id"], "category": obj["category"], "bbox": box,
                        "center_x": cx, "center_y": cy, "diagnostic_half": region})
        if "pool" in obj["category"]:
            pool_counts[region] += 1
    save("objects.json", objects)
    if objects:
        with (BASE / "objects.csv").open("w") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(objects[0]))
            writer.writeheader()
            writer.writerows(objects)
        with Image.open(original) as image:
            image = image.convert("RGB")
        draw = ImageDraw.Draw(image)
        draw.line([(0, 1536), (4592, 1536)], fill="#ff3030", width=6)
        for obj in objects:
            draw.rectangle(obj["bbox"], outline="#00ddff", width=5)
            draw.text((obj["bbox"][0], max(0, obj["bbox"][1]-14)), obj["id"], fill="#00ddff")
        image.save(BASE / "objects_overlay.png")
    before = read(BASE / "provenance/source_before.json")
    after = {p: sha(ROOT / p) for p in before}
    changed = [p for p in before if before[p] != after[p]]
    old = read(BASE / "provenance/historical_before.json")
    modified_history = [p for p, value in old.items() if sha(ROOT / p) != value]
    integrity = {"changed_existing_source_files": changed, "allowed_upstream_change_only": changed == ["src/rs_agent/vlm_backend.py"],
        "historical_files_checked": len(old), "historical_files_changed": modified_history,
        "downstream_geometry_tools_prompts_and_existing_configs_unchanged": set(changed) <= {"src/rs_agent/vlm_backend.py"}}
    integrity["passed"] = integrity["allowed_upstream_change_only"] and not modified_history
    assert integrity["passed"], integrity
    save("preservation_checks.json", integrity)
    save("provenance/source_after.json", after)
    patch = []
    for name in changed + ["tests/test_planner_image_preview.py"]:
        old_path = BASE / "provenance/before" / name
        patch.extend(difflib.unified_diff(old_path.read_text().splitlines(keepends=True) if old_path.exists() else [],
            (ROOT / name).read_text().splitlines(keepends=True), fromfile="before/"+name, tofile="after/"+name))
    (BASE / "upstream_changes.patch").write_text("".join(patch))
    baseline = read(BASE.parent / "ngram_sharded_6gpu_001/run_001/samples/thinkgeo_q0262/upstream/status.json")
    summary = {"sample_id": "thinkgeo_q0262", "upstream_status": status.get("status", "startup_failed"),
        "graph_generated": (case / "transition/graph.json").is_file(), "native_validation": validation,
        "trajectory": trajectory, "errors": errors, "status": status, "decisions": decisions,
        "original_tool_image_checks": tool_checks, "object_count": len(objects),
        "diagnostic_pool_center_half_counts": dict(pool_counts), "diagnostic_counts_are_not_a_downstream_model_answer": True,
        "reference_counts_for_postrun_review_only": {"upper": 4, "lower": 1},
        "reference_used_in_inference": False, "baseline_status": baseline["status"],
        "baseline_first_input_tokens": 16537, "offline_tests_passed": 258,
        "downstream_model_calls": 0, "preservation_checks": integrity}
    summary["manual_visual_review"] = read(BASE / "manual_visual_review.json")
    save("summary.json", summary)
    token_rows = "\n".join(f'| {x["round"]} | {x["image_tokens"]:,} | {x["input_tokens"]:,} | {x["total_required"]:,} |' for x in decisions)
    text = f'''# q0262：Planner 长边 1024 像素真实上游测试

**上游状态：{summary["upstream_status"]}；图已生成：{summary["graph_generated"]}；原生校验：{validation.get("passed")}。**
轨迹：{" → ".join(trajectory)}。最终保留 {len(objects)} 个对象。
本轮只测试上游与独立 spatial_v2 构图，不运行下游模型，不以完成状态代替答案正确率。

## 单一变量

相对于已验证的六卡配置，只新增 `upstream.backend.decision_image_longest_edge: 1024`。
上下文仍为 16,384，decision_tokens/perception_tokens 均为 1,024，取证机会仍为 3。
模型、六卡行分片、工具、提示、实例关联与下游保持不变。

Planner 全图决策实际收到 1024×685 的等比预览，原图仍为 4592×3072。
每轮保存 planner_preview.png、预览尺寸/哈希、原图路径/尺寸/哈希；原图没有覆盖。
属性裁剪与 VLM 检测取证不应用此决策预览限制。
实际工具请求核对 {len(tool_checks)} 次，全部保持原图尺寸和相同文件哈希。

## 上下文与执行

原分辨率基线首轮输入为 16,537 tokens，加 1,024 输出预留后超过预算，因此没有进入模型生成。
本轮实际请求如下，图像 tokens 从归档输入中的 image token ID 精确统计：
新目录原图路径使首轮其他输入为 2,731 tokens，比归档基线多 18；图像 tokens 为 672。

| 轮次 | 图像 tokens | 输入 tokens | 输入+输出预留 |
|---|---:|---:|---:|
{token_rows}

实际模型/工具计数及不足见 [status](run_001/samples/thinkgeo_q0262/upstream/status.json)、
[轨迹](run_001/samples/thinkgeo_q0262/upstream/trace.json) 与 [结构化摘要](summary.json)。

## 候选检查

按现有对象框中心与原图 y=1536 作离线核对，泳池类别候选的上/下半图分布为 {dict(pool_counts)}。
这一步只是诊断统计，没有写回上游事实、图或模型答案。
题库参考记录为上半图 4、下半图 1；参考只在运行后的诊断中使用。
程序证据检查通过并不保证候选的识别、召回和分类完全正确，应结合可视化复核。

**目视复核发现 o005 是带太阳能板的屋顶误检，右侧真实泳池未被框到。**
所以候选中心恰好上 4 下 1，并不能验证对象定位正确，也不能当作完整准确率通过。
这一问题已存在于原始 HBB 响应。本次没有原分辨率成功取证的对照，HBB 又确实读取原图，不能归因于 1024 预览。
复核仅作实验分析，没有修改原始观测、extraction results 或图。

![o005 实际检测区域：太阳能板屋顶](lower_candidate_crop.png)

[目视检查记录](manual_visual_review.json)。

![上游候选；蓝框与 ID，红线为分析用中线](objects_overlay.png)

## 材料

- [实验配置](config.yaml)、[单变量说明](experiment.json)、[启动命令与退出状态](execution.json)。
- [日志](inference.log)、[原生校验](run_001/validation.json)、[六卡加载审计](run_001/runtime/runtime.json)。
- [对象列表](objects.json)、[源码补丁](upstream_changes.patch)、[258 项离线回归](offline_tests.log)。
- [保护检查](preservation_checks.json)：共享图/答案协议及校验器、下游、工具、关联与原实验保持不变。

''' + ("错误记录：\n\n" + "\n".join("- "+x for x in errors) if errors else "")
    (BASE / "report.md").write_text(text)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("status", "decisions", "preservation_checks")},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
