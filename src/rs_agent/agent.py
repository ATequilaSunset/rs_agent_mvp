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
from .lae_dino import HBB_PLANNER_CONTRACT, hbb_parameters, hbb_vocabulary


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
    "river_corridor": ["河道区域", "河道范围", "河道"],
}


def run_extraction_sample(sample, planner, registry, output_dir, **kwargs):
    """New object-only upstream entry; graph construction belongs to the caller."""
    from .upstream import run_upstream
    return run_upstream(sample, planner, registry, output_dir, **kwargs)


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
        from .spatial_graph import spatial_nodes, spatial_observations, build_spatial_graph, make_spatial_record
        selected = spatial_observations(observations)
        threshold = config.get("fusion_iou_threshold", 0.5)
        nodes = spatial_nodes(selected, threshold)
        graph = build_spatial_graph(nodes, policy=config.get("spatial_policy"),
                                    measurement_sources=[o["tool"] for o in selected],
                                    image_size=sample["image_size"], iou_threshold=threshold)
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
                          "纯位置、中心方位、距离或计数题可仅调用 HBB，图生产器保留各已调用工具最新成功观测的全部对象，不按 scope 裁剪。"
                          "需要面积或掩码拓扑关系时先调用 HBB，再调用 Segment；执行器将同图最新 HBB 中所请求类别的全部框与类别文本一起送入 SAM3。"
                          "同时需要长轴和面积/掩码时，调用 HBB、Segment 和 OBB；同类别实例按 IoU 一对一关联，保留各自测量和未匹配对象。"
                          "Python 从原图分辨率实例掩码计算面积、面积比较、交集、IoU 和像素集合拓扑关系；没有掩码不能用框替代。"
                          f"本轮最多调用 {config.get('max_tool_calls', 5)} 次工具；HBB 和 Segment 各计一次，取得所需测量后 finish，缺失证据交给下游报告。")
    expected_categories = question_categories(sample["question"])
    supported_all = set().union(*(set(c["supported_categories"]) for c in capabilities.values()))
    if capabilities.get("hbb_detect", {}).get("open_vocabulary"):
        supported_all.update(expected_categories)
    required_supported = set(expected_categories) & supported_all
    planner_capability_keys = ("supported_categories", "task", "backend", "vocabulary_mode", "vocabulary_version",
                               "parameters", "fixed_parameters", "allowed_arguments", "parameter_constraints", "resize_policy", "coverage_note",
                               "requires_tools", "required_arguments", "box_prompt_binding", "open_vocabulary")
    compact_capabilities = {name: {key: cap[key] for key in planner_capability_keys if key in cap}
                            for name, cap in capabilities.items()}
    initial = {**sample, "question_categories_from_text": expected_categories}
    messages = [
        {"role": "system", "content": system_prompt + "\n实际工具能力：\n" + json.dumps(compact_capabilities, ensure_ascii=False)},
        {"role": "user", "content": json.dumps(initial, ensure_ascii=False)},
    ]
    trace = {"sample_id": sample_id, "input": sample, "rounds": [], "observations": [],
             "finished": False, "execution_status": "failed", "limitations": [],
             "hbb_planner_contract": HBB_PLANNER_CONTRACT}
    observations = []
    hbb_observation = hbb_reference = None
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
                        covered = set()
                        for observation in latest_observations(observations):
                            if observation["tool"] == "hbb_detect":
                                covered.update(hbb_vocabulary(observation["parameters"]["categories"])["category_mapping"].values())
                            elif observation.get("backend") == "sam3":
                                covered.update(observation["parameters"]["categories"])
                            else:
                                covered.update(capabilities[observation["tool"]]["supported_categories"])
                        # Coverage here means a detection category can be observed, not that
                        # it has every required measurement. HBB-only references can coexist
                        # with segmented targets; downstream checks actual attributes.
                        if config.get("graph_mode") == "spatial_v2":
                            segmented = [o for o in observations if o.get("backend") == "sam3"]
                            requested = set(segmented[-1]["parameters"]["categories"]) if segmented else set()
                            expected_segmentable = required_supported & set(
                                capabilities.get("segment_objects", {}).get("supported_categories", []))
                            if segmented and expected_segmentable and not (requested & expected_segmentable):
                                raise ValueError("Supported question categories not yet covered by the requested SAM3 categories")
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
                    resolved_arguments = arguments
                    if action["name"] == "hbb_detect":
                        hbb_observation = hbb_reference = None
                        resolved_arguments = hbb_parameters(arguments)
                    if action["name"] == "segment_objects":
                        from .sam3_backend import (SAM3_PLANNER_CONTRACT, latest_hbb_observation,
                                                   resolve_planner_sam3_arguments)
                        guidance = [hbb_observation] if hbb_observation is not None else []
                        latest_hbb_observation(guidance)
                        if (capabilities[action["name"]].get("backend") == "sam3"
                                or config.get("segmentation", {}).get("backend") == "sam3"
                                or "categories" in arguments):
                            trace["sam3_planner_contract"] = SAM3_PLANNER_CONTRACT
                            if "box_prompts" in arguments:
                                round_record["ignored_planner_arguments"] = ["box_prompts"]
                            resolved_arguments = resolve_planner_sam3_arguments(arguments, guidance)
                        round_record["hbb_observation_file"] = hbb_reference
                    round_record["resolved_arguments"] = resolved_arguments
                    signature = (action["name"], json.dumps(resolved_arguments, sort_keys=True))
                    if repeats[signature] >= 2:
                        raise ValueError("Identical tool call already executed twice; use current observations")
                    repeats[signature] += 1
                    relative = Path("observations") / sample_id / f"round_{round_index + 1:02d}"
                    with time_limit(config.get("tool_timeout_seconds", 120)):
                        observation = registry.call(action["name"], sample["image"], resolved_arguments, run_dir / relative)
                    if observation.get("status") != "ok":
                        raise RuntimeError(f"Tool did not return successful observation: {observation}")
                    observation_file = relative / "observation.json"
                    save_json(run_dir / observation_file, observation)
                    round_record["tool_observation_file"] = str(observation_file)
                    trace["observations"].append(str(observation_file))
                    observations.append(observation)
                    called.append(action["name"])
                    if action["name"] == "hbb_detect":
                        hbb_observation, hbb_reference = observation, str(observation_file)
                    messages.append({"role": "user", "content": "真实OBSERVATION（完整观测另存文件）：\n" + json.dumps(observation_summary(observation), ensure_ascii=False)})
                except (ValueError, RuntimeError, TimeoutError) as exc:
                    round_record["error"] = f"{type(exc).__name__}: {exc}"
                    if config.get("stop_on_error", False):
                        raise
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
        from .spatial_graph import spatial_observations
        selected = spatial_observations(observations)
        if len(selected) > 1:
            trace["limitations"].append("cross_tool_association_is_iou_estimate")
        if not selected:
            trace["limitations"].append("spatial_measurement_missing")
    trace["selected_categories"] = scope
    trace["elapsed_seconds"] = round(time.monotonic() - started, 3)
    save_json(run_dir / "traces" / f"{sample_id}.json", trace)
    status = {"sample_id": sample_id, "execution_status": trace["execution_status"],
              "finished": trace["finished"], "n_nodes": len(nodes), "n_edges": len(edges),
              "tool_calls": called, "elapsed_seconds": trace["elapsed_seconds"],
              "limitations": trace["limitations"], "error": trace.get("error")}
    return record, status, {"sample_id": sample_id, "nodes": nodes}
