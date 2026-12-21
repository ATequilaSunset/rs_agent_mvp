"""Object-only evidence state. No pairwise relations or answer selection live here."""
from __future__ import annotations

import copy
import math
from pathlib import Path

from .geometry import _iou
from .lae_dino import HBB_QUERY_CATEGORY_ADAPTERS, hbb_vocabulary, resolve_hbb_query
from .spatial_graph import LOCALIZATION_BBOX_PRIORITY, SHAPE_VALUES, TOOL_ORDER, axis_attributes, localization_tool, mask_geometry, number, policy_values
from .trace import sha256
from .task_evidence import OCCUPANCY_VALUES, is_occupancy_host
from .vehicle_refinement import validate_refinement_body

# Use one scalar path per part so missing values, conflicts and sources are
# tracked independently. Graph export nests these paths under part_colors.
PART_COLOR_REGIONS = {
    "airplane": {"tail": "the tail fin and tail markings at the rear, excluding fuselage and main wings"},
}
PART_COLOR_FIELDS = frozenset(f"part_colors.{part}" for parts in PART_COLOR_REGIONS.values() for part in parts)
APPEARANCE = frozenset({"color", "fuselage_color", "material", "visible_condition", "shape"}) | PART_COLOR_FIELDS
REQUIRED_ATTRIBUTES = APPEARANCE | {"bbox", "center", "mask", "area_px2", "axis_orientation_deg", "axis_length_px"}
EXTERNAL_TOOLS = frozenset({"hbb_detect", "obb_detect", "segment_objects"})


def category_name(name):
    return hbb_vocabulary([name])["category_mapping"]["0"]


def checked_bbox(box, size):
    if (not isinstance(box, list) or len(box) != 4 or not all(number(x) for x in box)
            or not 0 <= box[0] < box[2] <= size["width"]
            or not 0 <= box[1] < box[3] <= size["height"]):
        raise ValueError("bbox must be finite original-image xyxy within image bounds")
    return list(box)


def appearance_attributes(category):
    fields = APPEARANCE - PART_COLOR_FIELDS
    if category != "airplane":
        fields = fields - {"fuselage_color"}
    return fields.union(f"part_colors.{part}" for part in PART_COLOR_REGIONS.get(category, {}))


def normalize_requirements(value):
    if not isinstance(value, list) or not value:
        raise ValueError("requirements must be a nonempty list")
    result = {}
    for item in value:
        if not isinstance(item, dict) or set(item) != {"category", "attributes"}:
            raise ValueError("Each requirement needs only category and attributes; no answer filters")
        category = category_name(item["category"])
        attrs = item["attributes"]
        if (not isinstance(attrs, list) or not attrs or any(not isinstance(x, str) for x in attrs)
                or len(set(attrs)) != len(attrs) or not set(attrs) <= REQUIRED_ATTRIBUTES):
            raise ValueError("Unknown or duplicate required object attributes")
        if (set(attrs) & APPEARANCE) - appearance_attributes(category):
            raise ValueError(f"Unsupported appearance attribute for {category}")
        if category in result and category != "vehicle":
            raise ValueError("Duplicate requirement category")
        result[category] = sorted(set(result.get(category, [])) | set(attrs) | {"bbox"})
    return [{"category": k, "attributes": v} for k, v in sorted(result.items())]


def normalized_geometry(measurements, image_size, policy=None, *, localization_first=True):
    """Recompute intrinsic attributes from actual measurements, using shared math."""
    by_tool = {m["tool"]: m for m in measurements}
    if not by_tool or len(by_tool) != len(measurements):
        raise ValueError("One active measurement per source is required")
    primary = localization_tool(by_tool) if localization_first else max(by_tool, key=TOOL_ORDER.__getitem__)
    attrs = axis_attributes(by_tool.get("obb_detect", {}).get("detection", {}),
                            policy_values(policy)["min_axis_aspect_ratio"])
    box = by_tool[primary]["bbox"]
    if "segment_objects" in by_tool:
        mask_box, area = mask_geometry(by_tool["segment_objects"]["detection"],
                                       {k: image_size[k] for k in ("width", "height")})
        attrs.update(area)
        if localization_first:
            attrs["mask_bbox"] = mask_box
        if not localization_first or primary == "segment_objects":
            box = mask_box
    attrs["confidence"] = by_tool[primary]["confidence"]
    return checked_bbox(box, image_size), attrs, primary


