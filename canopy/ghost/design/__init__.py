"""Prospective survey advice from public Ghost artifacts, with simulated power."""
from __future__ import annotations

import itertools

import numpy as np
from tqdm import tqdm

from canopy.common import Config, stage_run
from canopy.common.io import read_table, utc_now, write_json
from .model import simulate_power
from .rates import estimate_rates

DECLINES = (0.05, 0.10, 0.20)
VISITS = (6, 12)
SITES = (10, 20, 30, 40, 50, 60)
SIMULATIONS = 300
PSI0 = 0.5


def ghost_check(rates: list[dict], *, seed: int, simulations: int = SIMULATIONS,
                sites: int = 40) -> list[dict]:
    """Compare naive any-visit detection under F1 versus half-effort F2.

    Use the same occupancy states and visit uniforms for changed and unchanged
    designs. Pool F1 baseline designs equally and expose every component.
    Analysis deliberately ignores firmware and effort, taking any detection
    as occupancy. The standard simulation assumes no false detections.
    """
    results = []
    for decline in DECLINES:
        details = []
        for rate in rates:
            if rate['firmware'] != 'F1':
                continue
            f2 = next((r for r in rates if r['modality'] == rate['modality'] and
                       r['firmware'] == 'F2' and r['minutes'] == rate['minutes']), None)
            if f2 is None:
                continue
            p_early = rate['p_visit']
            p_late = float(-np.expm1(-f2['hazard_per_minute'] * rate['minutes'] / 2))
            for visits in VISITS:
                rng = np.random.default_rng(seed)
                # Match the power study's uniforms at N=40 exactly, then perturb only late detection.
                capacity = max(sites, max(SITES))
                latent = rng.random((2, simulations, capacity))
                occupied = latent[:, :, :sites] < np.array([PSI0, PSI0 - decline])[:, None, None]
                u = rng.random((2, simulations, capacity, max(VISITS)))[:, :, :sites, :visits]
                early = ((u[0] < p_early) & occupied[0, ..., None]).any(axis=-1).mean(axis=-1)
                late = ((u[1] < p_late) & occupied[1, ..., None]).any(axis=-1).mean(axis=-1)
                control = ((u[1] < p_early) & occupied[1, ..., None]).any(axis=-1).mean(axis=-1)
                naive = late - early
                details.append({'modality': rate['modality'], 'early_firmware': 'F1', 'late_firmware': 'F2',
                                'early_minutes': rate['minutes'], 'late_minutes': rate['minutes'] / 2,
                                'visits': visits, 'sites': sites, 'p_early': p_early, 'p_late': p_late,
                                'naive_change_mean': float(naive.mean()),
                                'naive_change_mc_se': float(naive.std(ddof=1) / np.sqrt(simulations)),
                                'unchanged_design_naive_change_mean': float((control - early).mean()),
                                'expected_naive_change': float((PSI0 - decline) * (1 - (1 - p_late)**visits)
                                                              - PSI0 * (1 - (1 - p_early)**visits))})
        if not details:
            raise ValueError('ghost check requires matched F1 and F2 designs')
        results.append({'decline': decline, 'naive_change_mean': float(np.mean([r['naive_change_mean'] for r in details])),
                        'true_change': -decline, 'designs': details})
    return results


def recommend(scenarios: list[dict], ghost: list[dict]) -> str:
    """Write two plain sentences from simulated power and observed design bias."""
    strongest = max((s for s in scenarios if s['decline'] == max(DECLINES)), key=lambda s: s['power_at_40'])
    qualified = [s for s in scenarios if s['sites_needed_80'] is not None]
    if qualified:
        best = min(qualified, key=lambda s: (s['sites_needed_80'], s['minutes'] * s['visits']))
        first = (f"For a {100 * best['decline']:g} percentage-point decline, the smallest tested design reaching 80% power uses "
                 f"{best['sites_needed_80']} sites, {best['visits']} {best['minutes']:g}-minute "
                 f"{best['modality']} visits per wave with {best['firmware']}.")
    else:
        first = (f"No tested design reaches 80% power with at most {max(SITES)} sites; for a {100 * strongest['decline']:g} percentage-point decline "
                 f"the best estimated power at 40 sites is {strongest['power_at_40']:.1%} (Monte Carlo SE {strongest['mc_se_at_40']:.1%}) using {strongest['visits']} "
                 f"{strongest['minutes']:g}-minute {strongest['modality']} visits per wave with {strongest['firmware']}.")
    g = ghost[0]
    return (first + f" Keep effort and firmware comparable between waves: halving minutes and switching to F2 gives "
            f"a pooled naive change of {100 * g['naive_change_mean']:+.1f} percentage points for a true {100 * g['true_change']:+.1f} point change, "
            "and firmware choice also requires separate false-detection calibration.")


