"""Infer site occupancy from repeated surveys with false detections."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import sys

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from tqdm import tqdm

from canopy.common import Config
from canopy.ghost.data import GhostData

from .detection import KEY, THRESHOLD, ObservationModel, design, false_design, fit_observation, survey_rows
from .settings import Settings

PRIOR_KEY = ["species_id", "region", "wave"]
DRAW_ATTR = "ghost_presence_draws"


def cell_grid(data: GhostData, waves: list[str]) -> pd.DataFrame:
    return (
        pd.DataFrame(product(sorted(data.sites["site_id"]), sorted(data.species["species_id"]), sorted(waves)),
                     columns=KEY)
        .merge(data.sites[["site_id", "region", "site_set"]], on="site_id", validate="many_to_one")
    )


def _row_cells(rows: pd.DataFrame, cells: pd.DataFrame) -> np.ndarray:
    return pd.MultiIndex.from_frame(cells[KEY]).get_indexer(pd.MultiIndex.from_frame(rows[KEY]))


def _em_prior(llr: np.ndarray, groups: np.ndarray, anchor: np.ndarray, settings: Settings) -> np.ndarray:
    # Unobserved cells have equal likelihoods under both states and contribute no evidence to EM.
    observed = llr != 0
    count = np.bincount(groups[observed], minlength=len(anchor))
    prior = anchor.copy()
    for _ in range(settings.em_iterations):
        posterior = expit(logit(prior[groups[observed]]) + llr[observed])
        total = np.bincount(groups[observed], weights=posterior, minlength=len(anchor))
        update = (total + settings.prior_strength * anchor) / (count + settings.prior_strength)
        if np.max(np.abs(update - prior), initial=0) < THRESHOLD:
            return update
        prior = update
    return prior


@dataclass(frozen=True)
class Replicate:
    present: ObservationModel
    absent: ObservationModel
    prior: pd.Series
    species_prior: pd.Series


@dataclass(frozen=True, eq=False)
class PresenceDraws:
    """Read-only joint draws keyed by cell, retained when pandas subsets a prediction."""

    index: pd.MultiIndex
    values: np.ndarray

    def __deepcopy__(self, memo):
        return self


@dataclass(frozen=True)
class OccupancyModel:
    replicates: tuple[Replicate, ...]
    settings: Settings
    waves: list[str]
    seed: int

    def predict(self, data: GhostData, sites: list[str]) -> pd.DataFrame:
        """Return contract occupancy rows and retain joint latent draws for trend summaries."""
        cells = cell_grid(data, self.waves)
        rows = survey_rows(data, self.waves)
        features = design(rows)
        absent_features = false_design(features)
        cell_id = _row_cells(rows, cells)
        prior_key = pd.MultiIndex.from_frame(cells[PRIOR_KEY])
        all_probabilities = []
        for replicate in self.replicates:
            present, like_present = replicate.present.likelihood(rows, features)
            _, like_absent = replicate.absent.likelihood(rows, absent_features)
            llr = np.bincount(cell_id, weights=like_present - like_absent, minlength=len(cells))
            fallback = cells["species_id"].map(replicate.species_prior).fillna(0.5).to_numpy()
            prior = replicate.prior.reindex(prior_key).fillna(pd.Series(fallback, index=prior_key)).to_numpy()
            all_probabilities.append(expit(logit(prior) + llr))
            if len(all_probabilities) == 1:
                cells["p_detect"] = -np.expm1(
                    np.bincount(cell_id, weights=np.log1p(-present), minlength=len(cells))
                )

        cells["psi"] = all_probabilities[0]
        bootstrap = np.asarray(all_probabilities[1:] or all_probabilities)
        tail = (1 - self.settings.interval) / 2
        low, high = np.quantile(bootstrap, [tail, 1 - tail], axis=0)
        cells["psi_low"] = np.minimum(low, cells["psi"])
        cells["psi_high"] = np.maximum(high, cells["psi"])
        cells["naive_detected"] = (np.bincount(cell_id[rows["detected"].eq(1)], minlength=len(cells)) > 0).astype(int)
        cells["n_surveys"] = np.bincount(cell_id, minlength=len(cells))
        cells["method"] = "detection_logistic_em"

        rng = np.random.default_rng(self.seed)
        draws = bootstrap[np.arange(self.settings.draws) % len(bootstrap)] > rng.random(
            (self.settings.draws, len(cells))
        )
        selected = cells["site_id"].isin(sites).to_numpy()
        result = cells.loc[selected].drop(columns="region").reset_index(drop=True)
        values = draws[:, selected]
        values.setflags(write=False)
        result.attrs[DRAW_ATTR] = PresenceDraws(pd.MultiIndex.from_frame(result[KEY]), values)
        return result


def fit(data: GhostData, cfg: Config, truth_sites: list[str]) -> OccupancyModel:
    """Fit detection from the supplied sites' truth; estimate priors from detections at all sites."""
    settings = Settings.from_config(cfg)
    waves = cfg["waves"]
    rng = np.random.default_rng(cfg["seed"])
    cells = cell_grid(data, waves)
    rows = survey_rows(data, waves)
    features = design(rows)
    absent_features = false_design(features)
    cell_id = _row_cells(rows, cells)
    prior_group, prior_keys = pd.MultiIndex.from_frame(cells[PRIOR_KEY]).factorize(sort=True)
    species_group, species_keys = pd.Index(cells["species_id"]).factorize(sort=True)
    prior_species = species_keys.get_indexer(prior_keys.get_level_values(0))

    truth = data.truth_for(truth_sites)
    labelled = rows[KEY].join(truth.set_index(KEY)["occupied"], on=KEY, validate="many_to_one")
    calibration_sites = sorted(labelled.loc[labelled["occupied"].notna(), "site_id"].unique())
    if not calibration_sites:
        raise ValueError("no detector outputs match truth for the supplied truth_sites")
    site_index = pd.Index(calibration_sites)
    sample_id = site_index.get_indexer(labelled["site_id"])
    occupied = labelled["occupied"].eq(1).fillna(False).to_numpy()
    unoccupied = labelled["occupied"].eq(0).fillna(False).to_numpy()

    replicates = []
    bootstraps = tqdm(range(settings.bootstrap + 1), desc="Fitting occupancy",
                      delay=10, disable=not sys.stderr.isatty())
    for iteration in bootstraps:
        n_sites = len(calibration_sites)
        counts = np.ones(n_sites, dtype=int)
        if iteration:
            counts = np.bincount(rng.integers(n_sites, size=n_sites), minlength=n_sites)
        present = fit_observation(rows.loc[occupied], features.loc[occupied],
                                  counts[sample_id[occupied]], settings.score_bins)
        absent = fit_observation(rows.loc[unoccupied], absent_features.loc[unoccupied],
                                 counts[sample_id[unoccupied]], settings.score_bins)
        _, like_present = present.likelihood(rows, features)
        _, like_absent = absent.likelihood(rows, absent_features)
        llr = np.bincount(cell_id, weights=like_present - like_absent, minlength=len(cells))
        pooled = _em_prior(llr, species_group, np.full(len(species_keys), 0.5), settings)
        grouped = _em_prior(llr, prior_group, pooled[prior_species], settings)
        replicates.append(Replicate(present, absent, pd.Series(grouped, index=prior_keys),
                                    pd.Series(pooled, index=species_keys)))
    return OccupancyModel(tuple(replicates), settings, list(waves), cfg["seed"])
