"""Deterministic, leakage-safe grouped splitting for Canopy observations."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from math import floor
from typing import Any, Iterable

import pandas as pd

from canopy.common import Config

_REQUIRED_COLUMNS = {"obs_id", "readable", "label", "is_noise_label", "duplicate_of", "session_id", "site_id", "timestamp_raw", "rel_path"}


@dataclass(frozen=True)
class SplitSettings:
    """Split settings read from the validated shared configuration."""
    seed: int
    group_priority: tuple[str, ...]
    holdout_val_species: tuple[str, ...] | str
    holdout_test_species: tuple[str, ...] | str
    holdout_min_units: int
    holdout_species_per_set: int
    fractions: dict[str, float]
    ignore_labels: tuple[str, ...]


@dataclass(frozen=True)
class SplitResult:
    splits: pd.DataFrame
    summary: dict[str, Any]


def settings_from_config(config: Config) -> SplitSettings:
    """Use the shared loader's v1.3 keys; no raw YAML or legacy aliases."""
    split = config["split"]
    return SplitSettings(
        seed=int(config["seed"]), group_priority=tuple(split["group_priority"]),
        holdout_val_species=split["holdout_val_species"] if split["holdout_val_species"] == "auto" else tuple(split["holdout_val_species"]),
        holdout_test_species=split["holdout_test_species"] if split["holdout_test_species"] == "auto" else tuple(split["holdout_test_species"]),
        holdout_min_units=int(split["holdout_min_units"]), holdout_species_per_set=int(split["holdout_species_per_set"]),
        fractions=dict(split["fractions"]), ignore_labels=tuple(str(x).casefold() for x in config["labels"]["ignore_labels"]),
    )


def _seed(seed: int, value: str) -> int:
    return int.from_bytes(sha256(f"{seed}:{value}".encode()).digest()[:8], "big")


def _group_value(row: pd.Series, priority: Iterable[str]) -> tuple[str, str] | None:
    for key in priority:
        if key == "site_date" and pd.notna(row["site_id"]) and pd.notna(row["timestamp_raw"]):
            return key, f"{row['site_id']}|{str(row['timestamp_raw'])[:10]}"
        if key == "source_file" and pd.notna(row["rel_path"]) and str(row["rel_path"]).strip():
            return key, str(row["rel_path"])
        if key in row and pd.notna(row[key]) and str(row[key]).strip():
            return key, str(row[key])
    return None


def _groups(frame: pd.DataFrame, settings: SplitSettings) -> tuple[pd.Series, dict[str, int]]:
    values: dict[str, str] = {}
    counts: dict[str, int] = {}
    for _, row in frame.iterrows():
        found = _group_value(row, settings.group_priority)
        if found is None:
            raise ValueError(f"Could not assign a group to observation {row['obs_id']}")
        key, value = found
        values[str(row.obs_id)] = f"{key}:{value}"
        counts[key] = counts.get(key, 0) + 1
    for _, row in frame.iterrows():
        if pd.notna(row.duplicate_of):
            source = str(row.duplicate_of)
            if source not in values:
                raise ValueError(f"duplicate_of {source!r} is not an observation id")
            values[str(row.obs_id)] = values[source]
    return pd.Series(values), counts


def _role(row: pd.Series, ignored: set[str]) -> str:
    if not bool(row.readable) or (pd.notna(row.label) and str(row.label).casefold() in ignored):
        return "ignored"
    if pd.notna(row.is_noise_label) and bool(row.is_noise_label):
        return "noise"
    return "unlabelled" if pd.isna(row.label) else "known"


def _eligible(known: pd.DataFrame, settings: SplitSettings) -> list[str]:
    stats = known.groupby("label").agg(units=("obs_id", "size"), groups=("group_id", "nunique")).reset_index()
    stats = stats[(stats.units >= settings.holdout_min_units) & (stats.groups >= 3)].copy()
    if stats.empty:
        return []
    median = float(stats.units.median())
    stats["distance"] = (stats.units - median).abs()
    stats["tie"] = stats.label.map(lambda x: _seed(settings.seed, str(x)))
    return stats.sort_values(["distance", "tie", "label"]).label.astype(str).tolist()


