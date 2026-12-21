"""Shared Ghost pieces: config, contract checks, fixtures and runner (CONTRACT.md section 10)."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from canopy.common.config import ConfigError
from canopy.common.io import table_path
from canopy.common.validate import check_dataset
from canopy.ghost import load_data, load_ghost_config
from canopy.ghost.run import main as run_main
from tests.fixtures.ghost.make_artifacts import make_artifacts
from tests.fixtures.ghost.make_raw import write_raw


@pytest.fixture
def cfg(tmp_path):
    return make_artifacts(tmp_path)


def test_sample_artifacts_match_contract(cfg):
    assert check_dataset(cfg.artifacts) == []


def test_load_data_hides_truth_when_asked(cfg):
    assert len(load_data(cfg).truth) and load_data(cfg, with_truth=False).truth.empty
    data = load_data(cfg)
    assert set(data.truth_for(data.cal_sites()[:2])["site_id"]) == set(data.cal_sites()[:2])


def _rewrite(cfg, table, change):
    df = pd.read_parquet(table_path(cfg, table))
    change(df)
    df.to_parquet(table_path(cfg, table), index=False)


def test_truth_for_blind_site_is_rejected(cfg):
    sites = pd.read_parquet(table_path(cfg, "ghost_sites"))
    blind = sites.loc[sites["site_set"] == "BLIND", "site_id"].iloc[0]
    _rewrite(cfg, "ghost_truth", lambda df: df.__setitem__("site_id", df["site_id"].where(df.index > 0, blind)))
    assert any("BLIND" in e for e in check_dataset(cfg.artifacts))


def test_psi_outside_its_interval_is_rejected(cfg):
    _rewrite(cfg, "ghost_occupancy", lambda df: df.__setitem__("psi_high", df["psi_low"]))
    assert any("psi_low <= psi <= psi_high" in e for e in check_dataset(cfg.artifacts))


@pytest.mark.parametrize("change, message", [
    (lambda plan: plan.update(budget=1), "budget"),
    (lambda plan: plan.update(selected=[s for s in plan["selected"] if s["region"] != "SOUTH"],
                              total_cost=sum(s["audit_cost"] for s in plan["selected"] if s["region"] != "SOUTH")),
     "SOUTH"),
    (lambda plan: plan.pop("baselines"), "missing keys"),
])
def test_field_plan_rules(cfg, change, message):
    path = cfg.artifacts / "field_plan.json"
    plan = json.loads(path.read_text())
    change(plan)
    path.write_text(json.dumps(plan))
    assert any(message in e for e in check_dataset(cfg.artifacts))


def test_config_defaults_and_unknown_keys(tmp_path):
    path = tmp_path / "g.yaml"
    path.write_text("dataset_id: g\nraw_dir: data/raw/g\n")
    cfg = load_ghost_config(path, tmp_path)
    assert cfg["late_waves"] == ["W2", "W3"] and cfg["plan"] == {} and cfg.artifacts == tmp_path / "g"
    path.write_text("dataset_id: g\nraw_dir: x\nbudget: 30\n")
    with pytest.raises(ConfigError, match="unknown key"):
        load_ghost_config(path)


def test_repo_configs_load():
    for name in ("ghost_v1", "ghost_fixture"):
        assert load_ghost_config(f"configs/ghost/{name}.yaml")["plan"].get("budget") == 30


def test_raw_fixture_has_the_real_files_and_dirt(tmp_path):
    frames = write_raw(tmp_path)
    raw = {p.name for p in tmp_path.glob("*.csv")}
    assert {"sites.csv", "species.csv", "surveys.csv", "detector_outputs.csv", "habitat_by_wave.csv",
            "reference_occupancy.csv"} <= raw
    det = pd.read_csv(tmp_path / "detector_outputs.csv", dtype=str)
    assert det["model_score"].str.endswith("%").any() and det.duplicated().any()
    truth = pd.read_csv(tmp_path / "reference_occupancy.csv")
    blind = set(frames["sites"].loc[frames["sites"]["site_set"] == "BLIND", "site_id"])
    assert not blind & set(truth["site_id"])


def test_runner_stops_on_unbuilt_stage_unless_available(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "g.yaml"
    path.write_text("dataset_id: g\nraw_dir: raw\n")
    missing = [s for s in ("clean", "occupancy", "plan", "evaluate") if not _built(s)]
    if not missing:
        pytest.skip("every stage is built")
    assert run_main(["--config", str(path), "--stages", missing[0]]) == 1
    assert run_main(["--config", str(path), "--stages", missing[0], "--available"]) == 0


def _built(stage: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(f"canopy.ghost.{stage}") is not None
