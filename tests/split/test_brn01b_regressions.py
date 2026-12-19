"""Regression tests for the Contract 1.3 split corrections (BRN-01b)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from canopy.common import load_config
from canopy.split import build_splits


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "brain" / "observations.parquet"


def observations() -> pd.DataFrame:
    """Return a fresh copy of the small Contract §7.1 fixture."""
    return pd.read_parquet(FIXTURE)


def config(tmp_path: Path, *, labels: dict | None = None, split: dict | None = None):
    """Create a valid v1.3 project config through the shared loader."""
    payload = {
        "dataset_id": "brain_fixture_v1",
        "root": "tests/fixtures/brain",
        "seed": 20261219,
        "labels": labels or {"synonyms": {}, "noise_labels": [], "ignore_labels": []},
        "split": split or {
            "group_priority": ["session_id", "site_date", "source_file", "obs_id"],
            "holdout_val_species": "auto",
            "holdout_test_species": "auto",
            "holdout_min_units": 3,
            "holdout_species_per_set": 1,
            "fractions": {"train": 0.6, "val": 0.2, "test": 0.2},
        },
    }
    path = tmp_path / "split.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return load_config(path)


def test_ignored_labels_come_from_labels_section(tmp_path: Path) -> None:
    frame = observations()
    frame.loc[frame.index[0], "label"] = "crying_baby"
    cfg = config(tmp_path, labels={"synonyms": {}, "noise_labels": [], "ignore_labels": ["crying_baby"]})
    result = build_splits(frame, cfg).splits.set_index("obs_id")
    assert result.loc["0000000000000001", ["role", "split"]].tolist() == ["ignored", "excluded"]


def test_v13_config_keys_drive_split_settings(tmp_path: Path) -> None:
    cfg = config(
        tmp_path,
        split={
            "group_priority": ["source_file", "obs_id"],
            "holdout_val_species": ["Aquila fasciata"],
            "holdout_test_species": ["Buceros bicornis"],
            "holdout_min_units": 3,
            "holdout_species_per_set": 1,
            "fractions": {"train": 0.5, "val": 0.25, "test": 0.25},
        },
    )
    result = build_splits(observations(), cfg)
    assert result.summary["holdout"]["val_species"] == ["Aquila fasciata"]
    assert result.summary["holdout"]["test_species"] == ["Buceros bicornis"]
    assert all(group.startswith("source_file:") for group in result.splits["group_id"])


def test_mixed_holdout_session_chooses_non_conflicting_sets(tmp_path: Path) -> None:
    frame = observations()
    frame.loc[frame["label"].isin(["Aquila fasciata", "Buceros bicornis"]), "session_id"] = "mixed-session"
    result = build_splits(frame, config(tmp_path)).splits
    active = result[result["role"] != "ignored"]
    assert (active.groupby("group_id")["split"].nunique() == 1).all()


def test_known_species_with_three_groups_reach_train_val_and_test(tmp_path: Path) -> None:
    cfg = config(
        tmp_path,
        split={
            "group_priority": ["session_id", "site_date", "source_file", "obs_id"],
            "holdout_val_species": ["Aquila fasciata"],
            "holdout_test_species": ["Buceros bicornis"],
            "holdout_min_units": 3,
            "holdout_species_per_set": 1,
            "fractions": {"train": 0.34, "val": 0.33, "test": 0.33},
        },
    )
    frame = observations()
    result = build_splits(frame, cfg).splits
    labels = frame[["obs_id", "label"]].merge(result, on="obs_id")
    for species in ("Elephas maximus", "Panthera tigris"):
        assert set(labels.loc[labels["label"] == species, "split"]) == {"train", "val", "test"}


def test_shared_holdout_mode_populates_both_holdout_splits(tmp_path: Path) -> None:
    frame = observations()
    frame = frame[frame["label"].isin(["Aquila fasciata", "Buceros bicornis"])].copy()
    result = build_splits(frame, config(tmp_path)).splits
    assert {"holdout_val", "holdout_test"}.issubset(set(result["split"]))


def test_rare_known_species_stays_train_and_is_warned(tmp_path: Path) -> None:
    frame = observations()
    frame = frame[~((frame["label"] == "Panthera tigris") & (frame["session_id"] == "Pan-2"))].copy()
    cfg = config(
        tmp_path,
        split={
            "group_priority": ["session_id", "site_date", "source_file", "obs_id"],
            "holdout_val_species": ["Aquila fasciata"],
            "holdout_test_species": ["Buceros bicornis"],
            "holdout_min_units": 3,
            "holdout_species_per_set": 1,
            "fractions": {"train": 0.6, "val": 0.2, "test": 0.2},
        },
    )
    built = build_splits(frame, cfg)
    labels = frame[["obs_id", "label"]].merge(built.splits, on="obs_id")
    assert set(labels.loc[labels["label"] == "Panthera tigris", "split"]) == {"train"}
    assert any("Panthera tigris" in warning for warning in built.summary["warnings"])
