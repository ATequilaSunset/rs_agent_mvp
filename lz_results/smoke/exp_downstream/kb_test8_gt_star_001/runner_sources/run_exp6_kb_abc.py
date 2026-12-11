"""One paired A/B/C thinking experiment on the unchanged edited exp6 graph."""
import argparse
import copy
from datetime import datetime, timezone
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rs_agent.trace import save_json, sha256
from rs_agent.graph_qa import parse_target_ids
from rs_agent.evaluation import evaluate_predictions

EXP = ROOT / "results/exp_downstream/exp6"
BASE = EXP / "rerun_top9_removed"
KB = ROOT / "knowledge_base/rs_graph_qa/v0.1.0"
OUT = EXP / "kb_abc_experiment"
CASES = [("A_baseline", "A: original input"), ("B_workflow", "B: fixed workflow"), ("C_retrieved_kb", "C: retrieved frozen rules")]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def kb_hashes():
    return {str(p.relative_to(KB)): sha256(p) for p in sorted(KB.rglob("*")) if p.is_file()}


def protected_files():
    paths = [p for p in EXP.rglob("*") if p.is_file() and OUT not in p.parents]
    paths.append(ROOT / "output/runs/dior39_001/graph.jsonl")
    paths += [ROOT / rel for rel in ["src/rs_agent/evaluation.py", "src/rs_agent/graph_qa.py", "src/rs_agent/graph_io.py", "src/rs_agent/geometry.py"]]
    return {str(p): sha256(p) for p in paths}


