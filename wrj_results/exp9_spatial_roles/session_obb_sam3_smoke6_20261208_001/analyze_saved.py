"""Post-completion, observed-graph-only diagnostics for six fixed OBB/SAM3 tasks.

Never invokes a model or changes a response. The reference here is computed
independently from the actual saved input's measurements *after* the live run,
not the dataset's annotation/answer labels. Native protocol acceptance and the
unchanged official Pilot draft score are reported separately.
"""
from collections import Counter
from pathlib import Path
import datetime
import json
import math
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'wrj_results/exp9_spatial_roles/obb_sam3_smoke6_20261208_001'
DATA = ROOT / 'dataset/DIOR_unified_spatial/obb_sam3_smoke6_20261208_001'
TASKS = ('SR01', 'SR14', 'SR20', 'SR24', 'SR29', 'SR30')
CONDITIONS = ('A_full', 'B_landmark', 'C_optimized')
EXPECTED_TYPES = {'bboxes': 'objects', 'count': 'count',
                  'area_difference_px2': 'number', 'distance_px': 'distance'}
OBSERVED_DISTANCE_TOLERANCE_PX = .05  # Exp9 native numerical-fact tolerance, not GT scoring threshold.


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


class Undetermined(ValueError):
    """The saved measurements do not identify a unique required fact/target."""


def require(condition, message):
    if not condition:
        raise Undetermined(message)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


class Observed:
    def __init__(self, graph):
        self.nodes = {n['id']: n for n in graph['E']}
        self.edges = graph['V']
        self.policy = graph['metadata']['policy']

    def group(self, category):
        return [i for i, n in self.nodes.items() if n['category'] == category]

    def center(self, object_id):
        ctr = self.nodes[object_id]['center']
        require(len(ctr) == 2 and all(finite(x) for x in ctr), f'invalid center: {object_id}')
        return ctr

    def area(self, object_id):
        area = self.nodes[object_id]['attributes'].get('area_px2')
        require(type(area) is int and area > 0, f'no positive measured mask area: {object_id}')
        return area

    def edges_for(self, relation, source, target, *, symmetric=False):
        return [e for e in self.edges if e['relation'] == relation and (
            (e['source'], e['target']) == (source, target) or
            (symmetric and e.get('symmetric') is True and (e['source'], e['target']) == (target, source)))]

    def measured(self, relation, source, target, unit, *, symmetric=False):
        edges = self.edges_for(relation, source, target, symmetric=symmetric)
        require(edges and all(finite(e.get('value')) and e.get('unit') == unit for e in edges),
                f'missing/invalid measured {relation}: {source}->{target}')
        values = [e['value'] for e in edges]
        require(all(math.isclose(v, values[0], rel_tol=0, abs_tol=1e-6) for v in values),
                f'conflicting {relation}: {source}->{target}')
        return values[0]

    def direction(self, relation, source, target):
        sx, sy = self.center(source)
        tx, ty = self.center(target)
        expected = {'left': sx < tx, 'right': sx > tx, 'above': sy < ty, 'below': sy > ty}[relation]
        actual = bool(self.edges_for(relation, source, target))
        require(actual == expected, f'direction fact disagrees with centers: {source} {relation} {target}')
        return actual

    def distance(self, source, target):
        return self.measured('dist_center_px', source, target, 'pixel')

    def angle(self, source, target):
        require(all(self.nodes[i]['attributes'].get('axis_status') == 'valid' for i in (source, target)),
                f'missing/invalid observed axis: {source}/{target}')
        return self.measured('axis_angle_difference', source, target, 'degree', symmetric=True)

    def intersection(self, source, target):
        value = self.measured('intersection_area_px2', source, target, 'pixel^2', symmetric=True)
        require(type(value) is int and 0 <= value <= min(self.area(source), self.area(target)),
                f'invalid observed intersection: {source}/{target}')
        return value


def rank(values, *, largest=False, context):
    require(bool(values), f'no observed candidates: {context}')
    require(all(finite(v) for v in values.values()), f'invalid rank data: {context}')
    best = (max if largest else min)(values.values())
    matches = [i for i, v in values.items() if math.isclose(v, best, rel_tol=0, abs_tol=1e-6)]
    require(len(matches) == 1, f'non-unique observed extremum: {context}: {matches}')
    return matches[0]


