"""Evaluate detection correction and field plans on held-out CAL sites."""
from __future__ import annotations

from dataclasses import replace
from importlib import import_module

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from canopy.common import Config, write_json
from canopy.ghost import load_data
from canopy.ghost.plan import revision, score, select

KEY = ["site_id", "species_id", "wave"]


def folds(sites: pd.DataFrame, count: int, seed: int) -> list[list[str]]:
    """Shuffle CAL sites within each region and distribute them round-robin."""
    cal = sites.loc[sites.site_set.eq("CAL")]
    if not 2 <= count <= len(cal):
        raise ValueError("evaluate.folds must be between 2 and the number of CAL sites")
    rng = np.random.default_rng(seed)
    result = [[] for _ in range(count)]
    offset = 0
    for _, group in cal.groupby("region", sort=True):
        for site in rng.permutation(sorted(group.site_id)):
            result[offset % count].append(str(site))
            offset += 1
    return [sorted(group) for group in result]


def _probability_metrics(frame, column):
    paired = frame[["occupied", column]].dropna()
    y, p = paired.occupied.to_numpy(), paired[column].to_numpy()
    if not len(y):
        return dict(n=0, brier=None, log_loss=None, auroc=None)
    clipped = np.clip(p, 1e-15, 1 - 1e-15)
    return {
        "n": len(y), "brier": float(np.mean((p - y) ** 2)),
        "log_loss": float(-np.mean(y * np.log(clipped) + (1 - y) * np.log1p(-clipped))),
        "auroc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
    }


def _interval_checks(regional, actual, sites):
    keys = ["region", "species_id", "wave"]
    truth = actual.merge(sites[["site_id", "region"]], on="site_id", validate="many_to_one")
    truth = pd.concat([truth, truth.assign(species_id="ALL")], ignore_index=True)
    shares = truth.groupby(keys, as_index=False).occupied.mean()
    intervals = regional.loc[regional.site_set.eq("CAL"), keys + ["psi_low", "psi_high"]]
    matched = intervals.merge(shares, on=keys, validate="one_to_one").dropna()
    return matched.assign(covered=matched.occupied.between(matched.psi_low, matched.psi_high))


def _occupancy(frame, checks, nominal):
    matched = frame.dropna(subset=["psi", "naive_detected"])
    corrected = {**_probability_metrics(matched, "psi"), "nominal_coverage": nominal}
    all_species = checks.species_id.eq("ALL")
    for prefix, mask in (("region", ~all_species), ("region_all", all_species)):
        covered = checks.loc[mask, "covered"]
        corrected[f"{prefix}_interval_n"] = len(covered)
        corrected[f"{prefix}_interval_coverage"] = float(covered.mean()) if len(covered) else None
    return {"corrected": corrected, "raw": _probability_metrics(matched, "naive_detected")}


def _change(frame, keys, values, cfg):
    early = frame.loc[frame.wave.isin(cfg["early_waves"])].groupby(keys)[values].mean()
    late = frame.loc[frame.wave.isin(cfg["late_waves"])].groupby(keys)[values].mean()
    return late - early


def _direction(delta):
    return np.select([delta.lt(0), delta.gt(0)], ["loss", "gain"], default="stable")


def _labels(trends):
    return trends.set_index(KEY[:2])[["label", "naive_delta"]]


def _loss_metrics(labels, predicted_loss, truth):
    actual_loss = truth.eq("loss")
    tp = int((actual_loss & predicted_loss).sum())
    fp = int((~actual_loss & predicted_loss).sum())
    fn = int((actual_loss & ~predicted_loss).sum())
    return {
        "n": len(truth), "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
        "confusion": pd.crosstab(truth, labels).to_dict(orient="index"),
    }


def _trend_metrics(labels, truth_delta):
    frame = labels.join(truth_delta.rename("delta")).dropna()
    truth = pd.Series(_direction(frame.delta), index=frame.index)
    raw = pd.Series(_direction(frame.naive_delta), index=frame.index)
    corrected = _loss_metrics(frame.label, frame.label.eq("genuine_loss"), truth)
    baseline = _loss_metrics(raw, raw.eq("loss"), truth)
    return {"corrected": corrected, "raw": baseline, "misleading_raw_losses": baseline["fp"]}


def _region_metrics(frame, cfg):
    columns = ["occupied", "psi", "naive_detected"]
    paired = frame.dropna(subset=columns)
    means = paired.groupby(["region", "wave"])[columns].mean().reset_index()
    changes = _change(means, ["region"], columns, cfg)

    def compare(row):
        return {
            "truth": float(row.occupied),
            "corrected": {"estimate": float(row.psi), "absolute_error": float(abs(row.psi - row.occupied))},
            "raw": {"estimate": float(row.naive_detected),
                    "absolute_error": float(abs(row.naive_detected - row.occupied))},
        }

    return {region: {"waves": {row.wave: compare(row) for row in waves.itertuples()},
                     "change": compare(changes.loc[region]) if region in changes.index
                     and changes.loc[region].notna().all() else None}
            for region, waves in means.groupby("region")}