def build(cfg: Config) -> dict:
    """Read the three public artifacts and return the complete seeded design study."""
    surveys = read_table(cfg, 'ghost_surveys')
    detections = read_table(cfg, 'ghost_detections')
    occupancy = read_table(cfg, 'ghost_occupancy')
    rates, metadata = estimate_rates(surveys, detections, occupancy)
    scenarios = []
    cells = list(itertools.product(rates, VISITS, DECLINES))
    for rate, visits, decline in tqdm(cells, desc='Survey designs', unit='design'):
        curve = simulate_power(rate['p_visit'], visits, decline, seed=cfg['seed'],
                               sites=SITES, simulations=SIMULATIONS, psi0=PSI0)
        passing = [r['sites'] for r in curve if r['power'] >= 0.8]
        at40 = next(r for r in curve if r['sites'] == 40)
        scenarios.append({**rate, 'visits': visits, 'decline': decline,
                          'sites_needed_80': min(passing) if passing else None,
                          'power_at_40': at40['power'], 'mc_se_at_40': at40['mc_se'],
                          'simulations_per_cell': SIMULATIONS, 'power_curve': curve})
    ghost = ghost_check(rates, seed=cfg['seed'])
    return {'created_at': utc_now(), 'method': (
        'Posterior-psi-weighted nonnegative least squares of -log(1-p_detect) on known-response active-minute exposures; '
        'p_visit=1-exp(-hazard*minutes). Independent two-wave Bernoulli occupancy, constant-p visit histories; '
        'joint single-season psi/p maximum likelihood by SciPy bracketed root of the positive-history score with '
        'constrained boundary solutions. Central 90% Wald difference interval from expected Fisher information; '
        'decline detected only when its upper endpoint is below zero. '
        'Smallest tested N with empirical power>=0.8, without monotonic smoothing or extrapolation.'),
        'seed': cfg['seed'], 'psi0': PSI0, 'scenarios': scenarios, 'ghost_check': ghost,
        'recommendation': recommend(scenarios, ghost),
        'disclosures': [
            'Simulated from detection rates estimated on synthetic data.',
            'Planning calculations, not held-out accuracy measurements or confirmed BLIND outcomes; no truth tables read.',
            'FINDINGS.md contains no explicit effort bands. Fallback: split positive active minutes at the within-modality median, '
            'pooling firmware, and use each half median as the candidate minutes. Zero/null minutes excluded from rate estimation.',
            "Effort bands split at: " + ", ".join(f"{name} {band['split_minutes']:g} minutes"
                                                  for name, band in sorted(metadata["bands"].items())) + ".",
            f'Hazard fit uses {metadata["n_occupancy_rows"]} occupancy rows and {metadata["n_known_positive_effort_responses"]} '
            f'known positive-effort detector responses; weighted hazard RMSE={metadata["weighted_hazard_rmse"]:.6f}.',
            'The aggregate p_detect decomposition is approximate: species, region, time and covariate heterogeneity are pooled; '
            'posterior psi weights and p_detect are estimated from the same responses, not independent calibration labels. '
            'Uncertainty in fitted detection hazards is not propagated, and rate comparisons are not causal firmware effects.',
            'Constant occupancy within each wave, independent sites, independent wave states, independent visits given presence; '
            'constant psi and p refitted separately per wave. Simulations assume zero false detections; '
            'F2 false detections seen in Ghost data require separate calibration before field use.',
            '300 simulations per cell; site grid 10,20,30,40,50,60; common random numbers across designs. '
            'Power curves are empirical and can fluctuate. sites_needed_80=null means not reached on this grid, not impossible.',
            'Asymptotic 90% Wald intervals can be inaccurate at small N. Zero-detection or psi=1 boundary fits have '
            'infinite variance and count as no detected decline; all replicates remain in the power denominator.',
            'Ghost check: naive occupancy is the fraction of sites with any detection, ignoring both changed effort and firmware. '
            'N=40, equal pooling of F1 modality/band/visit designs, 300 replicates each; late minutes halved and F2 applied. '
            'Matched unchanged-design controls isolate the effect of the survey change; no false detections simulated.',
            'Likelihood reference: https://www.uvm.edu/~tdonovan/Occupancy%20Exercises/Exercise3/Exercise%203.%20%20Single-Species%2C%20Single-Season%20Occupancy%20Models.pdf',
            'Solver reference: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html',
        ]}


def run(cfg: Config) -> None:
    """Write survey_design.json and logs/design.json; leave all inputs unchanged."""
    with stage_run(cfg, 'design') as log:
        payload = build(cfg)
        log.n_in = len(payload['scenarios']) * len(SITES) * SIMULATIONS
        log.n_out = len(payload['scenarios'])
        write_json(cfg.artifacts / 'survey_design.json', payload)
        print(payload['recommendation'])