def prepare():
    from transformers import AutoTokenizer
    if OUT.exists() and any(OUT.iterdir()):
        raise FileExistsError("Experiment directory is not empty; use its saved plan or --render-only")
    OUT.mkdir(parents=True, exist_ok=True)
    check = subprocess.run([sys.executable, str(KB / "validate.py")], capture_output=True, text=True, check=True)
    validation = json.loads(check.stdout)
    assert validation["passed"] and validation["frozen_integrity"]["verified"]
    save_json(OUT / "kb_preflight_validation.json", validation)
    hashes = kb_hashes()
    save_json(OUT / "kb_original_hashes.json", hashes)
    shutil.copytree(KB, OUT / "kb_snapshot")
    original_request = read(BASE / "request.json")
    record = read(BASE / "input_record.json")
    assert record == read(EXP / "graph.jsonl")
    assert record["messages"] == original_request["messages"]
    payload = json.loads(record["messages"][1]["content"])
    assert len(payload["TEXT"]["E"]) == 7 and len(payload["TEXT"]["V"]) == 152
    graph_bytes = (BASE / "graph.jsonl").read_bytes()
    (OUT / "graph.jsonl").write_bytes(graph_bytes)
    save_json(OUT / "input_record.json", record)
    spec = importlib.util.spec_from_file_location("exp6_frozen_kb_retrieval", KB / "retrieve.py")
    retriever = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(retriever)
    retrieval = retriever.retrieve(payload["query"], payload["TEXT"])
    save_json(OUT / "retrieval.json", retrieval)
    save_json(OUT / "knowledge_context.json", retrieval["knowledge_context"])
    knowledge = compact(retrieval["knowledge_context"])
    workflow_lines = [line[2:] for line in (KB / "experiment_plan.md").read_text(encoding="utf-8").splitlines() if line.startswith("> ")]
    assert len(workflow_lines) == 1
    workflow = workflow_lines[0]
    (OUT / "fixed_workflow.txt").write_text(workflow + "\n", encoding="utf-8")
    (OUT / "knowledge_context.txt").write_text(knowledge, encoding="utf-8")
    header = "\n\n通用辅助规则：以下内容只解释如何使用当前图中的证据，不包含本题场景事实，不覆盖上方原始协议。\n"
    suffixes = {
        "A_baseline": "",
        "B_workflow": header + "<fixed_workflow>\n" + workflow + "\n</fixed_workflow>",
        "C_retrieved_kb": header + '<retrieved_task_rules kb_version="v0.1.0">\n' + knowledge + "\n</retrieved_task_rules>",
    }
    settings = {k: v for k, v in original_request.items() if k != "messages"}
    assert settings["extra_body"]["chat_template_kwargs"]["enable_thinking"] is True
    tokenizer = AutoTokenizer.from_pretrained("/data/lz/models/Qwen3-32B", local_files_only=True)
    base_tokens = len(tokenizer.apply_chat_template(record["messages"], tokenize=True, add_generation_prompt=True, enable_thinking=True))
    infos = []
    for name, label in CASES:
        case = OUT / name
        messages = copy.deepcopy(record["messages"])
        messages[0]["content"] += suffixes[name]
        request = {**copy.deepcopy(settings), "messages": messages}
        assert messages[1] == record["messages"][1]
        assert messages[0]["content"].startswith(record["messages"][0]["content"])
        assert all(node["id"] not in suffixes[name] for node in payload["TEXT"]["E"])
        if name == "A_baseline":
            assert request == original_request
        tokens = len(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, enable_thinking=True))
        suffix_tokens = len(tokenizer.encode(suffixes[name], add_special_tokens=False)) if suffixes[name] else 0
        save_json(case / "request.json", request)
        (case / "injected_system_suffix.txt").write_text(suffixes[name], encoding="utf-8")
        info = {"name": name, "label": label, "input_tokens": tokens, "baseline_input_tokens": base_tokens,
            "additional_prompt_tokens": tokens-base_tokens, "suffix_tokens_standalone": suffix_tokens,
            "fits_context": tokens+settings["max_tokens"] <= 40960,
            "user_message_byte_identical": True, "query_and_TEXT_order_unchanged": True,
            "only_system_suffix_changed": True, "generation_settings_unchanged": True,
            "request_sha256": sha256(case / "request.json"),
            "system_suffix_sha256": sha256(case / "injected_system_suffix.txt")}
        save_json(case / "input_integrity.json", info)
        infos.append(info)
    plan = {"sample_id": record["id"], "query": payload["query"], "created_at_utc": now(),
        "input_graph_source": str(BASE / "graph.jsonl"), "input_graph_sha256": sha256(OUT / "graph.jsonl"),
        "nodes": len(payload["TEXT"]["E"]), "edges": len(payload["TEXT"]["V"]),
        "node_order": [n["id"] for n in payload["TEXT"]["E"]],
        "kb_version": read(KB / "manifest.json")["kb_version"], "kb_entries_sha256": retrieval["entries_sha256"],
        "kb_manifest_sha256": sha256(KB / "manifest.json"), "kb_rule_ids_in_order": retrieval["matched_ids"],
        "kb_rule_count": len(retrieval["matched_ids"]), "rule_serialization": "compact UTF-8 JSON of knowledge_context; unchanged list order",
        "generation": settings, "model_path": "/data/lz/models/Qwen3-32B", "base_url": "http://127.0.0.1:18000/v1",
        "service_settings": {"max_model_len": 40960, "dtype": "bfloat16", "tensor_parallel_size": 2, "reasoning_parser": "deepseek_r1"},
        "cases": infos, "automatic_retries": 0, "samples_per_condition": 1, "seed": settings["seed"],
        "primary_parser": "strict rs_agent.graph_qa.parse_target_ids on raw final content",
        "secondary_parser": "uniformly remove a sole outer Markdown code fence; no ID repair or answer changes",
        "primary_scoring": "existing evaluator, same category continuous IoU >= 0.5, unordered answer sets",
        "scope": "one previously seen exp6 sample, original seven-node ordering, development diagnostic only",
        "gold_policy": "all raw responses persisted before opening gold; no synthetic cases or correct IDs supplied to LLM",
        "source_schema_note": "Preserves prior experimental center fields exactly; no strict-standard schema migration",
        "script_sha256": sha256(__file__)}
    save_json(OUT / "plan.json", plan)
    save_json(OUT / "protected_files.json", protected_files())
    print(json.dumps({"prepared": True, "rules": plan["kb_rule_count"],
        "inputs": [{"name": c["name"], "tokens": c["input_tokens"], "fits_context": c["fits_context"]} for c in infos]}, ensure_ascii=False), flush=True)


