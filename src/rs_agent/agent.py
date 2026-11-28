"""Bounded planner/tool loop and evidence-grounded graph construction."""
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import signal
import time

from .geometry import build_edges, fuse_observations
from .graph_io import make_record, validate_record
from .trace import save_json


# Text-only extraction controls conservative scope validation, never object facts.
QUESTION_TERMS = {
    "airplane": ["飞机"], "airport": ["机场"], "baseballfield": ["棒球场"],
    "basketballcourt": ["篮球场"], "bridge": ["桥梁", "桥"], "chimney": ["烟囱"],
    "dam": ["水坝", "大坝"], "expressway-service-area": ["高速公路服务区", "服务区"],
    "expressway-toll-station": ["高速公路收费站", "收费站"],
    "golffield": ["高尔夫球场", "高尔夫"], "groundtrackfield": ["田径场"],
    "harbor": ["港口", "海港"], "overpass": ["立交桥"], "ship": ["船舶", "船只", "船"],
    "stadium": ["体育场"], "storagetank": ["储油罐", "储罐"],
    "tenniscourt": ["网球场"], "trainstation": ["火车站", "铁路车站"],
    "vehicle": ["车辆", "汽车", "车"], "windmill": ["风车", "风力发电机"],
    "helicopter": ["直升机"],
}


def question_categories(question):
    remaining = question
    found = set()
    terms = sorted(((term, category) for category, terms in QUESTION_TERMS.items() for term in terms),
                   key=lambda value: (-len(value[0]), value[0]))
    for term, category in terms:
        if term in remaining:
            found.add(category)
            remaining = remaining.replace(term, " ")
    return sorted(found)


@contextmanager
def time_limit(seconds):
    old_handler = signal.getsignal(signal.SIGALRM)
    old_timer = signal.getitimer(signal.ITIMER_REAL)
    started = time.monotonic()

    def expired(signum, frame):
        raise TimeoutError(f"Operation exceeded {seconds} seconds")

    signal.signal(signal.SIGALRM, expired)
    duration = min(seconds, old_timer[0]) if old_timer[0] > 0 else seconds
    signal.setitimer(signal.ITIMER_REAL, duration)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)
        if old_timer[0] > 0:
            signal.setitimer(signal.ITIMER_REAL, max(0.001, old_timer[0] - (time.monotonic() - started)), old_timer[1])


def observation_summary(observation):
    detections = observation.get("detections", [])
    visible = sorted(detections, key=lambda d: -d["confidence"])[:8]
    def summarize(d):
        item = {"source_id": d["source_id"], "category": d["category"],
                "bbox": [round(float(x), 2) for x in d["bbox"]],
                "confidence": round(float(d["confidence"]), 3)}
        for key in ("axis_orientation_deg", "axis_length_px", "minor_axis_length_px", "axis_orientation_ambiguous"):
            if key in d:
                item[key] = d[key]
        return item
    return {
        "tool": observation["tool"], "status": observation["status"],
        "category_counts": dict(Counter(d["category"] for d in detections)),
        "total_detections": len(detections), "omitted_detections": max(0, len(detections) - len(visible)),
        "detections": [summarize(d) for d in visible],
        "warnings": observation.get("warnings", []), "error": observation.get("error"),
    }


def latest_observations(observations):
    """A retry replaces a tool's measurements instead of duplicating objects."""
    latest = {}
    for observation in observations:
        latest[observation["tool"]] = observation
    return list(latest.values())


def export_observations(sample, observations, scope, config, system_template):
    """Choose a graph protocol, never choose a detection tool for the planner."""
    if config.get("graph_mode", "legacy") == "spatial_v2":
        from .spatial_graph import obb_nodes, build_spatial_graph, make_spatial_record
        nodes = obb_nodes(observations)
        graph = build_spatial_graph(nodes, policy=config.get("spatial_policy"))
        record = make_spatial_record(sample["sample_id"], sample["question"], graph, system_template)
        return record, nodes, graph["V"]
    nodes = fuse_observations(latest_observations(observations), iou_threshold=config.get("fusion_iou_threshold", 0.5))
    if scope:
        nodes = [node for node in nodes if node["category"] in scope]
    edges = build_edges(nodes)
    return make_record(sample["sample_id"], sample["question"], nodes, edges, system_template), nodes, edges


