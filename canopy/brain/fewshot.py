"""Register user-confirmed classes and match unfamiliar vectors to their prototypes."""

from collections import defaultdict
from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Sequence

import numpy as np

from canopy.common import Config, read_json, utc_now, write_json

from .fit import model_paths
from .spaces import discover, normalise


def support_prototype(vectors: np.ndarray, groups: Sequence[str]) -> np.ndarray:
    """Give each support group equal weight in a normalised prototype."""
    if len(vectors) != len(groups) or not len(vectors):
        raise ValueError("Support needs a nonempty group assignment for each vector")
    _, inverse = np.unique(groups, return_inverse=True)
    sums = np.zeros((int(inverse.max()) + 1, vectors.shape[1]), dtype=float)
    np.add.at(sums, inverse, vectors)
    return normalise((sums / np.bincount(inverse)[:, None]).mean(axis=0, keepdims=True))[0]


def match_prototypes(
    vectors: np.ndarray, prototypes: np.ndarray, cutoff: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the nearest prototype index and distance, with -1 for rejection."""
    distances = np.clip(1 - vectors @ prototypes.T, 0, 2)
    nearest = distances.argmin(axis=1)
    distance = distances[np.arange(len(vectors)), nearest]
    return np.where(distance <= cutoff, nearest, -1), distance


def _registry(config: Config) -> Path:
    return config.artifacts / "models" / "learned_classes.json"


def _vectors(config: Config, space: str) -> Path:
    return config.artifacts / "models" / f"learned_prototypes_{space}.npy"


@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def learn_class(
    config: Config, name: str, source_cluster_id: str | int, support_unit_ids: Sequence[str], space: str,
) -> dict:
    """Add a confirmed class from reference units, leaving base probes unchanged."""
    name = name.strip()
    unit_ids = sorted(set(support_unit_ids))
    if not name or not unit_ids:
        raise ValueError("A class name and at least one support unit are required")
    mapped = next((item for item in discover(config) if item.name == space), None)
    if mapped is None:
        raise ValueError(f"No embedding space named {space}")
    units = mapped.units().set_index("unit_id")
    if not set(unit_ids) <= set(units.index):
        raise ValueError("All support units must have an embedding in the specified space")
    support = units.loc[unit_ids]
    prototype = support_prototype(mapped.vectors(support.row.to_numpy()), support.obs_id.tolist())
    registry = _registry(config)
    with _locked(registry):
        learned = read_json(registry) if registry.is_file() else []
        classes_path = model_paths(config, space)["classes"]
        base = read_json(classes_path)["classes"] if classes_path.is_file() else []
        active = [row["name"] for row in learned if row["space"] == space]
        if name.casefold() in {entry.casefold() for entry in [*base, *active]}:
            raise ValueError(f"{name!r} already exists in {space}")
        path = _vectors(config, space)
        previous = np.load(path) if path.is_file() else prototype[None, :][:0]
        entry = {"name": name, "source_cluster_id": source_cluster_id, "support_unit_ids": unit_ids,
                 "space": space, "prototype_row": len(previous), "added_at": utc_now()}
        # Publish vectors first. An interrupted write can leave an unused row,
        # while the current registry continues to reference valid vectors.
        with TemporaryDirectory(dir=path.parent) as folder:
            staged = Path(folder) / path.name
            np.save(staged, np.vstack((previous, prototype)))
            staged.replace(path)
        write_json(registry, [*learned, entry])
        return entry


def unlearn_class(config: Config, name: str, space: str) -> bool:
    """Remove a class from inference while preserving other stable prototype rows."""
    registry = _registry(config)
    with _locked(registry):
        if not registry.is_file():
            return False
        entries = read_json(registry)
        keep = [entry for entry in entries if not (
            entry["space"] == space and entry["name"].casefold() == name.strip().casefold()
        )]
        if len(keep) == len(entries):
            return False
        write_json(registry, keep)
        return True


def apply_learned_classes(reference: Config, upload: Config, decisions: list[dict], thresholds: dict) -> None:
    """Promote unfamiliar upload verdicts within a fitted known-distance cutoff."""
    path = _registry(reference)
    if not path.is_file():
        return
    entries = defaultdict(list)
    for entry in read_json(path):
        entries[entry["space"]].append(entry)
    queries = defaultdict(list)
    for decision in decisions:
        if decision["category"] == "UNFAMILIAR":
            queries[decision["space"]].append(decision)
    for space in discover(upload):
        classes = entries.get(space.name)
        rows = queries.get(space.name)
        cutoff = thresholds.get(space.name, {}).get("d_known")
        if not classes or not rows or cutoff is None:
            continue
        prototypes = np.load(_vectors(reference, space.name), mmap_mode="r")[[entry["prototype_row"] for entry in classes]]
        units = space.units().set_index("unit_id")
        vectors = space.vectors(units.loc[[row["unit_id"] for row in rows], "row"].to_numpy())
        indices, distances = match_prototypes(vectors, prototypes, cutoff)
        for row, index, distance in zip(rows, indices, distances):
            trace = json.loads(row["gate_trace_json"])
            trace.append({"gate": "learned_prototype_distance", "value": float(distance), "threshold": cutoff,
                          "passed": bool(index >= 0)})
            row["gate_trace_json"] = json.dumps(trace)
            if index >= 0:
                name = classes[index]["name"]
                row.update(category="KNOWN", species=[name], confidence=float(1 - distance / 2),
                           reason=f"Matches user-confirmed examples of {name} within the fitted distance cutoff.")
