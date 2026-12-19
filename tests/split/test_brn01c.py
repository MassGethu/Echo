"""Regression checks for the four BRN-01c fixes."""

import sys

import pandas as pd

from canopy.common import check_dataset, read_table, write_table
from canopy.split import build_splits, stage
from tests.fixtures.make_artifacts import make_artifacts, make_config
from tests.split.test_brn01b_regressions import config, observations


def test_holdout_group_excludes_companions_with_original_roles(tmp_path):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    frame = read_table(cfg, "observations")
    groups = frame.loc[frame.label.eq("heldout_1"), "session_id"].unique()[:3]
    companions = pd.concat([
        frame[frame.label.eq("species_a")].head(1),
        frame[frame.is_noise_label.eq(True)].head(1),
        frame[frame.label.isna()].head(1),
    ])
    frame.loc[companions.index, "session_id"] = groups
    cfg.data["split"].update(holdout_val_species=["heldout_1"], holdout_test_species=["heldout_2"])
    write_table(cfg, "observations", frame)
    result = build_splits(frame, cfg)
    write_table(cfg, "splits", result.splits)
    assert check_dataset(cfg.artifacts) == []
    rows = result.splits.set_index("obs_id").loc[companions.obs_id]
    assert rows.split.tolist() == ["excluded"] * 3
    assert rows.role.tolist() == ["known", "noise", "unlabelled"]
    assert result.summary["n_excluded_holdout_companions"] == 3


def test_known_group_counts_follow_configured_fractions(tmp_path):
    cfg = config(tmp_path, split={"holdout_val_species": [], "holdout_test_species": []})
    frame = observations().query("label == 'Elephas maximus'").iloc[[0]]
    frame = pd.concat([frame] * 20, ignore_index=True)
    frame["obs_id"] = [f"{i:016x}" for i in range(20)]
    frame["session_id"] = frame.obs_id
    result = build_splits(frame, cfg)
    assert result.splits.split.value_counts().to_dict() == {"train": 12, "val": 4, "test": 4}


def test_noise_has_its_own_coverage_per_modality(tmp_path):
    cfg = config(tmp_path)
    frame = observations().query("is_noise_label == True")
    frame = pd.concat([frame.assign(modality=modality) for modality in ("audio", "image")], ignore_index=True)
    frame["obs_id"] = [f"{i:016x}" for i in range(len(frame))]
    frame["session_id"] = frame.obs_id
    result = build_splits(frame, cfg)
    joined = frame.merge(result.splits, on="obs_id")
    for _, rows in joined.groupby("modality"):
        assert set(rows.split) == {"train", "val", "test"}


def test_split_cli_accepts_limit_and_processes_all_groups(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = make_artifacts(make_config(tmp_path))
    monkeypatch.setattr(sys, "argv", ["split", "--config", str(cfg.path), "--limit", "1", "--force"])
    stage.main()
    assert len(read_table(cfg, "splits")) == len(read_table(cfg, "observations"))
