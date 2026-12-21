"""Contract-valid Ghost artifacts for every stage, so each role can build before the others finish.

    python -m tests.fixtures.ghost.make_artifacts      # writes artifacts/ghost_sample/

The tables have the right shape and plausible values, but the occupancy, trend, priority and plan
values are made up, not modelled. Never report numbers computed from them.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from canopy.common.config import Config
from canopy.common.io import utc_now, write_json, write_table
from canopy.common.validate import check_dataset

from .make_raw import clean_frames

EARLY, LATE = ("W0", "W1"), ("W2", "W3")


def make_artifacts(artifacts_root: Path | str = "artifacts", dataset_id: str = "ghost_sample", seed: int = 7) -> Config:
    cfg = Config(path=Path("configs/ghost/ghost_fixture.yaml"), data={"dataset_id": dataset_id, "root": ""},
                 artifacts_root=Path(artifacts_root))
    rng = np.random.default_rng(seed)
    f = clean_frames(seed)
    sites, species = f["sites"], f["species"]
    set_of = dict(zip(sites["site_id"], sites["site_set"]))
    region_of = dict(zip(sites["site_id"], sites["region"]))

    write_table(cfg, "ghost_sites", sites)
    write_table(cfg, "ghost_species", species)
    surveys = f["surveys"].astype({"scheduled_minutes": float, "active_minutes": float})
    surveys["effort_fraction"] = surveys["active_minutes"] / surveys["scheduled_minutes"]
    surveys["quality_flags"] = ""
    write_table(cfg, "ghost_surveys", surveys)
    det = f["detections"].merge(surveys[["survey_id", "site_id", "wave"]], on="survey_id")
    det = det.rename(columns={"reported_detection": "detected"})
    det["quality_flags"] = ""
    write_table(cfg, "ghost_detections", det)
    hab = f["habitat"].copy()
    hab["quality_flags"] = ""
    write_table(cfg, "ghost_habitat", hab)
    truth = f["truth"][f["truth"]["site_id"].map(set_of) == "CAL"]
    write_table(cfg, "ghost_truth", truth)

    naive = det.groupby(["site_id", "species_id", "wave"]).agg(naive_detected=("detected", "max"),
                                                                n_surveys=("survey_id", "nunique")).reset_index()
    occ = naive.copy()
    occ["site_set"] = occ["site_id"].map(set_of)
    occ["psi"] = np.where(occ["naive_detected"] == 1, rng.uniform(0.6, 0.99, len(occ)), rng.uniform(0.02, 0.5, len(occ)))
    half = rng.uniform(0.03, 0.25, len(occ))
    occ["psi_low"], occ["psi_high"] = (occ["psi"] - half).clip(0, 1), (occ["psi"] + half).clip(0, 1)
    occ["p_detect"] = rng.uniform(0.3, 0.95, len(occ))
    occ["method"] = "fixture"
    write_table(cfg, "ghost_occupancy", occ)

    def mean_over(waves, column):
        return occ[occ["wave"].isin(waves)].groupby(["site_id", "species_id"])[column].mean()

    tr = pd.DataFrame({"psi_early": mean_over(EARLY, "psi"), "psi_late": mean_over(LATE, "psi"),
                       "naive_early": mean_over(EARLY, "naive_detected"),
                       "naive_late": mean_over(LATE, "naive_detected")}).reset_index()
    tr["site_set"] = tr["site_id"].map(set_of)
    tr["delta"] = tr["psi_late"] - tr["psi_early"]
    spread = rng.uniform(0.05, 0.4, len(tr))
    tr["delta_low"], tr["delta_high"] = (tr["delta"] - spread).clip(-1, 1), (tr["delta"] + spread).clip(-1, 1)
    tr["p_decline"] = (0.5 - tr["delta"] / (2 * spread + 1e-9)).clip(0, 1)
    tr["naive_delta"] = tr["naive_late"] - tr["naive_early"]
    tr["label"] = np.select(
        [tr["delta_high"] < 0, tr["delta_low"] > 0, tr["naive_delta"] < 0, tr["naive_delta"] > 0, spread > 0.3],
        ["genuine_loss", "genuine_gain", "apparent_loss", "apparent_gain", "uncertain"], "stable")
    tr["reason"] = "fixture value"
    write_table(cfg, "ghost_trends", tr)

    occ["region"] = occ["site_id"].map(region_of)
    rows = []
    for (region, wave), g in occ.groupby(["region", "wave"]):
        for sp, h in list(g.groupby("species_id")) + [("ALL", g)]:
            for site_set, k in [("ALL", h)] + list(h.groupby("site_set")):
                rows.append({"region": region, "species_id": sp, "wave": wave, "site_set": site_set,
                             "naive_rate": k["naive_detected"].mean(), "psi_mean": k["psi"].mean(),
                             "psi_low": k["psi_low"].mean(), "psi_high": k["psi_high"].mean(),
                             "n_sites": k["site_id"].nunique()})
    write_table(cfg, "ghost_region_trends", pd.DataFrame(rows))

    pr = sites[["site_id", "region", "site_set", "audit_cost"]].copy()
    pr["priority"] = rng.uniform(0, 10, len(pr)).round(3)
    pr["rank"] = pr["priority"].rank(ascending=False, method="first").astype(int)
    pr["breakdown_json"] = [json.dumps({"uncertainty": round(float(v), 3)}) for v in rng.uniform(0, 1, len(pr))]
    write_table(cfg, "ghost_priority", pr)

    blind = pr[pr["site_set"] == "BLIND"].sort_values("priority", ascending=False)
    chosen = pd.concat([blind[blind["region"] == r].nsmallest(2, "audit_cost") for r in ("NORTH", "CENTRAL", "SOUTH")])
    selected = [{"site_id": s.site_id, "region": s.region, "audit_cost": int(s.audit_cost),
                 "priority": float(s.priority), "reason": "fixture choice"} for s in chosen.itertuples()]
    total = sum(s["audit_cost"] for s in selected)
    write_json(cfg.artifacts / "field_plan.json", {
        "created_at": utc_now(), "budget": 30, "min_per_region": 2, "candidates": "BLIND", "method": "fixture",
        "total_cost": total, "objective": float(chosen["priority"].sum()), "selected": selected,
        "regions": {r: {"sites": int((chosen["region"] == r).sum())} for r in ("NORTH", "CENTRAL", "SOUTH")},
        "baselines": {}})
    write_json(cfg.artifacts / "cleaning_report.json", {
        "created_at": utc_now(), "inputs": {}, "rows_out": {"ghost_surveys": len(surveys)},
        "fixes": [{"file": "surveys.csv", "issue": "fixture", "rows": 0, "action": "none"}]})
    write_json(cfg.artifacts / "ghost_eval.json", {
        "created_at": utc_now(), "git_sha": "fixture", "config_hash": "fixture", "cv": {"folds": 0},
        "occupancy": {}, "trends": {}, "regions": {}, "plan": {}, "disclosures": ["fixture values, not results"]})
    return cfg


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--artifacts-root", default="artifacts")
    parser.add_argument("--dataset-id", default="ghost_sample")
    args = parser.parse_args(argv)
    cfg = make_artifacts(args.artifacts_root, args.dataset_id)
    errors = check_dataset(cfg.artifacts)
    print("\n".join(errors) if errors else f"{cfg.artifacts}: contract OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
