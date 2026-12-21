"""Exercise contract-runner integration with a truth-isolated stand-in."""
import json
import sys
from types import ModuleType

import pandas as pd

from canopy.ghost.evaluate import folds
from canopy.ghost.run import main
from canopy.common import read_json, read_table
from tests.fixtures.ghost.make_artifacts import make_artifacts


def test_cli_repeatable_and_fit_never_sees_held_truth(tmp_path, monkeypatch):
    cfg = make_artifacts(tmp_path, "ghost_fixture")
    config = tmp_path / "fixture.yaml"
    config.write_text("dataset_id: ghost_fixture\nraw_dir: data/raw/ghost_fixture\n"
                      "evaluate: {folds: 2}\nplan: {min_per_region: 1}\n")
    module = ModuleType("canopy.ghost.occupancy")
    pending = []
    seen = []
    occ = read_table(cfg, "ghost_occupancy")
    trend = read_table(cfg, "ghost_trends")

    class Model:
        def predict(self, data, sites):
            assert data.truth.empty
            assert not set(sites) & pending.pop()
            seen.extend(sites)
            return occ.loc[occ.site_id.isin(sites)]

    def fit(data, config, truth_sites):
        assert set(data.truth.site_id) == set(truth_sites)
        pending.append(set(truth_sites))
        return Model()

    module.fit = fit
    module.trends = lambda frame, config: trend.loc[trend.site_id.isin(frame.site_id)]

    def regional(frame, data, config):
        rows = frame.merge(data.sites[["site_id", "region"]], on="site_id")
        rows = pd.concat([rows, rows.assign(species_id="ALL")])
        keys = ["region", "species_id", "wave", "site_set"]
        return rows[keys].drop_duplicates().assign(psi_low=0.0, psi_high=1.0)

    module.region_trends = regional
    monkeypatch.setitem(sys.modules, module.__name__, module)
    args = ["--config", str(config), "--artifacts-root", str(tmp_path), "--stages", "plan,evaluate"]
    assert main(args) == 0
    files = [cfg.artifacts / name for name in ("ghost_priority.parquet", "field_plan.json", "ghost_eval.json")]
    first = [path.read_bytes() for path in files]
    report = read_json(files[-1])
    sites = read_table(cfg, "ghost_sites")
    assert sorted(seen) == sorted(sites.loc[sites.site_set.eq("CAL"), "site_id"])
    assert report["plan"]["n_feasible"] == 2
    assert report["occupancy"]["raw"]["n"] == report["occupancy"]["corrected"]["n"]
    corrected = report["occupancy"]["corrected"]
    assert "interval_coverage" not in corrected
    assert corrected["region_interval_coverage"] == 1
    assert corrected["region_interval_n"] == 2 * 3 * 4 * occ.species_id.nunique()
    assert corrected["region_all_interval_coverage"] == 1
    assert corrected["region_all_interval_n"] == 2 * 3 * 4
    assert corrected["nominal_coverage"] == 0.9

    plan = read_json(files[1])
    scored = read_table(cfg, "ghost_priority")
    for region, summary in plan["regions"].items():
        chosen = [row for row in plan["selected"] if row["region"] == region]
        assert summary["priority_total"] == sum(row["priority"] for row in chosen)
        candidates = scored.loc[scored.region.eq(region) & scored.site_set.eq("BLIND")]
        assert abs(summary["candidate_priority_total"] - candidates.priority.sum()) < 1e-12
        breakdowns = scored.set_index("site_id").loc[
            [row["site_id"] for row in chosen], "breakdown_json"
        ].map(json.loads)
        for label in ("genuine_losses", "apparent_losses"):
            assert summary[label] == sum(part[label] for part in breakdowns)
        widths = sum(part["interval_width_sum"] for part in breakdowns)
        n = sum(part["interval_count"] for part in breakdowns)
        assert summary["mean_interval_width"] == (widths / n if n else None)
    reasons = [row["reason"] for row in plan["selected"]]
    assert len(set(reasons)) > 1
    assert all(len(reason) < 160 for reason in reasons)
    assert main(args) == 0
    assert [path.read_bytes() for path in files] == first


def test_round_robin_balances_regions():
    sites = pd.DataFrame({"site_id": [str(i) for i in range(12)], "site_set": ["CAL"] * 11 + ["BLIND"],
                          "region": ["A"] * 4 + ["B"] * 4 + ["C"] * 4})
    groups = folds(sites, 3, 12)
    assert sorted(int(site) for group in groups for site in group) == list(range(11))
    assert max(map(len, groups)) - min(map(len, groups)) <= 1
    for region in ("A", "B", "C"):
        ids = set(sites.loc[sites.region.eq(region), "site_id"])
        counts = [len(ids.intersection(group)) for group in groups]
        assert max(counts) - min(counts) <= 1
