"""Evaluate the model's closed set of node selectors. No relation or query access."""
from __future__ import annotations

from statistics import median

from ..categories import canonical_category
from ..spatial_graph import axis_difference, number
from ..spatial_operators import HORIZONTAL_TOLERANCE_DEG, MIN_AXIS_ASPECT_RATIO

EXTREMA = {
    "leftmost": ("center.0", "min"), "rightmost": ("center.0", "max"),
    "topmost": ("center.1", "min"), "bottommost": ("center.1", "max"),
    "smallest_area": ("attributes.area_px2", "min"),
    "largest_area": ("attributes.area_px2", "max"),
}
# A corner must satisfy both extrema on the entire filtered candidate set.
CORNERS = {
    "top_left": ("topmost", "leftmost"), "top_right": ("topmost", "rightmost"),
    "bottom_left": ("bottommost", "leftmost"), "bottom_right": ("bottommost", "rightmost"),
}
SINGLE = {"unique", *EXTREMA, *CORNERS}
BANDS = {"top_row": (1, min), "bottom_row": (1, max),
         "left_column": (0, min), "right_column": (0, max)}
AXES = {"horizontal_axis": 0, "vertical_axis": 90}
SETS = {"all", "exclude", *BANDS, *AXES}
FILTERS = {"subtype", "color", "part_colors.top"}


def operators(role):
    """Normalize single selectors and ordered expressions to the same operation names."""
    if "operator" in role:
        steps = [role["operator"]]
    else:
        steps = role.get("operators")
    if not isinstance(steps, list) or not steps:
        return []
    ops = []
    for step in steps:
        if isinstance(step, dict) and set(step) == {"op"}:
            step = step["op"]
        if not isinstance(step, str):
            return []
        ops.append(step)
    return ops


def valid_selector(role, *, target=False, allow_set=False):
    required = {"category", "description"}
    if not target:
        required.add("role_id")
    if not isinstance(role, dict) or set(role) - {"filters"} not in (required | {"operator"}, required | {"operators"}):
        return False
    filters = role.get("filters", {})
    ops = operators(role)
    allowed = SINGLE | SETS if target else SINGLE | BANDS.keys() | AXES.keys()
    if allow_set and ops == ["all"]:
        allowed = {"all"}
    return (all(isinstance(role[k], str) and role[k].strip() for k in required)
            and bool(ops) and all(op in allowed for op in ops)
            and "unique" not in ops[:-1]
            and isinstance(filters, dict) and filters.keys() <= FILTERS
            and all(isinstance(v, str) and v.strip() for v in filters.values()))


def _band(nodes, op):
    """Anchor at the outermost center. Do not merge neighboring bands by chaining."""
    axis, extreme = BANDS[op]
    anchor = extreme(n["center"][axis] for n in nodes)
    radius = median(n["bbox"][axis + 2] - n["bbox"][axis] for n in nodes) / 2
    return ([n for n in nodes if abs(n["center"][axis] - anchor) <= radius],
            {"axis": axis, "anchor_px": anchor, "radius_px": radius})


def _axis_filter(nodes, op):
    matches, unknown = [], []
    for node in nodes:
        attrs = node["attributes"]
        angle, ratio = attrs.get("axis_orientation_deg"), attrs.get("axis_aspect_ratio")
        if attrs.get("axis_status") != "valid" or not number(angle) or not number(ratio):
            unknown.append(node["id"])
        elif ratio >= MIN_AXIS_ASPECT_RATIO and axis_difference(angle, AXES[op]) <= HORIZONTAL_TOLERANCE_DEG:
            matches.append(node)
    return matches, unknown


def _category(label):
    if label.casefold() in {"service area", "service-area", "service_area"}:
        return "expressway-service-area"
    if label.casefold() in {"wind turbine", "wind-turbine", "wind_turbine", "windturbine"}:
        return "windmill"
    return canonical_category(label)


def same_category(a, b):
    return _category(a.strip().casefold()) == _category(b.strip().casefold())


