"""Upstream evidence requirements derived from explicit question intent.

These guards neither choose a tool action nor answer the question. They keep
measurement requirements and optional searches separate from positive evidence.
"""
from __future__ import annotations

import re

OCCUPANCY_VALUES = frozenset({"occupied", "unoccupied"})


def is_occupancy_host(category):
    name = re.sub(r"[\s_-]+", "", category.casefold())
    return any(word in name for word in ("court", "pool", "pitch", "playground", "sportsfield", "stadium"))


def question_evidence_policy(question):
    text = question.casefold()
    length = bool(re.search(r"\b(lengths?|longest|shortest|longer|shorter|wingspan)\b|长度|最长|最短|翼展", text))
    host = bool(re.search(r"\b(courts?|pools?|pitches|pitch|playgrounds?|stadiums?)\b|球场|泳池|游泳池", text))
    use = bool(re.search(r"\b(occupied|occupancy|unoccupied|in use|being used|anyone|anybody|empty)\b|有人|占用|使用中", text))
    # A question asking for a person count still needs person evidence.
    count_people = bool(re.search(r"\b(how many|number of|count)\b.{0,50}\b(people|persons?|players?|swimmers?)\b|多少人|人数", text))
    occupancy = host and use and not count_people
    return {"object_length_measurement": length, "host_occupancy": occupancy,
            "optional_categories": ["person"] if occupancy else [],
            "occupancy_values": sorted(OCCUPANCY_VALUES) if occupancy else [],
            "contract": ("Length requires OBB-derived axis_length_px; host occupancy requires a visible_condition "
                         "for every host candidate. Optional person search is not a positive-detection requirement; "
                         "empty person detections do not establish unoccupied.")}


def validate_task_requirements(requirements, policy):
    if policy.get("object_length_measurement") and not any(
            "axis_length_px" in req["attributes"] for req in requirements):
        raise ValueError("Object length requires axis_length_px from actual OBB; HBB extents cannot complete length evidence")
    if policy.get("host_occupancy"):
        if any(req["category"] == "person" for req in requirements):
            raise ValueError("Host occupancy uses per-host visible_condition; person is optional and must not be a required category")
        hosts = [req for req in requirements if is_occupancy_host(req["category"])]
        if not hosts or any("visible_condition" not in req["attributes"] for req in hosts):
            raise ValueError("Host occupancy requires bbox and visible_condition for every requested court/pool host category")
