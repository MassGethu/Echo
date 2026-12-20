"""Compare label-free clusterings using holdout validation observations only."""

from collections import Counter, defaultdict
from typing import Callable, Sequence

import numpy as np
from sklearn.metrics import adjusted_rand_score

from .spaces import normalise


_MIN_GAIN = 0.05
Density = Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]


def observation_means(vectors: np.ndarray, observations: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    """Return one L2-normalised mean per observation and a unit-to-mean index."""
    unique, inverse = np.unique(observations, return_inverse=True)
    sums = np.zeros((len(unique), vectors.shape[1]), dtype=float)
    np.add.at(sums, inverse, vectors)
    counts = np.bincount(inverse)
    return normalise(sums / counts[:, None]), inverse


def _score(truth: list[str], labels: np.ndarray) -> dict:
    covered = labels >= 0
    coverage = float(covered.mean())
    n_clusters = len(np.unique(labels[covered]))
    # Give each rejected observation its own singleton so the noise bucket
    # cannot look like a coherent species.
    partition = labels.copy()
    partition[~covered] = -1 - np.arange((~covered).sum())
    ari = float(adjusted_rand_score(truth, partition))
    score = max(ari, 0.0) * coverage if n_clusters >= 2 else 0.0
    return {"ari": ari, "coverage": coverage, "n_clusters": n_clusters, "score": score}


def _fragmentation(observations: Sequence[str], assignments: np.ndarray) -> dict:
    members = defaultdict(set)
    for observation, assigned in zip(observations, assignments):
        if assigned >= 0:
            members[int(assigned)].add(observation)
    return {"density_clusters": len(members),
            "single_observation_clusters": sum(len(ids) == 1 for ids in members.values())}


def compare_granularity(
    vectors: np.ndarray, observations: Sequence[str], labels: dict[str, str], density: Density,
) -> dict:
    """Cluster all candidates without labels, then score holdout_val observations."""
    selected = np.array([obs in labels for obs in observations], dtype=bool)
    ids = np.asarray(observations)[selected]
    unique = sorted(set(ids))
    counts = Counter(labels[obs] for obs in unique)
    report = {
        "selected": "window", "validation_split": "holdout_val", "n_units": len(ids),
        "n_observations": len(unique), "n_species": len(counts), "min_gain": _MIN_GAIN,
        "n_candidates": len(observations),
    }
    if len(counts) < 2 or min(counts.values()) < 2:
        return {**report, "reason": "Need two labelled holdout_val observations per species and at least two species."}
    means, _ = observation_means(vectors, observations)
    all_window_labels, _ = density(vectors)
    all_mean_labels, _ = density(means)
    window_labels = all_window_labels[selected]
    mean_by_obs = dict(zip(np.unique(observations), all_mean_labels))
    # Collapse each observation's window votes before comparison. A tie
    # retains the lowest ID, preferring abstention if -1 is among the ties.
    votes = [Counter() for _ in unique]
    index_by_obs = {obs: index for index, obs in enumerate(unique)}
    for obs, label in zip(ids, window_labels):
        votes[index_by_obs[obs]][int(label)] += 1
    window_votes = np.array([min(vote, key=lambda label: (-vote[label], label)) for vote in votes])
    mean_labels = np.array([mean_by_obs[obs] for obs in unique])
    truth = [labels[obs] for obs in unique]
    window = {**_score(truth, window_votes), **_fragmentation(ids, window_labels)}
    observation = {**_score(truth, mean_labels), **_fragmentation(unique, mean_labels)}
    gain = observation["score"] - window["score"]
    fewer_fragments = (
        observation["score"] > 0 and gain >= 0 and observation["coverage"] >= window["coverage"]
        and observation["density_clusters"] <= window["density_clusters"]
        and (observation["single_observation_clusters"] < window["single_observation_clusters"]
             or (window["density_clusters"] - observation["density_clusters"] >= 2
                 and observation["density_clusters"] >= len(counts)))
    )
    if gain >= _MIN_GAIN:
        report.update(selected="observation_mean", reason="Does better on the agreed holdout_val comparison.")
    elif fewer_fragments:
        report.update(selected="observation_mean", reason="Fewer validation fragments with no loss of score or coverage.")
    else:
        report["reason"] = "No clear holdout_val gain over the existing window path."
    return {**report, "window": window, "observation_mean": observation, "gain": gain}