def _fold_plan(data, all_sites, trends, regional, cfg, truth_delta):
    priorities = score(data.sites, data.species, trends,
                       regional, cfg["late_waves"])
    weights = data.species.set_index("species_id").conservation_weight
    losses = truth_delta[truth_delta.lt(0)].reset_index()
    by_site = losses.assign(weight=losses.species_id.map(weights)).groupby("site_id").weight.sum().to_dict()
    options = cfg["plan"]
    budget, minimum = options.get("budget", 30), options.get("min_per_region", 2)
    candidate_ids = sorted(data.sites.site_id)
    try:
        corrected = select(priorities, all_sites, budget, minimum, candidate_ids,
                           seed=cfg["seed"], loss_weights=by_site)
    except ValueError as error:
        return {"status": "infeasible", "reason": str(error)}
    raw = trends.assign(value=trends.naive_delta.lt(0) * trends.species_id.map(weights))
    raw = raw.groupby("site_id").value.sum().reindex(candidate_ids, fill_value=0).reset_index(name="priority")
    raw_plan = select(raw, all_sites, budget, minimum, candidate_ids, seed=cfg["seed"])

    def found(plan):
        return {"weighted_true_losses": int(sum(by_site.get(s["site_id"], 0) for s in plan["selected"])),
                "sites": [s["site_id"] for s in plan["selected"]], "total_cost": plan["total_cost"]}

    return {"status": "ok", "corrected": found(corrected), "raw": found(raw_plan),
            "baselines": corrected["baselines"]}


def run(cfg: Config) -> None:
    """Fit on training CAL truth and write predictions scored only on held-out CAL sites."""
    sha, date = revision()
    payload = {
        "created_at": date, "git_sha": sha, "config_hash": cfg.hash,
        "cv": {"folds": 0}, "occupancy": {}, "trends": {}, "regions": {}, "plan": {},
        "disclosures": ["Synthetic data.", "BLIND sites have no reference truth."],
    }
    destination = cfg.artifacts / "ghost_eval.json"
    try:
        occupancy = import_module("canopy.ghost.occupancy")
    except ModuleNotFoundError as error:
        if error.name != "canopy.ghost.occupancy":
            raise
        payload["disclosures"].append("No metrics computed because the occupancy stage is unavailable.")
        write_json(destination, payload)
        return

    data = load_data(cfg)
    groups = folds(data.sites, cfg["evaluate"].get("folds", 5), cfg["seed"])
    sites = data.cal_sites()
    truth_delta = _change(data.truth_for(sites), KEY[:2], ["occupied"], cfg).occupied
    predictions, labels, plans, checks = [], [], [], []
    for holdout in groups:
        train = sorted(set(sites) - set(holdout))
        training = replace(data, truth=data.truth_for(train))
        model = occupancy.fit(training, cfg, train)
        no_truth = data.truth.iloc[:0].copy()
        predicted = model.predict(replace(data, truth=no_truth), holdout)
        predicted = predicted.loc[predicted.site_id.isin(holdout)]
        trends = occupancy.trends(predicted, cfg)
        labels.append(_labels(trends))
        held_sites = data.sites.loc[data.sites.site_id.isin(holdout)]
        held = replace(data, sites=held_sites, truth=no_truth)
        actual = data.truth_for(holdout)
        predictions.append(actual.merge(predicted, on=KEY, validate="one_to_one", how="left"))
        regional = occupancy.region_trends(predicted, held, cfg)
        checks.append(_interval_checks(regional, actual, held_sites))
        plans.append(_fold_plan(held, data.sites, trends, regional, cfg,
                                truth_delta[truth_delta.index.get_level_values("site_id").isin(holdout)]))

    frame = pd.concat(predictions, ignore_index=True).merge(data.sites[["site_id", "region"]], on="site_id")
    payload["cv"] = {"folds": len(groups), "seed": cfg["seed"], "held_out_sites": groups, "n_sites": len(sites),
                     "n_truth_rows": len(frame)}
    payload["occupancy"] = _occupancy(frame, pd.concat(checks, ignore_index=True), cfg["occupancy"].get("interval", 0.9))
    payload["trends"] = _trend_metrics(pd.concat(labels), truth_delta)
    payload["regions"] = _region_metrics(frame, cfg)
    payload["plan"] = {"folds": plans, "n_feasible": sum(p["status"] == "ok" for p in plans)}
    payload["disclosures"] += [
        "Raw detections have no uncertainty interval. Undefined metrics are null.",
        "Folds hold out reference truth from fit. The occupancy model may use unlabeled surveys "
        "from all sites to estimate occupancy priors.",
        "Trend settings are fixed across folds. If their upstream defaults were chosen on these "
        "CAL sites, label and plan metrics do not independently validate that tuning.",
        "The effort terms, the link between waves, the evidence weight and the loss thresholds were "
        "chosen by comparing variants on the same 60 CAL sites, so these metrics are somewhat "
        "optimistic, not independent.",
        "Coverage measures how often each regional interval contains the true share of occupied held-out sites for that wave, by species and across all species.",
        "Plans are omitted for folds that cannot meet the configured budget and regional minimum.",
    ]
    write_json(destination, payload)
