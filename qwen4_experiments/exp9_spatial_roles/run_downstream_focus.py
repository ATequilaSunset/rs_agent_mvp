"""Small live Exp9 C run. Only XML objects and question text enter inference."""
from __future__ import annotations

import argparse
from pathlib import Path
import re

import run_phase1_step2_gt as gt
from run_gt_hbb import ROOT, annotation_graph, exp9, sha256, xml


PUBLIC = {
    "dior-spatial-SR24": ("依赖地标与长轴计数", "count", "hbb_obb"),
    "dior-center-14431": ("同类极值地标与远距筛选", "bboxes", "hbb"),
}
ADDITIONAL = {
    "focus-12093": ("12093", "hbb", "direction",
                    "中心距离最左侧风力发电机最近的另一台风力发电机，中心位于最右侧风力发电机的哪个方向？"),
    "focus-22050": ("22050", "hbb_obb", "count", None),
}
VERSION = "focus_dior_xml_gt_v1"


def load_focus(version):
    if version != VERSION:
        raise ValueError(version)
    old = gt.CASES
    try:
        gt.CASES = PUBLIC
        questions, graphs, source = gt.load_annotations(gt.VERSION)
    finally:
        gt.CASES = old
    manifest = exp9.read(xml.FROZEN / "manifest.json")
    source.update(version_id=version, benchmark_ids=list(PUBLIC),
                  supplemental_ids=list(ADDITIONAL),
                  benchmark_evaluation_scope="public questions only; see focus audit for supplemental diagnostics")
    source["adapter_hashes"][str(Path(__file__).resolve().relative_to(ROOT))] = sha256(Path(__file__))
    for sid, (iid, mode, kind, wording) in ADDITIONAL.items():
        image_path = xml.XML_ROOT.parents[1] / "JPEGImages-test" / (iid + ".jpg")
        image = dict(image_id=iid, image_size={"width": 800, "height": 800},
                     image_path=str(image_path), image_sha256=sha256(image_path))
        graph = (annotation_graph(image, manifest) if mode == "hbb"
                 else gt.axis_graph(image, manifest, include_hbb=True))
        q = dict(sample_id=sid, task_id=sid, image_id=iid, source_dataset="supplemental_xml",
                 query=wording or questions[0]["query"], answer_kind=kind, requires_masks=False)
        questions.append(q)
        graphs[iid] = dict(image_id=iid, TEXT=graph)
        source["annotations"][sid] = dict(**image, task=q["query"], mode=mode,
                                          nodes=len(graph["E"]), edges=len(graph["V"]),
                                          annotation=graph["metadata"]["annotation_source"])
        print("XML", sid, mode, len(graph["E"]), "nodes", len(graph["V"]), "edges", flush=True)
    return questions, graphs, source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"phase2_downstream_gt_[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Use a fresh phase2_downstream_gt_* ID")
    load, score = exp9.load_frozen_dataset, exp9._score_selected

    def benchmark_only(questions, graphs, results, experiment):
        # Invoked by Exp9 only once all four live samples are terminal.
        def subset(rows):
            selected = [r for r in rows if r["sample_id"] in PUBLIC]
            if [r["sample_id"] for r in selected] != list(PUBLIC):
                raise ValueError("Public samples out of order")
            return selected
        rows = subset(questions)
        return score(rows, {q["image_id"]: graphs[q["image_id"]] for q in rows},
                     {key: subset(val) for key, val in results.items()}, experiment)

    argv = ["--version-id", VERSION, "--run-id", args.run_id, "--condition", "C_optimized"]
    for sid in (*PUBLIC, *ADDITIONAL):
        argv.extend(["--sample-id", sid])
    try:
        exp9.load_frozen_dataset, exp9._score_selected = load_focus, benchmark_only
        return exp9.main(argv)
    finally:
        exp9.load_frozen_dataset, exp9._score_selected = load, score


if __name__ == "__main__":
    raise SystemExit(main())
