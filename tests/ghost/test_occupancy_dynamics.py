"""Presence histories link the waves, respect known truth and never leave the probability range."""

import numpy as np
import pandas as pd
import pytest

from canopy.ghost import load_ghost_config
from canopy.ghost.occupancy.detection import fit_scores
from canopy.ghost.occupancy.dynamics import Dynamics, histories
from canopy.ghost.occupancy.settings import Settings

FIRST, STEPS = np.zeros((1, 1)), np.zeros((3, 1))


def presence(evidence, known=None):
    weight = Dynamics(4, 0.1).posterior(np.array([evidence], dtype=float), FIRST, STEPS, known)
    assert weight.sum() == pytest.approx(1)
    return (weight @ histories(4))[0]


def test_histories_cover_every_pattern_once():
    paths = histories(4)
    assert paths.shape == (16, 4) and len(np.unique(paths, axis=0)) == 16


def test_an_unseen_wave_borrows_from_its_neighbours():
    assert presence([5, 0, 5, 5])[1] > 0.9
    assert presence([-5, 0, -5, -5])[1] < 0.1
    assert presence([0, 0, 0, 0]) == pytest.approx([0.5] * 4)


def test_strong_evidence_still_shows_a_loss():
    result = presence([6, 6, -6, -6])
    assert (result[:2] > 0.95).all() and (result[2:] < 0.05).all()


def test_known_presence_is_fixed_and_unknown_waves_are_not():
    result = presence([-9, 0, 0, 0], np.array([[1, np.nan, np.nan, 0]]))
    assert result[[0, 3]] == pytest.approx([1, 0])
    assert 0 < result[1] < 1


def test_fit_learns_persistence_and_stays_in_range():
    truth = np.repeat([[1, 1, 1, 1], [0, 0, 0, 0]], 40, axis=0).astype(float)
    model = Dynamics(4, 1.0).fit(np.zeros((80, 4)), np.zeros((80, 1)), np.zeros((240, 1)), truth, 5)
    assert model._rate("lost", STEPS).max() < 0.05 and model._rate("gained", STEPS).max() < 0.05
    extreme = model.posterior(np.array([[800.0, -800, 800, -800]]), FIRST, STEPS) @ histories(4)
    assert np.isfinite(extreme).all() and (extreme >= 0).all() and (extreme <= 1 + 1e-12).all()


def test_scores_favour_presence_with_a_limit_and_missing_scores_say_nothing():
    rng = np.random.default_rng(0)
    rows = pd.DataFrame(dict(firmware="F1", modality="audio", detected=1,
                             model_score=np.r_[rng.normal(0.8, 0.05, 50), rng.normal(0.3, 0.05, 50)]))
    inside = np.arange(100) < 50
    model = fit_scores(rows, inside, ~inside, np.ones(100))
    ratio = model.log_ratio(rows.head(3).assign(model_score=[0.8, 0.3, np.nan]))
    assert ratio.tolist() == [3, -3, 0]


@pytest.mark.parametrize("bad", [dict(evidence_weight=0), dict(evidence_weight=1.5), dict(regularization=0),
                                 dict(refit_iterations=0), dict(use_scores="yes")])
def test_bad_settings_are_rejected(bad):
    cfg = load_ghost_config("configs/ghost/ghost_fixture.yaml")
    cfg["occupancy"].update(bad)
    with pytest.raises(ValueError):
        Settings.from_config(cfg)
