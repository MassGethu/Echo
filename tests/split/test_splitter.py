"""Acceptance tests for leakage-safe grouped splitting."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from canopy.common import load_config
from canopy.split import build_splits


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "brain" / "observations.parquet"


def _fixture() -> pd.DataFrame:
    return pd.read_parquet(FIXTURE)


def _config(tmp_path):
    path = tmp_path / "split.yaml"
    path.write_text(yaml.safe_dump({
        "dataset_id": "brain_fixture_v1", "root": "tests/fixtures/brain", "seed": 20261219,
        "split": {"group_priority": ["session_id", "site_date", "source_file", "obs_id"],
                  "holdout_val_species": "auto", "holdout_test_species": "auto",
                  "holdout_min_units": 3, "holdout_species_per_set": 2,
                  "fractions": {"train": 0.6, "val": 0.2, "test": 0.2}},
    }))
    return load_config(path)


def test_groups_never_cross_splits(tmp_path) -> None:
    result = build_splits(_fixture(), _config(tmp_path))
    active = result.splits[result.splits.role != "ignored"]
    assert (active.groupby("group_id")["split"].nunique() == 1).all()


def test_heldout_species_never_reach_train(tmp_path) -> None:
    observations = _fixture()
    result = build_splits(observations, _config(tmp_path))
    heldout = set(result.summary["holdout"]["val_species"]) | set(result.summary["holdout"]["test_species"])
    merged = observations[["obs_id", "label"]].merge(result.splits, on="obs_id")
    assert not merged.loc[merged["label"].isin(heldout) & (merged["split"] == "train")].any().any()


def test_duplicate_inherits_canonical_group(tmp_path) -> None:
    result = build_splits(_fixture(), _config(tmp_path)).splits.set_index("obs_id")
    assert result.loc["000000000000000d", "group_id"] == result.loc["0000000000000001", "group_id"]


def test_same_seed_produces_same_split(tmp_path) -> None:
    first = build_splits(_fixture(), _config(tmp_path)).splits
    second = build_splits(_fixture(), _config(tmp_path)).splits
    pd.testing.assert_frame_equal(first, second)


def test_too_few_species_records_shared_holdout_fallback(tmp_path) -> None:
    observations = _fixture()
    keep = observations[observations["label"].isin(["Aquila fasciata", "Buceros bicornis"]) | observations["is_noise_label"].fillna(False)]
    result = build_splits(keep, _config(tmp_path))
    assert result.summary["holdout"]["mode"] == "shared_species_weaker"
    assert result.summary["holdout"]["val_species"] == result.summary["holdout"]["test_species"]
