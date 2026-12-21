"""Site and regional trend summaries from joint occupancy draws."""

from __future__ import annotations

import numpy as np
import pandas as pd

from canopy.common import Config
from canopy.common.schemas import TABLES
from canopy.ghost.data import GhostData

from .detection import KEY
from .model import DRAW_ATTR
from .settings import Settings


def _draws(occupancy: pd.DataFrame, cfg: Config, settings: Settings) -> np.ndarray:
    index = pd.MultiIndex.from_frame(occupancy[KEY])
    joint = occupancy.attrs.get(DRAW_ATTR)
    if joint is not None:
        columns = joint.index.get_indexer(index)
        if (columns >= 0).all():
            return joint.values[:, columns]

    # A standalone or reloaded table has only marginal probabilities.
    rng = np.random.default_rng(cfg["seed"])
    sorted_positions = index.argsort()
    random = rng.random((settings.draws, len(index)))[:, np.argsort(sorted_positions)]
    return random < occupancy["psi"].to_numpy()


def _interval(draws: np.ndarray, point: float, interval: float) -> tuple[float, float]:
    tail = (1 - interval) / 2
    low, high = np.quantile(draws, [tail, 1 - tail])
    return min(low, point), max(high, point)


def _label(delta: float, decline: float, gain: float, width: float, naive: float, options: Settings) -> tuple[str, str]:
    if delta < 0 and -delta >= options.min_change and decline >= options.direction_probability:
        return "genuine_loss", "Detection-corrected occupancy probably fell."
    if delta > 0 and delta >= options.min_change and gain >= options.direction_probability:
        return "genuine_gain", "Detection-corrected occupancy probably rose."
    if width > options.max_interval_width:
        return "uncertain", "The occupancy change interval is too wide to determine a trend."
    if naive < 0 and -naive >= options.min_naive_change:
        return "apparent_loss", "Raw detections fell without clear evidence of an occupancy decline."
    if naive > 0 and naive >= options.min_naive_change:
        return "apparent_gain", "Raw detections rose without clear evidence of an occupancy gain."
    return "stable", "The surveys show no clear occupancy change."


def trends(occupancy: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Compare early and late occupancy by site and species, applying labels in contract order."""
    settings = Settings.from_config(cfg)
    draws = _draws(occupancy, cfg, settings)
    early = occupancy["wave"].isin(cfg["early_waves"]).to_numpy()
    late = occupancy["wave"].isin(cfg["late_waves"]).to_numpy()
    probabilities = occupancy["psi"].to_numpy()
    detections = occupancy["naive_detected"].to_numpy()
    site_sets = occupancy["site_set"].to_numpy()
    results = []
    for (site, species), positions in occupancy.groupby(KEY[:2], sort=True).indices.items():
        before = positions[early[positions]]
        after = positions[late[positions]]
        if not len(before) or not len(after):
            continue
        psi_early, psi_late = probabilities[before].mean(), probabilities[after].mean()
        naive_early, naive_late = detections[before].mean(), detections[after].mean()
        delta = psi_late - psi_early
        naive_delta = naive_late - naive_early
        changes = draws[:, after].mean(axis=1) - draws[:, before].mean(axis=1)
        low, high = _interval(changes, delta, settings.interval)
        decline, gain = (changes < 0).mean(), (changes > 0).mean()
        label, reason = _label(delta, decline, gain, high - low, naive_delta, settings)
        results.append(dict(site_id=site, species_id=species, site_set=site_sets[positions[0]],
                            psi_early=psi_early, psi_late=psi_late, delta=delta, delta_low=low,
                            delta_high=high, p_decline=decline, naive_early=naive_early,
                            naive_late=naive_late, naive_delta=naive_delta, label=label, reason=reason))
    return pd.DataFrame(results, columns=list(TABLES["ghost_trends"]))


def region_trends(occupancy: pd.DataFrame, data: GhostData, cfg: Config) -> pd.DataFrame:
    """Compute wave-level regional means and intervals for each species and for all species."""
    settings = Settings.from_config(cfg)
    draws = _draws(occupancy, cfg, settings)
    region = occupancy["site_id"].map(data.sites.set_index("site_id")["region"])
    groups = occupancy[KEY + ["site_set"]].assign(region=region)
    results = []
    for all_species in (False, True):
        for all_sets in (False, True):
            group = groups.assign(
                species_id="ALL" if all_species else groups["species_id"],
                site_set="ALL" if all_sets else groups["site_set"],
            )
            keys = ["region", "species_id", "wave", "site_set"]
            for (area, species, wave, site_set), positions in group.groupby(keys, sort=True).indices.items():
                subset = occupancy.iloc[positions]
                mean = subset["psi"].mean()
                low, high = _interval(draws[:, positions].mean(axis=1), mean, settings.interval)
                results.append(dict(region=area, species_id=species, wave=wave, site_set=site_set,
                                    naive_rate=subset["naive_detected"].mean(), psi_mean=mean,
                                    psi_low=low, psi_high=high, n_sites=subset["site_id"].nunique()))
    return pd.DataFrame(results, columns=list(TABLES["ghost_region_trends"])).sort_values(
        ["region", "species_id", "wave", "site_set"], ignore_index=True
    )
