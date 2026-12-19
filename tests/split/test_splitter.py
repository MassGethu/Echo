"""Acceptance tests for leakage-safe grouped splitting."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from canopy.split import SplitConfig, build_splits


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "brain" / "observations.parquet"


def _fixture() -> pd.DataFrame:
    return pd.read_parquet(FIXTURE)


def _config() -> SplitConfig:
    return SplitConfig(seed=20261219, holdout_min_units=3, holdout_species_per_split=2)


def test_groups_never_cross_splits() -> None:
    result = build_splits(_fixture(), _config())
    assert (result.splits.groupby("group_id")["split"].nunique() == 1).all()


def test_heldout_species_never_reach_train() -> None:
    observations = _fixture()
    result = build_splits(observations, _config())
    heldout = set(result.summary["holdout"]["val_species"]) | set(result.summary["holdout"]["test_species"])
    merged = observations[["obs_id", "label"]].merge(result.splits, on="obs_id")
    assert not merged.loc[merged["label"].isin(heldout) & (merged["split"] == "train")].any().any()


def test_duplicate_inherits_canonical_group() -> None:
    result = build_splits(_fixture(), _config()).splits.set_index("obs_id")
    assert result.loc["obs000000000013", "group_id"] == result.loc["obs000000000001", "group_id"]


def test_same_seed_produces_same_split() -> None:
    first = build_splits(_fixture(), _config()).splits
    second = build_splits(_fixture(), _config()).splits
    pd.testing.assert_frame_equal(first, second)


def test_too_few_species_records_shared_holdout_fallback() -> None:
    observations = _fixture()
    keep = observations[observations["label"].isin(["Aquila fasciata", "Buceros bicornis"]) | observations["is_noise_label"].fillna(False)]
    result = build_splits(keep, _config())
    assert result.summary["holdout"]["mode"] == "shared_species_weaker"
    assert result.summary["holdout"]["val_species"] == result.summary["holdout"]["test_species"]
