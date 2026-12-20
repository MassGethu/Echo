"""BRN-05 reports, baselines and repeatability on contract fixtures."""

from pathlib import Path

import numpy as np

from canopy.common import check_dataset, read_json, read_table, write_json, write_table
from canopy.evaluation import stage
from canopy.evaluation.metrics import interval
from tests.brain.test_decide import fitted_fixture
from tests.fixtures.make_artifacts import make_config


def test_bootstrap_resamples_whole_groups_and_keeps_absent_interval_null():
    def statistic(indices):
        assert all(np.count_nonzero(indices == left) == np.count_nonzero(indices == right)
                   for left, right in ((0, 1), (2, 3)))
        return float(np.mean(indices < 2))

    result = interval(["a", "a", "b", "b"], statistic, 9)
    assert result["n_resamples"] == 1000
    assert result["low"] == 0 and result["high"] == 1
    assert interval(["a", "a"], statistic, 9)["low"] is None


def test_missing_inputs_report_all_experiments_without_fabricating_metrics(tmp_path):
    cfg = make_config(tmp_path, tmp_path / "artifacts")
    stage.run(cfg)
    report = read_json(cfg.artifacts / "eval.json")
    assert report["splits_hash"] is None
    assert set(report["experiments"]) == set(stage._EXPERIMENTS)
    assert all(row["status"] == "unavailable" and row["reason"] and row["metrics"] == {}
               and row["interval"] is None for row in report["experiments"].values())
    assert check_dataset(cfg.artifacts) == []


def test_dataset_report_is_deterministic_with_baselines_counts_and_intervals(tmp_path, monkeypatch):
    cfg = fitted_fixture(tmp_path)
    decisions = read_table(cfg, "decisions")
    splits = read_table(cfg, "splits")
    joined = decisions.merge(splits[["obs_id", "split"]], on="obs_id")
    primary = read_json(cfg.artifacts / "models" / "thresholds.json")["primary_spaces"]
    unfamiliar = joined.query("split == 'holdout_test' and category == 'UNFAMILIAR'")
    unfamiliar = unfamiliar[unfamiliar.space.eq(unfamiliar.unit_type.map(primary))]
    clusters, cases = [], []
    for space, rows in unfamiliar.groupby("space"):
        for row in rows.itertuples():
            clusters.append(dict(unit_id=row.unit_id, space=space, cluster_id=0,
                                 membership_prob=0.8, umap_x=0.0, umap_y=0.0))
        cases.append(dict(case_id=f"{space}-0", space=space, cluster_id=0,
                          size=len(rows), status="pattern",
                          coherence=None, stability=None, source_entropy=None, n_sources=0, nearest_known=None,
                          nearest_known_dist=None, fallback=None, time_span=[], sites=[], priority=0.5,
                          priority_breakdown={}, representatives=[], contradictions=[], next_step="fixture"))
    write_table(cfg, "clusters", clusters)
    write_json(cfg.artifacts / "cases.json", cases)
    original = stage.pq.read_table

    def guarded(path, *args, **kwargs):
        if Path(path).name == "observations.parquet" and "label" in kwargs.get("columns", []):
            assert set(kwargs["filters"][0][2]) <= set(splits.loc[splits.split.isin(["test", "holdout_test"]), "obs_id"])
        return original(path, *args, **kwargs)

    monkeypatch.setattr(stage.pq, "read_table", guarded)
    stage.run(cfg)
    path = cfg.artifacts / "eval.json"
    first = path.read_bytes()
    results = read_json(path)["experiments"]
    for key, report in results.items():
        if key.startswith(("E4_", "E11_")):
            assert report["status"] == "unavailable" and "mix_test" in report["reason"]
            continue
        assert report["n"] >= report["n_groups"] > 1, key
        assert report["baseline"]["metrics"] and report["interval"]["n_resamples"] == 1000, key
        assert report["baseline"]["interval"]["n_resamples"] == 1000
        assert report["status"] == "available"
        if not key.startswith(("E7_", "E8_")):
            strata = report["by_space"]
            assert set(strata) == {f"{kind}/{space}" for kind, space in primary.items()}
            assert all(row["n"] >= row["n_groups"] > 1 and row["baseline"]["metrics"]
                       and row["interval"]["n_resamples"] == 1000 for row in strata.values())
            assert report["n"] == strata[f'{report["unit_type"]}/{report["space"]}']["n"]
    assert not results["E3_four_category"]["degraded_inputs_included"]
    assert "Degraded" in results["E3_four_category"]["notes"]
    assert results["E9_prioritisation"]["additional_baselines"][0]["name"] == "random"
    fewshot = results["E8_fewshot"]
    assert fewshot["baseline"]["name"] == "no_new_class"
    assert all(set(space["by_k"]) == {"1", "3", "5"} for space in fewshot["by_space"].values())
    assert all(row["n_draws"] == 10 and len(row["draw_range"]["query_accuracy"]) == 2
               for space in fewshot["by_space"].values() for row in space["by_k"].values())
    stage.run(cfg)
    assert path.read_bytes() == first
    assert check_dataset(cfg.artifacts) == []
