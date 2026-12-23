"""Planner-selected original-image views. Only mapped detections enter extraction."""
import copy
import json
import math
from pathlib import Path

from PIL import Image

from .extraction import checked_bbox
from .spatial_graph import axis_attributes, number
from .trace import save_json, sha256


def render(image, rect):
    with Image.open(image["path"]) as source:
        tile = source.convert("RGB").crop(rect)
    factor = min(4., 1024 / max(tile.size))
    size = tuple(max(1, round(x * factor)) for x in tile.size)
    return tile.resize(size, Image.Resampling.LANCZOS)


def zoom_in(state, args, folder):
    image = state.image
    w, h = image["width"], image["height"]
    if args.get("mode") == "region" and set(args) == {"mode", "roi"}:
        box = checked_bbox(args["roi"], {"width": 1000, "height": 1000})
        x, y, r, b = [v * length / 1000 for v, length in zip(box, (w,h,w,h))]
    elif args.get("mode") == "object" and set(args) <= {"mode", "object_id", "padding_ratio"}:
        x, y, r, b = state.object(args["object_id"])["bbox"]
        pad = args.get("padding_ratio", .5)
        if not number(pad) or not 0 <= pad <= 2:
            raise ValueError("padding_ratio must be in [0,2]")
        dx, dy = (r-x)*pad, (b-y)*pad
        x, y, r, b = max(0,x-dx), max(0,y-dy), min(w,r+dx), min(h,b+dy)
    else:
        raise ValueError("Expected a normalized region or an existing object for zoom_in")
    rect = [math.floor(x), math.floor(y), math.ceil(r), math.ceil(b)]
    if rect == [0,0,w,h] or min(rect[2]-rect[0], rect[3]-rect[1]) < 8:
        raise ValueError("Select a proper subregion at least 8 original pixels on each side")
    tile = render(image, rect)
    path = folder / "zoom.png"
    tile.save(path)
    view = {"path": str(path.resolve()), "sha256": sha256(path), "original_sha256": image["sha256"],
            "width": tile.width, "height": tile.height, "original_xyxy": rect}
    save_json(folder / "view.json", view)
    return view


def project(local, view):
    """Map each axis independently to absorb rounding of the resized dimensions."""
    x, y, r, b = view["original_xyxy"]
    def point(u, v):
        return [x + u*(r-x)/view["width"], y + v*(b-y)/view["height"]]
    detections = copy.deepcopy(local)
    for det in detections:
        box = checked_bbox(det["bbox"], view)
        det["bbox"] = point(*box[:2]) + point(*box[2:])
        if "obb_corners" in det:
            quad = [point(*p) for p in det["obb_corners"]]
            attrs = axis_attributes({"obb_corners": quad}, min_aspect_ratio=0)
            det.update({k: attrs[k] for k in ("obb_corners","axis_orientation_deg","axis_length_px","minor_axis_length_px")})
            # Detector-native rotated boxes are in the immutable local source file.
            det.pop("raw_rbox", None)
    return detections


def bind_local(observation, view, image, raw_path):
    if observation["tool"] not in {"hbb_detect","obb_detect","vlm_perception"}:
        raise ValueError("ZoomIn supports bounding box detections only")
    bound = copy.deepcopy(observation)
    bound.update(image_sha256=image["sha256"], image_size={k:image[k] for k in ("width","height")},
                 zoom_view=view, local_source={"path": str(raw_path.resolve()), "sha256": sha256(raw_path)},
                 detections=project(observation["detections"], view))
    if "image" in bound:
        bound["image"] = image["path"]
    return bound


def validate_view(body, image):
    view = body["zoom_view"]
    checked_bbox(view["original_xyxy"], image)
    if view["original_sha256"] != image["sha256"] or sha256(view["path"]) != view["sha256"]:
        raise ValueError("ZoomIn source or crop changed")
    expected = render(image, view["original_xyxy"])
    with Image.open(view["path"]) as crop:
        if (crop.size != (view["width"],view["height"]) or crop.size != expected.size
                or crop.convert("RGB").tobytes() != expected.tobytes()):
            raise ValueError("ZoomIn pixels differ from the original-image crop")
    raw = Path(body["local_source"]["path"])
    local = json.loads(raw.read_text())
    if (local.get("image_size") != {k:view[k] for k in ("width","height")}
            or local.get("image_sha256", view["sha256"]) != view["sha256"]
            or local.get("image",view["path"]) != view["path"]
            or bind_local(local, view, image, raw) != body):
        raise ValueError("ZoomIn projection or local evidence changed")
    return local
