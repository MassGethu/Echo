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


def fit_msp_cutoff(cases: Sequence[ValidationCase], max_false_acceptance: float = FALSE_ACCEPTANCE_CAP) -> float:
    """Pick the least restrictive MSP cutoff that respects the holdout-val cap."""
    if not 0 <= max_false_acceptance <= 1:
        raise ValueError("False-acceptance cap must be between zero and one")
    if any(case.split not in {"val", "holdout_val"} for case in cases):
        raise ValueError("MSP fitting accepts only val and holdout_val")
    known = []
    unknown = []
    for case in cases:
        score = case.evidence.top_prob
        if score is None or not np.isfinite(score):
            continue
        if case.split == "val" and case.category == "KNOWN":
            known.append(score)
        elif case.split == "holdout_val" and case.category == "UNFAMILIAR":
            unknown.append(score)
    if not known or not unknown:
        raise ValueError("MSP fitting requires scored known val and unfamiliar holdout_val cases")
    allowed = int(np.floor(max_false_acceptance * len(unknown)))
    if allowed == len(unknown):
        return 0.0
    # Acceptance is inclusive. Step above the first score that would exceed
    # the budget, excluding all ties there, including ties at 1.0.
    boundary = sorted(unknown, reverse=True)[allowed]
    return float(np.nextafter(boundary, np.inf))


def _grid(values: np.ndarray) -> list[float]:
    observed = values[np.isfinite(values)]
    if not len(observed):
        raise ValueError("Cannot fit a threshold without finite validation evidence")
    return np.unique(np.quantile(observed, np.linspace(0, 1, 7))).tolist()


def _noise_grid(values: np.ndarray) -> list[float]:
    """Include the middle of the largest observed score gap as a cutoff."""
    grid = _grid(values)
    observed = np.unique(values)
    if len(observed) > 1:
        gap = int(np.diff(observed).argmax())
        grid.append(float((observed[gap] + observed[gap + 1]) / 2))
    return sorted(set(grid))


def _grid_scores(known_rules, biological, noise, expected, strata, n_distances):
    """Score every rule pair from counts by label and distance band."""
    totals = np.bincount(expected, minlength=4)
    noise_counts = np.bincount(expected[noise], minlength=4)
    active = np.flatnonzero(biological)
    order = active[np.argsort(strata[active], kind="stable")]
    unique, offsets = np.unique(strata[order], return_index=True)
    buckets = np.bincount(strata[order], minlength=(n_distances + 1) * 4)
    known = np.zeros((len(known_rules), len(buckets)), dtype=np.int64)
    if len(order):
        known[:, unique] = np.add.reduceat(known_rules[:, order], offsets, axis=1, dtype=np.int64)
    leftover = (buckets - known).reshape(len(known), n_distances + 1, 4)
    # Bucket i+1 and above meet distance threshold i, including equality.
    unfamiliar = leftover[:, ::-1].cumsum(axis=1)[:, -2::-1, :]
    known_counts = known.reshape(len(known), n_distances + 1, 4).sum(axis=1)
    ambiguous = totals - noise_counts - known_counts[:, None, :] - unfamiliar
    correct = np.stack(np.broadcast_arrays(
        ambiguous[:, :, 0], noise_counts[1], known_counts[:, None, 2], unfamiliar[:, :, 3],
    ), axis=-1)
    predicted = np.stack(np.broadcast_arrays(
        ambiguous.sum(axis=-1), noise_counts.sum(), known_counts[:, None, :].sum(axis=-1), unfamiliar.sum(axis=-1),
    ), axis=-1)
    denominator = totals + predicted
    f1 = np.divide(2 * correct, denominator, out=np.zeros_like(correct, dtype=float), where=denominator > 0)
    return f1.mean(axis=-1), known_counts[:, 3] / totals[3]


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
        noises = _noise_grid(noise[measured])
        noise_pairs = [(lo, hi) for lo, hi in product(noises, repeat=2) if lo <= hi]
    else:
        noise_pairs = [(0.0, 1.0)]
    distances = _grid(distance)
    rules = list(product(_grid(probability), _grid(margin), distances))
    p, m, known_distance = np.asarray(rules).T
    known_rules = (probability >= p[:, None]) & (margin >= m[:, None]) & (distance <= known_distance[:, None])
    bins = np.searchsorted(distances, np.where(np.isfinite(distance), distance, -np.inf), side="right")
    strata = 4 * bins + expected
    allowed_distance = known_distance[:, None] <= np.asarray(distances)[None, :]

    best = None
    best_rank = None
    for q, (lo, hi) in product(_grid(quality), noise_pairs):
        quality_pass = ~non_animal & (quality >= q)
        is_noise = non_animal | (quality_pass & measured & (noise >= hi))
        biological = quality_pass & (~measured | ((noise <= lo) & ~is_noise))
        scores, acceptance = _grid_scores(known_rules, biological, is_noise, expected, strata, len(distances))
        feasible = allowed_distance & (acceptance[:, None] <= max_false_acceptance)
        if not feasible.any():
            continue
        top_score = float(scores[feasible].max())
        rule_index, unknown_index = np.where(feasible & (scores == top_score))
        pick = np.lexsort((unknown_index, rule_index, known_distance[rule_index], acceptance[rule_index]))[0]
        i, j = rule_index[pick], unknown_index[pick]
        prob, minimum_margin, d_known = rules[i]
        false_acceptance = float(acceptance[i])
        rank = (top_score, -false_acceptance, -d_known)
        if best_rank is None or rank > best_rank:
            best = ThresholdFit(Thresholds(q, hi, lo, prob, minimum_margin, d_known, distances[j]),
                                top_score, false_acceptance)
            best_rank = rank
    if best is None:
        raise ValueError("No validation threshold candidate meets the holdout false-acceptance cap")
    return best
