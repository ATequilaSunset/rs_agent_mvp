"""Inspect the new live run only, never call a model or alter its outputs.

References come from full annotation coordinates, never from projected V, model
choices or rankings. The official evaluation is retained for the two public rows.
"""
import argparse
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from wrj_scripts.spatial_subgraph_projection import decode_spatial_edges

LABELS = {"13930": "SR24 · 依赖地标", "14431": "14431 · 大图筛选",
          "12093": "12093 · 双地标", "22050": "22050 · 依赖地标迁移"}
INV = {"left":"right", "right":"left", "above":"below", "below":"above",
       "axis_angle_difference":"axis_angle_difference", "dist_center_px":"dist_center_px"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def axis(n):
    assert n["attributes"]["axis_status"] == "valid"
    pts = n["attributes"]["obb_corners"]
    a, b = max(zip(pts, pts[1:] + pts[:1]), key=lambda ab: math.dist(*ab))
    return math.degrees(math.atan2(b[1]-a[1], b[0]-a[0])) % 180


def reference(graph, iid):
    # All inputs are full annotation nodes. Only Step 2 needs projected edges.
    nodes = {n["id"]: n for n in graph["E"]}
    def ids(category):
        return [i for i, n in nodes.items() if n["category"] == category]
    def x(i):
        a, _, b, _ = nodes[i]["bbox"]
        return (a+b)/2
    def y(i):
        _, a, _, b = nodes[i]["bbox"]
        return (a+b)/2
    def dist(i, j):
        return math.hypot(x(i)-x(j), y(i)-y(j))

    facts = {}
    def add(i, relation, j, value=None):
        facts[i, relation, j] = value
    def direction(i, j, axes="xy"):
        if "x" in axes and x(i) != x(j):
            add(i, "left" if x(i) < x(j) else "right", j)
        if "y" in axes and y(i) != y(j):
            add(i, "above" if y(i) < y(j) else "below", j)
    def ranking(group, anchor, reverse=False):
        return sorted(group, key=lambda i: dist(i, anchor), reverse=reverse)
    def ranked_text(group, anchor):
        return "、".join(f"{i}（{dist(i, anchor):.2f} px）" for i in group)

    if iid in {"13930", "22050"}:
        a, = ids("basketballcourt")
        courts = ids("tenniscourt")
        pool = ranking([i for i in courts if x(i)<x(a) and y(i)>y(a)], a)
        b = pool[0]
        assert len(pool) >= 2 and dist(pool[0], a) < dist(pool[1], a)
        direction(b, a)
        add(b, "dist_center_px", a, dist(b, a))
        angle = {}
        tol = graph["metadata"]["policy"]["parallel_tolerance_deg"]
        for i in courts:
            direction(i, a, "y")
            if y(i) < y(a):
                angle[i] = abs((axis(nodes[i])-axis(nodes[b])+90) % 180-90)
                add(i, "axis_angle_difference", b, angle[i])
        witnesses = [i for i, value in angle.items() if value <= tol]
        expected = len(witnesses)
        bindings = {"L1":a, "L2":b}
        steps = [f"唯一篮球场 {a}。左下方候选从近到远为 " + ranked_text(pool, a) + "。",
                 f"以最近的 {b} 为方向参照，上方各网球场与它的长轴夹角为 " +
                 "、".join(f"{i}（{v:.2f}°）" for i,v in angle.items()) + "。",
                 f"夹角不超过 {tol:g}° 的有 {expected} 块。"]
    elif iid == "12093":
        group = ids("windmill")
        a, b = min(group,key=x), max(group,key=x)
        pool = ranking([i for i in group if i != a], a)
        subject = pool[0]
        assert subject != b and dist(subject,a)<dist(pool[1],a) and x(subject)!=x(b) and y(subject)!=y(b)
        for i in pool:
            add(i, "dist_center_px", a, dist(i, a))
            if i != b:
                direction(i, b)
        expected = ("左" if x(subject)<x(b) else "右") + ("上方" if y(subject)<y(b) else "下方")
        bindings, witnesses = {"L1":a, "L2":b}, [subject]
        steps = [f"最左风机 {a}，最右风机 {b}。排除 {a} 后最近的两台为 " + ranked_text(pool[:2],a) + "。",
                 f"{subject} 相对 {b} 的中心偏移为 ({x(subject)-x(b):g}, {y(subject)-y(b):g}) px，位于{expected}。"]
    elif iid == "14431":
        ships = ids("ship")
        a = min(ships,key=y)
        pool = ranking([i for i in ships if x(i)<x(a) and y(i)>y(a)],a,True)
        assert len(pool)>3 and dist(pool[2],a)>dist(pool[3],a)
        for i in ships:
            if i != a:
                direction(i,a)
        for i in pool:
            add(i, "dist_center_px", a, dist(i, a))
        bindings, witnesses = {"L1":a}, pool[:3]
        expected = witnesses
        steps = [f"从 {len(ships)} 艘船中定位最上方的 {a}。左下方共有 {len(pool)} 艘候选船。",
                 "按中心距离从远到近为 " + ranked_text(pool,a) + "。取前三艘，答案按集合比较。"]
    else:
        raise ValueError(iid)
    return bindings, expected, witnesses, facts, steps


def check_facts(facts, edges):
    lookup = {(e["source"], e["relation"], e["target"]): e for e in edges}
    checked = []
    for (i, rel, j), measurement in facts.items():
        e = lookup.get((i, rel, j)) or lookup.get((j, INV[rel], i))
        ok = bool(e) and (measurement is None or math.isclose(e["value"], measurement, abs_tol=1e-5))
        checked.append({"subject":i, "relation":rel, "object":j, "expected":measurement,
                        "retained":ok, "matching_edge":e})
    return checked


def body(folder):
    return json.loads(read(folder/"request.json")["messages"][-1]["content"])


def inspect(folder, official, info):
    data, r, plan = (read(folder/f) for f in ("input_record.json", "result.json", "plan.json"))
    q, full = data["query"], data["TEXT"]
    sid, iid = q["sample_id"], q["image_id"]
    assert all(t["actual_api_call"] for t in r["actual_completion_attempts"])
    ref, answer, targets, facts, explanation = reference(full,iid)
    assert all(x["retained"] for x in check_facts(facts,full["V"]))
    loc = body(folder/"01_landmark")["role_candidates"]
    all_nodes = {n["id"]:n for n in full["E"]}
    coverage = {}
    for role, oid in ref.items():
        wanted = {n for n in all_nodes if all_nodes[n]["category"]==all_nodes[oid]["category"]}
        sent = {n["id"] for n in loc[role]}
        coverage[role] = {"expected":sorted(wanted),"received":sorted(sent),"all_present":sent==wanted}
    view = r.get("TEXT_star")
    checked, intact, returned, second_tokens = [], None, [], 0
    if view is not None:
        actual = body(folder/"02_answer")["TEXT"]
        if isinstance(actual["V"],dict):
            actual["V"] = decode_spatial_edges(actual["V"])
        indices = r["projection_audit"]["retained_edge_indices"]
        intact = (actual == view and full["E"] == view["E"] and full["metadata"] == view["metadata"]
                  and full["schema_version"] == view["schema_version"]
                  and [full["V"][i] for i in indices] == view["V"])
        checked = check_facts(facts, actual["V"])
        second_tokens = read(folder/"02_answer"/"attempt.json")["prompt_tokens_local"]
    raw = r.get("resolved_answer") or {}
    prediction = r.get("answer_prediction")
    if q["answer_kind"] == "count":
        returned = raw.get("witness_ids") or []
    elif q["answer_kind"] == "direction":
        returned = [raw.get("subject_id")] if raw.get("reference_id")==ref["L2"] else []
    else:
        returned = prediction or []
    value_ok = sorted(prediction or []) == sorted(answer) if isinstance(answer,list) else prediction == answer
    if sid in official:
        value_ok = official[sid]["answer_correct"]
    preserved = sum(1 for f in checked if f["retained"])
    # A count can be right even when the selected reference or witnesses are wrong.
    # Public 14431 asks for an unordered set. 12093 additionally needs a matching
    # direction subject. The two counting questions rank the dependent reference.
    ranks = (r["landmarks"].get("L2") == ref["L2"] if q["answer_kind"] == "count"
             else sorted(targets) == sorted(returned))
    original_check = r.get("answer_validation") or {}
    return dict(sample_id=sid, image_id=iid, label=LABELS[iid], public=sid in official,
                question=q["query"], image_path=info["image_path"], route=r["route"], status=r["status"],
                error=r.get("error"), expected_roles=ref, bound=r["landmarks"], binding_ok=r["landmarks"]==ref,
                ranking_ok=ranks and r["landmarks"]==ref,
                native_ranking_check=original_check.get("ranking_correctness"),
                native_completeness_check=original_check.get("selection_completeness"),
                role_candidates=coverage, expected_answer=answer, answer=prediction, answer_ok=value_ok,
                expected_ids=targets, reported_ids=returned, witness_ok=sorted(targets)==sorted(returned),
                evidence_status=r["evidence_status"], explanation=explanation, edge_source_exact=intact,
                required_facts=checked, required=len(facts), retained=preserved,
                projection_ok=bool(intact and preserved==len(facts)), nodes=len(full["E"]),
                original=len(full["V"]), kept=len(view["V"]) if view is not None else None,
                tokens_full=plan["full_prompt_tokens"], tokens_step1=plan["first_prompt_tokens"],
                tokens_step2=second_tokens, request_count=len(r["actual_completion_attempts"]))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    run = parser.parse_args().run.resolve()
    summary = read(run/"summary.json")
    assert summary["status"] == "live_completed" and summary["model_inference_performed"]
    config = read(run/"config.json")
    assert config["source"]["version_id"]=="focus_dior_xml_gt_v1" and not config["dry_run"]
    official = {r["sample_id"]: r for r in
                read(run/"benchmark_evaluation.json")["groups"]["C_optimized"]["rows"]}
    rows = []
    for sid in config["sample_ids"]:
        d = run/"C_optimized"/"samples"/sid
        r = inspect(d,official,config["source"]["annotations"][sid])
        rows.append(r)
        print(r["label"], r["bound"], r["answer"], r["expected_answer"], r["status"],
              r["reported_ids"], r["retained"], r["required"], r["error"])
    (run/"focus_audit.json").write_text(json.dumps(rows,ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    from render_downstream_focus import render
    render(run, rows)


if __name__ == "__main__":
    main()