def generate_all():
    from openai import OpenAI
    plan = read(OUT / "plan.json")
    assert all(not (OUT / name / "request_attempt.json").exists() for name, _ in CASES), "Existing request: refuse repeat sampling"
    assert kb_hashes() == read(OUT / "kb_original_hashes.json")
    client = OpenAI(base_url=plan["base_url"], api_key="EMPTY", timeout=1800, max_retries=0)
    deadline = time.monotonic()+600
    while True:
        try:
            models = client.models.list().model_dump(mode="json")
            model = next(m for m in models["data"] if m["id"] == plan["generation"]["model"])
            assert model["max_model_len"] >= 40960
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)
    launch = read(ROOT / "output/planner/launch.json")
    assert launch["reasoning_parser"] == "deepseek_r1" and launch["max_model_len"] == 40960
    save_json(OUT / "service_launch.json", launch)
    save_json(OUT / "service_models.json", models)
    for info in plan["cases"]:
        case = OUT / info["name"]
        request = read(case / "request.json")
        assert sha256(case / "request.json") == info["request_sha256"]
        assert {k: v for k, v in request.items() if k != "messages"} == plan["generation"]
        attempt = {"started_at_utc": now(), "status": "in_progress", "attempt": 1, "automatic_retries": 0}
        if not info["fits_context"]:
            attempt.update(status="context_error", error="Full input plus fixed output budget exceeds context; no truncation")
            save_json(case / "request_attempt.json", attempt)
            print(f"CONTEXT_ERROR {info['name']}", flush=True)
            continue
        save_json(case / "request_attempt.json", attempt)
        print(f"REQUEST {info['name']}: {info['input_tokens']} input tokens", flush=True)
        started = time.monotonic()
        try:
            response = client.chat.completions.create(**request).model_dump(mode="json")
            save_json(case / "response.json", response)
            generation = {"elapsed_seconds": round(time.monotonic()-started, 3), "completed_at_utc": now(),
                "response_id": response["id"], "usage": response.get("usage"), "finish_reason": response["choices"][0]["finish_reason"]}
            save_json(case / "generation.json", generation)
            message = response["choices"][0]["message"]
            (case / "llm_final_answer.txt").write_text(message.get("content") or "", encoding="utf-8")
            (case / "llm_thinking.txt").write_text(message.get("reasoning_content") or "", encoding="utf-8")
            attempt.update(status="completed", completed_at_utc=now(), response_id=response["id"])
            save_json(case / "request_attempt.json", attempt)
            print(f"DONE {info['name']}: {compact(message.get('content'))}", flush=True)
        except Exception as error:
            attempt.update(status="api_error", error=f"{type(error).__name__}: {error}", completed_at_utc=now())
            save_json(case / "request_attempt.json", attempt)
            print(f"API_ERROR {info['name']}: {error}", flush=True)


def parse(response, nodes):
    final = response["choices"][0]["message"].get("content") or ""
    strict = parse_target_ids(final, nodes)
    secondary = copy.deepcopy(strict)
    method = "raw final JSON"
    fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", final, re.DOTALL)
    if strict["status"] == "invalid_response" and fence:
        secondary = parse_target_ids(fence.group(1), nodes)
        method = "sole outer Markdown fence removed; no ID repairs"
    if response["choices"][0]["finish_reason"] != "stop":
        for result in (strict, secondary):
            result.update(status="invalid_response", extracted_objects=[], error="Incomplete model generation")
    return strict, secondary, method


