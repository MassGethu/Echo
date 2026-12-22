"""Independent likelihood checks and prospective survey-design invariants."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize
from scipy.stats import binom

from canopy.common import Config
from canopy.common.io import write_table
from canopy.ghost.design import build, ghost_check, recommend
from canopy.ghost.design.model import fit_counts, fit_occupancy, simulate_power
from canopy.ghost.design.rates import estimate_rates
from tests.fixtures.ghost.make_raw import clean_frames


def _nll(params, y):
    psi, p = params
    k = y.sum(axis=1)
    positive = k > 0
    return -(np.log(psi) * positive.sum() + k[positive].sum() * np.log(p)
             + (y.shape[1] * positive.sum() - k[positive].sum()) * np.log1p(-p)
             + (~positive).sum() * np.log(1 - psi + psi * (1 - p)**y.shape[1]))


def test_mle_matches_independent_numerical_maximum():
    rng = np.random.default_rng(123)
    y = (rng.random((120, 6)) < .32) & (rng.random(120) < .55)[:, None]
    psi, p, variance = fit_occupancy(y)
    fits = [minimize(_nll, start, args=(y,), method='L-BFGS-B', bounds=[(1e-7, 1 - 1e-7)] * 2)
            for start in [(0.3, 0.2), (0.8, 0.6), (0.6, 0.3)]]
    reference = min(fits, key=lambda r: r.fun)
    assert reference.success
    assert [psi, p] == pytest.approx(reference.x, abs=1e-5)
    assert variance > 0
    # Independent expected Fisher information by enumerating all count outcomes.
    j = y.shape[1]
    k = np.arange(j + 1)
    mass = binom.pmf(k, j, p)
    probs = psi * mass
    probs[0] += 1 - psi
    derivative_psi = mass.copy()
    derivative_psi[0] -= 1
    derivative_p = psi * mass * (k / p - (j - k) / (1 - p))
    score = np.stack([derivative_psi, derivative_p], axis=1)
    information = len(y) * (score.T / probs) @ score
    assert variance == pytest.approx(np.linalg.inv(information)[0, 0])


def test_perfect_detection_equals_naive_and_empty_is_uninformative():
    y = np.zeros((40, 12), dtype=int)
    y[:17] = 1
    psi, p, variance = fit_occupancy(y)
    assert psi == np.any(y, axis=1).mean()
    assert p == 1
    assert variance == pytest.approx(psi * (1 - psi) / len(y))
    psi, _, variance = fit_occupancy(np.zeros((40, 6), dtype=int))
    assert psi == 0
    assert np.isinf(variance)
    # Single positive visits drive the constrained MLE to psi=1, not invalid psi>1.
    y = np.zeros((10, 6), dtype=int)
    y[:3, 0] = 1
    psi, p, variance = fit_occupancy(y)
    assert psi == 1
    assert p == pytest.approx(3 / 60)
    assert np.isinf(variance)


def test_invalid_history_statistics_rejected():
    with pytest.raises(ValueError):
        fit_counts(10, 6, np.array([3]), np.array([19]))
    with pytest.raises(ValueError):
        fit_occupancy(np.array([[0, 2], [1, 0]]))


def test_more_effort_and_visits_within_monte_carlo_noise():
    curves = {}
    for p in [.15, .3, .6, 1.0]:
        for visits in [6, 12]:
            curves[p, visits] = simulate_power(p, visits, .30, seed=42)
    finite_thresholds = []
    for (p, visits), curve in curves.items():
        finite_thresholds += [c['sites'] for c in curve if c['power'] >= .8]
        for better in [(q, visits) for q in [.15, .3, .6, 1.0] if q > p] + ([(p, 12)] if visits == 6 else []):
            a = next((c['sites'] for c in curve if c['power'] >= .8), np.inf)
            b = next((c['sites'] for c in curves[better] if c['power'] >= .8), np.inf)
            assert b <= a + 10  # one site-grid step is the declared MC threshold tolerance
            for old, new in zip(curve, curves[better]):
                combined_se = np.hypot(old['mc_se'], new['mc_se'])
                assert new['power'] >= old['power'] - 3 * combined_se
    assert finite_thresholds  # exercise actual crossings, not just null==null
    assert curves[1.0, 6] == curves[1.0, 12]
    assert curves[.3, 6] == simulate_power(.3, 6, .30, seed=42)


@pytest.fixture
def study(tmp_path):
    frames = clean_frames()
    surveys = frames['surveys'].copy()
    detections = frames['detections'].rename(columns={'reported_detection': 'detected'}).copy()
    detections = detections.merge(surveys[['survey_id', 'site_id', 'wave']], on='survey_id')
    surveys['effort_fraction'] = surveys.active_minutes / surveys.scheduled_minutes
    surveys['quality_flags'] = ''
    detections['quality_flags'] = ''
    hazards = {'audio:F1': .006, 'audio:F2': .009, 'camera:F1': .0015, 'camera:F2': .002}
    joined = detections.merge(surveys[['survey_id', 'modality', 'firmware', 'active_minutes']], on='survey_id')
    joined['hazard'] = (joined.modality + ':' + joined.firmware).map(hazards) * joined.active_minutes
    aggregate = joined.groupby(['site_id', 'species_id', 'wave']).hazard.sum().reset_index()
    aggregate['p_detect'] = -np.expm1(-aggregate.pop('hazard'))
    aggregate['site_set'] = 'CAL'  # synthetic study only, no real truth access
    aggregate['psi'] = .5
    aggregate['psi_low'], aggregate['psi_high'] = .2, .8
    aggregate['naive_detected'], aggregate['n_surveys'], aggregate['method'] = 0, 12, 'test study'
    cfg = Config(path=tmp_path / 'cfg.yaml', data={'dataset_id': 'design_test', 'seed': 42}, artifacts_root=tmp_path)
    for table, frame in [('surveys', surveys), ('detections', detections), ('occupancy', aggregate)]:
        write_table(cfg, f'ghost_{table}', frame)
    return cfg, surveys, detections, aggregate, hazards


def test_rate_decomposition_recovers_known_hazards_and_bands(study):
    _, surveys, detections, occupancy, expected = study
    rates, metadata = estimate_rates(surveys, detections, occupancy)
    assert metadata['hazards'] == pytest.approx(expected)
    assert metadata['weighted_hazard_rmse'] < 1e-10
    for modality in ['audio', 'camera']:
        for firmware in ['F1', 'F2']:
            low, high = sorted([r for r in rates if r['modality'] == modality and r['firmware'] == firmware], key=lambda r: r['minutes'])
            assert low['p_visit'] < high['p_visit']
            assert high['p_visit'] == pytest.approx(1 - np.exp(-expected[f'{modality}:{firmware}'] * high['minutes']))


def test_ghost_change_differs_from_true_and_matches_expectation(study):
    _, surveys, detections, occupancy, _ = study
    rates, _ = estimate_rates(surveys, detections, occupancy)
    ghost = ghost_check(rates, seed=42)
    assert ghost[0]['naive_change_mean'] < ghost[0]['true_change'] - .01
    for row in ghost:
        assert row['true_change'] == -row['decline']
        assert row['naive_change_mean'] == pytest.approx(np.mean([r['naive_change_mean'] for r in row['designs']]))
        for detail in row['designs']:
            assert detail['late_minutes'] == detail['early_minutes'] / 2
            assert detail['late_firmware'] == 'F2'
            assert detail['naive_change_mean'] == pytest.approx(detail['expected_naive_change'], abs=4 * detail['naive_change_mc_se'])
            assert detail['naive_change_mean'] != detail['unchanged_design_naive_change_mean']


def test_cli_output_complete_seeded_and_inputs_untouched(study):
    cfg, *_ = study
    config = cfg.path
    config.write_text('dataset_id: design_test\nraw_dir: unused\nseed: 42\n')
    # The public loader defaults to artifacts/; use a cwd with that directory.
    (cfg.artifacts.parent / 'artifacts').mkdir()
    target = cfg.artifacts.parent / 'artifacts' / cfg.dataset_id
    cfg.artifacts.rename(target)
    inputs = {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in target.glob('*.parquet')}
    repo = str(Path(__file__).resolve().parents[2])
    import os
    env = {**os.environ, 'PYTHONPATH': repo}
    command = [sys.executable, '-m', 'canopy.ghost.design', '--config', str(config)]
    subprocess.run(command, cwd=cfg.artifacts.parent, env=env, capture_output=True, text=True, check=True, timeout=30)
    result = json.loads((target / 'survey_design.json').read_text())
    assert len(result['scenarios']) == 48
    assert len(result['ghost_check']) == 3
    assert result['psi0'] == .5 and result['seed'] == 42
    for scenario in result['scenarios']:
        assert scenario['simulations_per_cell'] == 300
        assert [x['sites'] for x in scenario['power_curve']] == [10, 20, 30, 40, 50, 60]
        crossing = [x['sites'] for x in scenario['power_curve'] if x['power'] >= .8]
        assert scenario['sites_needed_80'] == (min(crossing) if crossing else None)
        assert scenario['power_at_40'] == scenario['power_curve'][3]['power']
    assert result['recommendation'] == recommend(result['scenarios'], result['ghost_check'])
    assert {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in target.glob('*.parquet')} == inputs
    subprocess.run(command, cwd=cfg.artifacts.parent, env=env, capture_output=True, text=True, check=True, timeout=30)
    second = json.loads((target / 'survey_design.json').read_text())
    result.pop('created_at'); second.pop('created_at')
    assert result == second


def test_missing_outputs_excluded_and_rank_failure_explicit(study):
    _, surveys, detections, occupancy, hazards = study
    det = detections.copy()
    det.loc[:19, 'detected'] = np.nan
    joined = det[det.detected.notna()].merge(surveys[['survey_id', 'modality', 'firmware', 'active_minutes']], on='survey_id')
    joined['hazard'] = (joined.modality + ':' + joined.firmware).map(hazards) * joined.active_minutes
    target = joined.groupby(['site_id', 'species_id', 'wave']).hazard.sum()
    occ = occupancy.set_index(['site_id', 'species_id', 'wave']).copy()
    occ['p_detect'] = -np.expm1(-target)
    rates, metadata = estimate_rates(surveys, det, occ.reset_index())
    assert metadata['hazards'] == pytest.approx(hazards)
    assert metadata['n_known_positive_effort_responses'] == len(det) - 20
    with pytest.raises(ValueError, match='independent exposure'):
        estimate_rates(surveys, det, occ.assign(psi=0).reset_index())