def observed_expected(task_id, graph):
    """Only these six exact public question semantics; does not consume model output."""
    g = Observed(graph)
    facts = {}
    try:
        if task_id == 'SR01':
            tanks = g.group('storagetank')
            require(len(tanks) == 2, 'the upper/lower tank pair is not unique')
            ys = {i:g.center(i)[1] for i in tanks}
            upper = rank(ys, context='upper tank'); lower = rank(ys, largest=True, context='lower tank')
            require(g.direction('below', lower, upper), 'missing lower tank direction')
            areas = {i:g.area(i) for i in tanks}
            facts.update(upper_tank=upper, lower_tank=lower, center_y=ys, area_px2=areas)
            expected = areas[lower] - areas[upper]
            facts['calculation'] = {'operation':'subtract', 'operand_ids':[lower, upper]}
        elif task_id == 'SR14':
            courts, vehicles = g.group('tenniscourt'), g.group('vehicle')
            xs = {i:g.center(i)[0] for i in courts}
            ref = rank(xs, largest=True, context='rightmost tennis court')
            angles = {i:g.angle(i, ref) for i in vehicles}
            limit = g.policy['parallel_tolerance_deg']
            expected = [i for i in vehicles if angles[i] <= limit]
            facts.update(reference_tennis_court=ref, tennis_center_x=xs, vehicle_axis_angle_difference_deg=angles,
                         parallel_tolerance_deg=limit, eligible_vehicle_ids=expected)
        elif task_id == 'SR20':
            tanks = g.group('storagetank')
            xs = {i:g.center(i)[0] for i in tanks}
            ref = rank(xs, largest=True, context='rightmost tank')
            candidates = [i for i in tanks if i != ref and g.direction('left', i, ref) and g.direction('below', i, ref)]
            areas = {i:g.area(i) for i in candidates}
            selected = rank(areas, largest=True, context='larger tank to lower left')
            expected = g.distance(selected, ref)
            facts.update(reference_tank=ref, tank_center_x=xs, lower_left_candidate_ids=candidates,
                         candidate_mask_area_px2=areas, selected_tank=selected, center_distance_px=expected)
        elif task_id == 'SR24':
            basketball, courts = g.group('basketballcourt'), g.group('tenniscourt')
            require(len(basketball) == 1, 'basketball landmark not unique')
            ref = basketball[0]
            lower_left = [i for i in courts if g.direction('left', i, ref) and g.direction('below', i, ref)]
            distances = {i:g.distance(i, ref) for i in lower_left}
            axis_ref = rank(distances, context='nearest tennis court to lower left of basketball court')
            above = [i for i in courts if g.direction('above', i, ref)]
            angles = {i:g.angle(i, axis_ref) for i in above}
            limit = g.policy['parallel_tolerance_deg']
            eligible = [i for i in above if angles[i] <= limit]
            expected = len(eligible)
            facts.update(basketball_reference=ref, lower_left_tennis_candidates=lower_left,
                         lower_left_center_distances_px=distances, axis_reference_tennis_court=axis_ref,
                         above_tennis_candidates=above, above_axis_angle_difference_deg=angles,
                         parallel_tolerance_deg=limit, eligible_tennis_ids=eligible)
        elif task_id in ('SR29', 'SR30'):
            regions, vehicles = g.group('expressway-service-area'), g.group('vehicle')
            require(len(regions) == 2, 'the upper/lower service area pair is not unique')
            ys = {i:g.center(i)[1] for i in regions}
            upper = rank(ys, context='upper service area'); lower = rank(ys, largest=True, context='lower service area')
            require(g.direction('below', lower, upper), 'missing lower service area direction')
            areas = {i:g.area(i) for i in vehicles}
            region = upper if task_id == 'SR29' else lower
            overlap = {i:g.intersection(i, region) for i in vehicles}
            facts.update(upper_service_area=upper, lower_service_area=lower, service_area_center_y=ys,
                         vehicle_mask_area_px2=areas, tested_service_area=region,
                         vehicle_intersection_area_px2=overlap)
            if task_id == 'SR29':
                candidates = [i for i in vehicles if overlap[i] == areas[i]]
                distances = {i:g.distance(i, lower) for i in candidates}
                selected = rank(distances, context='inside upper service area, nearest to lower area')
                facts.update(inside_upper_vehicle_ids=candidates, candidate_center_distance_to_lower_px=distances)
            else:
                candidates = [i for i in vehicles if overlap[i] == 0]
                selected = rank({i:areas[i] for i in candidates}, largest=True,
                                context='larger vehicle disjoint from lower service area')
                facts.update(disjoint_lower_vehicle_ids=candidates)
            expected = [selected]
            facts.update(selected_vehicle=selected, selected_vehicle_bbox=g.nodes[selected]['bbox'])
        else:
            raise Undetermined(f'No observed-only evaluator for {task_id}')
    except Undetermined as exc:
        return {'status':'undetermined', 'reason':str(exc), 'facts':facts, 'answer':None}
    return {'status':'determined', 'facts':facts, 'answer':expected}