class ExtractionState:
    def __init__(self, image, *, iou_threshold=.5, policy=None):
        if (not isinstance(image, dict) or set(image) != {"path", "sha256", "width", "height"}
                or any(type(image[k]) is not int or image[k] <= 0 for k in ("width", "height"))
                or not isinstance(image["sha256"], str) or len(image["sha256"]) != 64):
            raise ValueError("Invalid image identity")
        if not number(iou_threshold) or not 0 < iou_threshold <= 1:
            raise ValueError("Invalid association threshold")
        self.image = copy.deepcopy(image)
        self.zoom_enabled = False
        self.zoom_view = None
        self.iou_threshold = iou_threshold
        self.policy = policy_values(policy)
        self.localization_first = True
        self.task_policy = {}
        self.objects = []
        self.requirements = []
        self.observations = {}
        self.searches = {}

    def set_requirements(self, requirements):
        incoming = normalize_requirements(requirements)
        old = {x["category"]: set(x["attributes"]) for x in self.requirements}
        new = {x["category"]: set(x["attributes"]) for x in incoming}
        if any(k not in new or not attrs <= new[k] for k, attrs in old.items()):
            raise ValueError("Requirements may be extended, never weakened to enable finish")
        self.requirements = incoming

    def object(self, identifier):
        found = [o for o in self.objects if o["id"] == identifier]
        if len(found) != 1:
            raise ValueError("Unknown object ID: " + str(identifier))
        return found[0]

    def _register(self, identifier, observation, path):
        if identifier in self.observations:
            raise ValueError("Observation IDs are immutable")
        if observation.get("image_sha256") != self.image["sha256"]:
            raise ValueError("Observation belongs to a different image")
        if observation.get("image_size") != {k: self.image[k] for k in ("width", "height")}:
            raise ValueError("Observation image dimensions disagree")
        self.observations[identifier] = {"path": str(Path(path).resolve()), "sha256": sha256(path),
                                         "source": observation["tool"]}

    def ingest_detections(self, identifier, observation, path, categories):
        # Malformed observations must not leave half-committed objects/searches.
        draft = copy.deepcopy(self)
        draft._ingest_detections(identifier, observation, path, categories)
        self.__dict__.update(draft.__dict__)

    def _ingest_detections(self, identifier, observation, path, categories):
        tool = observation.get("tool")
        if tool not in TOOL_ORDER or observation.get("status") != "ok":
            raise ValueError("Expected successful real geometry observation")
        requested = {category_name(x) for x in categories}
        query_mapping = {}
        if tool == "hbb_detect" and "query_category_mapping" in observation:
            resolution = resolve_hbb_query(observation.get("requested_parameters"), list(observation["raw_names"].values()))
            if (observation["query_category_mapping"] != resolution["query_category_mapping"]
                    or observation.get("parameters") != resolution["resolved_parameters"]
                    or requested != {category_name(c) for c in resolution["resolved_parameters"]["categories"]}):
                raise ValueError("HBB observation query mapping or ingest categories disagree")
            query_mapping = {category_name(k): category_name(v) for k, v in resolution["query_category_mapping"].items()}
            # The fixed vocabulary also covers requirements not passed as tool
            # parameters. Record coarse or unsupported evidence honestly.
            for req in self.requirements:
                category = req["category"]
                if category not in requested:
                    actual = HBB_QUERY_CATEGORY_ADAPTERS.get(category, category)
                    if actual in requested:
                        query_mapping[category] = actual
                    else:
                        self.searches.setdefault(category, []).append({"observation_id": identifier, "tool": tool,
                            "status": "unsupported", "reason": "category_outside_fixed_full_vocabulary"})
        detections = observation.get("detections")
        if not isinstance(detections, list):
            raise ValueError("Observation needs a detection list")
        self._register(identifier, observation, path)
        prepared, source_ids = [], set()
        for raw in detections:
            det = copy.deepcopy(raw)
            category = category_name(det["category"])
            if category not in requested:
                raise ValueError("Detection category was not requested")
            det["category"] = category
            checked_bbox(det["bbox"], self.image)
            sid, confidence = det.get("source_id"), det.get("confidence")
            if not isinstance(sid, str) or not sid or sid in source_ids:
                raise ValueError("Detection source IDs must be unique")
            source_ids.add(sid)
            if tool == "vlm_perception":
                if confidence is not None or set(det) != {"category", "bbox", "source_id", "confidence"}:
                    raise ValueError("VLM detection cannot invent scores, masks or axes")
            elif not number(confidence) or not 0 <= confidence <= 1:
                raise ValueError("Tool detection requires its real confidence")
            prepared.append(det)
        prepared.sort(key=lambda d: (d["category"], sum(d["bbox"][::2]), sum(d["bbox"][1::2]), d["source_id"]))
        pairs = []
        refining_parent = observation.get("parent_binding", {}).get("object_id") if observation.get("kind") == "vehicle_refinement" else None
        def same_refinement_parent(obj):
            import json
            for measurement in obj["measurements"]:
                if measurement["tool"] == "vlm_perception":
                    body = json.loads(Path(self.observations[measurement["observation_id"]]["path"]).read_text())
                    if body.get("kind") == "vehicle_refinement" and body["parent_binding"]["object_id"] == refining_parent:
                        return True
            return False
        for i, det in enumerate(prepared):
            overlaps = [(j, _iou(det["bbox"], obj["bbox"])) for j, obj in enumerate(self.objects)
                        if obj["category"] == det["category"] and (not refining_parent or same_refinement_parent(obj))]
            eligible = sorted([(j, score) for j, score in overlaps if score >= self.iou_threshold], key=lambda x: -x[1])
            if len(eligible) > 1 and math.isclose(eligible[0][1], eligible[1][1], abs_tol=1e-9):
                raise ValueError("Ambiguous instance association; cannot silently relabel objects")
            pairs.extend((-score, i, j) for j, score in eligible)
        assigned, used = {}, set()
        for _, i, j in sorted(pairs):
            if i not in assigned and j not in used:
                assigned[i] = j
                used.add(j)
        for i, det in enumerate(prepared):
            if i in assigned:
                obj = self.objects[assigned[i]]
            else:
                obj = {"id": f"o{len(self.objects)+1:03d}", "category": det["category"],
                       "bbox": det["bbox"], "center": [], "attributes": {},
                       "attribute_status": {}, "attribute_sources": {}, "measurements": []}
                self.objects.append(obj)
            measurement = {"tool": tool, "observation_id": identifier,
                           "source_id": identifier + ":" + det["source_id"],
                           "raw_source_id": det["source_id"], "bbox": det["bbox"],
                           "confidence": det["confidence"], "detection": det}
            obj["measurements"] = [m for m in obj["measurements"] if m["tool"] != tool] + [measurement]
            box, attrs, primary = normalized_geometry(obj["measurements"], self.image, self.policy,
                                                       localization_first=self.localization_first)
            obj["bbox"], obj["center"] = box, [(box[0]+box[2])/2, (box[1]+box[3])/2]
            obj["attributes"].update(attrs)
            for name in ("category", "bbox", "center", "mask", "area_px2", "axis_orientation_deg", "axis_length_px"):
                value = self.value(obj, name)
                valid = value is not None and (name not in {"axis_orientation_deg", "axis_length_px"} or attrs["axis_status"] == "valid")
                obj["attribute_status"][name] = "available" if valid else "unknown"
                source = next(m for m in obj["measurements"] if m["tool"] ==
                              ("obb_detect" if name in {"axis_orientation_deg", "axis_length_px"} and "obb_detect" in {m['tool'] for m in obj['measurements']} else
                               "segment_objects" if name in {"mask", "area_px2"} and "segment_objects" in {m['tool'] for m in obj['measurements']} else primary))
                if valid:
                    obj["attribute_sources"][name] = [{"observation_id": source["observation_id"],
                                                       "source_id": source["source_id"], "value": value}]
        for category in requested:
            self.searches.setdefault(category, []).append({"observation_id": identifier, "tool": tool,
                "status": "detected" if any(d["category"] == category for d in prepared) else "no_detections"})
        for category, actual in query_mapping.items():
            if category != actual:
                self.searches.setdefault(category, []).append({"observation_id": identifier, "tool": tool,
                    "status": "coarse_candidates" if any(d["category"] == actual for d in prepared) else "no_detections",
                    "queried_category": actual, "satisfies_subtype_requirements": False})

    @staticmethod
    def value(obj, name):
        if name in {"category", "bbox", "center"}:
            return obj.get(name)
        return obj["attributes"].get("mask_path" if name == "mask" else name)

    def ingest_attributes(self, identifier, observation, path):
        if observation.get("tool") != "vlm_perception" or observation.get("status") != "ok":
            raise ValueError("Expected successful VLM attribute observation")
        obj = self.object(observation.get("object_id"))
        if observation.get("bound_bbox") != obj["bbox"]:
            raise ValueError("Attribute observation bbox binding differs from current object")
        values = observation.get("attributes")
        if not isinstance(values, dict) or not values or not set(values) <= appearance_attributes(obj["category"]):
            raise ValueError("VLM may only supply appearance attributes")
        if any(v is not None and (not isinstance(v, str) or not v.strip() or len(v) > 160) for v in values.values()):
            raise ValueError("Appearance attributes require a short string or null")
        if values.get("shape") is not None and values["shape"] not in SHAPE_VALUES:
            raise ValueError("shape requires a canonical shape label or null when unclear")
        if (self.task_policy.get("host_occupancy") and is_occupancy_host(obj["category"])
                and values.get("visible_condition") is not None
                and values["visible_condition"] not in OCCUPANCY_VALUES):
            raise ValueError("Host visible_condition must be occupied, unoccupied or null when unclear")
        self._register(identifier, observation, path)
        for name, value in values.items():
            claim = {"observation_id": identifier, "source_id": obj["id"], "value": value}
            obj["attribute_sources"].setdefault(name, []).append(claim)
            previous = obj["attributes"].get(name)
            status = obj["attribute_status"].get(name, "unknown")
            if value is None:
                if previous is None:
                    obj["attribute_status"][name] = "unknown"
            elif status == "conflict" or (previous is not None and previous.casefold() != value.casefold()):
                obj["attribute_status"][name] = "conflict"
            else:
                obj["attributes"][name] = value
                obj["attribute_status"][name] = "available"

    def missing(self):
        problems = []
        if not self.requirements:
            problems.append({"code": "requirements_missing"})
        if not self.observations:
            problems.append({"code": "valid_observation_missing"})
        for req in self.requirements:
            objects = [o for o in self.objects if o["category"] == req["category"]]
            if not objects:
                problems.append({"code": "category_evidence_missing", "category": req["category"],
                                 "searches": copy.deepcopy(self.searches.get(req["category"], []))})
            for obj in objects:
                for attr in req["attributes"]:
                    if obj["attribute_status"].get(attr) != "available":
                        problems.append({"code": "attribute_missing", "object_id": obj["id"], "attribute": attr,
                                         "status": obj["attribute_status"].get(attr, "unknown")})
                    elif (attr == "visible_condition" and self.task_policy.get("host_occupancy")
                          and is_occupancy_host(obj["category"]) and self.value(obj, attr) not in OCCUPANCY_VALUES):
                        problems.append({"code": "occupancy_value_invalid", "object_id": obj["id"]})
        return problems

    def export(self):
        result = {"image": self.image, "objects": self.objects, "observations": self.observations}
        if self.localization_first:
            result["geometry_convention"] = LOCALIZATION_BBOX_PRIORITY
        return copy.deepcopy(result)

    def context(self):
        return {"image": copy.deepcopy(self.image), "objects": [
            {**{k: copy.deepcopy(obj[k]) for k in ("id", "category", "bbox", "center", "attributes", "attribute_status")},
             "attribute_sources": {name: [{"observation_id": c["observation_id"],
                 "source": self.observations[c["observation_id"]]["source"]} for c in claims]
                 for name, claims in obj["attribute_sources"].items()}}
            for obj in self.objects], "searches": copy.deepcopy(self.searches)}