def analyze():
    record = read(OUT / "input_record.json")
    plan = read(OUT / "plan.json")
    graph = json.loads(record["messages"][1]["content"])["TEXT"]
    for name, _ in CASES:
        assert read(OUT / name / "request_attempt.json")["status"] != "in_progress"
    # Ground truth and expected graph targets are consulted only after all
    # model requests have finished. No scoring data enters any request.
    with (ROOT / "dataset/DIOR_650/ground_truth.jsonl").open() as f:
        gold = next(row for row in map(json.loads, f) if row["sample_id"] == record["id"])
    save_json(OUT / "gold_record.json", gold)
    assert "左下方" in plan["query"] and "最近的三艘船" in plan["query"]
    refs = [n for n in graph["E"] if n["category"] == "车"]
    assert len(refs) == 1
    ref = refs[0]
    eligible = []
    for node in graph["E"]:
        if node["category"] != "船":
            continue
        x1,y1,x2,y2 = node["bbox"]
        cx,cy = (x1+x2)/2,(y1+y2)/2
        a,b,c,d = ref["bbox"]
        if cx < a and cy > d:
            distance = math.hypot(max(a-cx,0,cx-c),max(b-cy,0,cy-d))
            direct = next(e[3] for e in graph["V"] if e[:3] == [node["id"],"dist_box_px",ref["id"]])
            assert abs(direct-distance) < 1e-6
            eligible.append({"id":node["id"],"dist_box_px":direct})
    eligible.sort(key=lambda n:n["dist_box_px"])
    assert len(eligible) > 3 and eligible[2]["dist_box_px"] != eligible[3]["dist_box_px"]
    expected = [n["id"] for n in eligible[:3]]
    rule = {"sample_id":record["id"],**parse_target_ids(compact({"target_ids":expected}),graph["E"])}
    rule_comparison, _ = evaluate_predictions([record],[rule],[gold],iou_threshold=.5)
    assert rule_comparison[0]["answer_set_correct"]
    save_json(OUT / "graph_rule_audit.json", {"scope":"post-generation only", "reference":ref,
        "eligible_candidates_nearest_first":eligible,"expected_target_ids":expected,"rule_matches_gold":True})
    results = []
    for info in plan["cases"]:
        case = OUT / info["name"]
        attempt = read(case / "request_attempt.json")
        if attempt["status"] == "completed":
            response = read(case / "response.json")
            strict, secondary, method = parse(response, graph["E"])
            message = response["choices"][0]["message"]
            reasoning = message.get("reasoning_content") or ""
            generation = read(case / "generation.json")
            assert generation["usage"]["prompt_tokens"] == info["input_tokens"]
            finish = response["choices"][0]["finish_reason"]
        else:
            status = attempt["status"]
            strict = {"status":status,"target_ids":None,"extracted_objects":[],"error":attempt.get("error")}
            secondary = copy.deepcopy(strict)
            method, reasoning, finish = "no completed response", "", None
            generation = {"elapsed_seconds":None,"usage":{"completion_tokens":None},"finish_reason":None}
        strict_prediction = {"sample_id":record["id"],**strict}
        secondary_prediction = {"sample_id":record["id"],**secondary}
        save_json(case / "prediction_strict.json",strict_prediction)
        save_json(case / "prediction_fence_normalized.json",secondary_prediction)
        primary_comp, primary_metrics = evaluate_predictions([record],[strict_prediction],[gold],iou_threshold=.5)
        secondary_comp, secondary_metrics = evaluate_predictions([record],[secondary_prediction],[gold],iou_threshold=.5)
        selected = set(secondary["target_ids"] or [])
        eligible_ids = {n["id"] for n in eligible}
        p,s = primary_comp[0],secondary_comp[0]
        result = {"name":info["name"],"label":info["label"],"target_ids":secondary["target_ids"],
            "strict_status":strict["status"],"secondary_status":secondary["status"],"secondary_parse_method":method,
            "strict_tp":p["tp"],"strict_fp":p["fp"],"strict_fn":p["fn"],"strict_f1":p["f1"],"strict_answer_set_correct":p["answer_set_correct"],
            "semantic_tp":s["tp"],"semantic_fp":s["fp"],"semantic_fn":s["fn"],"semantic_f1":s["f1"],"semantic_answer_set_correct":s["answer_set_correct"],
            "graph_answer_set_correct":secondary["status"]=="valid" and selected==set(expected),
            "spatially_ineligible_selected_ids":sorted(selected-eligible_ids),
            "missing_expected_ids":sorted(set(expected)-selected),"o016_selected":"o016" in selected,
            "input_tokens":info["input_tokens"],"additional_prompt_tokens":info["additional_prompt_tokens"],
            "generation":generation,"reasoning_present":bool(reasoning.strip()),"reasoning_characters":len(reasoning),"finish_reason":finish}
        save_json(case / "summary.json",{**result,"primary_comparison":p,"primary_metrics":primary_metrics,
            "secondary_comparison":s,"secondary_metrics":secondary_metrics})
        results.append(result)
    old_response = read(BASE / "response.json")
    a_response = read(OUT / "A_baseline/response.json") if (OUT / "A_baseline/response.json").exists() else None
    summary = {"query":plan["query"],"sample_id":record["id"],"expected_target_ids":expected,
        "kb_version":plan["kb_version"],"kb_rule_count":plan["kb_rule_count"],"kb_rule_ids":plan["kb_rule_ids_in_order"],
        "results":results,"baseline_raw_message_matches_historical":bool(a_response and a_response["choices"][0]["message"]==old_response["choices"][0]["message"]),
        "samples_per_condition":1,"seed":plan["seed"],"primary_parser":"strict raw final JSON",
        "secondary_parser":"sole Markdown fence normalization for target-selection analysis only",
        "interpretation":"One previously seen sample and one seed; prompt details and length change together; no general or retrieval-only effectiveness claim"}
    save_json(OUT / "summary.json",summary)
    assert kb_hashes() == read(OUT / "kb_original_hashes.json")
    checks = {path:sha256(path)==value for path,value in read(OUT / "protected_files.json").items()}
    assert all(checks.values())
    save_json(OUT / "validation.json",{"passed":True,"protected_file_hashes_unchanged":checks,
        "frozen_kb_hashes_unchanged":True,"all_original_user_messages_unchanged":True,
        "primary_and_secondary_parsers_uniform_across_conditions":True,"generation_parameters_equal":True,
        "gold_not_supplied_to_model":True,"rule_pack_contains_no_current_scene_node_ids":True})
    return summary, graph, gold


