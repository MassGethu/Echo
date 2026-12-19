"""Deterministic grouped split generation for Canopy observations."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Iterable

import numpy as np
import pandas as pd


_REQUIRED_COLUMNS = {
    "obs_id",
    "readable",
    "label",
    "is_noise_label",
    "duplicate_of",
    "session_id",
    "site_id",
    "timestamp_raw",
    "rel_path",
}


@dataclass(frozen=True)
class SplitConfig:
    """Configuration for a reproducible, leakage-safe split.

    Grouping keys are ordered by reliability.  The first populated key is used
    per observation, and duplicate records always reuse their canonical
    observation's group.
    """

    seed: int
    group_priority: tuple[str, ...] = (
        "session_id",
        "site_id_date",
        "rel_path",
        "obs_id",
    )
    holdout_min_units: int = 3
    holdout_species_per_split: int = 2
    val_fraction: float = 0.2
    test_fraction: float = 0.2
    ignore_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class SplitResult:
    """Split rows and the contract-required audit summary."""

    splits: pd.DataFrame
    summary: dict[str, Any]


def _stable_seed(seed: int, value: str) -> int:
    digest = sha256(f"{seed}:{value}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def _first_text(row: pd.Series, candidates: Iterable[str]) -> tuple[str, str] | None:
    for key in candidates:
        if key == "site_id_date":
            site = row.get("site_id")
            timestamp = row.get("timestamp_raw")
            if pd.notna(site) and pd.notna(timestamp):
                return key, f"{site}|{str(timestamp)[:10]}"
            continue
        value = row.get(key)
        if pd.notna(value) and str(value).strip():
            return key, str(value)
    return None


def _initial_groups(observations: pd.DataFrame, config: SplitConfig) -> tuple[pd.Series, dict[str, int]]:
    groups: dict[str, str] = {}
    group_key_counts: dict[str, int] = {}
    for _, row in observations.iterrows():
        found = _first_text(row, config.group_priority)
        if found is None:
            raise ValueError(f"Could not assign a group to observation {row['obs_id']}")
        key, value = found
        groups[str(row["obs_id"])] = f"{key}:{value}"
        group_key_counts[key] = group_key_counts.get(key, 0) + 1

    # Duplicate rows must travel with the original record even if their own
    # metadata would otherwise point to another grouping key.
    for _, row in observations.iterrows():
        duplicate_of = row.get("duplicate_of")
        if pd.notna(duplicate_of):
            canonical = str(duplicate_of)
            if canonical not in groups:
                raise ValueError(f"duplicate_of {canonical!r} is not an observation id")
            groups[str(row["obs_id"])] = groups[canonical]
    return pd.Series(groups), group_key_counts


def _choose_holdouts(known: pd.DataFrame, config: SplitConfig) -> tuple[list[str], list[str], str, list[str]]:
    species_stats = (
        known.groupby("label", dropna=True)
        .agg(units=("obs_id", "size"), groups=("group_id", "nunique"))
        .reset_index()
    )
    eligible = species_stats[
        (species_stats["units"] >= config.holdout_min_units)
        & (species_stats["groups"] >= 3)
    ].copy()
    warnings: list[str] = []
    target = config.holdout_species_per_split
    if eligible.empty:
        warnings.append("No species met holdout eligibility; no held-out species selected.")
        return [], [], "none_available", warnings

    # Mid-frequency labels are less likely to be singleton artefacts or dominate
    # the demo.  A stable seeded ordering breaks ties reproducibly.
    median = float(eligible["units"].median())
    eligible["distance_to_median"] = (eligible["units"] - median).abs()
    eligible["seed_order"] = eligible["label"].map(lambda label: _stable_seed(config.seed, str(label)))
    ranked = eligible.sort_values(["distance_to_median", "seed_order", "label"])["label"].tolist()

    if len(ranked) >= 2 * target:
        return ranked[:target], ranked[target : 2 * target], "disjoint", warnings

    shared = ranked[: min(target, len(ranked))]
    warnings.append(
        "Too few eligible species for disjoint holdouts; using shared species across holdout splits."
    )
    return shared, shared, "shared_species_weaker", warnings


def _assign_groups(groups: list[str], config: SplitConfig) -> dict[str, str]:
    shuffled = sorted(groups, key=lambda group: _stable_seed(config.seed, group))
    n_groups = len(shuffled)
    if n_groups < 3:
        return {group: "train" for group in shuffled}
    n_test = max(1, round(n_groups * config.test_fraction))
    n_val = max(1, round(n_groups * config.val_fraction))
    if n_test + n_val >= n_groups:
        n_test, n_val = 1, 1
    assignments = {group: "train" for group in shuffled}
    for group in shuffled[:n_val]:
        assignments[group] = "val"
    for group in shuffled[n_val : n_val + n_test]:
        assignments[group] = "test"
    return assignments


def _role_for(row: pd.Series, ignore_labels: set[str]) -> str:
    label = row.get("label")
    if not bool(row.get("readable")) or (pd.notna(label) and str(label) in ignore_labels):
        return "ignored"
    if bool(row.get("is_noise_label")):
        return "noise"
    if pd.isna(label):
        return "unlabelled"
    return "known"


def build_splits(observations: pd.DataFrame, config: SplitConfig) -> SplitResult:
    """Create contract-compliant splits without allowing group or holdout leakage.

    Parameters
    ----------
    observations:
        The Integrator's ``observations.parquet`` table (Contract §7.1).
    config:
        Seed and split settings.  No model outputs are read at this stage.

    Returns
    -------
    SplitResult
        ``splits`` has the Contract §7.3 columns; ``summary`` records all
        decisions needed to audit leakage and holdout selection.
    """
    missing = sorted(_REQUIRED_COLUMNS - set(observations.columns))
    if missing:
        raise ValueError(f"observations missing required split columns: {missing}")
    if observations["obs_id"].duplicated().any():
        raise ValueError("obs_id must be unique before splitting")
    if not 0 <= config.val_fraction < 1 or not 0 <= config.test_fraction < 1:
        raise ValueError("split fractions must be in [0, 1)")

    frame = observations.copy()
    group_series, group_key_counts = _initial_groups(frame, config)
    frame["group_id"] = frame["obs_id"].map(group_series)
    ignored = set(config.ignore_labels)
    frame["role"] = frame.apply(lambda row: _role_for(row, ignored), axis=1)

    known = frame[frame["role"] == "known"].copy()
    holdout_val_species, holdout_test_species, holdout_mode, warnings = _choose_holdouts(known, config)
    heldout_species = set(holdout_val_species) | set(holdout_test_species)
    frame.loc[(frame["role"] == "known") & frame["label"].isin(heldout_species), "role"] = "heldout"

    heldout_groups: dict[str, str] = {}
    for species, split in ((species, "holdout_val") for species in holdout_val_species):
        for group in frame.loc[(frame["label"] == species) & (frame["role"] == "heldout"), "group_id"].unique():
            heldout_groups[str(group)] = split
    for species in holdout_test_species:
        for group in frame.loc[(frame["label"] == species) & (frame["role"] == "heldout"), "group_id"].unique():
            current = heldout_groups.get(str(group))
            if current == "holdout_val" and holdout_mode == "disjoint":
                raise ValueError(f"group {group!r} contains species selected for both holdout splits")
            heldout_groups[str(group)] = "holdout_test" if holdout_mode == "disjoint" else "holdout_val"

    assignments: dict[str, str] = dict(heldout_groups)
    for role in ("known", "noise"):
        role_groups = [
            str(group)
            for group in frame.loc[(frame["role"] == role) & ~frame["group_id"].isin(heldout_groups), "group_id"].unique()
        ]
        assignments.update(_assign_groups(role_groups, config))

    def split_for(row: pd.Series) -> str:
        group = str(row["group_id"])
        if group in assignments:
            return assignments[group]
        if row["role"] == "unlabelled":
            return "unlabelled"
        if row["role"] == "ignored":
            return "excluded"
        return "train"

    frame["split"] = frame.apply(split_for, axis=1)
    # If a group includes a held-out item, all its companions are quarantined
    # with it.  This is stricter than per-row assignment and prevents leakage.
    for group, split in heldout_groups.items():
        frame.loc[frame["group_id"] == group, "split"] = split

    output = frame[["obs_id", "group_id", "split", "role"]].sort_values("obs_id").reset_index(drop=True)
    group_crosses = output.groupby("group_id")["split"].nunique()
    if (group_crosses > 1).any():
        raise AssertionError("a group crossed splits")
    heldout_train = frame[(frame["label"].isin(heldout_species)) & (frame["split"] == "train")]
    if not heldout_train.empty:
        raise AssertionError("a held-out species reached train")

    count_rows = (
        frame.groupby(["split", "role", "modality"], dropna=False)
        .size()
        .rename("n")
        .reset_index()
        .to_dict(orient="records")
    )
    summary = {
        "seed": config.seed,
        "group_key_counts": group_key_counts,
        "group_key_used": sorted(group_key_counts),
        "holdout": {
            "val_species": holdout_val_species,
            "test_species": holdout_test_species,
            "mode": holdout_mode,
        },
        "counts_by_split_role_modality": count_rows,
        "n_groups": int(output["group_id"].nunique()),
        "warnings": warnings,
    }
    return SplitResult(splits=output, summary=summary)
