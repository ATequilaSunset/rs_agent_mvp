"""Prepare the fixed DIOR test set and load inference inputs without reading GT."""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


_GROUP_COUNTS = {
    "multiple_objects_multiple_classes": 26,
    "multiple_objects_single_class": 13,
}
_INPUT_KEYS = {"sample_id", "image", "question", "image_size"}
_SEED = 42
_SMOKE_SIZE = 10


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _jsonl_bytes(rows: Iterable[dict[str, Any]]) -> bytes:
    return "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
        for row in rows
    ).encode("utf-8")


def _test_root(path: str | Path) -> Path:
    root = Path(path).expanduser().resolve(strict=True)
    if (root / "test").is_dir():
        root = root / "test"
    if root.name != "test" or not all((root / group).is_dir() for group in _GROUP_COUNTS):
        raise ValueError(f"Expected a DIOR test directory with the two supported groups: {root}")
    return root


def _select_smoke(samples: list[dict[str, Any]]) -> list[str]:
    """Stratify offline using GT metadata, never exposed by ``load_inputs``."""
    forced = [s for s in samples if not s["directional"] or s["image_id"] == "15776"]
    if sum(not s["directional"] for s in samples) != 4:
        raise ValueError("Expected exactly four test questions without a direction filter")
    if not any(s["image_id"] == "15776" for s in forced):
        raise ValueError("Required non-square sample 15776 is missing")
    selected = {s["sample_id"] for s in forced}
    candidates = [s for s in samples if s["sample_id"] not in selected]
    random.Random(_SEED).shuffle(candidates)
    requirements = (
        {("group", group) for group in _GROUP_COUNTS}
        | {("distance", kind) for kind in ("nearest", "farthest")}
        | {("top_k", value) for value in (1, 2, 3)}
    )

    def coverage(sample: dict[str, Any]) -> set[tuple[str, Any]]:
        return {(key, sample[key]) for key in ("group", "distance", "top_k")}

    covered = set().union(*(coverage(s) for s in forced))
    while not requirements.issubset(covered):
        available = [s for s in candidates if s["sample_id"] not in selected]
        if not available or len(selected) >= _SMOKE_SIZE:
            raise ValueError("Cannot satisfy all smoke-set coverage requirements")
        best = max(available, key=lambda s: len(coverage(s) & (requirements - covered)))
        if not (coverage(best) & (requirements - covered)):
            raise ValueError("Required smoke-set stratum is absent")
        selected.add(best["sample_id"])
        covered.update(coverage(best))
    for sample in candidates:
        if len(selected) == _SMOKE_SIZE:
            break
        selected.add(sample["sample_id"])
    if len(selected) != _SMOKE_SIZE:
        raise ValueError("Expected exactly ten smoke samples")
    # Keep the same canonical ordering as inputs.jsonl, regardless of split.
    return [s["sample_id"] for s in samples if s["sample_id"] in selected]