def validate_extractions(results, *, policy=None):
    """Validate intrinsic facts against immutable observations, without building V."""
    if not isinstance(results, dict) or set(results) not in ({"image", "objects", "observations"},
                                                               {"image", "objects", "observations", "geometry_convention"}):
        raise ValueError("Expected object-only extraction results")
    localization_first = "geometry_convention" in results
    if localization_first and results["geometry_convention"] != LOCALIZATION_BBOX_PRIORITY:
        raise ValueError("Invalid extraction localization convention")
    image = results["image"]
    ExtractionState(image, policy=policy)
    if sha256(image["path"]) != image["sha256"]:
        raise ValueError("Original image changed")
    raw = {}
    for oid, ref in results["observations"].items():
        import json
        if sha256(ref["path"]) != ref["sha256"]:
            raise ValueError("Raw observation changed: " + oid)
        body = json.loads(Path(ref["path"]).read_text())
        if body.get("image_sha256") != image["sha256"] or body.get("tool") != ref["source"]:
            raise ValueError("Observation identity disagrees")
        source, local = image, body
        if "zoom_view" in body:
            from .zoom import validate_view
            source = body["zoom_view"]
            local = validate_view(body, image)
        if "generation_audit" in body:
            audit = body["generation_audit"]
            for file in ("request", "response"):
                if sha256(audit[file]["path"]) != audit[file]["sha256"]:
                    raise ValueError("VLM generation artifact changed")
            request = json.loads(Path(audit["request"]["path"]).read_text())
            response = json.loads(Path(audit["response"]["path"]).read_text())
            from .vlm_backend import parse_object
            decoded = parse_object(response["content"])
            if response.get("complete") is not True or sha256(request["image_path"]) != request["image_sha256"]:
                raise ValueError("VLM generation is incomplete or image changed")
            refinement = body.get("kind") == "vehicle_refinement"
            if refinement:
                validate_refinement_body(body, decoded, raw)
            if "attributes" in body or refinement:
                if ((not refinement and decoded.get("attributes") != body["attributes"])
                        or request["image_sha256"] != body["crop_sha256"]):
                    raise ValueError("Appearance differs from raw VLM generation")
                from PIL import Image
                with Image.open(image["path"]) as source, Image.open(request["image_path"]) as crop:
                    expected_crop = source.convert("RGB").crop(body["crop_region_xyxy"])
                    if crop.size != expected_crop.size or crop.convert("RGB").tobytes() != expected_crop.tobytes():
                        raise ValueError("VLM crop does not come from the original image")
            else:
                if request["image_sha256"] != source["sha256"] or len(decoded["detections"]) != len(local["detections"]):
                    raise ValueError("VLM detection input or candidate count differs")
                for predicted, normalized in zip(decoded["detections"], local["detections"]):
                    box = [x*source["width" if i%2 == 0 else "height"]/1000 for i, x in enumerate(predicted["bbox_1000"])]
                    if box != normalized["bbox"] or category_name(predicted["category"]) != normalized["category"]:
                        raise ValueError("VLM bbox differs from its raw generation")
        raw[oid] = body
    for body in raw.values():
        if body.get("kind") == "vehicle_refinement":
            binding = body["parent_binding"]
            parents = [o for o in results["objects"] if o["id"] == binding["object_id"]]
            if (len(parents) != 1 or parents[0]["category"] != "vehicle"
                    or not any(m["bbox"] == binding["bbox"] for m in parents[0]["measurements"])):
                raise ValueError("Refinement parent identity no longer matches the measured vehicle")
    seen, consumed = set(), set()
    for obj in results["objects"]:
        if set(obj) != {"id", "category", "bbox", "center", "attributes", "attribute_status", "attribute_sources", "measurements"}:
            raise ValueError("Objects contain only intrinsic facts and provenance")
        if not isinstance(obj["id"], str) or not obj["id"] or obj["id"] in seen:
            raise ValueError("Duplicate object IDs")
        seen.add(obj["id"])
        if category_name(obj["category"]) != obj["category"]:
            raise ValueError("Object category is not canonical")
        for m in obj["measurements"]:
            source = raw[m["observation_id"]]
            matches = [d for d in source.get("detections", []) if d["source_id"] == m["raw_source_id"]]
            if len(matches) != 1 or matches[0] != m["detection"] or source["tool"] != m["tool"]:
                raise ValueError("Measurement differs from raw observation")
            if (m["source_id"] != m["observation_id"] + ":" + m["raw_source_id"]
                    or m["bbox"] != m["detection"]["bbox"] or m["confidence"] != m["detection"]["confidence"]
                    or m["detection"]["category"] != obj["category"]):
                raise ValueError("Measurement binding changed")
            if m["source_id"] in consumed:
                raise ValueError("A measurement was assigned to two objects")
            consumed.add(m["source_id"])
            if m["tool"] == "vlm_perception":
                if m["confidence"] is not None:
                    raise ValueError("VLM detections cannot have fabricated confidence")
            elif m["tool"] not in EXTERNAL_TOOLS or not number(m["confidence"]) or not 0 <= m["confidence"] <= 1:
                raise ValueError("Invalid tool measurement")
        box, expected, _ = normalized_geometry(obj["measurements"], image, policy, localization_first=localization_first)
        if obj["bbox"] != box or obj["center"] != [(box[0]+box[2])/2, (box[1]+box[3])/2]:
            raise ValueError("Object geometry differs from measurements")
        if set(obj["attributes"]) - set(expected) - appearance_attributes(obj["category"]):
            raise ValueError("Unrecognized intrinsic attribute; relations/answers are forbidden")
        if any(obj["attributes"].get(k) != v for k, v in expected.items()):
            raise ValueError("Intrinsic measurements were modified")
        for name, status in obj["attribute_status"].items():
            if name not in REQUIRED_ATTRIBUTES | {"category"} or status not in {"available", "unknown", "conflict", "not_applicable"}:
                raise ValueError("Invalid intrinsic property status")
            if status == "available":
                value = ExtractionState.value(obj, name)
                claims = obj["attribute_sources"].get(name, [])
                if value is None or not claims or not any(c["value"] == value for c in claims):
                    raise ValueError("Available attribute has no corresponding value/source")
        for name in set(obj["attributes"]) & APPEARANCE:
            if name == "shape" and (not isinstance(obj["attributes"][name], str)
                                    or obj["attributes"][name] not in SHAPE_VALUES):
                raise ValueError("Invalid intrinsic shape label")
            claims = obj["attribute_sources"].get(name, [])
            if not claims:
                raise ValueError("Appearance has no source")
            for claim in claims:
                source = raw[claim["observation_id"]]
                if (source.get("object_id") != obj["id"] or source.get("tool") != "vlm_perception"
                        or name not in source.get("attributes", {}) or source["attributes"][name] != claim["value"]):
                    raise ValueError("Appearance claim differs from its raw observation")
                if name == "shape" and claim["value"] is not None and (
                        not isinstance(claim["value"], str) or claim["value"] not in SHAPE_VALUES):
                    raise ValueError("Invalid shape in raw appearance observation")
            if obj["attribute_status"].get(name) == "available" and any(
                    c["value"] is not None and c["value"].casefold() != obj["attributes"][name].casefold() for c in claims):
                raise ValueError("Conflicting attribute cannot be marked available")
    return True