def _field(node, path):
    value = node.get("attributes")
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _extrema(nodes, path, order):
    """Preserve ties and reject incomplete measurements across the whole candidate set."""
    values = []
    for node in nodes:
        if path == "attributes.area_px2":
            value = _field(node, "area_px2")
            if type(value) is not int or value <= 0 or _field(node, "area_unit") != "pixel^2":
                raise ValueError("missing_candidate_attribute:" + path)
        else:
            center = node.get("center")
            if not isinstance(center, list) or len(center) != 2 or not all(map(number, center)):
                raise ValueError("missing_candidate_attribute:center")
            value = center[int(path[-1])]
        values.append(value)
    extreme = (min if order == "min" else max)(values)
    return [node for node, value in zip(nodes, values) if value == extreme]


def _ids(nodes):
    return [n["id"] for n in nodes]


def _evaluate(role, nodes, exclude):
    label = role["category"].strip().casefold()
    category = _category(label)
    candidates = [n for n in nodes if _category(n["category"]) == category]
    filters = dict(role.get("filters", {}))
    if label in {"truck", "bus"}:
        if filters.setdefault("subtype", label).casefold() != label:
            return {"category": _ids(candidates), "error": "conflicting_subtype"}
    ops = operators(role)
    audit = {"category": _ids(candidates), "filters": filters, "operators": ops, "steps": []}
    if not candidates:
        return dict(audit, error="no_observed_category")

    filtered, unknown = [], []
    for node in candidates:
        values = {k: _field(node, k) for k in filters}
        if any(isinstance(v, str) and v.strip() and v.casefold() != filters[k].casefold()
               for k, v in values.items()):
            continue
        if any(not isinstance(v, str) or not v.strip() for v in values.values()):
            unknown.append(node["id"])
        else:
            filtered.append(node)
    audit["filtered"] = _ids(filtered)
    if unknown:
        return dict(audit, error="missing_filter_measurement", unknown=unknown)
    result = filtered
    for op in ops:
        if not result:
            return dict(audit, ids=[], error="empty_selection")
        step = {"op": op}
        audit["steps"].append(step)
        if op == "exclude":
            result = [n for n in result if n["id"] not in exclude]
        elif op in BANDS:
            result, params = _band(result, op)
            step.update(params)
        elif op in AXES:
            result, unknown = _axis_filter(result, op)
            if unknown:
                return dict(audit, error="unreliable_axis", unknown=unknown)
        elif op in EXTREMA or op in CORNERS:
            # Corner extrema are simultaneous. Separate steps narrow their input in order.
            source = result
            for name in CORNERS.get(op, (op,)):
                try:
                    matches = _extrema(source, *EXTREMA[name])
                except ValueError as exc:
                    return dict(audit, error=str(exc))
                matching = set(_ids(matches))
                result = [n for n in result if n["id"] in matching]
        step["ids"] = _ids(result)
    audit["ids"] = _ids(result)
    if not result:
        audit["error"] = "empty_selection"
    elif (("role_id" in role and ops != ["all"]) or ops[-1] in SINGLE) and len(result) != 1:
        audit["error"] = "ambiguous_selection"
    return audit


def resolve(semantic, nodes):
    """Return auditable results, including ambiguities for the second planning turn."""
    refs = {ref["role_id"]: _evaluate(ref, nodes, ()) for ref in semantic["references"]}
    sets = {rid: r["ids"] for rid, r in refs.items() if "error" not in r and r["operators"] == ["all"]}
    bindings = {rid: r["ids"][0] for rid, r in refs.items() if "error" not in r and rid not in sets}
    role = semantic["target"]
    if operators(role):
        # Only program-defined tools have executable target selectors.
        target = _evaluate(role, nodes, set(bindings.values()))
    else:
        ids = [n["id"] for n in nodes if same_category(n["category"], role["category"])]
        target = {"category": ids, "ids": ids}
        if not ids:
            target["error"] = "no_observed_category"
    errors = {rid: r["error"] for rid, r in {**refs, "target": target}.items() if "error" in r}
    result = {"references": refs, "target": target, "bindings": bindings, "errors": errors}
    if sets:
        result["set_bindings"] = sets
    return result
