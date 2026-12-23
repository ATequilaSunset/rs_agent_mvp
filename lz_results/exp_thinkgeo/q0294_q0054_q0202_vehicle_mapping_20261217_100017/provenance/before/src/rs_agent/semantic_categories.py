"""Task labels retain subtype meaning; fixed detectors keep their own labels.

The legacy categories.canonical_category function intentionally stays unchanged.
It describes coarse checkpoint classes, not synonymy of task concepts.
"""
import re

from .categories import canonical_category


_VEHICLE_SYNONYMS = {
    "car": "car", "cars": "car", "automobile": "car", "automobiles": "car",
    "passengercar": "car",
    "truck": "truck", "trucks": "truck", "lorry": "truck", "lorries": "truck",
    "bus": "bus", "buses": "bus",
    "smallvehicle": "small_vehicle", "smallvehicles": "small_vehicle",
    "largevehicle": "large_vehicle", "largevehicles": "large_vehicle",
}
VEHICLE_SUBCATEGORIES = frozenset(_VEHICLE_SYNONYMS.values())


def semantic_category(name):
    """Normalize genuine aliases without replacing a subtype by its parent."""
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
