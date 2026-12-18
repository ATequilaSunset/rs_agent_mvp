"""Live Exp9 on the three preceding Qwen4 cases, using all DIOR XML boxes."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph
from wrj_scripts import prepare_exp9_gt_hbb_smoke4 as xml
from wrj_scripts import run_exp9_spatial as exp9
from wrj_scripts.exp8_runtime import read_rows, sha256

CASES = ("dior-center-15624", "dior-center-21589", "dior-center-12223")
CONDITIONS = ("B_landmark", "C_optimized")
VERSION = "dior_xml_hbb_three"


def annotation_graph(image, manifest):
    iid, size = image["image_id"], image["image_size"]
    path = xml.XML_ROOT / (iid + ".xml")
    digest = sha256(path)
    if sha256(ROOT / image["image_path"]) != image["image_sha256"]:
        raise ValueError("Image changed: " + iid)
    dets, mapping = xml.parse_annotation(path, iid, size)
    threshold = manifest["fusion_iou_threshold"]
    nodes = spatial_nodes([{"tool": "hbb_detect", "status": "ok", "detections": dets}], threshold)
    for node in nodes:
        measurement, = node["measurements"]
        node["id"] = mapping[measurement["detection"]["source_id"]]["graph_id"]
    nodes.sort(key=lambda n: int(n["id"][1:]))
    graph = build_spatial_graph(nodes, policy=manifest["spatial_policy"],
                                measurement_sources=["hbb_detect"], image_size=size,
                                iou_threshold=threshold)
    graph["metadata"].update(
        scope="all_xml_annotated_objects", input_kind="gt_hbb_annotation_diagnostic",
        upstream_coverage="complete_annotation_objects_not_certified_scene_truth",
        annotation_source={"dataset":"DIOR", "path":str(path), "sha256":digest,
                           "object_order":"complete original XML traversal"},
        detector_executed=False,
        confidence_semantics="1.0 annotation adapter sentinel, not detector probability",
        measurement_source_semantics="hbb_detect protocol slot represents only XML HBB annotations in this diagnostic; no detector observation")
    validate_spatial_graph(graph, width=size["width"], height=size["height"])
    if sha256(path) != digest or len(graph["E"]) != len(dets):
        raise ValueError("Annotation mismatch: " + iid)
    for node, det in zip(graph["E"], dets):
        if (node["id"] != mapping[det["source_id"]]["graph_id"]
                or node["bbox"] != det["bbox"] or node["category"] != det["category"]
                or node["attributes"]["axis_status"] != "missing" or "area_px2" in node["attributes"]):
            raise ValueError("Inconsistent XML object: " + iid)
    return graph


def load_annotations(version):
    if version != VERSION:
        raise ValueError(version)
    manifest = exp9.read(xml.FROZEN / "manifest.json")
    if manifest["status"] != "frozen":
        raise ValueError("Public questions are not frozen")
    for name in ("images", "queries"):
        if sha256(xml.FROZEN / (name + ".jsonl")) != manifest[name + "_sha256"]:
            raise ValueError("Changed public input: " + name)
    by_id = {q["sample_id"]:q for q in read_rows(xml.FROZEN / "queries.jsonl")}
    images = {r["image_id"]:r for r in read_rows(xml.FROZEN / "images.jsonl")}
    queries = [by_id[sid] for sid in CASES]
    graphs, audit = {}, {}
    for q in queries:
        if q["source_dataset"] != "center50" or q["requires_masks"] or q["answer_kind"] != "bboxes":
            raise ValueError("Expected a Center50 HBB question")
        iid = q["image_id"]
        graph = annotation_graph(images[iid], manifest)
        graphs[iid] = {"image_id":iid, "TEXT":graph}
        audit[iid] = {**graph["metadata"]["annotation_source"], "nodes":len(graph["E"]),
                      "edges":len(graph["V"]), "categories":dict(Counter(n["category"] for n in graph["E"]))}
        print("XML", iid, audit[iid]["nodes"], "nodes", audit[iid]["edges"], "edges", flush=True)
    return queries, graphs, {
        "kind":"gt_hbb_annotation_diagnostic", "version_id":version, "annotations":audit,
        "public_manifest_sha256":sha256(xml.FROZEN / "manifest.json"),
        "public_questions_source":str(xml.FROZEN / "queries.jsonl"),
        "adapter_sha256":sha256(Path(__file__)), "xml_parser_sha256":sha256(Path(xml.__file__)),
        "question_specific_answers_used_in_input":False, "detector_executed":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"live_gt_hbb_[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Use a fresh live_gt_hbb_* run ID")
    argv = ["--version-id", VERSION, "--run-id", args.run_id]
    for sid in CASES:
        argv.extend(["--sample-id", sid])
    for condition in CONDITIONS:
        argv.extend(["--condition", condition])
    # Same entry point as the predicted-graph runs. Replace only the input loader
    # for this invocation, following the existing Exp9 GT-HBB diagnostic pattern.
    previous = exp9.load_frozen_dataset
    try:
        exp9.load_frozen_dataset = load_annotations
        return exp9.main(argv)
    finally:
        exp9.load_frozen_dataset = previous


if __name__ == "__main__":
    sys.exit(main())
