"""Constant single-season occupancy MLE, using sufficient history statistics."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm


@lru_cache(maxsize=100_000)
def _positive_history_p(visits: int, detected_sites: int, detections: int) -> float:
    # Conditional positive-history mean = J*p / (1-(1-p)**J).
    if detections == detected_sites:
        return 0.0
    if detections == visits * detected_sites:
        return 1.0
    target = detections / (visits * detected_sites)

    def score(p: float) -> float:
        return p / -np.expm1(visits * np.log1p(-p)) - target

    return float(brentq(score, 1e-12, 1 - 1e-12))


def fit_counts(n: int, visits: int, detected_sites: np.ndarray,
               detections: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Joint MLE of constant psi/p and expected-information variance of psi.

    Inputs are the number of positive site histories and total positive visits,
    for independent equal-length histories. Empty/boundary-unidentified fits
    get infinite variance and cannot count as a detected decline.
    """
    d, t = np.broadcast_arrays(np.asarray(detected_sites), np.asarray(detections))
    if n < 1 or visits < 2 or np.any(d < 0) or np.any(d > n) or np.any(t < d) or np.any(t > visits * d):
        raise ValueError('invalid occupancy sufficient statistics')
    if np.any(d != np.floor(d)) or np.any(t != np.floor(t)):
        raise ValueError('history counts must be integers')
    pairs, inverse = np.unique(np.stack([d.ravel(), t.ravel()], axis=1), axis=0, return_inverse=True)
    roots = np.array([_positive_history_p(visits, int(a), int(b)) if a else 0.0 for a, b in pairs])
    p = roots[inverse].reshape(d.shape)
    a = 1 - (1 - p)**visits
    psi = np.divide(d / n, a, out=np.ones(d.shape, dtype=float), where=a > 0)
    boundary = psi >= 1
    p = np.where(boundary, t / (n * visits), p)
    psi = np.where(boundary, 1.0, psi)
    psi = np.where(d == 0, 0.0, psi)
    variance = np.full(d.shape, np.inf)
    interior = (psi > 0) & (psi < 1) & (p > 0) & (p < 1)
    pp, ps = p[interior], psi[interior]
    aa = 1 - (1 - pp)**visits
    derivative = visits * (1 - pp)**(visits - 1)
    zero = 1 - ps * aa
    i_psi = aa / (ps * zero)
    cross = derivative / zero
    i_p = (ps * visits / (pp * (1 - pp)) - ps * visits**2 * (1 - pp)**(visits - 2)
           + (ps * derivative)**2 / zero)
    info = i_psi - cross**2 / i_p
    variance[interior] = np.divide(1.0, n * info, out=np.full_like(info, np.inf), where=info > 0)
    perfect = (p == 1) & (psi > 0) & (psi < 1)
    variance[perfect] = psi[perfect] * (1 - psi[perfect]) / n
    return psi, p, variance


def fit_occupancy(histories: np.ndarray) -> tuple[float, float, float]:
    """Fit a binary sites-by-visits history; return psi, p and psi variance."""
    y = np.asarray(histories)
    if y.ndim != 2 or not np.isin(y, [0, 1]).all():
        raise ValueError('expected a binary sites-by-visits matrix')
    psi, p, variance = fit_counts(len(y), y.shape[1], np.array([(y.sum(axis=1) > 0).sum()]), np.array([y.sum()]))
    return float(psi[0]), float(p[0]), float(variance[0])


def simulate_power(p_visit: float, visits: int, decline: float, *, seed: int,
                   sites: tuple[int, ...] = (10, 20, 30, 40, 50, 60),
                   simulations: int = 300, psi0: float = 0.5) -> list[dict]:
    """Simulate two independent waves, fit each, and test a central 90% Wald interval.

    Shared random uniforms across designs reduce noise in effort comparisons.
    Boundary fits remain in the denominator as non-detections of change.
    """
    if not 0 < p_visit <= 1 or not 0 <= psi0 - decline < psi0 <= 1:
        raise ValueError('invalid detection probability or decline')
    rng = np.random.default_rng(seed)
    latent = rng.random((2, simulations, max(sites)))
    response = rng.random((2, simulations, max(sites), 12 if visits <= 12 else visits))
    present = latent < np.array([psi0, psi0 - decline])[:, None, None]
    counts = ((response[..., :visits] < p_visit) & present[..., None]).sum(axis=-1)
    total = counts.cumsum(axis=-1)
    positive = (counts > 0).cumsum(axis=-1)
    z = norm.ppf(0.95)
    result = []
    for n in sites:
        psi, _, variance = fit_counts(n, visits, positive[..., n - 1], total[..., n - 1])
        upper = psi[1] - psi[0] + z * np.sqrt(variance[0] + variance[1])
        power = float(np.mean(upper < 0))
        result.append({'sites': n, 'power': power, 'mc_se': float(np.sqrt(power * (1 - power) / simulations)),
                       'uninformative_fits': int((~np.isfinite(variance)).any(axis=0).sum())})
    return result