def _atomic_write(path: Path, content: bytes) -> None:
    if path.exists():
        if not path.is_file() or path.read_bytes() != content:
            raise FileExistsError(f"Existing dataset content differs: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def prepare_dataset(
    gold_root: str | Path, images_root: str | Path, output_dir: str | Path
) -> dict[str, Any]:
    """Copy the 39 labeled test images and separate runtime inputs from GT.

    Source roots may point directly at ``test`` or at its parent. Existing
    identical outputs are reusable; differing files are reported before writes.
    This is a preparation operation. Inference must use ``load_inputs`` only.
    """
    from PIL import Image

    gold_root = _test_root(gold_root)
    images_root = _test_root(images_root)
    output_dir = Path(output_dir).expanduser().resolve()
    if output_dir in (gold_root, images_root):
        raise ValueError("Dataset output must be separate from both source roots")

    inputs: list[dict[str, Any]] = []
    ground_truth: list[dict[str, Any]] = []
    samples: list[dict[str, Any]] = []
    copies: list[tuple[Path, Path, str]] = []
    seen_ids: set[str] = set()
    for group, expected_count in _GROUP_COUNTS.items():
        files = sorted((gold_root / group).glob("*.json"))
        if len(files) != expected_count:
            raise ValueError(f"Expected {expected_count} gold files in {group}, found {len(files)}")
        for source_gold in files:
            gold = json.loads(source_gold.read_text(encoding="utf-8"))
            image_id = gold.get("image_id")
            if not isinstance(image_id, str) or not image_id.isdigit() or source_gold.stem != image_id:
                raise ValueError(f"Invalid or inconsistent image_id in {source_gold}")
            sample_id = f"dior-{image_id}-distance_top_k"
            if sample_id in seen_ids:
                raise ValueError(f"Duplicate sample_id: {sample_id}")
            seen_ids.add(sample_id)
            image_name = gold.get("image")
            if image_name != f"{image_id}.jpg":
                raise ValueError(f"Image name does not match its ID in {source_gold}")
            question = gold.get("question")
            if not isinstance(question, str) or not question.strip():
                raise ValueError(f"Missing question in {source_gold}")
            source_image = images_root / group / image_name
            with Image.open(source_image) as image:
                image.load()
                width, height = image.size
            image_size = {"width": width, "height": height}
            if gold.get("image_size") != image_size:
                raise ValueError(f"Gold size disagrees with actual image: {source_image}")
            relative_image = (Path("images") / group / image_name).as_posix()
            inputs.append(
                {"sample_id": sample_id, "image": relative_image, "question": question, "image_size": image_size}
            )
            # Retain the complete original gold record for independent evaluation.
            ground_truth.append({"sample_id": sample_id, **gold})
            rule = gold.get("selection_rule", {})
            spatial_filter = rule.get("spatial_filter", "")
            metric = rule.get("distance_metric", "")
            if "不限制相对方向" in spatial_filter and "中心到地标标注框中心" in metric:
                directional = False
            elif "中心点到地标轴对齐标注框" in metric:
                directional = True
            else:
                raise ValueError(f"Unrecognized distance rule in {source_gold}")
            if "最近" in question and "最远" not in question:
                distance = "nearest"
            elif "最远" in question and "最近" not in question:
                distance = "farthest"
            else:
                raise ValueError(f"Unrecognized nearest/farthest question in {source_gold}")
            top_k = rule.get("top_k")
            if type(top_k) is not int or top_k not in (1, 2, 3):
                raise ValueError(f"Unexpected top_k in {source_gold}")
            image_sha = _sha256(source_image)
            samples.append(
                {
                    "sample_id": sample_id,
                    "image_id": image_id,
                    "group": group,
                    "distance": distance,
                    "top_k": top_k,
                    "directional": directional,
                    "image_size": image_size,
                    "source_gold": str(source_gold),
                    "source_image": str(source_image),
                    "image": relative_image,
                    "gold_sha256": _sha256(source_gold),
                    "image_sha256": image_sha,
                }
            )
            copies.append((source_image, output_dir / relative_image, image_sha))

    smoke_ids = _select_smoke(samples)
    inputs_content = _jsonl_bytes(inputs)
    gt_content = _jsonl_bytes(ground_truth)
    smoke_content = _json_bytes(smoke_ids)
    manifest = {
        "schema_version": 1,
        "dataset": "DIOR_650",
        "split": "test",
        "sample_count": len(inputs),
        "gold_root": str(gold_root),
        "images_root": str(images_root),
        "output_dir": str(output_dir),
        "group_counts": dict(Counter(s["group"] for s in samples)),
        "distance_counts": dict(Counter(s["distance"] for s in samples)),
        "top_k_counts": dict(sorted(Counter(str(s["top_k"]) for s in samples).items())),
        "directional_count": sum(s["directional"] for s in samples),
        "unconstrained_count": sum(not s["directional"] for s in samples),
        "image_size_counts": dict(Counter(f'{s["image_size"]["width"]}x{s["image_size"]["height"]}' for s in samples)),
        "conversion": {"copy_images": True, "preserve_questions": True, "runtime_input_keys": sorted(_INPUT_KEYS)},
        "smoke": {
            "seed": _SEED,
            "size": _SMOKE_SIZE,
            "sample_ids": smoke_ids,
            "constraints": ["both_groups", "nearest_and_farthest", "top_k_1_2_3", "all_four_unconstrained", "image_15776"],
            "stratification_metadata_is_offline_only": True,
        },
        "files": {
            name: {"sha256": hashlib.sha256(content).hexdigest()}
            for name, content in (
                ("inputs.jsonl", inputs_content),
                ("ground_truth.jsonl", gt_content),
                ("smoke_ids.json", smoke_content),
            )
        },
        "samples": samples,
    }
    metadata = {
        "inputs.jsonl": inputs_content,
        "ground_truth.jsonl": gt_content,
        "smoke_ids.json": smoke_content,
        "manifest.json": _json_bytes(manifest),
    }
    # Preflight every existing target, so a conflict cannot partially replace data.
    for _, destination, expected_sha in copies:
        if destination.exists() and (not destination.is_file() or _sha256(destination) != expected_sha):
            raise FileExistsError(f"Existing dataset image differs: {destination}")
    for name, content in metadata.items():
        destination = output_dir / name
        if destination.exists() and (not destination.is_file() or destination.read_bytes() != content):
            raise FileExistsError(f"Existing dataset content differs: {destination}")
    for source, destination, expected_sha in copies:
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=f".{destination.name}.", delete=False) as handle:
                temporary = Path(handle.name)
            try:
                shutil.copy2(source, temporary)
                if _sha256(temporary) != expected_sha:
                    raise OSError(f"Image copy checksum mismatch: {source}")
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
    for name, content in metadata.items():
        _atomic_write(output_dir / name, content)
    return manifest


