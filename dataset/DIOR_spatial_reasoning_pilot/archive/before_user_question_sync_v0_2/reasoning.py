"""Execute private question expressions against source annotations and real masks."""

from __future__ import annotations

import math
from collections.abc import Iterator

import cv2
import numpy as np


class InvalidCandidate(ValueError):
    """A referring expression or selection does not support an unambiguous task."""


OP_BRANCHES = {
    'category': {'semantic'}, 'extreme': {'position'}, 'bboxes': {'position'},
    'filter_direction': {'position', 'direction'},
    'rank_distance': {'position', 'distance'}, 'center_distance': {'position', 'distance'},
    'quadrant': {'position', 'direction'},
    'area_difference': {'area'}, 'rank_area': {'area'},
    'larger_pair_relation': {'area', 'position', 'direction', 'distance'},
    'filter_axis': {'orientation'}, 'boolean_axis': {'orientation'},
    'filter_inside': {'containment'}, 'regions_containing': {'containment'},
    'filter_disjoint': {'disjoint'}, 'boolean_disjoint': {'disjoint'},
    'filter_partial': {'overlap'}, 'boolean_partial': {'overlap'},
    'intersection_area': {'area', 'overlap'},
}


def expressions(value) -> Iterator[dict]:
    if isinstance(value, dict):
        if 'op' in value:
            yield value
        for child in value.values():
            yield from expressions(child)
    elif isinstance(value, list):
        for child in value:
            yield from expressions(child)


def branches(expression):
    return set().union(*(OP_BRANCHES.get(item['op'], set()) for item in expressions(expression)))


def potential_outputs(expression, scene):
    """Conservative candidates, retaining rejected peers for annotation completeness."""
    name = expression['op']
    if name == 'category':
        return {n['id'] for n in scene['objects'] + scene['supplemental_regions']
                if n['category'] == expression['category']}
    if 'items' in expression:
        return potential_outputs(expression['items'], scene)
    raise ValueError(f'Expression does not return entities: {name}')


def required_masks(expression, scene):
    required = set()
    for item in expressions(expression):
        name = item['op']
        if name in ['rank_area', 'larger_pair_relation']:
            required |= potential_outputs(item['items'], scene)
        elif name in ['area_difference', 'boolean_disjoint', 'boolean_partial', 'intersection_area']:
            required |= potential_outputs(item['a'], scene) | potential_outputs(item['b'], scene)
        elif name in ['filter_partial', 'filter_disjoint']:
            required |= potential_outputs(item['items'], scene) | potential_outputs(item['reference'], scene)
        elif name == 'filter_inside':
            required |= potential_outputs(item['items'], scene) | potential_outputs(item['region'], scene)
        elif name == 'regions_containing':
            required |= potential_outputs(item['items'], scene) | potential_outputs(item['subject'], scene)
    # A supplemental region's position must also come from its real mask, never a guide box.
    supplemental = {n['id'] for n in scene['supplemental_regions']}
    for item in expressions(expression):
        if item['op'] == 'category':
            required |= potential_outputs(item, scene) & supplemental
    return required


