"""Extensible graph from HBB, OBB and original-resolution instance masks.

Image coordinates have x rightwards and y downwards. Axes are undirected,
modulo 180 degrees; a pair's axis angle is always in [0, 90]. No parallel or
perpendicular labels are emitted by this producer.
Mask areas are foreground-pixel counts, with strict greater/less comparison
edges. Equal areas produce no comparison edge. Arithmetic is left to downstream.
"""
from __future__ import annotations

import copy
import itertools
import json
import math
from pathlib import Path
from zipfile import BadZipFile

from .geometry import build_edges, fuse_observations
from .trace import sha256

SCHEMA_VERSION = "spatial_v2"
SHAPE_VALUES = frozenset({"rectangular", "oval", "circular", "triangular", "irregular", "other"})
PREVIOUS_GRAPH_REVISION = "multi_measurement_center_v1"
BOUNDARY_GRAPH_REVISION = "multi_measurement_hbb_center_v2"
CENTER_ONLY_GRAPH_REVISION = "multi_measurement_hbb_center_only_v3"
GRAPH_REVISION = "multi_measurement_hbb_obb_center_v4"
CENTER_GRAPH_REVISIONS = {BOUNDARY_GRAPH_REVISION, CENTER_ONLY_GRAPH_REVISION, GRAPH_REVISION}
CENTER_ONLY_GRAPH_REVISIONS = {CENTER_ONLY_GRAPH_REVISION, GRAPH_REVISION}
CENTER_CONVENTION = "HBB midpoint when observed; otherwise primary measured bbox midpoint"
BOX_CENTER_CONVENTION = "HBB midpoint > OBB envelope midpoint > visual HBB midpoint > derived mask bbox midpoint"
LOCALIZATION_BBOX_PRIORITY = "hbb > obb_envelope > vlm_bbox > derived_mask_extent"
DISTANCE_CONVENTION = "original-image Euclidean distance between HBB-based object centers only"
MASK_DISTANCE_CONVENTION = "minimum Euclidean distance between foreground pixel centers"
CENTER_IN_MASK_CONVENTION = "floor original-image center coordinates; foreground pixel membership"
DEFAULT_POLICY = {"min_axis_aspect_ratio": 0, "parallel_tolerance_deg": 10.0,
                  "perpendicular_tolerance_deg": 10.0}
SYSTEM_TEMPLATE = "根据原始问题和完整 spatial_v2 场景图推理；不得编造对象或测量值。"
AREA_RELATIONS = {"area_greater_than", "area_less_than"}
TOOL_ORDER = {"vlm_perception": -1, "hbb_detect": 0, "obb_detect": 1, "segment_objects": 2}
LOCALIZATION_TOOL_ORDER = ("hbb_detect", "obb_detect", "vlm_perception", "segment_objects")
CENTER_DIRECTION = "subject center compared strictly to reference center"
LEGACY_DIRECTION = "subject center strictly outside reference bbox boundary"
MASK_SYMMETRIC_RELATIONS = {"mask_disjoint", "mask_partial_overlap", "mask_intersects"}
MASK_RELATIONS = MASK_SYMMETRIC_RELATIONS | {"mask_inside", "mask_contains"}
MASK_METRICS = {"intersection_area_px2", "mask_iou", "mask_coverage_fraction"}


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def noncenter_distance_relation(relation):
    return relation.startswith("dist_") and relation != "dist_center_px"


def localization_tool(by_tool):
    """Use observed box geometry for placement; masks supply their own area."""
    return next(tool for tool in LOCALIZATION_TOOL_ORDER if tool in by_tool)


def policy_values(policy=None):
    result = {**DEFAULT_POLICY, **(policy or {})}
    if set(result) != set(DEFAULT_POLICY):
        raise ValueError("Unknown spatial policy key")
    minimum = result["min_axis_aspect_ratio"]
    if not number(minimum) or (minimum != 0 and minimum <= 1):
        raise ValueError("min_axis_aspect_ratio must be 0 (accept all valid OBB axes) or greater than 1")
    for name in ("parallel_tolerance_deg", "perpendicular_tolerance_deg"):
        if not number(result[name]) or not 0 <= result[name] < 45:
            raise ValueError(name + " must be in [0,45)")
    return result


def axis_difference(a, b):
    if not number(a) or not number(b):
        raise ValueError("Axis angles must be finite numbers")
    delta = abs(a - b) % 180
    return min(delta, 180 - delta)


