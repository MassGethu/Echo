"""Infer site occupancy from repeated surveys with false detections."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
import sys

import numpy as np
import pandas as pd
from tqdm import tqdm

from canopy.common import Config
from canopy.ghost.data import GhostData

from .detection import (KEY, ObservationModel, ScoreModel, design, false_design, fit_observation, fit_scores,
                        survey_rows)
from .dynamics import Dynamics, covariates, histories
from .settings import Settings

DRAW_ATTR = "ghost_presence_draws"


def cell_grid(data: GhostData, waves: list[str]) -> pd.DataFrame:
    return (
        pd.DataFrame(product(sorted(data.sites["site_id"]), sorted(data.species["species_id"]), waves),
                     columns=KEY)
        .merge(data.sites[["site_id", "region", "site_set"]], on="site_id", validate="many_to_one")
    )


def _row_cells(rows: pd.DataFrame, cells: pd.DataFrame) -> np.ndarray:
    return pd.MultiIndex.from_frame(cells[KEY]).get_indexer(pd.MultiIndex.from_frame(rows[KEY]))


@dataclass(frozen=True)
class Replicate:
    present: ObservationModel
    absent: ObservationModel
    scores: ScoreModel | None
    dynamics: Dynamics | None = None

    def evidence(self, rows, features, absent_features, cell_id, shape, weight) -> tuple[np.ndarray, np.ndarray]:
        """Return P(detected | present) per visit and the log evidence for presence per site-species and wave."""
        probability, like_present = self.present.likelihood(rows, features)
        ratio = like_present - self.absent.likelihood(rows, absent_features)[1]
        if self.scores is not None:
            ratio = ratio + self.scores.log_ratio(rows)
        # Visits to one site are not fully independent, so their combined evidence is discounted.
        return probability, weight * np.bincount(cell_id, weights=ratio, minlength=np.prod(shape)).reshape(shape)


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
        shape = (len(cells) // len(self.waves), len(self.waves))
        first, steps = covariates(data, cells, self.waves)
        paths = histories(len(self.waves))
        posteriors = []
        for replicate in self.replicates:
            present, evidence = replicate.evidence(rows, features, absent_features, cell_id, shape,
                                                   self.settings.evidence_weight)
            posteriors.append(replicate.dynamics.posterior(evidence, first, steps))
            if len(posteriors) == 1:
                cells["p_detect"] = -np.expm1(
                    np.bincount(cell_id, weights=np.log1p(-present), minlength=len(cells))
                )

        probabilities = [np.clip(weight @ paths, 0, 1).ravel() for weight in posteriors]
        cells["psi"] = probabilities[0]
        bootstrap = np.asarray(probabilities[1:] or probabilities)
        tail = (1 - self.settings.interval) / 2
        low, high = np.quantile(bootstrap, [tail, 1 - tail], axis=0)
        cells["psi_low"] = np.minimum(low, cells["psi"])
        cells["psi_high"] = np.maximum(high, cells["psi"])
        cells["naive_detected"] = (np.bincount(cell_id[rows["detected"].eq(1)], minlength=len(cells)) > 0).astype(int)
        cells["n_surveys"] = np.bincount(cell_id, minlength=len(cells))
        cells["method"] = "detection_hmm"

        rng = np.random.default_rng(self.seed)
        # Draw whole histories, so a species' waves stay linked in every trend and interval.
        cumulative = np.cumsum(posteriors[1:] or posteriors, axis=2)
        draws = np.empty((self.settings.draws, len(cells)), dtype=bool)
        for number in range(self.settings.draws):
            chosen = cumulative[number % len(cumulative)]
            picks = (rng.random((shape[0], 1)) > chosen[:, :-1]).sum(axis=1)
            draws[number] = paths[picks].ravel()
        selected = cells["site_id"].isin(sites).to_numpy()
        result = cells.loc[selected].drop(columns="region").reset_index(drop=True)
        values = draws[:, selected]
        values.setflags(write=False)
        result.attrs[DRAW_ATTR] = PresenceDraws(pd.MultiIndex.from_frame(result[KEY]), values)
        return result


def fit(data: GhostData, cfg: Config, truth_sites: list[str]) -> OccupancyModel:
    """Fit detection from the supplied sites' truth, and presence histories from surveys at all sites."""
    settings = Settings.from_config(cfg)
    waves = cfg["waves"]
    rng = np.random.default_rng(cfg["seed"])
    cells = cell_grid(data, waves)
    rows = survey_rows(data, waves)
    features = design(rows)
    absent_features = false_design(features)
    cell_id = _row_cells(rows, cells)
    shape = (len(cells) // len(waves), len(waves))
    first, steps = covariates(data, cells, waves)

    truth = data.truth_for(truth_sites)
    labelled = rows[KEY].join(truth.set_index(KEY)["occupied"], on=KEY, validate="many_to_one")
    known = cells[KEY].join(truth.set_index(KEY)["occupied"], on=KEY)["occupied"].to_numpy(float).reshape(shape)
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
        weights = np.where(sample_id >= 0, counts[sample_id], 0)
        present = fit_observation(rows.loc[occupied], features.loc[occupied], weights[occupied])
        absent = fit_observation(rows.loc[unoccupied], absent_features.loc[unoccupied], weights[unoccupied])
        scores = fit_scores(rows, occupied, unoccupied, weights) if settings.use_scores else None
        replicate = Replicate(present, absent, scores)
        _, evidence = replicate.evidence(rows, features, absent_features, cell_id, shape, settings.evidence_weight)
        # Resamples start from the full fit, so a few updates are enough.
        dynamics = Dynamics(len(waves), settings.regularization,
                            dict(replicates[0].dynamics.models) if iteration else {})
        dynamics.fit(evidence, first, steps, known, settings.refit_iterations if iteration else settings.em_iterations)
        replicates.append(replace(replicate, dynamics=dynamics))
    return OccupancyModel(tuple(replicates), settings, list(waves), cfg["seed"])
