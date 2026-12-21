"""Predict site-level detections under the early-wave survey design."""

from __future__ import annotations

import numpy as np
import pandas as pd

from canopy.common import Config
from canopy.ghost.data import GhostData

from .detection import KEY, design, false_design
from .model import OccupancyModel


def replay_report(
    data: GhostData, cfg: Config, model: OccupancyModel, occupancy: pd.DataFrame,
    regional: pd.DataFrame, created_at: str,
) -> dict:
    """Average counterfactual any-detection probabilities across site–species cells."""
    surveys = data.surveys.loc[data.surveys["wave"].isin(cfg["waves"])]
    site_modality = ["site_id", "modality"]
    early = surveys.loc[surveys["wave"].isin(cfg["early_waves"])]
    baseline = early.groupby(site_modality)["active_minutes"].mean().rename("reference_minutes")
    replay = surveys.join(baseline, on=site_modality, validate="many_to_one")
    active = replay["reference_minutes"].fillna(replay["active_minutes"])
    scheduled = replay["scheduled_minutes"]
    active = active.clip(upper=scheduled)
    fraction = active / scheduled.where(scheduled.gt(0))
    replay = replay.assign(active_minutes=active, effort_fraction=fraction, firmware="F1")
    traits = data.species[["species_id", "audio_suitability", "camera_suitability"]]
    visits = replay.merge(traits, how="cross")

    features = design(visits)
    fitted = model.replicates[0]
    per_visit = visits[KEY].assign(
        present=np.log1p(-fitted.present.detection_probability(features)),
        absent=np.log1p(-fitted.absent.detection_probability(false_design(features))),
    )
    # Occupancy is shared across visits, so combine within each latent state before mixing.
    log_none = per_visit.groupby(KEY)[["present", "absent"]].sum()
    cells = occupancy[KEY + ["psi"]].join(log_none, on=KEY, validate="one_to_one")
    any_detect = -np.expm1(cells[["present", "absent"]].fillna(0))
    cells["replay_raw"] = cells["psi"] * any_detect["present"] + (1 - cells["psi"]) * any_detect["absent"]
    cells["region"] = cells["site_id"].map(data.sites.set_index("site_id")["region"])
    expected = cells.groupby(["region", "wave"])["replay_raw"].mean()

    regions = {}
    whole_region = regional.loc[regional["species_id"].eq("ALL") & regional["site_set"].eq("ALL")]
    for row in whole_region.itertuples(index=False):
        regions.setdefault(row.region, {})[row.wave] = {
            "observed_raw": float(row.naive_rate),
            "replay_raw": float(expected.loc[row.region, row.wave]),
            "corrected": float(row.psi_mean),
            "corrected_low": float(row.psi_low),
            "corrected_high": float(row.psi_high),
        }
    return {
        "created_at": created_at,
        "reference_design": "W0–W1 effort, F1 firmware",
        "regions": regions,
        "notes": [
            "The replay gives each visit F1 firmware and its site's mean early-wave effort for that modality, capped at the visit's scheduled duration.",
            "For a site and modality without early effort measurements, the replay retains the visit's recorded effort.",
            "The observed-minus-replay gap estimates how the survey changes affected detections and can include model error and sampling variation.",
        ],
    }
