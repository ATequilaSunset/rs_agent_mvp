#!/usr/bin/env python3
"""Offline input-contract checks; never read labels or model responses.

Compare the public query-graph preparer with already exported query-conditioned
graphs.  This checks graph preparation, not answer accuracy, and makes no model
or network calls.  Only query/TEXT are decoded from each source record.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH = ROOT / "dataset/DIOR_center_relative_50/graph.jsonl"
sys.dont_write_bytecode = True

# Generic category vocabulary only; there are no sample IDs or answer labels.
_CATEGORY_NAMES = {
    "airplane": ("飞机",), "airport": ("机场",),
    "baseballfield": ("棒球场",), "basketballcourt": ("篮球场",),
    "bridge": ("桥", "桥梁"), "chimney": ("烟囱",),
    "dam": ("水坝", "大坝"),
    "expresswayservicearea": ("高速公路服务区", "服务区"),
    "expresswaytollstation": ("高速公路收费站", "收费站"),
    "golffield": ("高尔夫球场", "高尔夫"),
    "groundtrackfield": ("田径场",), "harbor": ("港口", "海港"),
    "overpass": ("立交桥",), "ship": ("船", "船舶", "船只"),
    "stadium": ("体育场",), "storagetank": ("储罐", "储油罐"),
    "tenniscourt": ("网球场",), "trainstation": ("火车站", "铁路车站"),
    "vehicle": ("车", "汽车", "车辆"),
    "windmill": ("风车", "风力发电机"), "helicopter": ("直升机",),
}


def category_key(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("category must be a nonempty string")
    normalized = "".join(c for c in value.casefold() if c.isalnum())
    for key, aliases in _CATEGORY_NAMES.items():
        if normalized == key or value.strip() in aliases:
            return key
    return normalized


def digest(data):
    return hashlib.sha256(data).hexdigest()


def edge_map(edges):
    """Compare all facts by endpoints/type, ignoring only serialization order."""
    if not isinstance(edges, list):
        raise ValueError("V must be a list")
    indexed = {}
    for edge in edges:
        if not isinstance(edge, list) or len(edge) not in (3, 4):
            raise ValueError("edge must have three or four elements")
        if not all(isinstance(v, str) for v in edge[:3]):
            raise ValueError("edge IDs and relation must be strings")
        key = tuple(edge[:3])
        if key in indexed:
            raise ValueError(f"duplicate edge: {key}")
        value = edge[3] if len(edge) == 4 else None
        if len(edge) == 4 and (isinstance(value, bool) or not isinstance(value, (int, float))
                               or not math.isfinite(value)):
            raise ValueError("edge distance must be finite numeric data")
        indexed[key] = (len(edge), value)
    return indexed


def verify_one(record, prepare_query_graph):
    sid = record.get("id", "<missing-id>")
    checks = []

    def check(name, ok, detail=None):
        row = {"check": name, "passed": bool(ok)}
        if detail is not None:
            row["detail"] = detail
        checks.append(row)

    payload = json.loads(record["messages"][1]["content"])
    if set(payload) != {"query", "TEXT"}:
        raise ValueError("source user payload must contain exactly query and TEXT")
    query, original = payload["query"], payload["TEXT"]
    if not isinstance(query, str) or set(original) != {"E", "V"}:
        raise ValueError("invalid source query/TEXT")
    supplied = copy.deepcopy(original)
    prepared = prepare_query_graph(query, supplied)
    check("caller_TEXT_unchanged", supplied == original)
    check("status_ready", prepared.get("status") == "ready", prepared.get("status"))
    result = {"sample_id": sid, "status": prepared.get("status"), "checks": checks}
    if prepared.get("status") != "ready":
        result["feedback"] = prepared.get("feedback")
        result["passed"] = False
        return result

    star = prepared["TEXT_star"]
    check("TEXT_star_fields", set(star) == {"E", "V"})
    old_nodes, new_nodes = original["E"], star["E"]
    ids = [n["id"] for n in old_nodes]
    check("source_E_IDs_unique", len(ids) == len(set(ids)))
    check("all_E_nodes_and_order_preserved", [n["id"] for n in new_nodes] == ids)
    fields_ok = len(old_nodes) == len(new_nodes)
    centers_ok = True
    if fields_ok:
        for before, after in zip(old_nodes, new_nodes):
            # Every existing field must be unchanged. Only a derived center may
            # be added, and it must agree with the original bbox.
            fields_ok &= all(k in after and after[k] == v for k, v in before.items())
            fields_ok &= not (set(after) - set(before) - {"center"})
            if "center" in after and "center" not in before:
                x1, y1, x2, y2 = before["bbox"]
                center = after["center"]
                centers_ok &= (isinstance(center, (list, tuple)) and len(center) == 2
                               and math.isclose(center[0], (x1 + x2) / 2, abs_tol=1e-9)
                               and math.isclose(center[1], (y1 + y2) / 2, abs_tol=1e-9))
    check("existing_E_fields_unchanged", fields_ok)
    check("new_centers_derived_from_bbox", centers_ok)

    old_edges, new_edges = edge_map(original["V"]), edge_map(star["V"])
    check("same_V_fact_set", old_edges.keys() == new_edges.keys(),
          {"source_facts": len(old_edges), "prepared_facts": len(new_edges)})
    numbers_ok = old_edges.keys() == new_edges.keys()
    if numbers_ok:
        for key, (arity, value) in old_edges.items():
            other_arity, other_value = new_edges[key]
            numbers_ok &= arity == other_arity
            if arity == 4:
                numbers_ok &= (other_value is not None and
                               math.isclose(value, other_value, rel_tol=1e-9, abs_tol=1e-6))
    check("V_distance_values_match", numbers_ok,
          {"relative_tolerance": 1e-9, "absolute_tolerance_px": 1e-6})

    source_refs = {edge[2] for edge in original["V"]}
    check("source_has_single_reference", len(source_refs) == 1)
    reference_id = next(iter(source_refs)) if len(source_refs) == 1 else None
    bindings = prepared["bindings"]
    bound_refs = bindings.get("reference_ids")
    if bound_refs is None and bindings.get("reference_id") is not None:
        bound_refs = [bindings["reference_id"]]
    check("reference_matches_exported_graph", bound_refs == [reference_id])
    if "reference_id" in bindings:
        check("reference_id_alias_consistent", bindings["reference_id"] == reference_id)
    target = category_key(bindings["target_category"])
    expected_candidates = [n["id"] for n in old_nodes
                           if category_key(n["category"]) == target and n["id"] != reference_id]
    candidates = bindings["candidate_ids"]
    check("all_target_category_candidates_preserved", candidates == expected_candidates,
          {"source_category_candidates": len(expected_candidates),
           "prepared_candidates": len(candidates)})
    source_subjects = {edge[0] for edge in original["V"]}
    check("candidate_set_matches_all_source_V_subjects", set(candidates) == source_subjects)
    check("reference_excluded_from_candidates", reference_id not in candidates)
    if "reference_category" in bindings and reference_id in ids:
        reference = next(n for n in old_nodes if n["id"] == reference_id)
        check("reference_category_matches_E",
              category_key(bindings["reference_category"]) == category_key(reference["category"]))
    # Membership is derived solely from category and reference exclusion above.
    # No eligibility set or expected top-k answer is calculated by this script.
    result.update(passed=all(c["passed"] for c in checks), nodes=len(old_nodes),
                  source_edges=len(old_edges), prepared_edges=len(new_edges),
                  candidate_count=len(expected_candidates), reference_id=reference_id)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    parser.add_argument("--output", type=Path, required=True, help="New JSON audit report path")
    args = parser.parse_args(argv)
    graph, output = args.graph.resolve(), args.output.resolve()
    if output == graph or graph.parent in output.parents:
        parser.error("--output must be outside the immutable input dataset directory")
    if output.exists():
        parser.error("Refusing to overwrite an existing report; choose a new --output")
    raw = graph.read_bytes()
    before = digest(raw)
    reports, errors = [], []
    try:
        sys.path.insert(0, str(ROOT / "src"))
        from rs_agent.query_graph import prepare_query_graph
        records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        for number, record in enumerate(records, 1):
            try:
                reports.append(verify_one(record, prepare_query_graph))
            except Exception as error:
                reports.append({"sample_id": record.get("id", f"line-{number}"),
                                "passed": False, "status": "audit_error", "checks": [],
                                "error": f"{type(error).__name__}: {error}"})
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    after = digest(graph.read_bytes())
    unique_ids = {row["sample_id"] for row in reports}
    passed = (not errors and before == after and len(reports) == len(unique_ids) == 50
              and all(row["passed"] for row in reports))
    report = {
        "audit_version": "1.0", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "passed": passed, "input_graph": str(graph), "input_sha256_before": before,
        "input_sha256_after": after, "input_bytes_unchanged": before == after,
        "expected_samples": 50, "checked_samples": len(reports),
        "ready_samples": sum(row.get("status") == "ready" for row in reports),
        "passed_samples": sum(row["passed"] for row in reports), "errors": errors,
        "scope": {"public_API_called": ["prepare_query_graph"],
                  "decoded_source_fields": ["id", "messages[1].content.query", "messages[1].content.TEXT"],
                  "gold_or_task_solution_files_read": False, "model_responses_read": False,
                  "answer_scoring_performed": False, "expected_answers_computed": False,
                  "model_or_network_calls": 0},
        "samples": reports,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                      encoding="utf-8")
    print(json.dumps({"passed": passed, "checked_samples": len(reports),
                      "passed_samples": report["passed_samples"], "output": str(output)},
                     ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
