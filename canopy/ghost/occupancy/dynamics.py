"""Presence histories across waves: a species that is there in one wave usually still is in the next.

A hidden Markov model per site and species. The chance of being present in the first wave, and of
disappearing or arriving between waves, depends on species, region, transition and site habitat.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from sklearn.linear_model import LogisticRegression

from canopy.ghost.data import GhostData

HABITAT = ["canopy_fraction", "fragmentation", "disturbance_index", "water_availability"]
LIMIT = 0.005  # no presence or transition probability is ever certain
START = {"first": 0.5, "lost": 0.15, "gained": 0.15}


def histories(n_waves: int) -> np.ndarray:
    """Every possible present/absent history, one per row."""
    return np.array([[code >> wave & 1 for wave in range(n_waves)] for code in range(2**n_waves)])


def _habitat(data: GhostData, sites: np.ndarray, waves: list[str]) -> np.ndarray:
    """Standardized habitat by site and wave; a gap takes the site's own mean, then the overall mean."""
    grid = pd.MultiIndex.from_product([pd.unique(sites), waves], names=["site_id", "wave"])
    values = data.habitat.set_index(["site_id", "wave"])[HABITAT].astype(float).reindex(grid)
    values = values.fillna(values.groupby(level="site_id").transform("mean"))
    values = ((values - values.mean()) / values.std().replace(0, 1)).fillna(0)
    return np.stack([values.xs(wave, level="wave").loc[sites].to_numpy() for wave in waves], axis=1)


def covariates(data: GhostData, cells: pd.DataFrame, waves: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Return first-wave features and transition features (stacked by transition) for sorted cells."""
    pairs = cells.iloc[::len(waves)]
    species = pd.get_dummies(pairs["species_id"]).to_numpy(float)
    region = pd.get_dummies(pairs["region"]).to_numpy(float)
    both = (species[:, :, None] * region[:, None]).reshape(len(pairs), -1)
    base = np.hstack([species, region, both])
    habitat = _habitat(data, pairs["site_id"].to_numpy(), waves)
    steps = []
    for step in range(len(waves) - 1):
        when = np.zeros((len(pairs), len(waves) - 1))
        when[:, step] = 1
        where = (when[:, :, None] * region[:, None]).reshape(len(pairs), -1)
        steps.append(np.hstack([base, when, where, habitat[:, step + 1], habitat[:, step + 1] - habitat[:, step]]))
    return np.hstack([base, habitat[:, 0]]), np.vstack(steps)


@dataclass
class Dynamics:
    """First-wave presence, loss and arrival rates fitted by EM."""

    n_waves: int
    regularization: float
    models: dict[str, LogisticRegression] = field(default_factory=dict)

    def _rate(self, name: str, features: np.ndarray) -> np.ndarray:
        if name not in self.models:
            return np.full(len(features), START[name])
        return np.clip(self.models[name].predict_proba(features)[:, 1], LIMIT, 1 - LIMIT)

    def _update(self, name: str, features: np.ndarray, events: np.ndarray, chances: np.ndarray) -> None:
        events = np.clip(events, 0, chances)
        self.models[name] = LogisticRegression(C=self.regularization, max_iter=500).fit(
            np.vstack([features, features]), np.repeat([1, 0], len(features)),
            sample_weight=np.concatenate([events, chances - events]) + 1e-9)

    def posterior(self, evidence: np.ndarray, first: np.ndarray, steps: np.ndarray,
                  known: np.ndarray | None = None) -> np.ndarray:
        """Return P(history | evidence) per site and species. `known` rows (0/1/NaN) fix the presence."""
        paths = histories(self.n_waves)
        start = self._rate("first", first)[:, None]
        score = evidence @ paths.T + np.log(np.where(paths[:, 0], start, 1 - start))
        lost, gained = (self._rate(name, steps).reshape(self.n_waves - 1, -1, 1) for name in ("lost", "gained"))
        for step in range(self.n_waves - 1):
            before, after = paths[:, step], paths[:, step + 1]
            score += np.log(np.where(before, np.where(after, 1 - lost[step], lost[step]),
                                     np.where(after, gained[step], 1 - gained[step])))
        if known is not None:
            impossible = ((known[:, None] != paths[None]) & ~np.isnan(known[:, None])).any(axis=2)
            score = np.where(impossible, -1e9, score)
        return np.exp(score - logsumexp(score, axis=1, keepdims=True))

    def fit(self, evidence: np.ndarray, first: np.ndarray, steps: np.ndarray, known: np.ndarray,
            iterations: int) -> "Dynamics":
        """Alternate between inferring histories and refitting the three rates."""
        paths = histories(self.n_waves)
        before, after = paths[:, :-1], paths[:, 1:]
        for _ in range(iterations):
            weight = self.posterior(evidence, first, steps, known)
            present = (weight @ before).T.ravel()
            self._update("first", first, weight @ paths[:, 0], np.ones(len(weight)))
            self._update("lost", steps, (weight @ (before * (1 - after))).T.ravel(), present)
            self._update("gained", steps, (weight @ ((1 - before) * after)).T.ravel(), 1 - present)
        return self