def axis_attributes(detection, min_aspect_ratio=DEFAULT_POLICY["min_axis_aspect_ratio"]):
    """Recompute axes from original corners, retaining uncertain measurements."""
    quad = detection.get("obb_corners")
    if quad is None:
        return {"axis_status": "missing", "axis_reason": "obb_corners_missing"}
    if (not isinstance(quad, list) or len(quad) != 4
            or any(not isinstance(p, list) or len(p) != 2 or not all(number(v) for v in p) for p in quad)):
        raise ValueError("obb_corners must contain four finite 2D points")
    vectors = [(quad[(i + 1) % 4][0] - p[0], quad[(i + 1) % 4][1] - p[1]) for i, p in enumerate(quad)]
    lengths = [math.hypot(*v) for v in vectors]
    cross = [vectors[i][0] * vectors[(i + 1) % 4][1] - vectors[i][1] * vectors[(i + 1) % 4][0] for i in range(4)]
    if min(lengths) <= 0 or not (all(v > 0 for v in cross) or all(v < 0 for v in cross)):
        raise ValueError("OBB corners must be ordered and form a nondegenerate convex quadrilateral")
    major = max(range(4), key=lambda i: lengths[i])
    angle = math.degrees(math.atan2(vectors[major][1], vectors[major][0])) % 180
    supplied = detection.get("axis_orientation_deg")
    if supplied is not None and (not number(supplied) or axis_difference(supplied, angle) > 1e-4):
        raise ValueError("Supplied axis angle disagrees with OBB corners")
    ratio = max(lengths) / min(lengths)
    flag = detection.get("axis_orientation_ambiguous", False)
    if type(flag) is not bool:
        raise ValueError("axis_orientation_ambiguous must be boolean")
    # Zero is the explicit experiment policy: every geometrically valid OBB
    # supplies an undirected longest-edge axis. Preserve the original tool's
    # ambiguity flag for provenance, but do not use it as an exclusion gate.
    ambiguous = min_aspect_ratio != 0 and (ratio < min_aspect_ratio or flag)
    return {"obb_corners": copy.deepcopy(quad), "axis_orientation_deg": angle,
            "axis_length_px": max(lengths), "minor_axis_length_px": min(lengths),
            "axis_aspect_ratio": ratio, "axis_status": "ambiguous" if ambiguous else "valid",
            "axis_reason": "near_square_or_tool_flagged" if ambiguous else None,
            "tool_axis_ambiguous": flag}


def obb_nodes(observations):
    """Use the latest successful OBB observation only; do not merge tool types."""
    latest = [o for o in observations if o.get("tool") == "obb_detect" and o.get("status") == "ok"]
    return fuse_observations(latest[-1:])


def spatial_observation(observations):
    """Compatibility helper: latest specialized measurement, or HBB fallback."""
    return next((o for o in reversed(observations)
                 if o.get("tool") in {"obb_detect", "segment_objects"} and o.get("status") == "ok"),
                next((o for o in reversed(observations)
                      if o.get("tool") == "hbb_detect" and o.get("status") == "ok"), None))


def spatial_observations(observations):
    """Latest successful observation per tool, independent of invocation order."""
    latest = {o["tool"]: o for o in observations
              if o.get("tool") in TOOL_ORDER and o.get("status") == "ok"}
    return [latest[tool] for tool in TOOL_ORDER if tool in latest]


def spatial_nodes(observations, iou_threshold=0.5):
    """Retain every latest detection; associate same-class boxes one-to-one."""
    return fuse_observations(spatial_observations(observations), iou_threshold=iou_threshold,
                             prefer_latest_geometry=True)


def mask_geometry(detection, image_size, *, return_mask=False):
    """Recount a tool's binary NPZ mask; never substitute box area or fill holes."""
    import numpy as np

    if (not isinstance(image_size, dict) or set(image_size) != {"width", "height"}
            or any(type(v) is not int or v <= 0 for v in image_size.values())):
        raise ValueError("Segmentation requires the original image width/height")
    path = detection.get("mask_path")
    if not isinstance(path, str) or not path.strip() or Path(path).suffix != ".npz":
        raise ValueError("Segmentation requires a tool-produced binary NPZ mask_path")
    try:
        with np.load(path, allow_pickle=False) as artifact:
            mask = artifact["mask"]
        if mask.ndim != 2 or mask.shape != (image_size["height"], image_size["width"]):
            raise ValueError("Mask dimensions disagree with the original image")
        if mask.dtype not in (np.dtype("bool"), np.dtype("uint8")) or not np.all((mask == 0) | (mask == 1)):
            raise ValueError("Tool masks must be boolean/uint8 with foreground 1 and background 0")
        area = int(np.count_nonzero(mask))
        if area == 0:
            raise ValueError("An instance mask must contain foreground pixels")
        reported = detection.get("mask_area_px")
        if reported is not None and (type(reported) is not int or reported != area):
            raise ValueError("Tool-reported area disagrees with its saved mask")
        ys, xs = np.nonzero(mask)
        box = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        attrs = {"area_px2": area, "area_unit": "pixel^2", "mask_path": path,
                 "mask_sha256": sha256(path)}
        return (box, attrs, mask.astype(bool, copy=False)) if return_mask else (box, attrs)
    except (OSError, KeyError, TypeError, EOFError, BadZipFile) as error:
        raise ValueError("Cannot read the segmentation mask: " + str(error)) from error


def area_edges(entities):
    """All measured objects are compared, including objects of different classes."""
    measured = sorted((n for n in entities if "area_px2" in n["attributes"]), key=lambda n: n["id"])
    edges = []
    for a, b in itertools.combinations(measured, 2):
        aa, ba = a["attributes"]["area_px2"], b["attributes"]["area_px2"]
        if aa == ba:
            continue
        larger, smaller = (a, b) if aa > ba else (b, a)
        edges.extend([{"source": larger["id"], "relation": "area_greater_than", "target": smaller["id"]},
                      {"source": smaller["id"], "relation": "area_less_than", "target": larger["id"]}])
    return edges


