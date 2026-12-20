"""Fit per-space gate thresholds from labelled validation evidence."""

from dataclasses import dataclass
from itertools import product
from typing import Sequence

import numpy as np

from .gates import Evidence, Thresholds


_CATEGORIES = ("AMBIGUOUS", "NOISE", "KNOWN", "UNFAMILIAR")
FALSE_ACCEPTANCE_CAP = 0.2


@dataclass(frozen=True)
class ValidationCase:
    """Evidence and expected category in val or holdout_val."""

    evidence: Evidence
    split: str
    category: str


@dataclass(frozen=True)
class ThresholdFit:
    """Best feasible thresholds and their validation objective."""

    thresholds: Thresholds
    macro_f1: float
    holdout_false_acceptance: float


def _grid(values: np.ndarray) -> list[float]:
    observed = values[np.isfinite(values)]
    if not len(observed):
        raise ValueError("Cannot fit a threshold without finite validation evidence")
    return np.unique(np.quantile(observed, [0, 0.5, 1])).tolist()


def _macro_f1(expected: np.ndarray, predicted: np.ndarray) -> float:
    actual_counts = np.bincount(expected, minlength=4)
    predicted_counts = np.bincount(predicted, minlength=4)
    correct = np.bincount(expected[expected == predicted], minlength=4)
    totals = actual_counts + predicted_counts
    return float(np.divide(2 * correct, totals, out=np.zeros(4), where=totals > 0).mean())


def fit_thresholds(cases: Sequence[ValidationCase], max_false_acceptance: float = FALSE_ACCEPTANCE_CAP) -> ThresholdFit:
    """Maximise four-category validation macro-F1 under the holdout-val cap."""
    if not 0 <= max_false_acceptance <= 1:
        raise ValueError("False-acceptance cap must be between zero and one")
    if any(case.split not in {"val", "holdout_val"} for case in cases):
        raise ValueError("Gate fitting accepts only val and holdout_val")
    if any((case.split == "holdout_val") != (case.category == "UNFAMILIAR") for case in cases):
        raise ValueError("UNFAMILIAR targets must come from holdout_val")
    holdout = np.array([case.split == "holdout_val" for case in cases], dtype=bool)
    if not holdout.any() or not any(case.category == "KNOWN" for case in cases):
        raise ValueError("Gate fitting requires known val and unfamiliar holdout_val cases")
    expected = np.array([_CATEGORIES.index(case.category) for case in cases])

    quality, noise, probability, margin, distance = np.asarray([
        [case.evidence.quality, case.evidence.noise_prob, case.evidence.top_prob,
         case.evidence.margin, case.evidence.knn_dist]
        for case in cases
    ], dtype=float).T
    audio = np.array([case.evidence.detection is None for case in cases])
    non_animal = np.array([case.evidence.detection not in (None, "animal") for case in cases])
    # Scores without a measured noise gate go straight to the species gates.
    measured = audio & np.isfinite(noise)
    if measured.any():
        noises = _grid(noise[measured])
        noise_pairs = [(lo, hi) for lo, hi in product(noises, repeat=2) if lo <= hi]
    else:
        noise_pairs = [(0.0, 1.0)]
    distances = _grid(distance)
    distance_pairs = [(known, unknown) for known, unknown in product(distances, repeat=2) if known <= unknown]

    best = None
    best_rank = None
    for q, (lo, hi), p, m, (d_known, d_unknown) in product(
        _grid(quality), noise_pairs, _grid(probability), _grid(margin), distance_pairs
    ):
        # Apply the gate order in batches while testing threshold candidates.
        quality_pass = ~non_animal & (quality >= q)
        is_noise = non_animal | (quality_pass & measured & (noise >= hi))
        biological = quality_pass & (~measured | ((noise <= lo) & ~is_noise))
        known = biological & (probability >= p) & (margin >= m) & (distance <= d_known)
        false_acceptance = float(known[holdout].mean())
        if false_acceptance > max_false_acceptance:
            continue
        unfamiliar = biological & ~known & (distance >= d_unknown)
        predicted = np.select([is_noise, known, unfamiliar], [1, 2, 3], default=0)
        score = _macro_f1(expected, predicted)
        rank = (score, -false_acceptance, -d_known)
        if best_rank is None or rank > best_rank:
            best = ThresholdFit(Thresholds(q, hi, lo, p, m, d_known, d_unknown), score, false_acceptance)
            best_rank = rank
    if best is None:
        raise ValueError("No validation threshold candidate meets the holdout false-acceptance cap")
    return best
