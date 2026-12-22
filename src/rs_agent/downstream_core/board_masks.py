"""Local computations on verified, original-resolution segmentation artifacts."""
from __future__ import annotations

import math
import re
from itertools import combinations

from ..spatial_graph import mask_geometry


def _mask(n, graph):
    attrs = n["attributes"]
    if not attrs.get("mask_path") or not attrs.get("mask_sha256"):
        raise ValueError(f"Missing mask for {n['id']}")
    box, measured, mask = mask_geometry(attrs, graph["metadata"].get("image_size"), return_mask=True)
    if (measured["mask_sha256"] != attrs["mask_sha256"] or measured["area_px2"] != attrs.get("area_px2")
            or box != attrs.get("mask_bbox", n["bbox"])):
        raise ValueError(f"Mask hash, area or extent mismatch for {n['id']}")
    return mask


def point_pairs(query):
    return [(int(x), int(y)) for x, y in re.findall(r"[(（]\s*(-?\d+)\s*[,，]\s*(-?\d+)\s*[)）]", query)]


def connected(query, graph, nodes):
    from scipy import ndimage

    points = point_pairs(query)
    if len(nodes) != 1 or len(points) != 2 or re.search(r"8[- ]connect|八连通", query, re.I):
        raise ValueError("Require a unique region and two explicit four-neighbor query points")
    mask = _mask(nodes[0], graph)
    if not all(0 <= x < mask.shape[1] and 0 <= y < mask.shape[0] for x, y in points):
        raise ValueError("Query point outside the original image")
    labels, _ = ndimage.label(mask, structure=ndimage.generate_binary_structure(2, 1))
    return dict(region=nodes[0]["id"], points_xy=points, connectivity=4,
                components=[int(labels[y, x]) for x, y in points], area_px2=int(mask.sum()))


def _rows(nodes, graph):
    """Connected components of side-by-side, approximately parallel berthing rows."""
    ids = [n["id"] for n in nodes]
    edges = {(e["source"], e["relation"], e["target"]): e["value"]
             for e in graph["V"] if e["relation"] in {"dist_center_px", "axis_angle_difference"}}
    adjacent = {k: set() for k in ids}
    tolerance = graph["metadata"]["policy"]["parallel_tolerance_deg"]
    for a, b in combinations(nodes, 2):
        i, j = a["id"], b["id"]
        angle = edges.get((i, "axis_angle_difference", j), edges.get((j, "axis_angle_difference", i)))
        d = edges.get((i, "dist_center_px", j), edges.get((j, "dist_center_px", i)))
        if angle is None or d is None or any(n["attributes"]["axis_status"] != "valid" for n in (a, b)):
            raise ValueError("Missing reliable pair geometry for ship grouping")
        if angle > tolerance:
            continue
        # A neighbor must be close in HBB-center distance, with little offset
        # along either OBB long axis. These are scale-relative row heuristics.
        widths = [n["attributes"]["minor_axis_length_px"] for n in (a, b)]
        if d > 2 * max(widths):
            continue
        dx, dy = (v - u for u, v in zip(a["center"], b["center"]))
        for n in (a, b):
            theta = math.radians(n["attributes"]["axis_orientation_deg"])
            if abs(dx * math.cos(theta) + dy * math.sin(theta)) > n["attributes"]["axis_length_px"] / 2:
                break
        else:
            adjacent[i].add(j)
            adjacent[j].add(i)
    seen = set()
    for root in ids:
        if root in seen:
            continue
        row, pending = set(), [root]
        while pending:
            k = pending.pop()
            if k not in row:
                row.add(k)
                pending.extend(adjacent[k] - row)
        seen.update(row)
        if len(row) >= 2:
            yield sorted(row)


def _occupancy(ids, nodes, graph):
    import numpy as np
    from scipy.spatial import ConvexHull

    union = _mask(nodes[ids[0]], graph)
    for oid in ids[1:]:
        union |= _mask(nodes[oid], graph)
    # Pixels are unit squares. Only the two end pixels in each occupied
    # scanline can contribute corners to the hull.
    y = np.flatnonzero(union.any(axis=1))
    left = np.argmax(union[y], axis=1)
    right = union.shape[1] - np.argmax(union[y, ::-1], axis=1)
    vertices = np.vstack([np.column_stack((x, y + dy)) for x in (left, right) for dy in (0, 1)])
    hull = float(ConvexHull(vertices).volume)
    area = int(union.sum())
    return dict(ids=ids, union_px2=area, hull_px2=hull, compactness=area / hull)


def compact_groups(query, graph, nodes):
    match = re.search(r"(\d+(?:\.\d+)?|one|一)\s*(?:percentage points?|个百分点)", query, re.I)
    if not match:
        raise ValueError("Specify the compactness tolerance in percentage points")
    pp = 1.0 if match[1].lower() in {"one", "一"} else float(match[1])
    if not 0 <= pp <= 100:
        raise ValueError("Invalid compactness tolerance")
    by_id = {n["id"]: n for n in nodes}
    groups = [_occupancy(row, by_id, graph) for row in _rows(nodes, graph)]
    if not groups:
        raise ValueError("No complete berthing rows with at least two members")
    threshold = max(g["compactness"] for g in groups) - pp / 100
    qualifying_ids = [oid for g in groups if g["compactness"] >= threshold - 1e-12 for oid in g["ids"]]
    return dict(groups=groups, tolerance_pp=pp, threshold=threshold, qualifying_ids=qualifying_ids,
                parallel_tolerance_deg=graph["metadata"]["policy"]["parallel_tolerance_deg"],
                max_width_factor=2, max_axial_offset_fraction=0.5)