def _species_groups(known: pd.DataFrame) -> dict[str, set[str]]:
    return {str(label): set(rows.group_id.astype(str)) for label, rows in known.groupby("label")}


def _auto_holdouts(known: pd.DataFrame, settings: SplitSettings, warnings: list[str]) -> tuple[list[str], list[str], str]:
    ranked = _eligible(known, settings)
    if not ranked:
        warnings.append("No species met holdout eligibility; no held-out species selected.")
        return [], [], "none_available"
    target, groups = settings.holdout_species_per_set, _species_groups(known)
    if len(ranked) < 2 * target:
        warnings.append("Too few eligible species for disjoint holdouts; using shared_species_weaker.")
        shared = ranked[: min(target, len(ranked))]
        return shared, shared, "shared_species_weaker"
    for val in combinations(ranked, min(target, len(ranked))):
        for test in combinations([x for x in ranked if x not in val], min(target, len(ranked) - len(val))):
            val_groups = set().union(*(groups[x] for x in val))
            test_groups = set().union(*(groups[x] for x in test))
            if not val_groups & test_groups:
                return list(val), list(test), "disjoint"
    warnings.append("Too few non-conflicting species for disjoint holdouts; using shared_species_weaker.")
    shared = ranked[: min(target, len(ranked))]
    return shared, shared, "shared_species_weaker"


def _holdouts(known: pd.DataFrame, settings: SplitSettings, warnings: list[str]) -> tuple[list[str], list[str], str]:
    if settings.holdout_val_species == "auto" and settings.holdout_test_species == "auto":
        return _auto_holdouts(known, settings, warnings)
    ranked = _eligible(known, settings)
    val = [x for x in ranked if x not in settings.holdout_test_species][:settings.holdout_species_per_set] if settings.holdout_val_species == "auto" else list(settings.holdout_val_species)
    test = [x for x in ranked if x not in val][:settings.holdout_species_per_set] if settings.holdout_test_species == "auto" else list(settings.holdout_test_species)
    groups = _species_groups(known)
    val_groups = set().union(*(groups.get(x, set()) for x in val))
    test_groups = set().union(*(groups.get(x, set()) for x in test))
    if set(val) & set(test) or val_groups & test_groups:
        warnings.append("Configured holdout sets overlap by group; selected non-conflicting automatic sets.")
        return _auto_holdouts(known, settings, warnings)
    return val, test, "disjoint"


def _assign_stratum(
    groups: set[str], assignments: dict[str, str], settings: SplitSettings, stratum: str
) -> list[str]:
    """Fill per-stratum group quotas without moving already assigned groups."""
    splits = [split for split in ("train", "val", "test") if settings.fractions[split] > 0]
    ideals = {split: len(groups) * settings.fractions[split] for split in splits}
    quotas = {split: floor(ideals[split]) for split in splits}
    remaining = len(groups) - sum(quotas.values())
    for split in sorted(splits, key=lambda split: ideals[split] - quotas[split], reverse=True)[:remaining]:
        quotas[split] += 1
    if len(groups) >= len(splits):
        for split in splits:
            if quotas[split] == 0:
                donors = (name for name in splits if quotas[name] > 1)
                donor = max(donors, key=lambda name: quotas[name] - ideals[name])
                quotas[donor] -= 1
                quotas[split] += 1

    counts = Counter(assignments[group] for group in groups if group in assignments)
    pending = sorted(
        groups - assignments.keys(),
        key=lambda group: (_seed(settings.seed, f"{stratum}:{group}"), group),
    )
    for group in pending:
        split = max(
            splits,
            key=lambda name: (counts[name] == 0 and quotas[name] > 0, quotas[name] - counts[name]),
        )
        assignments[group] = split
        counts[split] += 1
    return [split for split in splits if quotas[split] and not counts[split]]