def mask_relation_values(intersection, source_area, target_area):
    """Pixel-set semantics only, not claims about unobserved/semantic regions."""
    return {"mask_inside": intersection == source_area,
            "mask_contains": intersection == target_area,
            "mask_intersects": intersection > 0,
            "mask_disjoint": intersection == 0,
            "mask_partial_overlap": 0 < intersection < min(source_area, target_area)}


def bridge_span_value(bridge, corridor, angle):
    """Bank-to-bank centerline test for supplied bridge/corridor footprints.

    Use the pilot's half-pixel sampling, reliable-axis and 3px margin convention.
    Return None (no edge) when the visible bridge does not give a reliable line.
    A mere nonzero intersection never establishes spanning.
    """
    import numpy as np

    yy, xx = np.nonzero(bridge)
    if (xx.min() == 0 or yy.min() == 0 or xx.max() == bridge.shape[1] - 1
            or yy.max() == bridge.shape[0] - 1):
        return None  # image clipping may hide a bridge endpoint
    radians = math.radians(angle)
    u = np.array([math.cos(radians), math.sin(radians)])
    normal = np.array([-u[1], u[0]])
    points = np.column_stack([xx + .5, yy + .5])
    along, across = points @ u, points @ normal
    samples = np.arange(along.min(), along.max() + .001, .5)
    line = samples[:, None] * u + np.median(across) * normal
    px, py = np.floor(line[:, 0]).astype(int), np.floor(line[:, 1]).astype(int)
    valid = (px >= 0) & (px < bridge.shape[1]) & (py >= 0) & (py < bridge.shape[0])
    if not valid.all() or bridge[py, px].mean() < .95:
        return None
    hits = corridor[py, px]
    for index in (0, -1):
        x, y = px[index], py[index]
        # Reject endpoints within <3 pixels of the opposite bank label.
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx * dx + dy * dy >= 9:
                    continue
                a, b = x + dx, y + dy
                if not (0 <= a < corridor.shape[1] and 0 <= b < corridor.shape[0]):
                    return None
                if corridor[b, a] != hits[index]:
                    return None
    transitions = np.flatnonzero(hits[1:] != hits[:-1]) + 1
    spans = bool(not hits[0] and not hits[-1] and hits.any() and len(transitions) == 2)
    if spans and min(transitions[0], transitions[1] - transitions[0], len(hits) - transitions[1]) * .5 < 3:
        return None
    return spans


def mask_edges(entities, masks, *, extended=True, historical_mask_distance=False):
    """Measure all pairs of actual instance masks, including cross-category pairs."""
    import numpy as np

    edges = []
    measured = sorted((n for n in entities if n["id"] in masks), key=lambda n: n["id"])
    if extended:
        for index, a in enumerate(measured):
            aid = a["id"]
            for subject in entities:
                if subject["id"] == aid:
                    continue
                x, y = map(math.floor, subject["center"])
                inside = 0 <= y < masks[aid].shape[0] and 0 <= x < masks[aid].shape[1] and bool(masks[aid][y, x])
                edges.append({"source": subject["id"], "relation": "center_in_mask", "target": aid,
                              "value": inside})
            if not historical_mask_distance or index + 1 == len(measured):
                continue
            from scipy.ndimage import distance_transform_edt
            distances = distance_transform_edt(~masks[aid])
            for b in measured[index + 1:]:
                x1, y1, x2, y2 = b["bbox"]
                gap = float(distances[y1:y2, x1:x2][masks[b["id"]][y1:y2, x1:x2]].min())
                edges.append({"source": aid, "relation": "dist_mask_px", "target": b["id"],
                              "value": round(gap, 6), "unit": "pixel", "symmetric": True})
    for a, b in itertools.combinations(measured, 2):
        aid, bid = a["id"], b["id"]
        aa, ba = a["attributes"]["area_px2"], b["attributes"]["area_px2"]
        abox, bbox = a["attributes"].get("mask_bbox", a["bbox"]), b["attributes"].get("mask_bbox", b["bbox"])
        x1, y1 = max(abox[0], bbox[0]), max(abox[1], bbox[1])
        x2, y2 = min(abox[2], bbox[2]), min(abox[3], bbox[3])
        intersection = (int(np.count_nonzero(masks[aid][y1:y2, x1:x2] & masks[bid][y1:y2, x1:x2]))
                        if x1 < x2 and y1 < y2 else 0)
        edges.extend([
            {"source": aid, "relation": "intersection_area_px2", "target": bid,
             "value": intersection, "unit": "pixel^2", "symmetric": True},
            {"source": aid, "relation": "mask_iou", "target": bid,
             "value": intersection / (aa + ba - intersection), "unit": "fraction", "symmetric": True},
            {"source": aid, "relation": "mask_coverage_fraction", "target": bid,
             "value": intersection / aa, "unit": "fraction"},
            {"source": bid, "relation": "mask_coverage_fraction", "target": aid,
             "value": intersection / ba, "unit": "fraction"},
        ])
        for relation, applies in mask_relation_values(intersection, aa, ba).items():
            if applies:
                edge = {"source": aid, "relation": relation, "target": bid}
                if relation in MASK_SYMMETRIC_RELATIONS:
                    edge["symmetric"] = True
                edges.append(edge)
                if relation in {"mask_inside", "mask_contains"}:
                    edges.append({"source": bid, "relation": "mask_contains" if relation == "mask_inside" else "mask_inside",
                                  "target": aid})
        for bridge, corridor in ((a, b), (b, a)):
            if (bridge["category"] == "bridge" and corridor["category"] == "river_corridor"
                    and bridge["attributes"]["axis_status"] == "valid"):
                value = bridge_span_value(masks[bridge["id"]], masks[corridor["id"]],
                                          bridge["attributes"]["axis_orientation_deg"])
                if value is not None:
                    edges.append({"source": bridge["id"], "relation": "bridge_spans_corridor",
                                  "target": corridor["id"], "value": value})
    return edges


