"""Bounded English grammar. Interpret the complete question before pruning."""
import re

from ..categories import canonical_category
from . import templates as t

_NOUN = r"[a-z]+(?:[ -][a-z]+){0,3}?"
_EXTREME = {
    "leftmost": ("center.0", "min"), "rightmost": ("center.0", "max"),
    "topmost": ("center.1", "min"), "bottommost": ("center.1", "max"),
    "upper": ("center.1", "min"), "lower": ("center.1", "max"),
    "largest": ("attributes.area_px2", "max"), "smallest": ("attributes.area_px2", "min"),
}
_ORDER = "|".join(_EXTREME)
_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def _category(noun):
    noun = noun.replace("service area", "expressway service area") if noun.startswith("service area") else noun
    for spelling in (noun, noun.removesuffix("s")):
        category = canonical_category(spelling)
        if not category.startswith("unmapped:"):
            return category
    raise ValueError(f"Unknown target category {noun}")


def _role(index, noun, order, description=None, **kwargs):
    attribute, sense = _EXTREME[order]
    fields = ("area_px2",) if attribute == "attributes.area_px2" else ("center",)
    role = t._role(f"L{index}", _category(noun), description or f"{order} {noun}", fields)
    role["locator_rule"] = dict(kind="extreme", attribute=attribute, order=sense, **kwargs)
    return role


def _plan(*args, **kwargs):
    result = t._plan(*args, source="english", **kwargs)
    result.update(route_kind="landmarks" if result["roles"] else "candidate_pairs",
                  distinct_pairs=[["L1", "L2"]] if len(result["roles"]) == 2 else [])
    return result


def _operator(op, kind, noun, **kwargs):
    return dict(status="ready", route_kind="spatial_operator", roles=[], constraints=[], answer_kind=kind,
                operator=dict(operation=op, cat=_category(noun), answer_kind=kind, **kwargs))


def parse_english(query):
    q = " ".join(query.lower().split()).rstrip("?.!")
    m = re.fullmatch(rf"(?:find|mark|locate) (?:the )?(all|one|two|three|four|five|[1-9]\d*) ({_NOUN}) "
                     rf"(?:(above|below)(?: and )?)?(?:to the (left|right) of )? *the ({_ORDER}) ({_NOUN})"
                     r"(?: that (?:are|is) (closest|nearest|farthest) (?:to|from) it)?", q)
    if m:
        count, noun, vertical, horizontal, order, ref, rank = m.groups()
        if not (vertical or horizontal) or (count == "all") != (rank is None):
            return None
        k = None if count == "all" else _NUMBERS.get(count) or int(count)
        relations = (t.X if horizontal else ()) + (t.Y if vertical else ()) + (t.DIST if rank else ())
        constraint = dict(t._constraint("L1", relations), directions=[d for d in (vertical, horizontal) if d])
        return _plan("bboxes", [_role(1, ref, order)], _category(noun), [constraint],
                     rank="nearest" if rank in {"closest", "nearest"} else rank, top_k=k,
                     selection="top_k" if rank else "all_matching", target_attrs=("bbox", "center"))

    m = re.fullmatch(rf"how many ({_NOUN}) are in the ((?:expressway )?service area) "
                     r"(?:at|in) the (upper|lower)[ -](left|right)(?: corner)?", q)
    if m:
        noun, region, vertical, horizontal = m.groups()
        other = dict(zip(("attribute", "order"), _EXTREME[vertical]))
        role = _role(1, region, horizontal + "most", f"{vertical} {horizontal} {region}", also_extreme=other)
        constraint = dict(t._constraint("L1", ["center_in_mask"]), predicate="center_in_mask")
        return _plan("count", [role], _category(noun), [constraint], target_attrs=("center",))

    m = re.fullmatch(r"(?:assuming a ground sampling distance of \d+(?:\.\d+)? (?:meters?|metres?|m) (?:per|/) pixel, )?"
                     rf"what is the center-to-center distance between the two ({_NOUN})"
                     r"( with (?:clearly )?visible red wing markings)?,? in (meters|metres|pixels)"
                     r"(?:\? round to (?:two decimal places|the nearest integer))?", q)
    if m:
        noun, marking, unit = m.groups()
        attrs = ["red_wing_markings_visible"] if marking else []
        plan = _plan("distance_px" if unit == "pixels" else "distance_m", [], _category(noun),
                     target_attrs=["center", *attrs], candidate_pair_required=True, selection="measured_pair")
        plan["required_flags"] = attrs
        return plan

    m = re.fullmatch(rf"by how many square pixels is the (lower|upper) ({_NOUN}) larger than the (upper|lower) \2", q)
    if m and m[1] != m[3]:
        roles = [_role(i, m[2], side, category_count=2) for i, side in enumerate((m[1], m[3]), 1)]
        return _plan("area_difference_px2", roles, pairs=[t._pair("L1", "L2", t.AREA)],
                     selection="reference_pair_measurement")

    m = re.fullmatch(rf"use the ({_ORDER}) ({_NOUN}) in the (upper|lower|left|right) half "
                     rf"\(center ([xy]) ([<>]) (\d+(?:\.\d+)?)\) and the ({_ORDER}) ({_NOUN}) "
                     rf"in the entire image as references\. which other ({_NOUN}) is (at most|at least) "
                     r"(\d+(?:\.\d+)?) pixels from each reference"
                     r"(?:\? use euclidean distances between horizontal bounding box centers)?"
                     r"(?:\. return its horizontal bounding box as \[xmin, ymin, xmax, ymax\])?", q)
    if m:
        first, a, half, axis, sign, cutoff, second, b, target, bound, radius = m.groups()
        if axis + sign != {"upper": "y<", "lower": "y>", "left": "x<", "right": "x>"}[half]:
            raise ValueError("Contradictory half and center filter")
        region = dict(attribute="center." + str("xy".index(axis)), op=sign, value=float(cutoff))
        roles = [_role(1, a, first, f"{first} {a} with center {axis} {sign} {cutoff}", filter=region),
                 _role(2, b, second, f"{second} {b} in the entire image")]
        key = "max_distance_px" if bound == "at most" else "min_distance_px"
        constraints = [{**t._constraint(r["role_id"], t.DIST), key: float(radius)} for r in roles]
        return _plan("bboxes", roles, _category(target), constraints, target_attrs=("center", "bbox"),
                     selection="unique_matching")

    m = re.fullmatch(rf"(?:find|mark|locate) the (largest|smallest) ({_NOUN})(?: by (?:mask )?area)?", q)
    if m:
        return _operator("area_extreme", "bboxes", m[2], order="最大" if m[1] == "largest" else "最小")
    m = re.fullmatch(rf"how many ({_NOUN}) are (?:there )?in the image", q)
    if m:
        return _operator("class_count", "count", m[1])
    m = re.fullmatch(rf"(?:find|calculate|what is) the center-to-center distance between the largest and "
                     rf"(?:the )?smallest ({_NOUN})(?: by (?:mask )?area)? in pixels", q)
    if m:
        return _operator("extrema_distance", "distance_px", m[1], metric="dist_center_px")
    return None