def visualize(summary, graph, gold):
    os.environ.setdefault("MPLCONFIGDIR",str(ROOT / ".cache/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.lines import Line2D
    from PIL import Image
    image = Image.open(ROOT / "dataset/DIOR_650/images/multiple_objects_multiple_classes/23416.jpg").convert("RGB")
    ref = next(n for n in graph["E"] if n["category"] == "车")
    fig, axes = plt.subplots(2,2,figsize=(14,10),dpi=170)

    def box(ax,bbox,color,label=None,width=1.5,style="-"):
        x1,y1,x2,y2=bbox
        ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=width,linestyle=style))
        if label:
            ax.text(x1,y1-5,label,color="white",fontsize=9,bbox={"facecolor":color,"edgecolor":"none","pad":1})

    for index, ax in enumerate(axes.flat):
        ax.imshow(image)
        ax.set(xlim=(0,800),ylim=(750,300),xlabel="x (px)",ylabel="y (px)")
        ax.axhline(ref["bbox"][3],color="#f59e0b",linestyle=":",linewidth=.9)
        for node in graph["E"]:
            box(ax,node["bbox"],"#0891b2" if index==0 else "#94a3b8",node["id"] if index==0 else None,width=1)
        box(ax,ref["bbox"],"#f59e0b",ref["id"]+" (ref)",width=2.5)
        if index==0:
            ax.set_title("Unchanged query + TEXT\n7 nodes, 152 edges; original E/V ordering",fontsize=12)
        else:
            result=summary["results"][index-1]
            for target in gold["answer"]["objects"]:
                box(ax,target["bbox"],"#16a34a",width=3,style="--")
            selected=set(result["target_ids"] or [])
            for node in graph["E"]:
                if node["id"] in selected:
                    box(ax,node["bbox"],"#2563eb",node["id"],width=2)
            ids=", ".join(result["target_ids"] or []) or "null / no targets"
            ax.set_title(f"{result['label']} | selection TP={result['semantic_tp']}/3\n{ids} | strict JSON: {result['strict_status']}",fontsize=11)
    fig.suptitle("exp6 | Qwen3-32B thinking | Frozen KB v0.1.0 A/B/C comparison",fontsize=15)
    fig.legend(handles=[Line2D([0],[0],color="#2563eb",label="Selected IDs (uniform fence normalization)"),
        Line2D([0],[0],color="#16a34a",linestyle="--",label="Gold boxes"),
        Line2D([0],[0],color="#f59e0b",label="Reference vehicle")],loc="lower center",ncol=3,frameon=False,bbox_to_anchor=(.5,.025))
    fig.text(.5,.008,"Image unchanged; text-only model. Selection hits and strict-format scoring are reported separately.",ha="center",fontsize=9)
    fig.subplots_adjust(left=.05,right=.98,top=.88,bottom=.10,wspace=.18,hspace=.35)
    for ext in ("png","svg"):
        fig.savefig(OUT / ("kb_abc_comparison."+ext),facecolor="white",dpi=170)
    plt.close(fig)
    expected=set(summary["expected_target_ids"])
    ships=[n["id"] for n in graph["E"] if n["category"]=="船"]
    values=[]
    for r in summary["results"]:
        selected=set(r["target_ids"] or [])
        values.append([1 if x in selected and x in expected else 2 if x in selected else 3 if x in expected else 0 for x in ships])
    from matplotlib.colors import ListedColormap
    fig,ax=plt.subplots(figsize=(10,3.5),dpi=180)
    ax.imshow(values,cmap=ListedColormap(["#e2e8f0","#86efac","#fca5a5","#fdba74"]),vmin=0,vmax=3,aspect="auto")
    ax.set_xticks(range(len(ships)),ships)
    ax.set_yticks(range(3),[r["label"] for r in summary["results"]])
    for row in range(3):
        for col in range(len(ships)):
            ax.text(col,row,["--","TP","FP","FN"][values[row][col]],ha="center",va="center",fontsize=12)
    ax.set_title("A/B/C target selection (uniform outer-fence normalization)")
    fig.tight_layout()
    for ext in ("png","svg"):
        fig.savefig(OUT / ("selection_matrix."+ext),facecolor="white",dpi=180)
    plt.close(fig)