def run_sample(sample, planner, registry, capabilities, config, run_dir, system_template, system_prompt):
    run_dir = Path(run_dir)
    sample_id = sample["sample_id"]
    if config.get("graph_mode", "legacy") not in {"legacy", "spatial_v2"}:
        raise ValueError("Unknown graph_mode")
    if config.get("graph_mode") == "spatial_v2":
        system_prompt += ("\n当前为 spatial_v2 图配置：由你阅读问题并选择工具，执行器不代替你选工具。"
                          "图生产器保留全部 OBB 对象，不按 scope 裁剪，不混合 HBB 或分割测量。"
                          f"本轮最多调用 {config.get('max_tool_calls', 5)} 次工具；预算为一次时不补检，收到结果后 finish，缺失证据交给下游报告。")
    expected_categories = question_categories(sample["question"])
    supported_all = set().union(*(set(c["supported_categories"]) for c in capabilities.values()))
    required_supported = set(expected_categories) & supported_all
    planner_capability_keys = ("supported_categories", "task", "backend", "vocabulary_mode", "vocabulary_version",
                               "parameters", "allowed_arguments", "parameter_constraints", "resize_policy", "coverage_note")
    compact_capabilities = {name: {key: cap[key] for key in planner_capability_keys if key in cap}
                            for name, cap in capabilities.items()}
    initial = {**sample, "question_categories_from_text": expected_categories}
    messages = [
        {"role": "system", "content": system_prompt + "\n实际工具能力：\n" + json.dumps(compact_capabilities, ensure_ascii=False)},
        {"role": "user", "content": json.dumps(initial, ensure_ascii=False)},
    ]
    trace = {"sample_id": sample_id, "input": sample, "rounds": [], "observations": [],
             "finished": False, "execution_status": "failed", "limitations": []}
    observations = []
    called = []
    repeats = Counter()
    scope = expected_categories
    started = time.monotonic()
    try:
        with time_limit(config.get("sample_timeout_seconds", 600)):
            for round_index in range(config.get("max_rounds", 8)):
                try:
                    request, response, action, error = planner.next_action(messages)
                except Exception as exc:
                    if hasattr(exc, "request_payload"):
                        trace["rounds"].append({"round": round_index + 1, "planner_request": exc.request_payload,
                                                "planner_response": None, "action": None, "error": str(exc)})
                    raise
                round_record = {"round": round_index + 1, "planner_request": request,
                                "planner_response": response, "action": action}
                trace["rounds"].append(round_record)
                content = response["choices"][0]["message"].get("content") or ""
                messages.append({"role": "assistant", "content": content})
                try:
                    if error:
                        raise ValueError(error)
                    if action.get("action") == "finish":
                        if not observations:
                            raise ValueError("At least one successful real tool call is required before finish")
                        covered = set().union(*(set(capabilities[name]["supported_categories"]) for name in called))
                        missing = required_supported - covered
                        if missing:
                            raise ValueError(f"Supported question categories not yet covered by called tools: {sorted(missing)}")
                        scope_object = action.get("scope", {})
                        if not isinstance(scope_object, dict):
                            raise ValueError("scope must be a JSON object")
                        scope_value = scope_object.get("categories", [])
                        if not isinstance(scope_value, list) or any(not isinstance(x, str) for x in scope_value):
                            raise ValueError("scope.categories must be a list of category strings")
                        if expected_categories:
                            scope = sorted(set(scope_value) | set(expected_categories))
                            if not set(expected_categories).issubset(scope_value):
                                trace["limitations"].append("planner_scope_expanded_to_cover_question_categories")
                        else:
                            scope = []
                            trace["limitations"].append("question_scope_unresolved_all_observed_objects_retained")
                        trace["finished"] = True
                        break
                    if action.get("action") != "call_tool" or action.get("name") not in capabilities:
                        raise ValueError("Expected a known call_tool action or finish")
                    if sum(repeats.values()) >= config.get("max_tool_calls", 5):
                        raise ValueError("Tool call budget exhausted; finish using current observations")
                    arguments = action.get("arguments", {})
                    if not isinstance(arguments, dict):
                        raise ValueError("arguments must be a JSON object")
                    signature = (action["name"], json.dumps(arguments, sort_keys=True))
                    if repeats[signature] >= 2:
                        raise ValueError("Identical tool call already executed twice; use current observations")
                    repeats[signature] += 1
                    relative = Path("observations") / sample_id / f"round_{round_index + 1:02d}"
                    with time_limit(config.get("tool_timeout_seconds", 120)):
                        observation = registry.call(action["name"], sample["image"], arguments, run_dir / relative)
                    if observation.get("status") != "ok":
                        raise RuntimeError(f"Tool did not return successful observation: {observation}")
                    observation_file = relative / "observation.json"
                    save_json(run_dir / observation_file, observation)
                    round_record["tool_observation_file"] = str(observation_file)
                    trace["observations"].append(str(observation_file))
                    observations.append(observation)
                    called.append(action["name"])
                    messages.append({"role": "user", "content": "真实OBSERVATION（完整观测另存文件）：\n" + json.dumps(observation_summary(observation), ensure_ascii=False)})
                except (ValueError, RuntimeError, TimeoutError) as exc:
                    round_record["error"] = f"{type(exc).__name__}: {exc}"
                    messages.append({"role": "user", "content": "执行反馈：" + round_record["error"] + "。请修正下一动作，不编造观测。"})
                save_json(run_dir / "traces" / f"{sample_id}.json", trace)
            if not trace["finished"]:
                raise RuntimeError("Planner did not finish within the bounded loop")
            record, nodes, edges = export_observations(sample, observations, scope, config, system_template)
            validate_record(record, sample["image_size"]["width"], sample["image_size"]["height"], system_template)
            trace["execution_status"] = "completed"
    except Exception as exc:
        trace["error"] = f"{type(exc).__name__}: {exc}"
        try:
            record, nodes, edges = export_observations(sample, observations, scope, config, system_template)
        except (ValueError, KeyError, TypeError) as export_error:
            trace["graph_export_error"] = str(export_error)
            record, nodes, edges = export_observations(sample, [], scope, config, system_template)
    unsupported = sorted(set(expected_categories) - supported_all)
    if unsupported:
        trace["limitations"].append("unsupported_question_categories:" + ",".join(unsupported))
    if not nodes:
        trace["limitations"].append("no_question_relevant_detections")
    trace["limitations"].append("semantic_inside_and_directed_heading_unknown")
    if config.get("graph_mode") == "spatial_v2":
        trace["graph_mode"] = "spatial_v2"
        trace["limitations"].append("detection_coverage_unknown")
        if any(name != "obb_detect" for name in called):
            trace["limitations"].append("non_obb_observations_retained_in_trace_but_not_used_in_graph")
        if "obb_detect" not in called:
            trace["limitations"].append("obb_evidence_missing")
    trace["selected_categories"] = scope
    trace["elapsed_seconds"] = round(time.monotonic() - started, 3)
    save_json(run_dir / "traces" / f"{sample_id}.json", trace)
    status = {"sample_id": sample_id, "execution_status": trace["execution_status"],
              "finished": trace["finished"], "n_nodes": len(nodes), "n_edges": len(edges),
              "tool_calls": called, "elapsed_seconds": trace["elapsed_seconds"],
              "limitations": trace["limitations"], "error": trace.get("error")}
    return record, status, {"sample_id": sample_id, "nodes": nodes}
