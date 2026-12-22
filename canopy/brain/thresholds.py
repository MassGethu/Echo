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
    species_correct: bool = False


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


def _grid(values: np.ndarray, points: int = 7) -> np.ndarray:
    observed = values[np.isfinite(values)]
    if not len(observed):
        raise ValueError("Cannot fit a threshold without finite validation evidence")
    unique = np.unique(observed)
    return unique if len(unique) <= points else np.unique(np.quantile(observed, np.linspace(0, 1, points)))


def _noise_grid(values: np.ndarray) -> list[float]:
    """Include the middle of the largest observed score gap as a cutoff."""
    grid = _grid(values).tolist()
    observed = np.unique(values)
    if len(observed) > 1:
        gap = int(np.diff(observed).argmax())
        grid.append(float((observed[gap] + observed[gap + 1]) / 2))
    return sorted(set(grid))


def _grid_scores(biological, noise, expected, known_bins, novel_bins, known_shape, novel_shape):
    """Score the full grid from validation counts, including known-label correctness."""
    # The fifth stratum is a KNOWN target with a correct top species.
    totals = np.bincount(expected, minlength=5)
    noise_counts = np.bincount(expected[noise], minlength=5)

    known = np.bincount(known_bins[biological & (known_bins >= 0)], minlength=np.prod(known_shape))
    known = known.reshape(known_shape)
    # Axes count passed probability and margin cutoffs and rank the distance.
    known = known[:0:-1, :0:-1].cumsum(axis=0).cumsum(axis=1)[::-1, ::-1]
    known_counts = known.cumsum(axis=2)[:, :, 1::2, :]

    novelty = np.bincount(novel_bins[biological], minlength=np.prod(novel_shape)).reshape(novel_shape)
    # Prefix over probability gives low scores. Suffix over distance gives far rows.
    low = novelty.cumsum(axis=0)[:-1]
    low_far = low[:, ::-1].cumsum(axis=1)[:, -2::-2, :]
    far = novelty.sum(axis=0)[::-1].cumsum(axis=0)[-2::-2]
    novel_counts = low.sum(axis=1)[:, None, :] + far[None, :, :] - low_far

    # Known takes precedence when both distance cutoffs equal the measured distance.
    shape = (*known_counts.shape[:-1], novel_counts.shape[1], 5)
    unfamiliar = np.broadcast_to(novel_counts[:, None, None, :, :], shape).copy()
    diagonal = np.arange(novel_counts.shape[1])
    unfamiliar[:, :, diagonal, diagonal, :] -= known[:, :, 1::2, :]
    acceptance = known_counts[..., 3] / totals[3]
    known_counts = known_counts[..., None, :]
    ambiguous = totals - noise_counts - known_counts - unfamiliar
    correct = np.stack(np.broadcast_arrays(
        ambiguous[..., 0], noise_counts[1], known_counts[..., 4], unfamiliar[..., 3],
    ), axis=-1)
    predicted = np.stack(np.broadcast_arrays(
        ambiguous.sum(axis=-1), noise_counts.sum(), known_counts.sum(axis=-1), unfamiliar.sum(axis=-1),
    ), axis=-1)
    denominator = totals[:4].copy()
    denominator[2] += totals[4]
    denominator = denominator + predicted
    f1 = np.divide(2 * correct, denominator, out=np.zeros_like(correct, dtype=float), where=denominator > 0)
    return f1.mean(axis=-1), acceptance


def fit_thresholds(cases: Sequence[ValidationCase], max_false_acceptance: float = FALSE_ACCEPTANCE_CAP) -> ThresholdFit:
    """Maximise species-aware four-category macro-F1 under the holdout-val cap."""
    if not 0 <= max_false_acceptance <= 1:
        raise ValueError("False-acceptance cap must be between zero and one")
    if any(case.split not in {"val", "holdout_val"} for case in cases):
        raise ValueError("Gate fitting accepts only val and holdout_val")
    if any((case.split == "holdout_val") != (case.category == "UNFAMILIAR") for case in cases):
        raise ValueError("UNFAMILIAR targets must come from holdout_val")
    holdout = np.array([case.split == "holdout_val" for case in cases], dtype=bool)
    if not holdout.any() or not any(case.category == "KNOWN" for case in cases):
        raise ValueError("Gate fitting requires known val and unfamiliar holdout_val cases")
    expected = np.array([4 if case.category == "KNOWN" and case.species_correct
                         else _CATEGORIES.index(case.category) for case in cases])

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
    # Include boundaries that can reject every known match or disable the far-distance rule.
    probabilities = _grid(probability, 21)
    probabilities = np.append(probabilities, np.nextafter(probabilities[-1], np.inf))
    margins = _grid(margin)
    distances = _grid(distance, 21)
    distances = np.append(distances, np.nextafter(distances[-1], np.inf))

    prob_rank = np.searchsorted(probabilities, probability, side="right")
    margin_rank = np.searchsorted(margins, margin, side="right")
    # Odd bins hold exact distance cutoffs. Even bins hold the intervening ranges.
    distance_rank = np.searchsorted(distances, distance) + np.searchsorted(distances, distance, side="right")
    known_shape = (len(probabilities) + 1, len(margins) + 1, 2 * len(distances) + 1, 5)
    known_bins = np.ravel_multi_index((prob_rank, margin_rank, distance_rank, expected), known_shape)
    known_bins[~(np.isfinite(probability) & np.isfinite(margin) & np.isfinite(distance))] = -1
    novel_shape = (known_shape[0], known_shape[2], 5)
    novel_bins = np.ravel_multi_index(
        (np.where(np.isfinite(probability), prob_rank, len(probabilities)),
         np.where(np.isfinite(distance), distance_rank, 0), expected), novel_shape,
    )

    best = None
    best_rank = None
    ordered_distances = distances[:, None] <= distances[None, :]
    for q, (lo, hi) in product(_grid(quality), noise_pairs):
        quality_pass = ~non_animal & (quality >= q)
        is_noise = non_animal | (quality_pass & measured & (noise >= hi))
        biological = quality_pass & (~measured | ((noise <= lo) & ~is_noise))
        scores, acceptance = _grid_scores(
            biological, is_noise, expected, known_bins, novel_bins, known_shape, novel_shape,
        )
        feasible = ordered_distances & (acceptance[..., None] <= max_false_acceptance)
        if not feasible.any():
            continue
        top_score = float(scores[feasible].max())
        p, m, near, far = np.where(feasible & (scores == top_score))
        pick = np.lexsort((far, m, p, distances[near], acceptance[p, m, near]))[0]
        p, m, near, far = p[pick], m[pick], near[pick], far[pick]
        false_acceptance = float(acceptance[p, m, near])
        rank = (top_score, -false_acceptance, -distances[near])
        if best_rank is None or rank > best_rank:
            selected = Thresholds(float(q), float(hi), float(lo), float(probabilities[p]),
                                  float(margins[m]), float(distances[near]), float(distances[far]))
            best = ThresholdFit(selected, top_score, false_acceptance)
            best_rank = rank
    if best is None:
        raise ValueError("No validation threshold candidate meets the holdout false-acceptance cap")
    return best