def _stratify_known(frame: pd.DataFrame, assignments: dict[str, str], settings: SplitSettings, warnings: list[str]) -> None:
    species_groups = _species_groups(frame[frame.role == "known"])
    # Reserve rare-species groups before assigning more common labels that share them.
    for species, groups in species_groups.items():
        if len(groups) < 3:
            assignments.update(dict.fromkeys(groups, "train"))
            warnings.append(f"{species}: fewer than 3 groups; kept entirely in train.")
    for species, groups in sorted(species_groups.items(), key=lambda item: (len(item[1]), item[0])):
        if len(groups) >= 3:
            missing = _assign_stratum(groups, assignments, settings, species)
            if missing:
                warnings.append(f"{species}: no groups in {', '.join(missing)} with the existing group assignments.")


def build_splits(observations: pd.DataFrame, config: Config) -> SplitResult:
    """Split Contract §7.1 observations with groups and heldouts never leaking into train."""
    missing = sorted(_REQUIRED_COLUMNS - set(observations.columns))
    if missing:
        raise ValueError(f"observations missing required split columns: {missing}")
    if observations.obs_id.duplicated().any():
        raise ValueError("obs_id must be unique before splitting")
    settings, frame = settings_from_config(config), observations.copy()
    group_values, key_counts = _groups(frame, settings)
    frame["group_id"] = frame.obs_id.map(group_values)
    frame["role"] = frame.apply(lambda row: _role(row, set(settings.ignore_labels)), axis=1)
    warnings: list[str] = []
    val_species, test_species, mode = _holdouts(frame[frame.role == "known"], settings, warnings)
    selected = set(val_species) | set(test_species)
    frame.loc[(frame.role == "known") & frame.label.isin(selected), "role"] = "heldout"
    heldout = frame[frame.role == "heldout"]
    if mode == "shared_species_weaker":
        held_groups = sorted(set(heldout.group_id), key=lambda g: _seed(settings.seed, g))
        cut = max(1, len(held_groups) // 2)
        assignments = {g: ("holdout_val" if i < cut else "holdout_test") for i, g in enumerate(held_groups)}
    else:
        assignments = {g: "holdout_val" for g in heldout.loc[heldout.label.isin(val_species), "group_id"]}
        assignments.update({g: "holdout_test" for g in heldout.loc[heldout.label.isin(test_species), "group_id"]})
    in_holdout_group = frame.group_id.isin(assignments)
    companions = in_holdout_group & ~frame.role.isin(["heldout", "ignored"])
    _stratify_known(frame[~in_holdout_group], assignments, settings, warnings)
    noise = frame[(frame.role == "noise") & ~in_holdout_group]
    for modality, rows in noise.groupby("modality"):
        missing = _assign_stratum(set(rows.group_id), assignments, settings, f"noise:{modality}")
        if missing:
            warnings.append(f"{modality} noise: no groups in {', '.join(missing)} with the existing group assignments.")
    frame["split"] = frame.group_id.map(assignments).fillna("unlabelled")
    frame.loc[companions | frame.role.eq("ignored"), "split"] = "excluded"
    output = frame[["obs_id", "group_id", "split", "role"]].sort_values("obs_id").reset_index(drop=True)
    active = output[output.split != "excluded"]
    if (active.groupby("group_id").split.nunique() > 1).any():
        raise AssertionError("an active group crossed splits")
    if not frame[(frame.label.isin(selected)) & (frame.split == "train")].empty:
        raise AssertionError("a held-out species reached train")
    counts = frame.groupby(["split", "role", "modality"], dropna=False).size().rename("n").reset_index().to_dict(orient="records")
    return SplitResult(output, {
        "seed": settings.seed,
        "group_key_counts": key_counts,
        "group_key_used": sorted(key_counts),
        "holdout": {"val_species": val_species, "test_species": test_species, "mode": mode},
        "counts_by_split_role_modality": counts,
        "n_groups": int(output.group_id.nunique()),
        "n_excluded_holdout_companions": int(companions.sum()),
        "warnings": warnings,
    })
