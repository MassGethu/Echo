"""Regression tests for truth isolation, corrected regional trends and stage outputs."""

from dataclasses import replace

import pandas as pd
import pytest

from canopy.common import check_dataset, read_table, table_path
from canopy.ghost import load_data, load_ghost_config
from canopy.ghost.occupancy import fit, region_trends, run, trends
from canopy.ghost.occupancy.model import DRAW_ATTR
from tests.fixtures.ghost.make_artifacts import make_artifacts
from tests.fixtures.ghost.make_raw import clean_frames

OUTPUTS = ("ghost_occupancy", "ghost_trends", "ghost_region_trends")


@pytest.fixture(scope="module")
def prepared(tmp_path_factory):
    root = tmp_path_factory.mktemp("occupancy")
    cfg = load_ghost_config("configs/ghost/ghost_fixture.yaml", root)
    cfg["occupancy"].update(bootstrap=5, draws=160)
    make_artifacts(root, cfg.dataset_id)
    return cfg, load_data(cfg)


def test_fit_cannot_use_other_truth(prepared, monkeypatch):
    cfg, data = prepared
    sites = data.cal_sites()
    training, held_out = sites[:-3], sites[-3:] + data.blind_sites()
    original = replace(data, truth=clean_frames()["truth"])
    changed = original.truth.copy()
    mask = ~changed.site_id.isin(training)
    changed.loc[mask, "occupied"] = 1 - changed.loc[mask, "occupied"]
    changed_data = replace(data, truth=changed)

    truth_for = type(data).truth_for
    accesses = []

    def tracked(self, sites):
        accesses.append(set(sites))
        return truth_for(self, sites)

    monkeypatch.setattr(type(data), "truth_for", tracked)
    before = fit(original, cfg, training).predict(original, held_out)
    after = fit(changed_data, cfg, training).predict(changed_data, held_out)
    assert accesses == [set(training), set(training)]
    pd.testing.assert_frame_equal(before, after)
    assert (before.attrs[DRAW_ATTR].values == after.attrs[DRAW_ATTR].values).all()


def test_corrected_region_change_is_closer_than_raw(prepared):
    cfg, data = prepared
    occupancy = fit(data, cfg, data.cal_sites()).predict(data, list(data.sites.site_id))
    summary = region_trends(occupancy, data, cfg).query("species_id == 'ALL' and site_set == 'ALL'")
    truth = clean_frames()["truth"].merge(data.sites[["site_id", "region"]], on="site_id")
    means = truth.groupby(["region", "wave"], as_index=False).occupied.mean()
    comparison = summary.merge(means, on=["region", "wave"], validate="one_to_one")
    early = comparison[comparison.wave.isin(cfg["early_waves"])].groupby("region")
    late = comparison[comparison.wave.isin(cfg["late_waves"])].groupby("region")
    values = ["naive_rate", "psi_mean", "occupied"]
    delta = late[values].mean() - early[values].mean()
    assert (delta.psi_mean - delta.occupied).abs().mean() < (delta.naive_rate - delta.occupied).abs().mean()


def test_missing_response_contributes_no_likelihood(prepared):
    cfg, data = prepared
    site = data.blind_sites()[0]
    mask = data.detections.site_id.eq(site) & data.detections.species_id.eq("SP01") & data.detections.wave.eq("W0")
    detectors = data.detections.copy()
    detectors["detected"] = detectors.detected.astype("Int64")
    detectors.loc[mask, "detected"] = pd.NA
    nulls = replace(data, detections=detectors)
    absent = replace(data, detections=detectors.loc[~mask])
    model = fit(nulls, cfg, data.cal_sites())
    predicted = model.predict(nulls, [site])
    pd.testing.assert_frame_equal(predicted, model.predict(absent, [site]))
    row = predicted.query("species_id == 'SP01' and wave == 'W0'").iloc[0]
    assert (row.n_surveys, row.p_detect, row.naive_detected) == (0, 0, 0)
    assert 0 < row.psi < 1


def test_stage_is_deterministic_and_contract_valid(prepared):
    cfg, data = prepared
    run(cfg)
    assert not check_dataset(cfg.artifacts)
    paths = [table_path(cfg, name) for name in OUTPUTS] + [cfg.artifacts / "ghost_replay.json"]
    originals = {path: path.read_bytes() for path in paths}
    run(cfg)
    assert all(path.read_bytes() == original for path, original in originals.items())
    assert len(read_table(cfg, "ghost_occupancy")) == len(data.sites) * len(data.species) * len(cfg["waves"])


def test_trends_use_draws_by_cell_after_filter_and_reorder(prepared):
    cfg, data = prepared
    occupancy = fit(data, cfg, data.cal_sites()).predict(data, data.cal_sites())
    subset = occupancy[occupancy.site_id.eq(data.cal_sites()[0])].iloc[::-1].reset_index(drop=True)
    expected = trends(occupancy, cfg).query("site_id == @subset.site_id.iloc[0]").reset_index(drop=True)
    pd.testing.assert_frame_equal(trends(subset, cfg), expected)


def test_region_interval_uses_joint_draws(prepared):
    import numpy as np

    from canopy.ghost.occupancy.detection import KEY
    from canopy.ghost.occupancy.model import PresenceDraws

    cfg, data = prepared
    sites = data.sites.query("region == 'NORTH' and site_set == 'CAL'").head(2)
    occupancy = sites[["site_id", "site_set"]].assign(
        species_id="SP01", wave="W0", psi=0.5, psi_low=0.0, psi_high=1.0, naive_detected=1
    )
    values = np.array([[True, False], [False, True]])
    occupancy.attrs[DRAW_ATTR] = PresenceDraws(pd.MultiIndex.from_frame(occupancy[KEY]), values)
    summary = region_trends(occupancy, data, cfg).query("species_id == 'SP01' and site_set == 'ALL'").iloc[0]
    assert (summary.psi_low, summary.psi_mean, summary.psi_high, summary.n_sites) == (0.5, 0.5, 0.5, 2)
