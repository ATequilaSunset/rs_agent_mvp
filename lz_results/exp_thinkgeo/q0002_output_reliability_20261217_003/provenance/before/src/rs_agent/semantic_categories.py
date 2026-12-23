"""Upstream task labels use the user-selected coarse vehicle category."""
import re

from .categories import canonical_category


_VEHICLE_SYNONYMS = {
    "vehicle": "vehicle", "vehicles": "vehicle",
    "car": "vehicle", "cars": "vehicle", "automobile": "vehicle", "automobiles": "vehicle",
    "passengercar": "vehicle", "passengercars": "vehicle",
    "truck": "vehicle", "trucks": "vehicle", "lorry": "vehicle", "lorries": "vehicle",
    "bus": "vehicle", "buses": "vehicle",
    "smallvehicle": "small_vehicle", "smallvehicles": "small_vehicle",
    "largevehicle": "large_vehicle", "largevehicles": "large_vehicle",
}
VEHICLE_SUBCATEGORIES = frozenset(_VEHICLE_SYNONYMS.values()) - {"vehicle"}
VEHICLE_CATEGORY_MAPPING = {"car": "vehicle", "truck": "vehicle", "bus": "vehicle"}


def vehicle_category_policy():
    return {"mapping": dict(VEHICLE_CATEGORY_MAPPING), "fine_classification": False,
            "requirement_merge": "union_of_required_attributes",
            "appearance": "only_when_required_by_question",
            "semantic_limit": "car/truck/bus distinctions are intentionally unavailable"}


def semantic_category(name):
    """Normalize labels, intentionally collapsing car/truck/bus to vehicle."""
    key = re.sub(r"[\s_-]+", "", str(name).strip().lower())
    if key in _VEHICLE_SYNONYMS:
        return _VEHICLE_SYNONYMS[key]
    coarse = canonical_category(name)
    return (re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")
            if coarse.startswith("unmapped:") else coarse)


def coarse_tool_category(name):
    """A tool query adapter, never a claim that a coarse detection is a subtype."""
    category = semantic_category(name)
    return "vehicle" if category in VEHICLE_SUBCATEGORIES else category


def coarse_category_adapters(supported):
    if "vehicle" not in supported:
        return {}
    return {name: "vehicle" for name in sorted(VEHICLE_SUBCATEGORIES)}