def no_duplicate_keys(pairs):
    d = {}
    for key, value in pairs:
        if key in d:
            raise ValueError(f'duplicate key: {key}')
        d[key] = value
    return d


def reject_constant(value):
    raise ValueError(f'nonfinite JSON constant: {value}')


def parse_raw(content, kind):
    if not isinstance(content, str):
        return None, 'no_answer_request_or_response', None
    text = content.strip()
    fence = re.fullmatch(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```', text, flags=re.S|re.I)
    if fence:
        text = fence.group(1)
    try:
        raw = json.loads(text, object_pairs_hook=no_duplicate_keys, parse_constant=reject_constant)
    except (TypeError, ValueError):
        return None, 'invalid_json', None
    if not isinstance(raw, dict):
        return None, 'invalid_json_object', raw
    format_status = 'single_json_fence' if fence else 'json'
    if raw.get('answer_type') != EXPECTED_TYPES[kind]:
        format_status += '+answer_type_mismatch'
    answer = raw.get('answer')
    if answer is None:
        return None, 'null_answer', raw
    if kind == 'bboxes':
        valid = isinstance(answer, list) and all(isinstance(x, str) for x in answer) and len(set(answer)) == len(answer)
    elif kind == 'distance_px':
        valid = finite(answer) and answer >= 0
    else:
        valid = type(answer) is int and (answer >= 0 or kind == 'area_difference_px2')
    return (answer, format_status, raw) if valid else (None, 'invalid_answer_value', raw)


def observed_match(answer, expected, kind, nodes):
    if expected['status'] != 'determined':
        return None
    if answer is None:
        return False
    target = expected['answer']
    if kind == 'bboxes':
        return (isinstance(answer, list) and all(isinstance(i, str) and i in nodes for i in answer)
                and len(answer) == len(set(answer)) and set(answer) == set(target))
    if kind == 'distance_px':
        return finite(answer) and math.isclose(answer, target, rel_tol=0, abs_tol=OBSERVED_DISTANCE_TOLERANCE_PX)
    return type(answer) is int and answer == target


def raw_final(result):
    for step in result.get('steps', []):
        if step['stage'] == 'answer' and step.get('response'):
            choices = step['response'].get('choices', [])
            if choices:
                return choices[0].get('message', {}).get('content')
    return None


def summarize(cases, condition, tasks):
    rows = [cases[t]['conditions'][condition] for t in tasks]
    measured = [r for r in rows if r['raw_observed_graph_match'] is not None]
    eligible = [r for r in rows if r['pilot_draft_correct'] is not None]
    return {'samples':len(rows), 'observed_graph_determined_samples':len(measured),
            'raw_observed_graph_matches':sum(r['raw_observed_graph_match'] is True for r in measured),
            'verified_observed_graph_matches':sum(r['verified_observed_graph_match'] is True for r in measured),
            'native_accepted':sum(r['native_accepted'] for r in rows),
            'pilot_draft_eligible':len(eligible), 'pilot_draft_correct':sum(r['pilot_draft_correct'] is True for r in eligible),
            'pilot_draft_accuracy':sum(r['pilot_draft_correct'] is True for r in eligible)/len(eligible) if eligible else None,
            'statuses':dict(Counter(r['status'] for r in rows)),
            'logical_input_tokens':sum(r['composed_input_tokens'] for r in rows),
            'physical_input_tokens':sum(r['physical_input_tokens'] for r in rows)}


def main():
    # Must not compute observed reference facts or read any score before live completion.
    summary = read(RUN/'summary.json')
    if summary.get('status') != 'live_completed' or summary.get('model_inference_performed') is not True:
        raise RuntimeError('Refusing all observation/score analysis until model live run is completed')
    evaluation = read(RUN/'benchmark_evaluation.json')
    if evaluation.get('gold_read_after_all_selected_conditions') is not True:
        raise RuntimeError('Missing completed benchmark evaluation provenance')
    queries = [json.loads(line) for line in (DATA/'queries.jsonl').read_text(encoding='utf-8').splitlines()]
    assert tuple(q['task_id'] for q in queries) == TASKS
    graphs = {r['image_id']:r['TEXT'] for r in map(json.loads, (DATA/'graphs.jsonl').read_text(encoding='utf-8').splitlines())}
    cases = {}
    for c in CONDITIONS:
        rows = evaluation['groups'][c]['rows']
        assert [r['sample_id'] for r in rows] == [q['sample_id'] for q in queries]
        for row, query in zip(rows, queries):
            tid, sid = query['task_id'], query['sample_id']
            folder = RUN/c/'samples'/sid
            inp, result = read(folder/'input_record.json'), read(folder/'result.json')
            graph = graphs[query['image_id']]
            assert inp['query'] == query and inp['TEXT'] == graph and result['sample_id'] == sid
            view = result.get('TEXT_star')
            if tid not in cases:
                cases[tid] = {'sample_id':sid, 'image_id':query['image_id'], 'query':query['query'],
                              'answer_kind':query['answer_kind'], 'measurement_sources':graph['metadata']['measurement_sources'],
                              'graph_nodes':len(graph['E']), 'graph_edges':len(graph['V']),
                              'observed_reference':observed_expected(tid, graph), 'conditions':{}}
            case = cases[tid]
            raw = raw_final(result)
            answer, parse_status, raw_dict = parse_raw(raw, query['answer_kind'])
            nodes = {n['id']:n for n in graph['E']}
            accepted = result['status'] == 'completed'
            attempts = result['actual_completion_attempts']
            req = [{'stage':a['stage'], 'prompt_tokens':a['prompt_tokens_local'], 'actual_api_call':a['actual_api_call'],
                    'finish_reason':a.get('finish_reason'), 'usage':a.get('usage') if a['actual_api_call'] else a.get('source_usage')}
                   for a in attempts]
            ref = case['observed_reference']
            case['conditions'][c] = {'route':result['route'], 'status':result['status'], 'error':result.get('error'),
                                     'landmarks':result.get('landmarks'), 'locator_validation':result.get('locator_validation'),
                                     'answer_validation':result.get('answer_validation'), 'native_accepted':accepted,
                                     'verified_answer':result.get('answer'), 'raw_answer':answer, 'raw_answer_format':parse_status,
                                     'raw_observed_graph_match':observed_match(answer, ref, query['answer_kind'], nodes),
                                     'verified_observed_graph_match':observed_match(result.get('answer') if accepted else None,
                                                                                     ref, query['answer_kind'], nodes),
                                     'raw_model_witnesses':{k:raw_dict[k] for k in ('witness_ids','subject_id','reference_id','calculation','reference_ids')
                                                            if isinstance(raw_dict,dict) and k in raw_dict},
                                     'pilot_draft_score_status':row['score_status'], 'pilot_draft_correct':row['correct'],
                                     'pilot_draft_scored':row['correct'] is not None,
                                     'subgraph_nodes':len(view['E']) if view is not None else None,
                                     'subgraph_edges':len(view['V']) if view is not None else None,
                                     'requests':req, 'composed_input_tokens':sum(a['prompt_tokens'] for a in req),
                                     'physical_input_tokens':sum(a['prompt_tokens'] for a in req if a['actual_api_call']),
                                     'projection_transport':(result.get('projection_audit') or {}).get('transport'),
                                     'raw_final_content':raw}
    groups = {c:{'all':summarize(cases, c, TASKS),
                 'obb':summarize(cases, c, ('SR14','SR24')),
                 'sam3':summarize(cases, c, ('SR01','SR20','SR29','SR30'))} for c in CONDITIONS}
    review = {'status':'completed','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope':'Post-run observed-graph facts only. No model responses repaired or re-scored against a changed draft. Observed raw answer match ignores evidence and answer_type envelope errors, requires an unambiguous well-typed answer value, and records the format mismatch separately. OBB thresholds, mask area/intersection and center distances exclusively from the original native graph. This is not ground-truth accuracy. Native accepted status and unchanged eligible Pilot draft score are separate; unscored drafts are not counted as wrong.',
              'observed_distance_tolerance_px':OBSERVED_DISTANCE_TOLERANCE_PX,'physical_usage':summary.get('session_physical_usage'),
              'groups':groups,'cases':cases}
    out = RUN/'modality_review.json'
    with out.open('x', encoding='utf-8') as f:
        json.dump(review, f, ensure_ascii=False, indent=2, allow_nan=False); f.write('\n')
    for c, g in groups.items():
        print(c, {k:g['all'][k] for k in ('raw_observed_graph_matches','verified_observed_graph_matches','observed_graph_determined_samples', 'native_accepted','pilot_draft_eligible','pilot_draft_correct')})
    for t, case in cases.items():
        print(t, 'observed_expected=', case['observed_reference']['answer'],
              [(c, r['status'], r['raw_answer'], r['raw_observed_graph_match'], r['pilot_draft_score_status'])
               for c, r in case['conditions'].items()])
    print('saved', out)


if __name__ == '__main__':
    main()
