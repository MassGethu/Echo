"""Compare audio granularity at observation level using holdout_val only."""

import numpy as np

from canopy.brain.cluster_selection import compare_granularity, observation_means


def test_validation_comparison_chooses_means_for_clear_gain():
    ids = ["a", "a", "b", "b", "c", "c", "d", "d", "test", "test"]
    vectors = np.array([[1., 0.]] * 4 + [[0., 1.]] * 4 + [[-1., 0.]] * 2)
    labels = dict(a="one", b="one", c="two", d="two")
    lengths = []

    def density(data):
        assert (data < 0).any()  # unlabelled neighbours enter density, not the score
        lengths.append(len(data))
        assignments = np.repeat([0, 1, 0, 1, 2], 2) if len(data) == 10 else np.array([0, 0, 1, 1, 2])
        return assignments, np.ones(len(data))

    report = compare_granularity(vectors, ids, labels, density)
    assert lengths == [10, 5]
    assert report["n_observations"] == 4
    assert report["selected"] == "observation_mean"
    assert report["observation_mean"]["ari"] == 1
    assert report["gain"] >= report["min_gain"]


def test_ties_keep_windows_and_every_unit_maps_to_its_observation():
    vectors = np.array([[1., 0.]] * 4 + [[0., 1.]] * 4)
    ids = ["a", "a", "b", "b", "c", "c", "d", "d"]
    means, inverse = observation_means(vectors, ids)
    assert means.shape == (4, 2)
    np.testing.assert_array_equal(means[inverse], vectors)

    def density(data):
        return data.argmax(axis=1), np.ones(len(data))

    labels = dict(a="one", b="one", c="two", d="two")
    report = compare_granularity(vectors, ids, labels, density)
    assert report["selected"] == "window" and report["gain"] == 0


def test_fewer_validation_fragments_can_break_a_score_tie():
    ids = ["a", "a", "b", "b", "c", "c", "d", "d"]
    vectors = np.array([[1., 0.]] * 4 + [[0., 1.]] * 4)
    labels = dict(a="one", b="one", c="two", d="two")

    def density(data):
        assignment = [0, 2, 0, 2, 1, 3, 1, 3] if len(data) == 8 else [0, 0, 1, 1]
        return np.array(assignment), np.ones(len(data))

    report = compare_granularity(vectors, ids, labels, density)
    assert report["gain"] == 0
    assert report["window"]["density_clusters"] == 4
    assert report["observation_mean"]["density_clusters"] == 2
    assert report["selected"] == "observation_mean"


def test_validation_subset_collapses_but_the_full_neighbourhood_separates():
    ids = ["a", "a", "b", "b", "c", "c", "d", "d", "unlabelled"]
    vectors = np.array([[1., 0.]] * 4 + [[0., 1.]] * 4 + [[-1., 0.]])
    labels = dict(a="one", b="one", c="two", d="two")

    def density(data):
        if not (data < 0).any():
            return np.zeros(len(data), dtype=int), np.ones(len(data))
        if len(data) == 9:
            return np.array([0, 2, 1, 3, 0, 2, 1, 3, 4]), np.ones(len(data))
        return np.array([0, 0, 1, 1, 2]), np.ones(len(data))

    subset, _ = density(vectors[:-1])
    assert set(subset) == {0}
    result = compare_granularity(vectors, ids, labels, density)
    assert result["selected"] == "observation_mean"
    assert result["observation_mean"]["ari"] == 1 and result["n_observations"] == 4