def report(summary):
    plan=read(OUT / "plan.json")
    labels={"A_baseline":"A 原输入","B_workflow":"B 固定简短流程","C_retrieved_kb":"C 冻结知识库检索"}
    lines=["# exp6：接入冻结知识库的 A/B/C 对照", "",
        "本次实际运行三组 Qwen3-32B thinking，请求均保留同一原顺序 query/TEXT：7 个节点、152 条边。",
        "A 原始 system；B 在其后追加已冻结方案中的固定流程；C 在其后追加冻结检索器产生的 knowledge_context。", "",
        f"问题：{summary['query']}",f"图规则及 gold 的正确集合：`{summary['expected_target_ids']}`。", "",
        f"知识库版本：{summary['kb_version']}；命中 {summary['kb_rule_count']} 条，顺序见 retrieval.json。",
        "注入内容不含场景 ID、案例、正确答案、检索审计字段或来源快照。原知识库文件未修改，并保留完整快照。", "",
        "## 实际结果", "", "| 条件 | 模型目标 ID | 严格解析 | 严格 TP/3 | 去单层围栏后 TP/3 | 输入/输出 tokens | 耗时 |", "|---|---|---|---:|---:|---|---|",
    ]
    for r in summary['results']:
        lines.append(f"| {labels[r['name']]} | `{r['target_ids']}` | {r['strict_status']} | {r['strict_tp']}/3 | {r['semantic_tp']}/3 | {r['input_tokens']}/{r['generation']['usage']['completion_tokens']} | {r['generation']['elapsed_seconds']}s |")
    lines += ["", "主评分沿用严格 parse_target_ids：Markdown 围栏也会导致 invalid_response。辅助分析仅统一去除唯一外层围栏，不修改任何 ID；用于区分格式遵循与目标选择。两套原始评分分别保存在各组 summary.json 中。",
        f"A 与历史原顺序运行的完整 message 一致：{summary['baseline_raw_message_matches_historical']}。", "",
        "## 方法与控制", "",
        "Qwen3-32B BF16、TP=2、max_model_len=40960、deepseek_r1，enable_thinking=true。",
        "temperature=0.6、top_p=0.95、top_k=20、min_p=0、seed=42、max_tokens=11487；无 response_format 干预。",
        "每组采样一次，自动重试为 0，不按正确性重采样。全部请求完成并保存后才读取 gold，模型不接收 gold。",
        "三组的 user 消息逐字一致，E/V 次序、中心字段和坐标不变。输入保留既有实验的 center 扩展，没有将其迁移为标准三字段 schema。",
        "输入加固定输出预算超过上下文时记录 context_error，不裁剪 TEXT 或知识条目。", "",
        "## 结果解释的范围", "",
        "这是已见单题、单 seed 的开发性对照，不代表整体准确率或稳定成功率。C 同时增加规则细节和上下文长度，不能把变化全部归因于检索。",
        "格式合法性与选目标的改善分开解释；较长思考内容不自动等于推理正确。知识库未改变任何上游事实。", "",
        "## 产物", "",
        "- [框可视化](kb_abc_comparison.png) / [SVG](kb_abc_comparison.svg)",
        "- [选择矩阵](selection_matrix.png)","- [汇总](summary.json)","- [实际检索及命中原因](retrieval.json)",
        "- [实际注入的知识区块](knowledge_context.txt)","- [预先保存的计划与参数](plan.json)",
        "- [A 思考内容](A_baseline/llm_thinking.txt)","- [B 思考内容](B_workflow/llm_thinking.txt)",
        "- [C 思考内容](C_retrieved_kb/llm_thinking.txt)", "",
        "每组目录还保存 request.json、response.json、最终答案、严格/辅助预测、完整评分和输入校验。",
        "执行入口：`python scripts/run_exp6_kb_abc.py`；已有请求时拒绝重复采样。",
        "重绘：`python scripts/run_exp6_kb_abc.py --render-only`。", ""]
    (OUT / "README.md").write_text("\n".join(lines),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare-only",action="store_true")
    parser.add_argument("--render-only",action="store_true")
    args=parser.parse_args()
    if not args.render_only:
        if not (OUT / "plan.json").exists():
            prepare()
        if args.prepare_only:
            return
        generate_all()
    summary,graph,gold=analyze()
    visualize(summary,graph,gold)
    report(summary)
    print(json.dumps({"output":str(OUT),"results":[{"condition":r['name'],"target_ids":r['target_ids'],
        "strict_status":r['strict_status'],"strict_tp":r['strict_tp'],"selection_tp":r['semantic_tp']} for r in summary['results']]},ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    main()
