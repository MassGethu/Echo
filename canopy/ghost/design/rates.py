"""Estimate nonnegative detection hazards using the public occupancy artifacts."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import nnls

KEY = ['site_id', 'species_id', 'wave']


def estimate_rates(surveys: pd.DataFrame, detections: pd.DataFrame,
                   occupancy: pd.DataFrame) -> tuple[list[dict], dict]:
    """Decompose aggregate p_detect into modality/firmware minute hazards.

    Each known detector response contributes its survey's active minutes to
    the corresponding site/species/wave exposure. Fit -log(1-p_detect) as a
    nonnegative sum of exposure hazards, weighted by posterior psi. No truth
    table or occupancy implementation internals are read.
    """
    if occupancy.duplicated(KEY).any() or surveys.survey_id.duplicated().any():
        raise ValueError('upstream artifact keys must be unique')
    joined = detections[['survey_id', 'species_id', 'detected']].merge(
        surveys[['survey_id', 'site_id', 'wave', 'modality', 'firmware', 'active_minutes']],
        on='survey_id', validate='many_to_one')
    usable = joined.detected.notna() & joined.active_minutes.notna() & joined.active_minutes.gt(0)
    valid = joined.loc[usable].copy()
    valid['group'] = valid.modality + ':' + valid.firmware
    exposure = valid.pivot_table(index=KEY, columns='group', values='active_minutes', aggfunc='sum', fill_value=0)
    frame = occupancy.set_index(KEY).join(exposure, how='inner')
    groups = sorted(exposure.columns)
    good = frame.psi.between(0, 1) & frame.p_detect.between(0, 1, inclusive='neither')
    frame = frame.loc[good]
    x = frame[groups].to_numpy(float)
    target = -np.log1p(-frame.p_detect.to_numpy(float))
    weight = np.sqrt(frame.psi.to_numpy(float))
    if not len(frame) or np.linalg.matrix_rank(x * weight[:, None]) < len(groups):
        raise ValueError('insufficient independent exposure contrasts to estimate modality/firmware hazards')
    hazards, residual = nnls(x * weight[:, None], target * weight)
    records = []
    bands = {}
    for modality, group in surveys.loc[surveys.active_minutes.gt(0)].groupby('modality'):
        cut = float(group.active_minutes.median())
        bands[modality] = {'split_minutes': cut, 'source': 'positive active-minute median; no explicit bands in FINDINGS.md'}
        for label, pick in [('lower', group.active_minutes <= cut), ('upper', group.active_minutes > cut)]:
            subset = group.loc[pick]
            if subset.empty:
                continue
            minutes = float(subset.active_minutes.median())
            for firmware in sorted(group.firmware.unique()):
                key = f'{modality}:{firmware}'
                if key not in groups or hazards[groups.index(key)] <= 0:
                    continue
                hazard = float(hazards[groups.index(key)])
                records.append({'modality': modality, 'firmware': firmware, 'minutes_band': label,
                                'minutes': minutes, 'p_visit': float(-np.expm1(-hazard * minutes)),
                                'hazard_per_minute': hazard,
                                'n_surveys_in_band': int(((subset.firmware == firmware)).sum())})
    metadata = {'bands': bands, 'n_occupancy_rows': len(frame), 'n_known_positive_effort_responses': int(usable.sum()),
                'weighted_hazard_rmse': float(residual / np.sqrt(weight.dot(weight))),
                'hazards': dict(zip(groups, map(float, hazards)))}
    return records, metadata