def build_spatial_graph(nodes, *, policy=None, measurement_source=None, measurement_sources=None,
                        image_size=None, iou_threshold=0.5, graph_revision=GRAPH_REVISION):
    if graph_revision not in CENTER_GRAPH_REVISIONS | {PREVIOUS_GRAPH_REVISION}:
        raise ValueError("Unknown graph revision")
    extended = graph_revision in CENTER_GRAPH_REVISIONS
    center_only = graph_revision in CENTER_ONLY_GRAPH_REVISIONS
    box_geometry = graph_revision == GRAPH_REVISION
    policy = policy_values(policy)
    observed_tools = {m["tool"] for n in nodes for m in n.get("measurements", [])}
    if not observed_tools <= set(TOOL_ORDER) or measurement_source not in (None, "fused", *TOOL_ORDER):
        raise ValueError("Unknown spatial measurement source")
    if measurement_sources is None:
        measurement_sources = sorted(observed_tools or ({measurement_source} if measurement_source in TOOL_ORDER else set()),
                                     key=TOOL_ORDER.__getitem__)
    if (not isinstance(measurement_sources, list) or any(t not in TOOL_ORDER for t in measurement_sources)
            or len(set(measurement_sources)) != len(measurement_sources)
            or not observed_tools <= set(measurement_sources)):
        raise ValueError("Invalid spatial measurement sources")
    measurement_sources = sorted(measurement_sources, key=TOOL_ORDER.__getitem__)
    if measurement_source not in (None, "fused") and measurement_sources != [measurement_source]:
        raise ValueError("measurement_source disagrees with actual measurement sources")
    if not number(iou_threshold) or not 0 < iou_threshold <= 1:
        raise ValueError("Invalid spatial association IoU threshold")
    source = measurement_sources[0] if len(measurement_sources) == 1 else ("fused" if measurement_sources else "none")
    entities = []
    masks = {}
    for node in nodes:
        measurements = node.get("measurements", [])
        by_tool = {m["tool"]: m["detection"] for m in measurements}
        if not measurements or len(by_tool) != len(measurements) or not set(by_tool) <= set(measurement_sources):
            raise ValueError("Each spatial node requires at most one measurement per source tool")
        association_primary = max(by_tool, key=TOOL_ORDER.__getitem__)
        primary = localization_tool(by_tool) if box_geometry else association_primary
        detection = by_tool[primary]
        if any(node["category"] != d["category"] for d in by_tool.values()):
            raise ValueError("Object category disagrees with its source measurement")
        if not box_geometry and node["bbox"] != by_tool[association_primary]["bbox"]:
            raise ValueError("Object geometry disagrees with its historical association measurement")
        box = copy.deepcopy(detection["bbox"] if box_geometry else node["bbox"])
        # Only actual OBB corners supply rotation; HBB aspect ratio is not an axis.
        attrs = axis_attributes(by_tool.get("obb_detect", {}), policy["min_axis_aspect_ratio"])
        if "segment_objects" in by_tool:
            mask_box, area_attrs, mask = mask_geometry(by_tool["segment_objects"], image_size, return_mask=True)
            attrs.update(area_attrs)
            masks[node["id"]] = mask
            if box_geometry:
                attrs["mask_bbox"] = mask_box
                if primary == "segment_objects":
                    box = mask_box
            else:
                box = mask_box
        if box_geometry and node["bbox"] not in (by_tool[association_primary]["bbox"], box):
            raise ValueError("Object geometry disagrees with its association or localization measurement")
        attrs["confidence"] = detection["confidence"]
        center_box = by_tool["hbb_detect"]["bbox"] if extended and not box_geometry and "hbb_detect" in by_tool else box
        entities.append({"id": node["id"], "category": node["category"], "bbox": box,
                         "center": [(center_box[0] + center_box[2]) / 2, (center_box[1] + center_box[3]) / 2],
                         "attributes": attrs,
                         "provenance": {"tool": primary, "source_id": detection["source_id"],
                                        "measurements": [{"tool": t, "source_id": d["source_id"],
                                                          "bbox": copy.deepcopy(d["bbox"]), "confidence": d["confidence"]}
                                                         for t, d in sorted(by_tool.items(), key=lambda item: TOOL_ORDER[item[0]])]}})
    edges = []
    for edge in build_edges(entities, direction_mode="center", use_node_centers=extended, historical_box_distance=not center_only):
        item = {"source": edge[0], "relation": edge[1], "target": edge[2]}
        if len(edge) == 4:
            item.update(value=edge[3], unit="pixel")
        edges.append(item)
    valid = sorted((n for n in entities if n["attributes"]["axis_status"] == "valid"), key=lambda n: n["id"])
    for a, b in itertools.combinations(valid, 2):
        edges.append({"source": a["id"], "relation": "axis_angle_difference", "target": b["id"],
                      "value": axis_difference(a["attributes"]["axis_orientation_deg"], b["attributes"]["axis_orientation_deg"]),
                      "unit": "degree", "symmetric": True})
    edges.extend(area_edges(entities))
    if masks:
        edges.extend(mask_edges(entities, masks, extended=extended, historical_mask_distance=graph_revision == BOUNDARY_GRAPH_REVISION))
    graph = {"schema_version": SCHEMA_VERSION, "E": entities, "V": edges,
             "metadata": {"measurement_source": source, "measurement_sources": measurement_sources,
                          "graph_revision": graph_revision,
                          "association": {"method": "same_category_one_to_one_bbox_iou", "iou_threshold": iou_threshold,
                                          "unmatched": "retained_without_missing_measurements"},
                          "bbox_priority": LOCALIZATION_BBOX_PRIORITY if box_geometry else "segment_mask_extent > obb_envelope > hbb",
                          "scope": "all_detected_objects",
                          "axis_convention": "image x-right y-down; undirected modulo 180 degrees",
                          "direction_convention": CENTER_DIRECTION,
                          "distance_convention": DISTANCE_CONVENTION if center_only else "original-image pixels; dist_box_px is center-to-box",
                          "policy": policy, "upstream_coverage": "unknown"}}
    if extended:
        graph["metadata"]["center_convention"] = BOX_CENTER_CONVENTION if box_geometry else CENTER_CONVENTION
    if "segment_objects" in measurement_sources:
        graph["metadata"].update(image_size=copy.deepcopy(image_size),
                                 area_definition="visible foreground pixels; holes preserved; no occlusion completion",
                                 topology_definition="predicted foreground pixel sets only; intersection includes zero; IoU is intersection/union; coverage is intersection/source area",
                                 area_comparison={"scope": "all_measured_objects", "comparison": "strict",
                                                  "equal_areas": "no_edge"})
        if extended:
            graph["metadata"]["center_in_mask_convention"] = CENTER_IN_MASK_CONVENTION
        if graph_revision == BOUNDARY_GRAPH_REVISION:
            graph["metadata"]["mask_distance_convention"] = MASK_DISTANCE_CONVENTION
    validate_spatial_graph(graph)
    return graph


