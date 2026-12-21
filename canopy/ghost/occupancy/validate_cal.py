"""Preliminary grouped CAL checks against raw detections and optional score likelihoods."""

from __future__ import annotations

import argparse
from dataclasses import replace
from itertools import product
import json

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from canopy.common import Config, read_json
from canopy.ghost import load_data, load_ghost_config
from canopy.ghost.data import GhostData

from .detection import KEY
from .model import fit
from .settings import Settings
from .summary import trends


def _classification(predicted: pd.Series, actual: pd.Series) -> dict:
    true_positive = int((predicted & actual).sum())
    calls = int(predicted.sum())
    losses = int(actual.sum())
    return {
        "calls": calls,
        "losses": losses,
        "precision": true_positive / calls if calls else None,
        "recall": true_positive / losses if losses else None,
        "f1": 2 * true_positive / (calls + losses) if calls + losses else 0.0,
    }


def _calibration(predicted: pd.Series, actual: pd.Series) -> dict:
    bins = pd.cut(predicted, np.linspace(0, 1, 6), include_lowest=True)
    reliability = (
        pd.DataFrame(dict(predicted=predicted, observed=actual))
        .groupby(bins, observed=True)
        .agg(n=("observed", "size"), predicted=("predicted", "mean"), observed=("observed", "mean"))
        .reset_index(drop=True)
    )
    gap = (reliability.predicted - reliability.observed).abs()
    return {
        "brier": float(((predicted - actual) ** 2).mean()),
        "calibration_error": float((reliability.n * gap).sum() / len(actual)),
        "bins": reliability.to_dict("records"),
    }


def evaluate_cal(
    data: GhostData, cfg: Config, folds: int, held_out_sites: list[list[str]] | None = None,
) -> dict:
    """Return out-of-fold CAL occupancy, trend and threshold comparisons."""
    sites = data.sites.query("site_set == 'CAL'").sort_values("site_id")
    if held_out_sites is None:
        if folds < 2 or sites.groupby("region").size().min() < folds:
            raise ValueError("need at least two folds and one CAL site per region in every fold")
        splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=cfg["seed"])
        held_out_sites = [sites.iloc[validation]["site_id"].tolist()
                          for _, validation in splitter.split(sites, sites["region"])]
    cal = set(sites["site_id"])
    if (len(held_out_sites) < 2 or not all(held_out_sites)
            or sorted(site for group in held_out_sites for site in group) != sorted(cal)):
        raise ValueError("held-out folds must contain every CAL site exactly once")
    predictions, summaries = [], []
    for validation_sites in held_out_sites:
        training_sites = sorted(cal.difference(validation_sites))
        occupancy = fit(data, cfg, training_sites).predict(data, validation_sites)
        summaries.append(trends(occupancy, cfg))
        occupancy.attrs.clear()
        predictions.append(occupancy)

    truth = data.truth_for(sites["site_id"])
    occupancy = pd.concat(predictions, ignore_index=True).merge(truth, on=KEY, validate="one_to_one")
    trends_oof = pd.concat(summaries, ignore_index=True)
    early = truth[truth.wave.isin(cfg["early_waves"])].groupby(KEY[:2]).occupied.mean()
    late = truth[truth.wave.isin(cfg["late_waves"])].groupby(KEY[:2]).occupied.mean()
    changes = trends_oof.join((late - early).rename("actual_change"), on=KEY[:2]).dropna(subset=["actual_change"])
    actual_loss = changes.actual_change < 0

    fields = ["psi", "naive_detected", "occupied"]
    regional = occupancy.merge(sites[["site_id", "region"]], on="site_id", validate="many_to_one")
    wave_means = regional.groupby(["region", "wave"])[fields].mean()
    early_rates = regional[regional.wave.isin(cfg["early_waves"])].groupby("region")[fields].mean()
    late_rates = regional[regional.wave.isin(cfg["late_waves"])].groupby("region")[fields].mean()
    regional_change = (late_rates - early_rates).rename(
        columns={"psi": "corrected", "naive_detected": "naive", "occupied": "truth"}
    )

    candidates = []
    for probability, change in product((0.70, 0.75, 0.80, 0.85, 0.90), (0.10, 0.15, 0.20, 0.25)):
        calls = changes.p_decline.ge(probability) & changes.delta.le(-change)
        candidates.append(dict(direction_probability=probability, min_change=change,
                               **_classification(calls, actual_loss)))
    candidate = max(candidates, key=lambda row: (row["f1"], row["precision"] or 0,
                                                 row["direction_probability"], row["min_change"]))
    return {
        "status": "preliminary",
        "folds": len(held_out_sites),
        "sites": len(sites),
        "occupancy_cells": len(occupancy),
        "site_species_trends": len(changes),
        "corrected": _calibration(occupancy.psi, occupancy.occupied),
        "naive": _calibration(occupancy.naive_detected, occupancy.occupied),
        "regional_waves": {
            area: waves.droplevel("region").rename(columns={
                "psi": "corrected", "naive_detected": "naive", "occupied": "truth",
            }).to_dict("index")
            for area, waves in wave_means.groupby(level="region")
        },
        "regional_changes": regional_change.to_dict("index"),
        "regional_change_mae": {
            key: float((regional_change[key] - regional_change.truth).abs().mean())
            for key in ("corrected", "naive")
        },
        "genuine_loss": _classification(changes.label.eq("genuine_loss"), actual_loss),
        "naive_loss": _classification(changes.naive_delta.lt(0), actual_loss),
        "best_loss_thresholds_in_grid": candidate,
    }


def main(argv: list[str] | None = None) -> None:
    """Print preliminary CAL-only metrics and optionally compare score evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    folds_option = parser.add_mutually_exclusive_group()
    folds_option.add_argument("--folds", type=int)
    folds_option.add_argument("--folds-from", help="Use held-out site groups from ghost_eval.json")
    parser.add_argument("--artifacts-root", default="artifacts")
    parser.add_argument("--compare-score-bins", type=int)
    args = parser.parse_args(argv)
    cfg = load_ghost_config(args.config, args.artifacts_root)
    data = load_data(cfg)
    folds = args.folds if args.folds is not None else cfg["evaluate"].get("folds", 5)
    held_out_sites = None
    if args.folds_from:
        cv = read_json(args.folds_from)["cv"]
        if cv["seed"] != cfg["seed"]:
            parser.error("ghost_eval.json seed must match the config seed")
        held_out_sites = cv["held_out_sites"]
    report = evaluate_cal(data, cfg, folds, held_out_sites)
    if args.compare_score_bins is not None:
        settings = Settings.from_config(cfg)
        options = dict(cfg["occupancy"], score_bins=args.compare_score_bins)
        alternate = replace(cfg, data=dict(cfg.data, occupancy=options))
        report = {
            str(settings.score_bins): report,
            str(args.compare_score_bins): evaluate_cal(data, alternate, folds, held_out_sites),
        }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
