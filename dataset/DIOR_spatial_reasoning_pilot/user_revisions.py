"""Bind reviewed question text to explicit semantics; never regenerate stale wording."""

import copy
import json

from task_plan import bboxes, cat, count, direction, disjoint, extreme, largest, op, parallel, ranked, unique


def apply_user_revisions(base_plans, root):
    rules_path = root / 'question_revision_rules.json'
    if not rules_path.is_file():
        return base_plans
    rules = json.loads(rules_path.read_text())
    source = root / rules['source_file']
    rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
    assert len({row['task_id'] for row in rows}) == len(rows), 'Duplicate reviewed task IDs'
    by_id = {plan['task_id']: copy.deepcopy(plan) for plan in base_plans}
    track, basketball = unique('groundtrackfield'), unique('basketballcourt')
    top_plane = extreme('airplane', 'top')
    right_ship = extreme('ship', 'right')
    river = unique(direction(cat('river_corridor'), unique('dam'), 'above'))
    overrides = {
        'SR03': (bboxes(direction(cat('expresswayservicearea'), unique('overpass'), 'right+above')), 'bboxes'),
        'SR05': (bboxes(ranked(cat('tenniscourt'), basketball, rank='farthest')), 'bboxes'),
        'SR07': (op('boolean_spans_corridor', a=unique('bridge'), b=river), 'boolean'),
        'SR10': (op('pairwise_native_axis', category='bridge', relation='parallel'), 'boolean'),
        'SR11': (bboxes(ranked(direction(cat('baseballfield'), track, 'left+above'), track)), 'bboxes'),
        'SR12': (bboxes(largest(direction(cat('baseballfield'), track, 'left+above'))), 'bboxes'),
        'SR13': (bboxes(ranked(cat('vehicle'), track)), 'bboxes'),
        'SR14': (bboxes(parallel(cat('vehicle'), op('extreme_axis_reference', items=cat('tenniscourt'), comparison_category='vehicle'))), 'bboxes'),
        'SR15': (bboxes(op('rank_area', items=cat('ship'), rank='largest')), 'bboxes'),
        'SR16': (bboxes(parallel(cat('ship'), right_ship)), 'bboxes'),
        'SR17': (bboxes(parallel(cat('vehicle'), op('common_axis', items=cat('basketballcourt')))), 'bboxes'),
        'SR18': (count(direction(cat('basketballcourt'), extreme('vehicle', 'bottom'), 'right+above')), 'count'),
        'SR22': (op('relative_direction', subject=unique(ranked(cat('airplane'), top_plane)), reference=top_plane), 'direction'),
        'SR26': (count(direction(cat('windmill'), extreme('windmill', 'left'), 'right+above')), 'count'),
        'SR27': (bboxes(ranked(direction(cat('vehicle'), right_ship, 'above'), right_ship, k=2, ordered=True)), 'ordered_bboxes'),
        'SR28': (count(parallel(direction(cat('vehicle'), right_ship, 'below'), right_ship)), 'count'),
    }
    decisions = rules['decisions']
    result = []
    for row in rows:
        tid = row['task_id']
        if tid == 'SR02_DISTANCE':
            base = copy.deepcopy(by_id['SR02'])
            base.update(task_id=tid, expression=op('pair_center_distance', items=cat('storagetank')), answer_kind='distance_px')
        else:
            assert tid in by_id, f'Unknown reviewed task ID: {tid}'
            base = by_id[tid]
        expected = rules['expected_user_questions'].get(tid)
        canonical = rules['canonical_question_overrides'].get(tid)
        if row['question'] not in [text for text in [expected, canonical] if text is not None]:
            raise ValueError(f'{tid}: question text changed without a corresponding reviewed semantic update')
        if decisions['delete_task_ids'] is not None and tid in decisions['delete_task_ids']:
            continue
        plan = copy.deepcopy(base)
        plan['question'] = canonical or row['question']
        if tid in overrides:
            plan['expression'], plan['answer_kind'] = copy.deepcopy(overrides[tid])
        plan['source_review_file'] = rules['source_file']
        if tid == 'SR03':
            plan['expected_target_count'] = 1
        if decisions['delete_task_ids'] is None and tid in ['SR04', 'SR05', 'SR06']:
            plan['clarification_required'] = 'Deletion IDs conflict with the still-present reviewed rows.'
        if tid == 'SR02':
            mode = decisions['SR02']
            if mode == 'pending':
                plan['clarification_required'] = 'This reviewed question still asks for both direction and distance.'
            elif mode in ['direction', 'split']:
                plan.update(expression=op('larger_pair_direction', items=cat('storagetank')), answer_kind='direction')
            elif mode == 'distance':
                plan.update(expression=op('pair_center_distance', items=cat('storagetank')), answer_kind='distance_px')
            else:
                raise ValueError(f'Unknown SR02 decision: {mode}')
        if tid == 'SR13':
            mode = decisions['SR13']
            if mode in ['pending', 'hold']:
                plan['clarification_required'] = 'The referenced ground-track field is absent from image 12091.'
            elif mode == 'basketballcourt':
                plan['expression'] = bboxes(ranked(cat('vehicle'), basketball))
            elif mode == 'replace_image':
                plan['image_id'] = decisions['SR13_replacement_image_id']
            else:
                raise ValueError(f'Unknown SR13 decision: {mode}')
        result.append(plan)
    if decisions['SR02'] == 'split' and not any(p['task_id'] == 'SR02_DISTANCE' for p in result):
        index = next(i for i, p in enumerate(result) if p['task_id'] == 'SR02') + 1
        result.insert(index, {'task_id': 'SR02_DISTANCE', 'image_id': '03308',
                             'question': rules['canonical_question_overrides']['SR02_DISTANCE'],
                             'expression': op('pair_center_distance', items=cat('storagetank')), 'answer_kind': 'distance_px',
                             'source_review_file': rules['source_file']})
    return result
