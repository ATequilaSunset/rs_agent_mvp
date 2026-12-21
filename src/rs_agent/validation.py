"""Validate saved run contracts and observation provenance without reading GT."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .data import load_inputs
from .geometry import build_edges
from .graph_io import load_system_template, make_record, validate_record


_TOOLS = {"hbb_detect", "obb_detect", "segment_objects"}
_PRIORITY = {"hbb_detect": 0, "obb_detect": 1, "segment_objects": 2}


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _decode(text):
    return json.loads(text, object_pairs_hook=_unique_fields)


def _read_json(path, errors):
    try:
        return _decode(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        errors.append(f"{path.name}: {error}")
        return None


def _read_jsonl(path, errors):
    rows = []
    try:
        with path.open(encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                if not line.strip():
                    errors.append(f"{path.name}:{number}: blank record")
                    continue
                try:
                    row = _decode(line)
                    if not isinstance(row, dict):
                        raise ValueError("record must be an object")
                    rows.append(row)
                except ValueError as error:
                    errors.append(f"{path.name}:{number}: {error}")
    except (OSError, UnicodeError) as error:
        errors.append(f"{path.name}: {error}")
    return rows


def _index(rows, field, expected, name, errors):
    indexed = {}
    for row in rows:
        identifier = row.get(field)
        if not isinstance(identifier, str) or not identifier:
            errors.append(f"{name}: missing string {field}")
        elif identifier in indexed:
            errors.append(f"{name}: duplicate ID {identifier}")
        else:
            indexed[identifier] = row
    if len(rows) != len(expected):
        errors.append(f"{name}: expected {len(expected)} records, found {len(rows)}")
    missing, extra = set(expected) - set(indexed), set(indexed) - set(expected)
    if missing:
        errors.append(f"{name}: missing IDs {sorted(missing)}")
    if extra:
        errors.append(f"{name}: unexpected IDs {sorted(extra)}")
    return indexed


def _signature(tool, detection):
    return json.dumps({"tool": tool, "detection": detection}, ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"), allow_nan=False)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_detection(detection, size):
    if not isinstance(detection, dict):
        raise ValueError("detection must be an object")
    for key in ("source_id", "category"):
        if not isinstance(detection.get(key), str) or not detection[key]:
            raise ValueError(f"detection requires {key}")
    box = detection.get("bbox")
    if not isinstance(box, list) or len(box) != 4 or not all(_is_number(x) for x in box):
        raise ValueError("detection requires four finite bbox coordinates")
    if not (0 <= box[0] < box[2] <= size["width"] and 0 <= box[1] < box[3] <= size["height"]):
        raise ValueError("detection bbox is outside the input image or has no area")
    confidence = detection.get("confidence")
    if not _is_number(confidence) or not 0 <= confidence <= 1:
        raise ValueError("detection requires confidence in [0,1]")


def _observation_path(run_dir, reference):
    if not isinstance(reference, str) or not reference or Path(reference).is_absolute():
        raise ValueError("observation reference must be a nonempty relative path")
    if Path(reference).parts[0] != "observations":
        raise ValueError("observation reference must stay in observations/")
    resolved = (run_dir / reference).resolve()
    if not resolved.is_relative_to(run_dir):
        raise ValueError("observation path escapes the run directory")
    # The validator must never follow references into evaluation annotations.
    if resolved.suffix != ".json" or resolved.name in {"manifest.json", "ground_truth.jsonl"}:
        raise ValueError("observation reference must identify an observation JSON")
    return resolved


def _check_trace(trace, sample, run_dir, errors, warnings, counts, tool_usage, requires_hbb=False):
    sample_id = sample["sample_id"]
    prefix = f"{sample_id}: "
    evidence = set()
    if not isinstance(trace, dict):
        errors.append(prefix + "missing trace object")
        return evidence
    if trace.get("sample_id") != sample_id or trace.get("input") != sample:
        errors.append(prefix + "trace input/ID does not equal the four-field runtime input")
    if trace.get("finished") is not True or trace.get("execution_status") != "completed":
        errors.append(prefix + "trace did not finish successfully")
    references = trace.get("observations")
    if not isinstance(references, list) or any(not isinstance(ref, str) for ref in references):
        errors.append(prefix + "trace observations must be a list of relative paths")
        references = []
    if len(references) != len(set(references)):
        errors.append(prefix + "duplicate observation references")
    observations = {}
    for reference in references:
        try:
            path = _observation_path(run_dir, reference)
        except ValueError as error:
            errors.append(prefix + str(error))
            continue
        observation = _read_json(path, errors)
        if not isinstance(observation, dict):
            errors.append(prefix + f"{reference}: observation must be an object")
            continue
        observations[reference] = observation
        tool = observation.get("tool")
        if not isinstance(tool, str) or tool not in _TOOLS or observation.get("status") != "ok":
            errors.append(prefix + f"{reference}: unsupported tool or unsuccessful saved observation")
        if observation.get("image_size") != sample["image_size"]:
            errors.append(prefix + f"{reference}: observation image_size disagrees with input")
        if not isinstance(observation.get("model_path"), str) or not observation["model_path"]:
            errors.append(prefix + f"{reference}: missing model_path")
        model_sha = observation.get("model_sha256")
        if not isinstance(model_sha, str) or re.fullmatch(r"[0-9a-fA-F]{64}", model_sha) is None:
            errors.append(prefix + f"{reference}: missing or invalid model_sha256")
        detections = observation.get("detections")
        if not isinstance(detections, list):
            errors.append(prefix + f"{reference}: detections must be a list")
            continue
        seen = set()
        for detection in detections:
            try:
                _check_detection(detection, sample["image_size"])
                if detection["source_id"] in seen:
                    raise ValueError("duplicate source_id in one observation")
                seen.add(detection["source_id"])
                evidence.add(_signature(observation["tool"], detection))
            except (KeyError, TypeError, ValueError) as error:
                errors.append(prefix + f"{reference}: {error}")

    rounds = trace.get("rounds")
    if not isinstance(rounds, list) or not rounds:
        errors.append(prefix + "trace requires planner rounds")
        return evidence
    executed = []
    successful_calls = 0
    final_action = None
    hbb_reference = None
    for number, round_record in enumerate(rounds, 1):
        label = prefix + f"round {number}: "
        if not isinstance(round_record, dict):
            errors.append(label + "round must be an object")
            continue
        request, response = round_record.get("planner_request"), round_record.get("planner_response")
        if not isinstance(request, dict) or not isinstance(request.get("messages"), list) or not request["messages"]:
            errors.append(label + "missing planner request with messages")
        if not isinstance(response, dict) or not isinstance(response.get("id"), str) or not response["id"]:
            errors.append(label + "missing actual planner response ID")
            continue
        counts["planner_responses"] += 1
        if "action" not in round_record:
            errors.append(label + "missing recorded action")
            continue
        action = round_record["action"]
        try:
            response_action = _decode(response["choices"][0]["message"]["content"])
        except (IndexError, KeyError, TypeError, ValueError) as error:
            if round_record.get("error") and action is None:
                warnings.append(label + f"planner output was rejected and retained: {error}")
                continue
            errors.append(label + f"cannot recover action from actual response: {error}")
            continue
        if response_action != action or not isinstance(action, dict):
            errors.append(label + "recorded action differs from the actual planner response")
            continue
        if action.get("action") == "call_tool" and action.get("name") == "hbb_detect":
            hbb_reference = None
        if round_record.get("error"):
            warnings.append(label + "rejected action/tool error was recorded: " + str(round_record["error"]))
            continue
        final_action = action.get("action")
        if final_action == "call_tool":
            if not isinstance(action.get("name"), str) or action["name"] not in _TOOLS or not isinstance(action.get("arguments"), dict):
                errors.append(label + "invalid tool action name/arguments")
                continue
            reference = round_record.get("tool_observation_file")
            if not isinstance(reference, str) or reference not in observations:
                errors.append(label + "successful call_tool lacks a linked observation")
                continue
            executed.append(reference)
            observation = observations[reference]
            if action.get("name") != observation.get("tool"):
                errors.append(label + "action tool differs from its observation")
                continue
            if action["name"] == "hbb_detect":
                try:
                    from .lae_dino import HBB_PLANNER_CONTRACT, hbb_parameters, hbb_vocabulary, normalize_predictions
                    contract = trace.get("hbb_planner_contract")
                    dynamic = observation.get("vocabulary_mode") == "open_vocabulary"
                    if contract is not None or dynamic:
                        if contract != HBB_PLANNER_CONTRACT or observation.get("hbb_planner_contract") != contract:
                            raise ValueError("unknown or missing HBB Planner contract")
                        expected = hbb_parameters(action["arguments"])
                        if round_record.get("resolved_arguments") != expected or observation.get("parameters") != expected:
                            raise ValueError("HBB arguments differ from the Planner request")
                        vocabulary = hbb_vocabulary(expected["categories"])
                        if not dynamic or any(observation.get(k) != v for k, v in vocabulary.items()):
                            raise ValueError("HBB observation vocabulary differs from requested categories/order")
                        if observation.get("supported_categories") != sorted(set(vocabulary["category_mapping"].values())):
                            raise ValueError("HBB observed categories differ from this request's mapping")
                        raw = _read_json(_observation_path(run_dir, reference).parent / "raw_predictions.json", errors)
                        classes = list(vocabulary["raw_names"].values())
                        if (not isinstance(raw, dict) or raw.get("classes") != classes
                                or raw.get("image_size") != sample["image_size"]):
                            raise ValueError("HBB raw predictions have a different vocabulary/image size")
                        normalized = normalize_predictions(raw["predictions"], classes,
                            sample["image_size"]["width"], sample["image_size"]["height"],
                            expected["conf"], expected["max_det"], vocabulary["category_mapping"])
                        if normalized != observation.get("detections"):
                            raise ValueError("HBB detections differ from raw predictions/request label mapping")
                    # No contract marker: retain historical fixed-vocabulary replay.
                except (KeyError, TypeError, ValueError, RuntimeError) as error:
                    errors.append(label + f"invalid HBB request vocabulary: {error}")
            if action["name"] == "segment_objects" and (requires_hbb or "resolved_arguments" in round_record):
                try:
                    from .sam3_backend import (SAM3_PLANNER_CONTRACT, latest_hbb_observation,
                                               resolve_planner_sam3_arguments, resolve_sam3_arguments)
                    prior = [observations[hbb_reference]] if hbb_reference is not None else []
                    latest_hbb_observation(prior)
                    if round_record.get("hbb_observation_file") != hbb_reference:
                        raise ValueError("segmentation does not reference the preceding HBB observation")
                    if observation.get("backend") == "sam3":
                        contract = trace.get("sam3_planner_contract")
                        if contract == SAM3_PLANNER_CONTRACT:
                            ignored = ["box_prompts"] if "box_prompts" in action["arguments"] else []
                            if round_record.get("ignored_planner_arguments", []) != ignored:
                                raise ValueError("ignored Planner arguments do not match its actual action")
                            expected = resolve_planner_sam3_arguments(action["arguments"], prior)
                        elif contract is None:  # Historical traces used the strict explicit-box contract.
                            if "ignored_planner_arguments" in round_record:
                                raise ValueError("legacy trace cannot ignore Planner arguments")
                            expected = resolve_sam3_arguments(action["arguments"], prior)
                        else:
                            raise ValueError("unknown SAM3 Planner contract")
                        if (round_record.get("resolved_arguments") != expected
                                or observation.get("parameters") != expected):
                            raise ValueError("segmentation arguments differ from all source HBB boxes")
                except (KeyError, TypeError, ValueError) as error:
                    errors.append(label + f"invalid HBB-to-segmentation dependency: {error}")
            if observation.get("status") == "ok":
                if action["name"] == "hbb_detect":
                    hbb_reference = reference
                successful_calls += 1
                counts["tool_calls"] += 1
                tool_usage[action["name"]] += 1
        elif final_action != "finish":
            errors.append(label + "unrecognized action without a rejection record")
    if successful_calls == 0:
        errors.append(prefix + "no successful planner-driven real-tool observation")
    last = rounds[-1]
    last_action = last.get("action") if isinstance(last, dict) else None
    if final_action != "finish" or not isinstance(last_action, dict) or last_action.get("action") != "finish" or last.get("error"):
        errors.append(prefix + "no final accepted planner finish action")
    if len(executed) != len(set(executed)) or set(executed) != set(references):
        errors.append(prefix + "observation list and executed call_tool rounds do not correspond one-to-one")
    return evidence


def validate_run(run_dir, dataset_dir, reference_path) -> dict[str, Any]:
    """Check saved inputs, responses, measurements, and complete geometric edges.

    Runtime inputs and smoke IDs are the only dataset files read. The validator
    checks the consistency of saved execution evidence; it does not rerun models.
    """
    run_dir = Path(run_dir).expanduser().resolve()
    errors, warnings = [], []
    counts = {"expected_samples": 0, "graph_records": 0, "completed_samples": 0,
              "failed_samples": 0, "empty_graphs": 0, "nodes": 0, "edges": 0,
              "planner_responses": 0, "tool_calls": 0}
    tool_usage = Counter()
    config = _read_json(run_dir / "run_config.json", errors)
    expected, inputs = [], {}
    if not isinstance(config, dict):
        errors.append("run_config.json must be an object")
    else:
        split = config.get("split")
        if split not in ("all", "smoke"):
            errors.append("run_config.json requires split=all or smoke")
        else:
            try:
                available = load_inputs(dataset_dir, split=split,
                                        allow_prepared_fields=config.get("graph_mode") == "spatial_v2")
                inputs = {sample["sample_id"]: sample for sample in available}
                requested = [sample["sample_id"] for sample in available]
                limit = config.get("limit")
                if limit is not None and (type(limit) is not int or limit <= 0):
                    errors.append("run_config.limit must be null or a positive integer")
                elif limit is not None:
                    requested = requested[:limit]
                ids = config.get("input_ids")
                if not isinstance(ids, list) or not ids or any(not isinstance(x, str) for x in ids):
                    errors.append("run_config.input_ids must be a nonempty list of string IDs")
                else:
                    expected = ids
                    if len(ids) != len(set(ids)):
                        errors.append("run_config.input_ids contains duplicates")
                    if ids != requested:
                        errors.append("run_config.input_ids differs from the selected split and explicit limit")
            except (OSError, TypeError, ValueError) as error:
                errors.append(f"Cannot read runtime inputs: {error}")
    counts["expected_samples"] = len(expected)
    spatial = isinstance(config, dict) and config.get("graph_mode") == "spatial_v2"
    try:
        if spatial:
            from .spatial_graph import SYSTEM_TEMPLATE
            template = SYSTEM_TEMPLATE
        else:
            template = load_system_template(reference_path)
    except (OSError, TypeError, ValueError) as error:
        errors.append(f"Invalid reference system: {error}")
        template = None
    graph_rows = _read_jsonl(run_dir / "graph.jsonl", errors)
    status_rows = _read_jsonl(run_dir / "sample_status.jsonl", errors)
    measured_rows = _read_jsonl(run_dir / "measured_nodes.jsonl", errors)
    graphs = _index(graph_rows, "id", expected, "graph.jsonl", errors)
    statuses = _index(status_rows, "sample_id", expected, "sample_status.jsonl", errors)
    measured = _index(measured_rows, "sample_id", expected, "measured_nodes.jsonl", errors)
    counts["graph_records"] = len(graph_rows)
    if [row.get("id") for row in graph_rows] != expected:
        errors.append("graph.jsonl order differs from run_config.input_ids")

    for sample_id in expected:
        if sample_id not in inputs:
            errors.append(f"{sample_id}: ID is absent from the selected runtime inputs")
            continue
        sample = inputs[sample_id]
        trace = _read_json(run_dir / "traces" / f"{sample_id}.json", errors)
        evidence = _check_trace(trace, sample, run_dir, errors, warnings, counts, tool_usage,
                                requires_hbb=config.get("segmentation", {}).get("requires_hbb", False))
        status = statuses.get(sample_id)
        if status is not None:
            if status.get("execution_status") == "completed":
                counts["completed_samples"] += 1
            else:
                counts["failed_samples"] += 1
                errors.append(f"{sample_id}: sample execution did not complete")
            if not isinstance(status.get("limitations"), list):
                errors.append(f"{sample_id}: status requires a limitations list")
            if isinstance(trace, dict) and status.get("execution_status") != trace.get("execution_status"):
                errors.append(f"{sample_id}: status and trace execution_status differ")
        record = graphs.get(sample_id)
        if record is None:
            continue
        try:
            validate_record(record, sample["image_size"]["width"], sample["image_size"]["height"], template)
            payload = _decode(record["messages"][1]["content"])
            graph = payload["TEXT"]
            if payload["query"] != sample["question"]:
                raise ValueError("exported query differs from the original runtime question")
            n_nodes, n_edges = len(graph["E"]), len(graph["V"])
            counts["nodes"] += n_nodes
            counts["edges"] += n_edges
            counts["empty_graphs"] += n_nodes == 0
            if status is not None and any(type(status.get(key)) is not int or status[key] != value
                                          for key, value in (("n_nodes", n_nodes), ("n_edges", n_edges))):
                raise ValueError("status node/edge counts differ from graph")
            nodes = measured.get(sample_id, {}).get("nodes")
            if not isinstance(nodes, list):
                raise ValueError("missing measured nodes list")
            consumed = set()
            for node in nodes:
                if not isinstance(node, dict):
                    raise ValueError("measured node must be an object")
                measurements = node.get("measurements")
                if not isinstance(measurements, list) or not measurements:
                    raise ValueError("each measured node requires source measurements")
                for measurement in measurements:
                    if not isinstance(measurement, dict) or set(measurement) != {"tool", "detection"}:
                        raise ValueError("measurement must contain tool and original detection")
                    tool, detection = measurement["tool"], measurement["detection"]
                    if tool not in _TOOLS:
                        raise ValueError("measurement names an unknown tool")
                    _check_detection(detection, sample["image_size"])
                    signature = _signature(tool, detection)
                    if signature not in evidence:
                        raise ValueError("node measurement has no matching saved raw-tool detection")
                    if signature in consumed:
                        raise ValueError("one raw detection was reused in multiple node measurements")
                    consumed.add(signature)
                    if detection["category"] != node.get("category"):
                        raise ValueError("node category differs from source detection")
                primary = (max if spatial else min)(measurements, key=lambda measurement: _PRIORITY[measurement["tool"]])
                if node.get("bbox") != primary["detection"]["bbox"]:
                    raise ValueError("node bbox differs from its priority source measurement")
            if spatial:
                from .spatial_graph import (CENTER_GRAPH_REVISIONS, PREVIOUS_GRAPH_REVISION, spatial_nodes, spatial_observations, build_spatial_graph,
                                            rebuild_historical_spatial_graph)
                observations = [_read_json(_observation_path(run_dir, ref), errors)
                                for ref in trace.get("observations", [])]
                observations = [o for o in observations if isinstance(o, dict)]
                historical = ("measurement_sources" not in graph["metadata"]
                              and config.get("spatial_graph_revision") is None)
                if historical:
                    # Old spatial_v2 artifacts used only the last specialized
                    # observation, with box-boundary directions. Do not rewrite them.
                    selected = next((o for o in reversed(observations) if o.get("status") == "ok"
                                     and o.get("tool") in {"obb_detect", "segment_objects"}), None)
                    expected_nodes = spatial_nodes([selected] if selected is not None else [])
                    expected_graph = rebuild_historical_spatial_graph(
                        expected_nodes, policy=config.get("spatial_policy"),
                        measurement_source=selected["tool"] if selected else "obb_detect",
                        image_size=sample["image_size"])
                else:
                    revision = graph["metadata"].get("graph_revision")
                    if revision not in CENTER_GRAPH_REVISIONS | {PREVIOUS_GRAPH_REVISION}:
                        raise ValueError("Unexpected spatial graph revision")
                    selected = spatial_observations(observations)
                    threshold = config.get("fusion_iou_threshold", 0.5)
                    expected_nodes = spatial_nodes(selected, threshold)
                    expected_graph = build_spatial_graph(expected_nodes, policy=config.get("spatial_policy"),
                                                         measurement_sources=[o["tool"] for o in selected],
                                                         image_size=sample["image_size"], iou_threshold=threshold,
                                                         graph_revision=revision)
                if nodes != expected_nodes:
                    raise ValueError("spatial_v2 must retain every required source detection in deterministic associations")
                if graph != expected_graph:
                    raise ValueError("spatial_v2 graph differs from full deterministic observation recomputation")
            else:
                expected_edges = build_edges(nodes, historical_box_distance=any(e[1] == "dist_box_px" for e in graph["V"]))
                if graph["V"] != expected_edges:
                    raise ValueError("edges differ from the complete deterministic geometry recomputation")
                expected_payload = _decode(make_record(sample_id, sample["question"], nodes, expected_edges,
                                                       template or record["messages"][0]["content"])["messages"][1]["content"])
                if graph["E"] != expected_payload["TEXT"]["E"]:
                    raise ValueError("exported nodes differ from measured nodes or category translation")
        except (IndexError, KeyError, TypeError, ValueError) as error:
            errors.append(f"{sample_id}: {error}")

    if not expected:
        errors.append("No expected runtime samples were available")
    if counts["nodes"] == 0:
        message = "The entire run has no nonempty graph; effective graph construction is unverified"
        (warnings if spatial else errors).append(message)
    report = {"passed": not errors, "errors": errors, "warnings": warnings, "counts": counts,
              "tool_usage": dict(tool_usage), "run_dir": str(run_dir),
              "dataset_dir": str(Path(dataset_dir).expanduser().resolve()),
              "reference_path": str(Path(reference_path).expanduser().resolve())}
    if run_dir.is_dir():
        try:
            (run_dir / "validation.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        except OSError as error:
            errors.append(f"Cannot write validation.json: {error}")
            report["passed"] = False
    return report
