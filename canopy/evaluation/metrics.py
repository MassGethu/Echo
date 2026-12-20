"""Deterministic evaluation metrics and group-level confidence intervals."""

from collections import defaultdict
from typing import Callable, Sequence

import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import adjusted_rand_score, confusion_matrix, normalized_mutual_info_score


def interval(groups: Sequence[str], metric: Callable[[np.ndarray], float | None], seed: int) -> dict:
    """Estimate a 95% percentile interval by resampling whole groups."""
    rows = defaultdict(list)
    for index, group in enumerate(groups):
        rows[group].append(index)
    if len(rows) < 2:
        return {"level": 0.95, "low": None, "high": None, "n_resamples": 0, "reason": "Fewer than two groups."}
    chunks = [np.asarray(rows[group]) for group in sorted(rows)]
    rng = np.random.default_rng(seed)
    estimates = []
    for draw in rng.integers(len(chunks), size=(1000, len(chunks))):
        value = metric(np.concatenate([chunks[int(i)] for i in draw]))
        if value is not None and np.isfinite(value):
            estimates.append(float(value))
    endpoints = np.quantile(estimates, [0.025, 0.975]).tolist() if estimates else [None, None]
    return {"level": 0.95, "low": endpoints[0], "high": endpoints[1],
            "n_resamples": 1000, "n_defined": len(estimates)}


def _ratio(numerator: int, denominator: int) -> float | None:
    return float(numerator / denominator) if denominator else None


def macro_f1(truth: np.ndarray, guessed: np.ndarray, labels: Sequence[str]) -> float:
    """Macro-F1 across the specified classes, counting missing classes as zero."""
    scores = []
    for label in labels:
        actual, predicted = truth == label, guessed == label
        scores.append(_ratio(2 * np.sum(actual & predicted), np.sum(actual) + np.sum(predicted)) or 0.0)
    return float(np.mean(scores))


def recognition(truth: np.ndarray, guessed: np.ndarray) -> dict:
    """Known-species accuracy, macro-F1, per-class precision and recall, and confusion."""
    labels = sorted(set(truth))
    display = sorted(set(truth) | set(guessed))
    return {
        "accuracy": float(np.mean(truth == guessed)), "macro_f1": macro_f1(truth, guessed, labels),
        "per_class": {
            label: {"precision": _ratio(np.sum((truth == label) & (guessed == label)), np.sum(guessed == label)),
                    "recall": _ratio(np.sum((truth == label) & (guessed == label)), np.sum(truth == label))}
            for label in labels
        },
        "confusion_labels": display, "confusion_matrix": confusion_matrix(truth, guessed, labels=display).tolist(),
    }


def auc(truth: np.ndarray, score: np.ndarray) -> float | None:
    """Compute tie-aware binary AUROC, returning null for a one-class draw."""
    positives = int(truth.sum())
    negatives = len(truth) - positives
    if not positives or not negatives:
        return None
    ranks = rankdata(score)
    return float((ranks[truth].sum() - positives * (positives + 1) / 2) / (positives * negatives))


def unknown(truth, scores, unfamiliar, accepted, correct):
    """Evaluate unknown detection and retained known matches."""
    from sklearn.metrics import roc_curve

    true_positive = int(np.sum(truth & unfamiliar))
    precision = _ratio(true_positive, np.sum(unfamiliar))
    recall = _ratio(true_positive, truth.sum())
    fpr, tpr, _ = roc_curve(truth, scores)
    return {
        "auroc": auc(truth, scores), "fpr_at_95_tpr": float(fpr[tpr >= 0.95].min()),
        "precision": precision, "recall": recall,
        "f1": _ratio(2 * true_positive, truth.sum() + unfamiliar.sum()),
        "false_acceptance_rate": float(accepted[truth].mean()),
        "known_accuracy_after_rejection": _ratio(np.sum(correct & accepted & ~truth), np.sum(accepted & ~truth)),
        "known_coverage": float(accepted[~truth].mean()),
    }


def clustering(truth: np.ndarray, membership: np.ndarray) -> dict:
    """Score clustering on assigned items and report coverage of the full set."""
    assigned = membership >= 0
    count = int(assigned.sum())
    purity = sum(np.unique(truth[membership == label], return_counts=True)[1].max()
                 for label in np.unique(membership[assigned]))
    return {
        "ari": float(adjusted_rand_score(truth[assigned], membership[assigned])) if count >= 2 else None,
        "nmi": float(normalized_mutual_info_score(truth[assigned], membership[assigned])) if count >= 2 else None,
        "purity": _ratio(purity, count), "coverage": float(assigned.mean()),
        "n_clusters": int(len(np.unique(membership[assigned]))), "n_species": len(set(truth)),
    }