class Evaluator:
    def __init__(self, scene, masks):
        self.scene = scene
        self.nodes = scene['objects'] + scene['supplemental_regions']
        self.masks = masks
        self.trace = []

    @staticmethod
    def single(value):
        if isinstance(value, list):
            if len(value) != 1:
                raise InvalidCandidate(f'Reference is not unique: {[n["id"] for n in value]}')
            return value[0]
        return value

    @staticmethod
    def center(node):
        if node.get('center') is None:
            raise InvalidCandidate(f'Region geometry is not available: {node["id"]}')
        return node['center']

    def mask(self, node):
        oid = self.single(node)['id']
        if oid not in self.masks:
            raise InvalidCandidate(f'Missing mask: {oid}')
        return self.masks[oid]

    def area(self, node):
        return int(np.count_nonzero(self.mask(node)))

    def distance(self, a, b):
        return math.dist(self.center(a), self.center(b))

    def axis_relation(self, a, b, relation):
        for node in [a, b]:
            if node.get('orientation_status') != 'source_matched' or node.get('axis_aspect_ratio', 0) < 1.5:
                raise InvalidCandidate(f'Ambiguous or unmatched long axis: {node["id"]}')
        delta = abs(a['axis_orientation_deg'] - b['axis_orientation_deg'])
        delta = min(delta, 180 - delta)
        deviation = delta if relation == 'parallel' else abs(90 - delta)
        if abs(deviation - 10) < 5:
            raise InvalidCandidate(f'Axis relation near tolerance boundary: {deviation}')
        self.trace.append({'operation': 'axis_relation', 'a': a['id'], 'b': b['id'],
                           'relation': relation, 'undirected_angle_deg': delta})
        return deviation <= 10

    def topology(self, a, b, relation):
        am, bm = self.mask(a), self.mask(b)
        intersection = int(np.count_nonzero(am & bm))
        a_only, b_only = int(np.count_nonzero(am & ~bm)), int(np.count_nonzero(bm & ~am))
        if relation == 'inside':
            value = a_only == 0
        elif relation == 'disjoint':
            value = intersection == 0
        elif relation == 'partial':
            value = intersection > 0 and a_only > 0 and b_only > 0
        else:
            raise ValueError(relation)
        evidence = {'operation': 'topology', 'a': a['id'], 'b': b['id'], 'relation': relation,
                    'intersection_px': intersection, 'a_only_px': a_only, 'b_only_px': b_only,
                    'value': value}
        if value and relation == 'disjoint':
            gap = float(cv2.distanceTransform((~bm).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[am].min())
            evidence['minimum_foreground_center_gap_px'] = gap
            if gap < 3:
                raise InvalidCandidate('Touching or nearly touching masks need replacement/review')
        if value and relation == 'inside':
            interior = float(cv2.distanceTransform(bm.astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[am].min())
            evidence['minimum_interior_margin_px'] = interior
            if interior < 3:
                raise InvalidCandidate('Containment too close to region boundary')
        if value and relation == 'partial':
            threshold = max(25, .01 * min(self.area(a), self.area(b)))
            if min(intersection, a_only, b_only) < threshold:
                raise InvalidCandidate('Partial overlap is too close to containment/disjointness')
        self.trace.append(evidence)
        return value

    @staticmethod
    def quadrant(dx, dy):
        if min(abs(dx), abs(dy)) < 8:
            raise InvalidCandidate('A center is too close to a direction boundary')
        return ('左' if dx < 0 else '右') + ('上方' if dy < 0 else '下方')

    def evaluate(self, expression):
        name = expression['op']
        ev = self.evaluate
        if name == 'category':
            value = [n for n in self.nodes if n['category'] == expression['category']]
        elif name == 'unique':
            value = self.single(ev(expression['items']))
        elif name == 'extreme':
            items = ev(expression['items'])
            axis = 0 if expression['side'] in ['left', 'right'] else 1
            descending = expression['side'] in ['right', 'bottom']
            items = sorted(items, key=lambda n: self.center(n)[axis], reverse=descending)
            if len(items) < 2:
                raise InvalidCandidate('An extreme reference must have same-class alternatives')
            gap = abs(self.center(items[0])[axis] - self.center(items[1])[axis])
            if gap < 20:
                raise InvalidCandidate(f'Near-tied extreme reference: {gap} px')
            value = items[0]
            self.trace.append({'operation': 'extreme_margin', 'side': expression['side'],
                               'resolved_id': value['id'], 'runner_up_gap_px': gap})
        elif name == 'filter_direction':
            reference = self.single(ev(expression['reference']))
            candidates = [n for n in ev(expression['items']) if n['id'] != reference['id']]
            value = []
            for candidate in candidates:
                dx = self.center(candidate)[0] - self.center(reference)[0]
                dy = self.center(candidate)[1] - self.center(reference)[1]
                flags = {'left': dx < 0, 'right': dx > 0, 'above': dy < 0, 'below': dy > 0}
                for side in expression['direction'].split('+'):
                    margin = abs(dx if side in ['left', 'right'] else dy)
                    if margin < 8:
                        raise InvalidCandidate(f'Direction axis margin too small: {candidate["id"]} {margin}')
                if all(flags[side] for side in expression['direction'].split('+')):
                    value.append(candidate)
        elif name == 'rank_distance':
            reference = self.single(ev(expression['reference']))
            candidates = [n for n in ev(expression['items']) if n['id'] != reference['id']]
            k = expression['k']
            if len(candidates) <= k:
                raise InvalidCandidate('A distance ranking must reject at least one eligible candidate')
            ranked = sorted([(self.distance(n, reference), n) for n in candidates],
                            key=lambda pair: pair[0], reverse=expression['rank'] == 'farthest')
            cutoff_gap = abs(ranked[k - 1][0] - ranked[k][0])
            threshold = max(10, .05 * min(ranked[k - 1][0], ranked[k][0]))
            if cutoff_gap < threshold:
                raise InvalidCandidate(f'Distance cutoff is too small: {cutoff_gap} < {threshold}')
            if expression.get('ordered'):
                for (d1, _), (d2, _) in zip(ranked[:k], ranked[1:k]):
                    if abs(d1 - d2) < max(10, .05 * min(d1, d2)):
                        raise InvalidCandidate('Selected distances are too close for a stable ordering')
            value = [node for _, node in ranked[:k]]
            self.trace.append({'operation': 'distance_ranking', 'reference_id': reference['id'],
                               'distances_px': [[node['id'], d] for d, node in ranked],
                               'cutoff_gap_px': cutoff_gap})
        elif name == 'rank_area':
            items = ev(expression['items'])
            if len(items) < 2:
                raise InvalidCandidate('Area comparison needs at least two candidates')
            ranked = sorted([(self.area(n), n) for n in items], key=lambda pair: pair[0], reverse=True)
            if (ranked[0][0] - ranked[1][0]) / ranked[1][0] < .2:
                raise InvalidCandidate('Area contrast is below the pilot selection margin')
            value = [ranked[0][1]]
            self.trace.append({'operation': 'area_ranking', 'areas_px2': [[n['id'], a] for a, n in ranked]})
        elif name == 'filter_axis':
            reference = self.single(ev(expression['reference']))
            value = [n for n in ev(expression['items']) if n['id'] != reference['id']
                     and self.axis_relation(n, reference, expression['relation'])]
        elif name == 'filter_inside':
            region = self.single(ev(expression['region']))
            value = [n for n in ev(expression['items']) if n['id'] != region['id'] and self.topology(n, region, 'inside')]
        elif name == 'regions_containing':
            subject = self.single(ev(expression['subject']))
            value = [n for n in ev(expression['items']) if self.topology(subject, n, 'inside')]
        elif name in ['filter_disjoint', 'filter_partial']:
            reference = self.single(ev(expression['reference']))
            relation = 'disjoint' if name == 'filter_disjoint' else 'partial'
            value = [n for n in ev(expression['items']) if n['id'] != reference['id'] and self.topology(n, reference, relation)]
        elif name in ['boolean_disjoint', 'boolean_partial']:
            a, b = self.single(ev(expression['a'])), self.single(ev(expression['b']))
            value = {'value': self.topology(a, b, 'disjoint' if name == 'boolean_disjoint' else 'partial')}
        elif name == 'boolean_axis':
            value = {'value': self.axis_relation(self.single(ev(expression['a'])), self.single(ev(expression['b'])), expression['relation'])}
        elif name == 'intersection_area':
            a, b = self.single(ev(expression['a'])), self.single(ev(expression['b']))
            area = int(np.count_nonzero(self.mask(a) & self.mask(b)))
            if area == 0:
                raise InvalidCandidate('The question presupposes a nonempty intersection')
            value = {'area_px2': area}
            self.trace.append({'operation': 'intersection_area', 'a': a['id'], 'b': b['id'], 'area_px2': area})
        elif name == 'area_difference':
            a, b = self.single(ev(expression['a'])), self.single(ev(expression['b']))
            aa, ba = self.area(a), self.area(b)
            if aa <= ba or (aa - ba) / ba < .2:
                raise InvalidCandidate('The question presupposes a clearly larger lower tank')
            value = {'area_difference_px2': aa - ba}
            self.trace.append({'operation': 'area_difference', 'a': a['id'], 'b': b['id'], 'areas_px2': [aa, ba]})
        elif name == 'larger_pair_relation':
            items = ev(expression['items'])
            if len(items) != 2:
                raise InvalidCandidate('This question requires exactly two tanks')
            items = sorted(items, key=lambda n: self.area(n), reverse=True)
            a, b = items
            if (self.area(a) - self.area(b)) / self.area(b) < .2:
                raise InvalidCandidate('The tank areas are too similar')
            value = {'direction': self.quadrant(self.center(a)[0] - self.center(b)[0], self.center(a)[1] - self.center(b)[1]),
                     'distance_px': round(self.distance(a, b), 2)}
            self.trace.append({'operation': 'larger_pair', 'larger_id': a['id'], 'smaller_id': b['id']})
        elif name == 'center_distance':
            a, b = self.single(ev(expression['a'])), self.single(ev(expression['b']))
            distance = self.distance(a, b)
            value = {'distance_px': round(distance, 2)}
            self.trace.append({'operation': 'center_distance', 'a': a['id'], 'b': b['id'], 'unrounded_distance_px': distance})
        elif name == 'quadrant':
            subject, reference = self.single(ev(expression['subject'])), self.single(ev(expression['reference']))
            value = {'direction': self.quadrant(self.center(subject)[0] - self.center(reference)[0], self.center(subject)[1] - self.center(reference)[1])}
        elif name == 'count':
            items = ev(expression['items'])
            if not items:
                raise InvalidCandidate('Empty-target counting question must be replaced')
            value = {'count': len(items)}
        elif name == 'bboxes':
            items = ev(expression['items'])
            if not items:
                raise InvalidCandidate('Empty-target localization question must be replaced')
            value = {'bboxes': [n['bbox'] for n in items]}
        else:
            raise ValueError(name)

        if isinstance(value, dict) and 'id' in value:
            result_summary = value['id']
        elif isinstance(value, list):
            result_summary = [n['id'] for n in value]
        else:
            result_summary = value
        self.trace.append({'operation': name, 'result': result_summary})
        return value
