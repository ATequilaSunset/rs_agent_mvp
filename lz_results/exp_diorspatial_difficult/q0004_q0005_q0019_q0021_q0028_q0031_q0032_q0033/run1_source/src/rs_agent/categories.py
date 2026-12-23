"""Canonical perception labels shared by the YOLO and LAE-DINO backends."""
import re


_ALIASES = {
    "airplane": "airplane", "plane": "airplane",
    "boat": "ship", "ship": "ship",
    "car": "vehicle", "bus": "vehicle", "truck": "vehicle",
    "largevehicle": "vehicle", "smallvehicle": "vehicle", "vehicle": "vehicle",
    "storagetank": "storagetank",
    "baseballdiamond": "baseballfield", "baseballfield": "baseballfield",
    "tenniscourt": "tenniscourt", "basketballcourt": "basketballcourt",
    "groundtrackfield": "groundtrackfield", "harbor": "harbor",
    "bridge": "bridge", "helicopter": "helicopter", "roundabout": "roundabout",
    "airport": "airport", "chimney": "chimney", "dam": "dam",
    "riverchannel": "river_corridor", "rivercorridor": "river_corridor",
    "roadsurface": "road_surface", "pavedaccesspath": "paved_access_path", "watersurface": "water_surface",
    "expresswayservicearea": "expressway-service-area",
    "expresswaytollstation": "expressway-toll-station",
    "golffield": "golffield", "golfcourse": "golffield",
    "overpass": "overpass", "stadium": "stadium",
    "trainstation": "trainstation", "windmill": "windmill",
}


def canonical_category(raw_name):
    """Translate a label without treating its spelling as an observation."""
    key = re.sub(r"[\s_-]+", "", str(raw_name).strip().lower())
    return _ALIASES.get(key, f"unmapped:{raw_name}")