def load_inputs(dataset_dir: str | Path, split: str = "all", *, allow_prepared_fields=False) -> list[dict[str, Any]]:
    """Read only inputs and, for smoke, the ID list; never open GT or manifest."""
    if split not in ("all", "smoke"):
        raise ValueError(f"Unsupported split: {split!r}")
    dataset_dir = Path(dataset_dir).expanduser().resolve(strict=True)
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    with (dataset_dir / "inputs.jsonl").open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            allowed = _INPUT_KEYS | ({"TEXT", "task_type"} if allow_prepared_fields else set())
            if not isinstance(row, dict) or not _INPUT_KEYS <= set(row) or set(row) - allowed:
                raise ValueError(f"Unexpected runtime input keys at line {line_number}")
            # Prepared graph paths and task labels are routing/evaluation metadata,
            # not inference evidence. Never read them or send them to the Planner.
            row = {key: value for key, value in row.items() if key in _INPUT_KEYS}
            sample_id = row["sample_id"]
            if not isinstance(sample_id, str) or not sample_id or sample_id in seen_ids:
                raise ValueError(f"Invalid or duplicate sample_id at line {line_number}")
            seen_ids.add(sample_id)
            if not isinstance(row["question"], str) or not row["question"].strip():
                raise ValueError(f"Invalid question at line {line_number}")
            size = row["image_size"]
            if not isinstance(size, dict) or set(size) != {"width", "height"} or any(
                type(size[key]) is not int or size[key] <= 0 for key in ("width", "height")
            ):
                raise ValueError(f"Invalid image_size at line {line_number}")
            if not isinstance(row["image"], str) or not row["image"]:
                raise ValueError(f"Invalid image at line {line_number}")
            relative_image = Path(row["image"])
            if relative_image.is_absolute():
                raise ValueError(f"Stored image path must be relative at line {line_number}")
            image = (dataset_dir / relative_image).resolve(strict=True)
            if not image.is_relative_to(dataset_dir) or not image.is_file():
                raise ValueError(f"Image is not a dataset file at line {line_number}")
            records.append({**row, "image": str(image)})
    if split == "smoke":
        ids = json.loads((dataset_dir / "smoke_ids.json").read_text(encoding="utf-8"))
        if not isinstance(ids, list) or any(not isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
            raise ValueError("smoke_ids.json must contain unique string IDs")
        missing = set(ids) - seen_ids
        if missing:
            raise ValueError(f"Smoke samples are absent from inputs: {sorted(missing)}")
        smoke_set = set(ids)
        records = [row for row in records if row["sample_id"] in smoke_set]
    return records
