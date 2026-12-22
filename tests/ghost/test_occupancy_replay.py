"""Ghost replay uses the regional artifact and recovers the fixture effort contrast."""

import pytest

from canopy.common import read_json, read_table
from canopy.ghost import load_ghost_config
from canopy.ghost.clean import run as clean
from canopy.ghost.occupancy import run
from tests.fixtures.ghost.make_raw import write_raw


def test_replay_matches_regional_rows_and_recovers_fixture_effort_contrast(tmp_path):
    cfg = load_ghost_config("configs/ghost/ghost_fixture.yaml", tmp_path)
    cfg["occupancy"].update(bootstrap=0, draws=64)
    raw_dir = tmp_path / "raw"
    write_raw(raw_dir)
    cfg.data.update(root=str(raw_dir), raw_dir=str(raw_dir))
    clean(cfg)
    run(cfg)

    report = read_json(cfg.artifacts / "ghost_replay.json")
    assert report["reference_design"] == "W0–W1 effort, F1 firmware"
    regions = report["regions"]
    published = read_table(cfg, "ghost_region_trends").query("species_id == 'ALL' and site_set == 'ALL'")
    assert set(regions) == set(published.region)
    for row in published.itertuples(index=False):
        assert set(regions[row.region]) == set(cfg["waves"])
        cell = regions[row.region][row.wave]
        assert cell["observed_raw"] == row.naive_rate
        assert cell["corrected"] == row.psi_mean
        assert cell["corrected_low"] == row.psi_low
        assert cell["corrected_high"] == row.psi_high
        assert 0 <= cell["replay_raw"] <= 1

    def mean(waves, period, field):
        return sum(waves[wave][field] for wave in cfg[period]) / len(cfg[period])

    for waves in regions.values():
        observed = mean(waves, "early_waves", "observed_raw")
        assert mean(waves, "early_waves", "replay_raw") == pytest.approx(observed, abs=0.10)
    # Pool the late waves of both reduced-effort regions: 8 sites each, and true presence also falls there.
    reduced = [regions[area] for area in ("NORTH", "CENTRAL")]
    replay, observed = (sum(mean(waves, "late_waves", field) for waves in reduced)
                        for field in ("replay_raw", "observed_raw"))
    assert replay > observed
