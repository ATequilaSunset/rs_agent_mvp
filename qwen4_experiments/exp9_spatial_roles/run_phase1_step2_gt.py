"""Stage 1 step 2. Live Qwen4 on one annotated scene per selected task."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
from xml.etree import ElementTree as ET

import run_gt_hbb as hbb
from run_gt_hbb import ROOT, exp9, read_rows, sha256, xml
from rs_agent.categories import canonical_category
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes, validate_spatial_graph

CASES = {
    "dior-center-11896": ("纯方位选框", "bboxes", "hbb"),
    "dior-center-12091": ("方位与距离选框", "bboxes", "hbb"),
    "dior-spatial-SR27": ("有序选框", "ordered_bboxes", "hbb"),
    "dior-spatial-SR18": ("方位计数", "count", "hbb"),
    "dior-spatial-SR22": ("最近目标方向", "direction", "hbb"),
    "dior-spatial-SR10": ("长轴平行判断", "boolean", "obb"),
    "dior-spatial-SR24": ("依赖地标与长轴计数", "count", "hbb_obb"),
}
VERSION = "phase1_step2_xml_gt"
OBB_ROOT = xml.XML_ROOT.parent / "Oriented Bounding Boxes"


def axis_graph(image, manifest, include_hbb):
    """Use the whole native OBB XML. SR10 compares the unordered native pair."""
    iid, size = image["image_id"], image["image_size"]
    path = OBB_ROOT / (iid + ".xml")
    sources = {str(path): sha256(path)}
    scene = ET.parse(path).getroot()
    if scene.findtext("filename") != iid + ".jpg" or any(
            int(scene.findtext("size/" + k)) != value for k, value in size.items()):
        raise ValueError("OBB file identity mismatch " + iid)
    obbs = []
    for i, obj in enumerate(scene.findall("object"), 1):
        category = canonical_category(obj.findtext("name"))
        points = [[float(obj.findtext(f"robndbox/{axis}_{corner}")) for axis in "xy"]
                  for corner in ("left_top", "right_top", "right_bottom", "left_bottom")]
        if category.startswith("unmapped:") or not all(
                0 <= x <= size["width"] and 0 <= y <= size["height"] for x, y in points):
            raise ValueError(f"Invalid OBB {iid} row {i}")
        x, y = zip(*points)
        obbs.append(dict(category=category, bbox=[min(x), min(y), max(x), max(y)],
                         obb_corners=points, source_id=f"gt_obb_xml:{iid}:o{i:03d}", confidence=1.0))
    obs = []
    if include_hbb:
        horizontal = xml.XML_ROOT / (iid + ".xml")
        sources[str(horizontal)] = sha256(horizontal)
        dets, _ = xml.parse_annotation(horizontal, iid, size)
        obs.append(dict(tool="hbb_detect", status="ok", detections=dets))
    obs.append(dict(tool="obb_detect", status="ok", detections=obbs))
    threshold = manifest["fusion_iou_threshold"]
    nodes = spatial_nodes(obs, threshold)
    if not nodes or len(nodes) != len(obbs) or any(len(n["measurements"]) != len(obs) for n in nodes):
        raise ValueError("Incomplete or ambiguous source coverage " + iid)
    for node in nodes:
        source = next(m for m in node["measurements"] if m["tool"] == obs[0]["tool"])
        node["id"] = source["detection"]["source_id"].split(":")[-1]
    nodes.sort(key=lambda n: n["id"])
    graph = build_spatial_graph(nodes, policy=manifest["spatial_policy"], image_size=size,
                                measurement_sources=[o["tool"] for o in obs], iou_threshold=threshold)
    graph["metadata"].update(
        scope="all_xml_annotated_objects", input_kind="gt_xml_annotation_diagnostic",
        upstream_coverage="complete_annotation_objects_not_certified_scene_truth",
        annotation_source={"dataset": "DIOR", "xml_sha256": sources,
                           "id_order": "horizontal XML" if include_hbb else "oriented XML"},
        detector_executed=False,
        confidence_semantics="1.0 annotation adapter sentinel, not detector probability",
        measurement_source_semantics="Tool slots contain only native DIOR XML annotations")
    validate_spatial_graph(graph, width=size["width"], height=size["height"])
    if any(sha256(Path(p)) != digest for p, digest in sources.items()):
        raise ValueError("XML changed " + iid)
    return graph


def load_annotations(version):
    manifest = exp9.read(xml.FROZEN / "manifest.json")
    if version != VERSION or manifest["status"] != "frozen":
        raise ValueError("Expected frozen public queries")
    for name in ("images", "queries"):
        if sha256(xml.FROZEN / (name + ".jsonl")) != manifest[name + "_sha256"]:
            raise ValueError("Changed public input: " + name)
    images = {r["image_id"]: r for r in read_rows(xml.FROZEN / "images.jsonl")}
    public = {r["sample_id"]: r for r in read_rows(xml.FROZEN / "queries.jsonl")}
    graphs, audit = {}, {}
    for sid, (label, kind, mode) in CASES.items():
        query = public[sid]
        iid = query["image_id"]
        image = images[iid]
        if iid in graphs or query["requires_masks"] or query["answer_kind"] != kind:
            raise ValueError("Unexpected selected question " + sid)
        if sha256(ROOT / image["image_path"]) != image["image_sha256"]:
            raise ValueError("Image changed " + iid)
        graph = (hbb.annotation_graph(image, manifest) if mode == "hbb"
                 else axis_graph(image, manifest, include_hbb=mode == "hbb_obb"))
        graphs[iid] = {"image_id": iid, "TEXT": graph}
        audit[sid] = dict(task=label, mode=mode, image_id=iid, image_path=image["image_path"],
                          image_sha256=image["image_sha256"], nodes=len(graph["E"]), edges=len(graph["V"]),
                          annotation=graph["metadata"]["annotation_source"])
        print("XML", sid, mode, len(graph["E"]), "nodes", len(graph["V"]), "edges", flush=True)
    return [public[sid] for sid in CASES], graphs, {
        "kind": "gt_xml_annotation_diagnostic", "version_id": version, "annotations": audit,
        "public_manifest_sha256": sha256(xml.FROZEN / "manifest.json"),
        "public_questions_source": str(xml.FROZEN / "queries.jsonl"),
        "adapter_hashes": {str(p.relative_to(ROOT)): sha256(p)
                           for p in map(Path, (__file__, hbb.__file__, xml.__file__))},
        "question_specific_answers_used_in_input": False, "detector_executed": False,
        "raw_image_in_prompt": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"phase1_step2_gt_[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Use a fresh phase1_step2_gt_* ID")
    argv = ["--version-id", VERSION, "--run-id", args.run_id, "--condition", "C_optimized"]
    for sid in CASES:
        argv.extend(["--sample-id", sid])
    previous = exp9.load_frozen_dataset
    try:
        exp9.load_frozen_dataset = load_annotations
        return exp9.main(argv)
    finally:
        exp9.load_frozen_dataset = previous


if __name__ == "__main__":
    raise SystemExit(main())