def rebuild_historical_spatial_graph(nodes, *, policy=None, measurement_source="obb_detect", image_size=None):
    """Audit saved pre-fusion spatial_v2 runs under their original contract.

    Only the run validator uses this. New inference always uses the full graph.
    """
    historical_policy = {"min_axis_aspect_ratio": 1.5, **(policy or {})}
    graph = build_spatial_graph(nodes, policy=historical_policy, measurement_source=measurement_source,
                                image_size=image_size, graph_revision=PREVIOUS_GRAPH_REVISION)
    old_edges = []
    for edge in build_edges(graph["E"], historical_box_distance=True):
        item = {"source": edge[0], "relation": edge[1], "target": edge[2]}
        if len(edge) == 4:
            item.update(value=edge[3], unit="pixel")
        old_edges.append(item)
    old_edges.extend(e for e in graph["V"] if e["relation"] == "axis_angle_difference" or e["relation"] in AREA_RELATIONS)
    graph["V"] = old_edges
    for n in graph["E"]:
        n["provenance"].pop("measurements")
    for key in ("measurement_sources", "graph_revision", "association", "bbox_priority", "topology_definition"):
        graph["metadata"].pop(key, None)
    graph["metadata"]["direction_convention"] = LEGACY_DIRECTION
    validate_spatial_graph(graph)
    return graph


def make_spatial_record(sample_id, question, graph, system_template=SYSTEM_TEMPLATE):
    return {"id": sample_id, "messages": [
        {"role": "system", "content": system_template},
        {"role": "user", "content": json.dumps({"query": question, "TEXT": graph}, ensure_ascii=False,
                                                 allow_nan=False, separators=(",", ":"))}]}


