"""Conditional observation models for occupied and unoccupied sites."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from canopy.ghost.data import GhostData

KEY = ["site_id", "species_id", "wave"]
PRESENT_CATEGORIES = ["species_id", "modality", "firmware_modality", "time_of_day"]
NUMERIC = ["log_minutes", "noise_index", "rain_index", "obstruction_index",
           "audio_suitability", "camera_suitability"]
THRESHOLD = 1e-6
MIN_EFFORT_FRACTION = 0.005


def survey_rows(data: GhostData, waves: list[str]) -> pd.DataFrame:
    """Join observed detector outputs to the survey design and species traits."""
    surveys = data.surveys.loc[data.surveys["wave"].isin(waves)]
    rows = data.detections.loc[data.detections["detected"].notna(),
                              ["survey_id", "species_id", "detected", "model_score"]]
    return (
        rows.merge(surveys, on="survey_id", validate="many_to_one")
        .merge(data.species[["species_id", "audio_suitability", "camera_suitability"]],
               on="species_id", validate="many_to_one")
        .sort_values(["survey_id", "species_id"], ignore_index=True)
    )


def design(rows: pd.DataFrame) -> pd.DataFrame:
    """Encode survey features, retaining a missingness indicator for numeric inputs."""
    features = rows.assign(
        log_minutes=np.log1p(rows["active_minutes"]),
        firmware_modality=rows["firmware"] + "/" + rows["modality"],
        audio_suitability=rows["audio_suitability"].where(rows["modality"].eq("audio"), 0),
        camera_suitability=rows["camera_suitability"].where(rows["modality"].eq("camera"), 0),
    )
    numeric = features[NUMERIC]
    # Audio and camera visits have different scheduled lengths and effort responses.
    # Keep unknown effort distinct from an observed near-zero fraction in the log transform.
    effort = np.log(rows["effort_fraction"].clip(lower=MIN_EFFORT_FRACTION)).fillna(0)
    return pd.concat([
        pd.get_dummies(features[PRESENT_CATEGORIES], dtype=float),
        numeric.fillna(0),
        numeric.isna().astype(float).add_suffix("_missing"),
        effort.rename("log_effort"),
        effort.where(rows["modality"].eq("audio"), 0).rename("log_effort_audio"),
    ], axis=1)


def false_design(features: pd.DataFrame) -> pd.DataFrame:
    """Select firmware and effort by modality for the false-positive model."""
    return features.filter(regex="^firmware_modality_|^log_effort")


@dataclass(frozen=True)
class ObservationModel:
    classifier: LogisticRegression | None
    marginal: float
    columns: pd.Index
    score_probs: dict[str, np.ndarray]

    def detection_probability(self, features: pd.DataFrame) -> np.ndarray:
        """Return probabilities for a supplied observation design."""
        if self.classifier is None or len(features) == 0:
            probability = np.full(len(features), self.marginal)
        else:
            matrix = features.reindex(columns=self.columns, fill_value=0).to_numpy(dtype=float)
            probability = self.classifier.predict_proba(matrix)[:, 1]
        return np.clip(probability, THRESHOLD, 1 - THRESHOLD)

    def likelihood(self, rows: pd.DataFrame, features: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Return any-detection probabilities and observed row log likelihoods."""
        probability = self.detection_probability(features)
        hits = rows["detected"].eq(1).to_numpy()
        log_likelihood = np.where(hits, np.log(probability), np.log1p(-probability))
        if self.score_probs:
            valid = hits & rows["model_score"].notna().to_numpy()
            scored = rows.loc[valid]
            pooled = self.score_probs[""]
            bins = _score_bins(scored, len(pooled))
            groups = scored["firmware"] + "/" + scored["modality"]
            score_prob = np.array([self.score_probs.get(group, pooled)[b] for group, b in zip(groups, bins)])
            log_likelihood[valid] += np.log(score_prob)
        return probability, log_likelihood


def _score_bins(rows: pd.DataFrame, n_bins: int) -> np.ndarray:
    return np.minimum((rows["model_score"].to_numpy(dtype=float) * n_bins).astype(int), n_bins - 1)


def fit_observation(
    rows: pd.DataFrame, features: pd.DataFrame, weights: np.ndarray, score_bins: int,
) -> ObservationModel:
    """Fit one truth stratum, with a smoothed constant for single-outcome samples."""
    target = rows["detected"].to_numpy(dtype=int)
    hits = weights @ target
    total = weights.sum()
    marginal = (hits + 0.5) / (total + 1)
    classifier = None
    if 0 < hits < total and len(features.columns):
        classifier = LogisticRegression(max_iter=300)
        classifier.fit(features.to_numpy(dtype=float), target, sample_weight=weights)

    score_probs = {}
    if score_bins:
        valid = (target == 1) & rows["model_score"].notna().to_numpy() & (weights > 0)
        scored = rows.loc[valid]
        bins = _score_bins(scored, score_bins)
        counts = np.bincount(bins, weights=weights[valid], minlength=score_bins)
        pooled = (counts + 1) / (counts.sum() + score_bins)
        score_probs[""] = pooled
        groups = (scored["firmware"] + "/" + scored["modality"]).to_numpy()
        for group in np.unique(groups):
            mask = groups == group
            counts = np.bincount(bins[mask], weights=weights[valid][mask], minlength=score_bins)
            score_probs[group] = (counts + 10 * pooled) / (counts.sum() + 10)
    return ObservationModel(classifier, marginal, features.columns, score_probs)
