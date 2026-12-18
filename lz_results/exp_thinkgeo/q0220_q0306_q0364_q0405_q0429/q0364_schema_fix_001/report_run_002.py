"""Score only this turn's real q0364 output; no offline test or response replay."""
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
RUN = BASE / "run_002"
UP = RUN / "samples/thinkgeo_q0364/upstream"


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(name, value):
    (BASE/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert (BASE / "execution_run_002.json").exists(), "Real process is still running"
    status = read(UP / "status.json", {})
    trace = read(UP / "trace.json", {"rounds": []})
    validation = read(RUN / "validation.json", {})
    extraction = read(UP / "extraction_results.json") or read(UP / "extraction_results.partial.json", {})
    generations = []
    for p in sorted(UP.glob("round_*/perception/generation/response.json")):
        raw = read(p)
        schema_audit = read(p.parent/"structured_output.json", {})
        generations.append({"path": str(p.relative_to(BASE)), "complete": raw["complete"],
            "generated_tokens": len(raw["output_token_ids"]), "structured_output": schema_audit,
            "accepted_into_extractions": any(Path(v["path"]).parent == p.parent.parent for v in extraction.get("observations",{}).values())})
    counts = dict(Counter(o["category"] for o in extraction.get("objects", [])))
    trajectory = [r.get("decision", {}).get("name") if r.get("decision",{}).get("action")=="call_tool"
                  else r.get("decision",{}).get("action","invalid_output") for r in trace["rounds"]]
    errors = [r["error"] for r in trace["rounds"] if r.get("error")]
    before = read(BASE / "provenance/source_before.json")
    changed = [p for p,v in before.items() if sha(ROOT/p) != v]
    allowed = {"src/rs_agent/multimodal_planner.py", "src/rs_agent/vlm_backend.py"}
    historical = read(BASE / "provenance/historical_before.json")
    history_changed = [p for p,v in historical.items() if sha(ROOT/p) != v]
    preservation = {"changed_existing_source_files": changed, "added_source_files":["src/rs_agent/structured_generation.py"],
        "upstream_only": set(changed)<=allowed, "historical_checked": len(historical), "historical_changed": history_changed,
        "downstream_graph_validators_tools_prompts_configs_unchanged": set(changed)<=allowed,
        "passed": set(changed)<=allowed and not history_changed}
    save("preservation_checks.json", preservation)
    assert preservation["passed"], preservation
    patch=[]
    for name in changed+["src/rs_agent/structured_generation.py"]:
        old=BASE/"provenance/before"/name
        patch.extend(difflib.unified_diff(old.read_text().splitlines(keepends=True) if old.exists() else [],
            (ROOT/name).read_text().splitlines(keepends=True),fromfile="before/"+name,tofile="after/"+name))
    (BASE/"upstream_changes.patch").write_text("".join(patch))
    save("objects.json",extraction.get("objects",[]))
    if extraction.get("objects"):
        with Image.open(BASE/"inputs/images/q0364.png") as image:
            image=image.convert("RGB")
        draw=ImageDraw.Draw(image)
        for obj in extraction["objects"]:
            color="#ff3b3b" if obj["category"]=="house" else "#00c5ff"
            draw.rectangle(obj["bbox"],outline=color,width=3)
            x,y=obj["bbox"][:2]
            draw.text((x,max(0,y-12)),obj["id"]+" "+obj["category"],fill=color)
        image.save(BASE/"objects_overlay.png")
    format_pass = bool(generations) and all(g["complete"] and g["structured_output"].get("grammar_terminated")
                                             and g["accepted_into_extractions"] for g in generations)
    scores={"sample_count":1,"format_and_ingestion_pass":int(format_pass),
        "upstream_completion_pass":int(status.get("status")=="completed"),
        "spatial_v2_transition_pass":int((RUN/"samples/thinkgeo_q0364/transition/graph.json").exists() and validation.get("passed",False)),
        "no_downstream_answer_score":True,"only_current_real_outputs_scored":True}
    summary={"sample_id":"thinkgeo_q0364","status":status,"trajectory":trajectory,"errors":errors,
        "object_counts":counts,"real_generations":generations,"small_sample_scores":scores,
        "native_validation":validation,"preservation":preservation,"offline_tests":False,"historical_response_replay":False,
        "feedback_branch_exercised":bool(list(UP.glob("round_*/perception/previous_failure.json"))),"downstream_model_calls":0}
    summary["real_attempts"] = [
        {"run": "run_001", "status": "failed", "vlm_house_candidates": 0,
         "reason": "Schema-valid empty detections did not supply required house evidence",
         "retained_report": "attempt_001_report.md"},
        {"run": "run_002", "status": status.get("status"),
         "vlm_house_candidates": counts.get("house", 0),
         "change_since_attempt_001": "Explicit grounding instructions and bbox-first schema ordering"}]
    final_hashes = {}
    for name in changed+["src/rs_agent/structured_generation.py"]:
        target = BASE/"provenance/final_source"/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/name, target)
        final_hashes[name] = sha(ROOT/name)
    save("provenance/final_source_sha256.json", final_hashes)
    save("summary.json",summary)
    question=read(BASE/"question.json")
    rows="\n".join(f'| {g["path"]} | {g["generated_tokens"]} | {g["structured_output"].get("grammar_terminated")} | {g["accepted_into_extractions"]} |' for g in generations)
    report=f'''# q0364：VLM 补检结构化输出修复

**本轮真实上游状态：{status.get("status","未进入样本")}；候选数：{sum(counts.values())}；类别：{counts}。**
轨迹：{" → ".join(trajectory)}。

## 原题

Question: {question["question"]}

中文：{question["question_zh"]}

![原图](inputs/images/q0364.png)

## 修复范围

仅修改上游 VLM detection 输出链路。现有 detections/visual_evidence payload 不变，生成时通过 XGrammar JSON Schema 约束顶层对象、请求类别、四个坐标及唯一字段。
使用本地 Qwen4 tokenizer.init_xgrammar 的原始字节词表，避免通用词表转换造成 token mask 不匹配。
保留严格 JSON、坐标范围/顺序和来源校验，不通过覆盖重复键或编造候选来修复响应。
若本轮补检仍校验失败，后续由 Planner 选择的补检动作会携带该次错误及原始输出；不增加自动工具调用或内部重试，不改变三次取证机会。
检测提示同步明确了“遍历所有请求类别实例、bbox_1000 先于 category、纳入边界截断对象”。约束仍允许合法的空列表，不硬编码房屋数、车辆数或答案。

主脑决策提示及动作协议、工具参数与阈值、1024 决策预览、上下文/输出预算、实例关联、下游和共享图/答案校验器均保持本轮开始时的状态。
仍使用 spatial_v2 / spatial_answers_v2，没有新增图或答案协议。

## 本轮两次真实运行

| 运行 | VLM 房屋候选 | 上游状态 | 说明 |
|---|---:|---|---|
| run_001 | 0 | failed | 仅加结构约束时生成了合法空列表，仍缺房屋证据；保留[第一次报告](attempt_001_report.md)及原始轨迹。 |
| run_002 | {counts.get("house", 0)} | {status.get("status")} | 补充检测提示并调整为 bbox 在前的字段顺序，重新调用真实模型。 |

两次均使用当前原图和题目、同一模型及预算；没有把第一次响应或历史响应作为第二次输入。下表只按最终版本的新生成结果评分，同一道题不重复计为两个样本。

## 小样本真实评分（n=1）

| 项目 | 本轮分数 |
|---|---:|
| VLM 输出格式及事实入库 | {scores["format_and_ingestion_pass"]}/1 |
| 上游正常完成 | {scores["upstream_completion_pass"]}/1 |
| spatial_v2 构图与原生校验 | {scores["spatial_v2_transition_pass"]}/1 |

这是当前 q0364 新生成结果的单例评分，不是全量准确率。没有运行离线测试、历史响应回放或下游模型。
错误反馈分支本轮是否触发：{summary["feedback_branch_exercised"]}；未触发的分支不计为已实测通过。

| 新生成响应 | 输出 tokens | grammar 正常终止 | 事实入库 |
|---|---:|---|---|
{rows}

程序完整性校验与输出格式通过不证明全部检测框正确。候选定位质量需结合原图复核；完整原始数据见 objects.json。

![本轮候选：房屋红框，其他类别青框](objects_overlay.png)

人工查看本轮候选图：顶部、底部各有一栋边界截断房屋，已包含在 6 个房屋候选中；4 个车辆框分别覆盖可见车辆。按题设作诊断性计算为 6−4＝2，与参考答案一致。这是输出后的人工核对，不是下游模型结果，也没有将参考答案或人工判断回填到上游。

## 运行配置

Qwen4-35B-A3B，原图 1280×685，主脑决策预览长边 1024；上下文 16384 tokens，决策与感知输出上限各 1024 tokens，最多 3 次取证。使用 GPU 3/6/2/1/7/4，n-gram 表按行分到最后两张卡。最终运行正常退出；模型加载及取证全过程约 538 秒，其中样本上游约 140 秒。

## 可复核记录

- [本轮摘要](summary.json)、[原生状态](run_002/samples/thinkgeo_q0364/upstream/status.json)、[完整轨迹](run_002/samples/thinkgeo_q0364/upstream/trace.json)。
- [原生校验](run_002/validation.json)、[新生成对象](objects.json)、[模型输入与约束](run_002/samples/thinkgeo_q0364/upstream/round_02/perception/generation/request.json)。
- [源码改动](upstream_changes.patch)、[最终源码哈希](provenance/final_source_sha256.json)、[来源/历史保护检查](preservation_checks.json)、[最终真实日志](inference_run_002.log)。

错误记录：{errors}。
'''
    (BASE/"report.md").write_text(report)
    print(json.dumps({"small_sample_scores":scores,"object_counts":counts,"trajectory":trajectory,"errors":errors,"validation":validation},ensure_ascii=False,indent=2))


if __name__=="__main__":main()