def validate_spatial_graph(graph, width=None, height=None):
    """Validate known measurements and preserve extension attributes/relations.

    Missing relationships remain missing evidence. Provenance completeness of
    produced graphs is separately checked against saved observations.
    """
    # Reject non-JSON/nonfinite values anywhere, including future extensions.
    json.dumps(graph, ensure_ascii=False, allow_nan=False)
    if not isinstance(graph, dict) or graph.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Expected spatial_v2 graph")
    if not isinstance(graph.get("E"), list) or not isinstance(graph.get("V"), list):
        raise ValueError("E and V must be lists")
    metadata = graph.get("metadata")
    if not isinstance(metadata, dict) or not isinstance(metadata.get("policy"), dict):
        raise ValueError("Spatial graph requires metadata.policy")
    policy = policy_values(metadata["policy"])
    convention = metadata.get("direction_convention", LEGACY_DIRECTION)
    if convention not in {CENTER_DIRECTION, LEGACY_DIRECTION}:
        raise ValueError("Unknown direction convention")
    sources = metadata.get("measurement_sources")
    extended = metadata.get("graph_revision") in CENTER_GRAPH_REVISIONS
    center_only = metadata.get("graph_revision") in CENTER_ONLY_GRAPH_REVISIONS
    box_geometry = metadata.get("graph_revision") == GRAPH_REVISION
    expected_center = BOX_CENTER_CONVENTION if box_geometry else CENTER_CONVENTION
    if extended and (sources is None or metadata.get("center_convention") != expected_center):
        raise ValueError("Missing HBB center measurement convention")
    if box_geometry and metadata.get("bbox_priority") != LOCALIZATION_BBOX_PRIORITY:
        raise ValueError("Current localization geometry must prioritize HBB and OBB")
    if center_only and (metadata.get("distance_convention") != DISTANCE_CONVENTION or "mask_distance_convention" in metadata):
        raise ValueError("Current graph requires the center-only distance convention")
    if sources is not None:
        if (not isinstance(sources, list) or any(t not in TOOL_ORDER for t in sources)
                or len(set(sources)) != len(sources)
                or metadata.get("measurement_source") != (sources[0] if len(sources) == 1 else ("fused" if sources else "none"))):
            raise ValueError("Invalid graph measurement sources")
    consumed = set()
    by_id = {}
    for node in graph["E"]:
        if not isinstance(node, dict):
            raise ValueError("Entity must be an object")
        identifier, category, box = node.get("id"), node.get("category"), node.get("bbox")
        if not isinstance(identifier, str) or not identifier or identifier in by_id:
            raise ValueError("Entity IDs must be unique nonempty strings")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Entity requires a category")
        if not isinstance(box, list) or len(box) != 4 or not all(number(v) for v in box):
            raise ValueError("bbox requires four finite numbers")
        if not (0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
            raise ValueError("Invalid bbox extent")
        if width is not None and (box[2] > width or box[3] > height):
            raise ValueError("bbox lies outside the image")
        center = node.get("center")
        if not isinstance(center, list) or len(center) != 2 or not all(number(v) for v in center):
            raise ValueError("Invalid node center")
        center_box = box
        attrs = node.get("attributes")
        if not isinstance(attrs, dict):
            raise ValueError("Entity requires extensible attributes")
        if "shape" in attrs and (not isinstance(attrs["shape"], str) or attrs["shape"] not in SHAPE_VALUES):
            raise ValueError("shape must be a canonical intrinsic shape label; omit it when unknown")
        if "part_colors" in attrs:
            colors = attrs["part_colors"]
            if not isinstance(colors, dict) or not colors or any(
                    not isinstance(part, str) or not part.isidentifier() or not isinstance(color, str)
                    or not color.strip() or len(color) > 160 for part, color in colors.items()):
                raise ValueError("part_colors requires named parts with visible colors; omit unknown parts")
        if sources is not None:
            provenance = node.get("provenance")
            measurements = provenance.get("measurements") if isinstance(provenance, dict) else None
            if not isinstance(measurements, list) or not measurements:
                raise ValueError("Entity requires source measurements")
            by_tool = {}
            for m in measurements:
                if not isinstance(m, dict) or set(m) != {"tool", "source_id", "bbox", "confidence"}:
                    raise ValueError("Invalid measurement provenance")
                tool, sid, measured_box = m["tool"], m["source_id"], m["bbox"]
                if (tool not in sources or tool in by_tool or not isinstance(sid, str) or not sid
                        or (tool, sid) in consumed):
                    raise ValueError("Duplicate or unknown source measurement")
                if (not isinstance(measured_box, list) or len(measured_box) != 4
                        or not all(number(v) for v in measured_box)
                        or not 0 <= measured_box[0] < measured_box[2]
                        or not 0 <= measured_box[1] < measured_box[3]
                        or not ((tool == "vlm_perception" and m["confidence"] is None)
                                or (tool != "vlm_perception" and number(m["confidence"]) and 0 <= m["confidence"] <= 1))):
                    raise ValueError("Invalid measurement geometry/confidence")
                if width is not None and (measured_box[2] > width or measured_box[3] > height):
                    raise ValueError("Source measurement lies outside image")
                consumed.add((tool, sid))
                by_tool[tool] = m
            primary = localization_tool(by_tool) if box_geometry else max(by_tool, key=TOOL_ORDER.__getitem__)
            if (provenance.get("tool") != primary or provenance.get("source_id") != by_tool[primary]["source_id"]
                    or attrs.get("confidence") != by_tool[primary]["confidence"]
                    or (primary != "segment_objects" and box != by_tool[primary]["bbox"])):
                raise ValueError("Entity primary geometry/source disagrees with measurements")
            if ("area_px2" in attrs) != ("segment_objects" in by_tool):
                raise ValueError("Area requires an actual Segment measurement")
            if "obb_detect" not in by_tool and "obb_corners" in attrs:
                raise ValueError("Axis requires an actual OBB measurement")
            if extended and not box_geometry and "hbb_detect" in by_tool:
                center_box = by_tool["hbb_detect"]["bbox"]
        if any(not math.isclose(v, (center_box[i] + center_box[i + 2]) / 2, abs_tol=1e-6)
               for i, v in enumerate(center)):
            raise ValueError("center disagrees with measured reference bbox midpoint")
        if "area_px2" in attrs:
            area = attrs["area_px2"]
            if type(area) is not int or area <= 0 or attrs.get("area_unit") != "pixel^2":
                raise ValueError("Mask area must be a positive integer foreground-pixel count in pixel^2")
            mask_box = attrs.get("mask_bbox") if box_geometry else box
            if (not isinstance(mask_box, list) or len(mask_box) != 4 or not all(number(v) for v in mask_box)
                    or not 0 <= mask_box[0] < mask_box[2] or not 0 <= mask_box[1] < mask_box[3]
                    or (width is not None and (mask_box[2] > width or mask_box[3] > height))):
                raise ValueError("Mask area requires its measured mask extent")
            if box_geometry and primary == "segment_objects" and box != mask_box:
                raise ValueError("Derived localization bbox disagrees with mask extent")
            if area > (mask_box[2] - mask_box[0]) * (mask_box[3] - mask_box[1]):
                raise ValueError("Mask area exceeds its bounding-box extent")
            if not isinstance(attrs.get("mask_path"), str) or not attrs["mask_path"].strip():
                raise ValueError("Mask area requires its artifact path")
            digest = attrs.get("mask_sha256")
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError("Mask area requires its artifact SHA256")
        derived = axis_attributes({**attrs, "axis_orientation_ambiguous": attrs.get("tool_axis_ambiguous", False)}, policy["min_axis_aspect_ratio"])
        for key, expected in derived.items():
            value = attrs.get(key)
            if number(expected):
                if not number(value) or not math.isclose(value, expected, abs_tol=1e-5, rel_tol=1e-8):
                    raise ValueError("Axis attribute disagrees with OBB: " + key)
            elif value != expected:
                raise ValueError("Axis attribute disagrees with OBB: " + key)
        by_id[identifier] = node
    geometry = {(e[0], e[1], e[2]): e for e in build_edges(graph["E"], direction_mode="center" if convention == CENTER_DIRECTION else "box", use_node_centers=extended, historical_box_distance=not center_only)}
    intersections = {}
    for edge in graph["V"]:
        if isinstance(edge, dict) and edge.get("relation") == "intersection_area_px2":
            a, b = edge.get("source"), edge.get("target")
            if not isinstance(a, str) or not isinstance(b, str):
                raise ValueError("Intersection endpoints must be IDs")
            intersections[tuple(sorted((a, b)))] = edge.get("value")
    seen = set()
    for edge in graph["V"]:
        if not isinstance(edge, dict):
            raise ValueError("Relations must be objects")
        source, relation, target = edge.get("source"), edge.get("relation"), edge.get("target")
        if not all(isinstance(v, str) and v for v in (source, relation, target)):
            raise ValueError("Relation requires string source/relation/target")
        if source not in by_id or target not in by_id or source == target:
            raise ValueError("Relation endpoints must exist and differ")
        if center_only and noncenter_distance_relation(relation):
            raise ValueError("Current graph supports only center-to-center distance measurements")
        key = (source, relation, target)
        if relation in {"axis_angle_difference", "intersection_area_px2", "mask_iou", "dist_mask_px"} | MASK_SYMMETRIC_RELATIONS:
            key = (*sorted((source, target)), relation)
        if key in seen:
            raise ValueError("Duplicate relation")
        seen.add(key)
        if relation in {"parallel", "perpendicular", "same_heading", "different_heading"}:
            raise ValueError("OBB graph must not contain inferred relation judgements")
        if relation in AREA_RELATIONS:
            a, b = by_id[source]["attributes"].get("area_px2"), by_id[target]["attributes"].get("area_px2")
            if a is None or b is None:
                raise ValueError("Area comparison requires two measured mask areas")
            if not (a > b if relation == "area_greater_than" else a < b):
                raise ValueError("Area relation contradicts foreground-pixel counts")
            if set(edge) != {"source", "relation", "target"}:
                raise ValueError("Area comparison edges contain only source/relation/target")
        elif relation in MASK_RELATIONS | MASK_METRICS:
            a = by_id[source]["attributes"].get("area_px2")
            b = by_id[target]["attributes"].get("area_px2")
            intersection = intersections.get(tuple(sorted((source, target))))
            if a is None or b is None or type(intersection) is not int or not 0 <= intersection <= min(a, b):
                raise ValueError("Mask relation requires a valid intersection of two measured masks")
            if relation == "intersection_area_px2":
                if set(edge) != {"source", "relation", "target", "value", "unit", "symmetric"} or edge.get("unit") != "pixel^2" or edge.get("symmetric") is not True:
                    raise ValueError("Invalid intersection area edge")
            elif relation in {"mask_iou", "mask_coverage_fraction"}:
                symmetric = relation == "mask_iou"
                expected = intersection / (a + b - intersection) if symmetric else intersection / a
                keys = {"source", "relation", "target", "value", "unit"} | ({"symmetric"} if symmetric else set())
                if (set(edge) != keys or edge.get("unit") != "fraction" or (symmetric and edge.get("symmetric") is not True)
                        or not number(edge.get("value")) or not math.isclose(edge["value"], expected, abs_tol=1e-8)):
                    raise ValueError("Mask ratio contradicts intersection and areas")
            else:
                symmetric = relation in MASK_SYMMETRIC_RELATIONS
                keys = {"source", "relation", "target"} | ({"symmetric"} if symmetric else set())
                if (set(edge) != keys or (symmetric and edge.get("symmetric") is not True)
                        or not mask_relation_values(intersection, a, b)[relation]):
                    raise ValueError("Mask topology contradicts intersection and areas")
        elif relation == "dist_mask_px":
            intersection = intersections.get(tuple(sorted((source, target))))
            value = edge.get("value")
            if (metadata.get("mask_distance_convention") != MASK_DISTANCE_CONVENTION
                    or any("area_px2" not in by_id[i]["attributes"] for i in (source, target))
                    or type(intersection) is not int or intersection < 0
                    or set(edge) != {"source", "relation", "target", "value", "unit", "symmetric"}
                    or edge.get("unit") != "pixel" or edge.get("symmetric") is not True
                    or not number(value) or value < 0 or (value == 0) != (intersection > 0)
                    or (intersection == 0 and value < 1)):
                raise ValueError("Invalid measured mask gap")
        elif relation == "center_in_mask":
            x, y = map(math.floor, by_id[source]["center"])
            x1, y1, x2, y2 = by_id[target]["attributes"].get("mask_bbox", by_id[target]["bbox"])
            if ("area_px2" not in by_id[target]["attributes"] or not extended
                    or metadata.get("center_in_mask_convention") != CENTER_IN_MASK_CONVENTION
                    or set(edge) != {"source", "relation", "target", "value"}
                    or type(edge.get("value")) is not bool
                    or (edge["value"] and not (x1 <= x < x2 and y1 <= y < y2))):
                raise ValueError("Invalid measured center-in-mask membership")
        elif relation == "berthed_at":
            provenance = edge.get("provenance")
            if (set(edge) != {"source", "relation", "target", "value", "provenance"}
                    or by_id[source]["category"] != "ship" or by_id[target]["category"] != "harbor"
                    or type(edge.get("value")) is not bool or not isinstance(provenance, dict)
                    or provenance.get("tool") != "vlm_perception"
                    or not isinstance(provenance.get("source_id"), str) or not provenance["source_id"]):
                raise ValueError("Berth attribution requires an actual visual ship-to-harbor observation")
        elif relation == "bridge_spans_corridor":
            bridge, corridor = by_id[source], by_id[target]
            intersection = intersections.get(tuple(sorted((source, target))))
            if (set(edge) != {"source", "relation", "target", "value"} or type(edge.get("value")) is not bool
                    or bridge["category"] != "bridge" or corridor["category"] != "river_corridor"
                    or bridge["attributes"]["axis_status"] != "valid"
                    or "area_px2" not in bridge["attributes"] or "area_px2" not in corridor["attributes"]
                    or intersection is None or (edge["value"] and not 0 < intersection < bridge["attributes"]["area_px2"])):
                raise ValueError("Spanning requires compatible bridge axis and corridor/bridge mask evidence")
        elif relation == "axis_angle_difference":
            a, b = by_id[source]["attributes"], by_id[target]["attributes"]
            if a["axis_status"] != "valid" or b["axis_status"] != "valid":
                raise ValueError("Angle relation requires two reliable axes")
            expected = axis_difference(a["axis_orientation_deg"], b["axis_orientation_deg"])
            if (edge.get("unit") != "degree" or edge.get("symmetric") is not True
                    or not number(edge.get("value")) or not math.isclose(edge["value"], expected, abs_tol=1e-5)):
                raise ValueError("Angle relation contradicts object axes")
        elif relation in {"left", "right", "above", "below", "dist_center_px", "dist_box_px"}:
            expected = geometry.get((source, relation, target))
            if expected is None:
                raise ValueError("Direction relation contradicts bbox geometry")
            if len(expected) == 4 and (edge.get("unit") != "pixel" or not number(edge.get("value"))
                                       or not math.isclose(edge["value"], expected[3], abs_tol=1e-5)):
                raise ValueError("Distance relation contradicts bbox geometry")


def center_distance_view(graph):
    """Expose only center-distance facts for new inference on validated graphs.

    Historical graphs retain their original metadata, nodes and edge dicts.
    When historical localization differs from observed box geometry, the caller
    needs a fresh graph from the original measurements before performing inference.
    """
    validate_spatial_graph(graph)
    for n in graph["E"]:
        measurements = {m["tool"]: m for m in n.get("provenance", {}).get("measurements", [])}
        if measurements:
            source = localization_tool(measurements)
            box = measurements[source]["bbox"] if source != "segment_objects" else n["attributes"].get("mask_bbox", n["bbox"])
            if n["bbox"] != box or any(not math.isclose(n["center"][i], (box[i]+box[i+2])/2, abs_tol=1e-6) for i in range(2)):
                raise ValueError(f"Historical localization differs from HBB/OBB geometry for {n['id']}; rebuild the graph")
    retained = [e for e in graph["V"] if not noncenter_distance_relation(e["relation"])]
    return graph if len(retained) == len(graph["V"]) else {**graph, "V": retained}

