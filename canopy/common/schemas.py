"""Artifact table schemas (CONTRACT.md section 7). Change the contract first."""
from __future__ import annotations

from dataclasses import dataclass

import pyarrow as pa

from .ids import OBS_ID_PATTERN, UNIT_ID_PATTERN

TIMESTAMP = pa.timestamp("ns", tz="UTC")
STR_LIST = pa.list_(pa.string())
FLOAT_LIST = pa.list_(pa.float64())

CATEGORIES = ("KNOWN", "UNFAMILIAR", "NOISE", "AMBIGUOUS")
SPLITS = ("train", "val", "test", "holdout_val", "holdout_test", "unlabelled", "excluded")
ROLES = ("known", "heldout", "noise", "unlabelled", "ignored")


@dataclass(frozen=True)
class Col:
    """One column: arrow type, null policy and allowed values."""

    type: pa.DataType
    null: bool = False
    enum: tuple[str, ...] | None = None
    unit: bool = False  # values must lie in [0, 1]
    pattern: str | None = None


def _s(null: bool = False, **kw) -> Col:
    return Col(pa.string(), null, **kw)


def _f(null: bool = False, **kw) -> Col:
    return Col(pa.float64(), null, **kw)


def _i(null: bool = False) -> Col:
    return Col(pa.int64(), null)


def _b(null: bool = False) -> Col:
    return Col(pa.bool_(), null)


OBS = _s(pattern=OBS_ID_PATTERN)
UNIT = _s(pattern=UNIT_ID_PATTERN)

TABLES: dict[str, dict[str, Col]] = {
    "observations": {
        "obs_id": OBS,
        "dataset_id": _s(),
        "modality": _s(enum=("audio", "image", "table")),
        "rel_path": _s(True),
        "file_sha1": _s(True, pattern=r"[0-9a-f]{40}"),
        "file_format": _s(True),
        "readable": _b(),
        "read_error": _s(True),
        "duration_s": _f(True),
        "sample_rate": _i(True),
        "channels": _i(True),
        "width": _i(True),
        "height": _i(True),
        "timestamp": Col(TIMESTAMP, True),
        "timestamp_raw": _s(True),
        "site_id": _s(True),
        "session_id": _s(True),
        "lat": _f(True),
        "lon": _f(True),
        "elevation_m": _f(True),
        "habitat": _s(True),
        "env_json": _s(True),
        "label_raw": _s(True),
        "label": _s(True),
        "label_source": _s(enum=("table", "folder", "filename", "none")),
        "label_conflict": _b(),
        "is_noise_label": _b(True),
        "duplicate_of": _s(True, pattern=OBS_ID_PATTERN),
        "link_key": _s(True),
    },
    "splits": {
        "obs_id": OBS,
        "group_id": _s(),
        "split": _s(enum=SPLITS),
        "role": _s(enum=ROLES),
    },
    "audio_windows": {
        "unit_id": UNIT,
        "obs_id": OBS,
        "start_s": _f(),
        "end_s": _f(),
        "model": _s(),
        "emb_row": _i(),
        "ssl_emb_row": _i(True),
        "rms_db": _f(),
        "snr_db_est": _f(),
        "clipping_frac": _f(),
        "quality": _f(unit=True),
        "noise_prob": _f(True, unit=True),
        "pt_top_labels": Col(STR_LIST),
        "pt_top_scores": Col(FLOAT_LIST),
    },
    # Nulls below are allowed only for `empty` rows; validate.py enforces that.
    "image_dets": {
        "unit_id": UNIT,
        "obs_id": OBS,
        "det_idx": _i(),
        "det_category": _s(enum=("animal", "person", "vehicle", "empty")),
        "det_conf": _f(True, unit=True),
        "bbox_x": _f(True, unit=True),
        "bbox_y": _f(True, unit=True),
        "bbox_w": _f(True, unit=True),
        "bbox_h": _f(True, unit=True),
        "crop_path": _s(True),
        "bioclip_emb_row": _i(True),
        "dino_emb_row": _i(True),
        "blur_var": _f(),
        "brightness": _f(),
        "contrast": _f(),
        "bbox_area_frac": _f(True),
        "quality": _f(unit=True),
        "pt_top_labels": Col(STR_LIST),
        "pt_top_scores": Col(FLOAT_LIST),
        "taxo_json": _s(),
    },
    "predictions": {
        "unit_id": UNIT,
        "obs_id": OBS,
        "unit_type": _s(enum=("audio", "image")),
        "space": _s(),
        "probe_top_labels": Col(STR_LIST),
        "probe_top_probs": Col(FLOAT_LIST),
        "margin": _f(),
        "entropy": _f(),
        "knn_dist": _f(),
        "proto_dist": _f(),
        "nearest_ref_unit_ids": Col(STR_LIST),
    },
    "decisions": {
        "unit_id": UNIT,
        "obs_id": OBS,
        "unit_type": _s(enum=("audio", "image")),
        "space": _s(),
        "category": _s(enum=CATEGORIES),
        "species": Col(STR_LIST),
        "confidence": _f(unit=True),
        "fallback_rank": _s(True),
        "fallback_name": _s(True),
        "fallback_score": _f(True),
        "gate_trace_json": _s(),
        "score_breakdown_json": _s(),
        "eco_plausibility": _f(True, unit=True),
        "eco_flag": _s(enum=("consistent", "unexpected", "no_data")),
        "reason": _s(),
    },
    "fused": {
        "fusion_group_id": _s(),
        "branch": _s(enum=("linked", "ecological", "single")),
        "member_unit_ids": Col(STR_LIST),
        "modalities": Col(STR_LIST),
        "fused_category": _s(enum=CATEGORIES),
        "fused_species": Col(STR_LIST),
        "fused_confidence": _f(unit=True),
        "weights_json": _s(),
        "conflict": _b(),
        "conflict_resolution": _s(True),
        "reason": _s(),
    },
    "clusters": {
        "unit_id": UNIT,
        "space": _s(),
        "cluster_id": _i(),
        "membership_prob": _f(unit=True),
        "umap_x": _f(),
        "umap_y": _f(),
    },
    "eco_scores": {
        "obs_id": OBS,
        "species": _s(),
        "log_prior": _f(),
        "eco_plausibility": _f(unit=True),
        "n_support": _i(),
        "context_json": _s(),
    },
}

# --- The Ghost Population (Fog challenge), CONTRACT.md section 10 ---
GHOST_REGIONS = ("NORTH", "CENTRAL", "SOUTH")
GHOST_WAVES = ("W0", "W1", "W2", "W3")
GHOST_SETS = ("CAL", "BLIND")
GHOST_TRENDS = ("genuine_loss", "genuine_gain", "apparent_loss", "apparent_gain", "stable", "uncertain")
SITE = _s(pattern=r"SITE-\d{3}")
SPECIES = _s(pattern=r"SP\d{2}")
WAVE = _s(enum=GHOST_WAVES)
P = _f(unit=True)
P_NULL = _f(True, unit=True)

GHOST_TABLES: dict[str, dict[str, Col]] = {
    "ghost_sites": {
        "site_id": SITE,
        "region": _s(enum=GHOST_REGIONS),
        "site_set": _s(enum=GHOST_SETS),
        "elevation_m": _f(True),
        "initial_canopy": P_NULL,
        "initial_isolation": P_NULL,
        "audit_cost": _i(),
    },
    "ghost_species": {
        "species_id": SPECIES,
        "guild": _s(),
        "audio_suitability": P,
        "camera_suitability": P,
        "conservation_weight": _i(),
    },
    "ghost_surveys": {
        "survey_id": _s(pattern=r"SITE-\d{3}-W\d-V\d{2}"),
        "site_id": SITE,
        "wave": WAVE,
        "replicate": _i(),
        "modality": _s(enum=("audio", "camera")),
        "scheduled_minutes": _f(),
        "active_minutes": _f(True),
        "effort_fraction": P_NULL,
        "noise_index": P_NULL,
        "obstruction_index": P_NULL,
        "rain_index": P_NULL,
        "firmware": _s(enum=("F1", "F2")),
        "time_of_day": _s(enum=("dawn", "day", "night")),
        "quality_flags": _s(),
    },
    "ghost_detections": {
        "survey_id": _s(pattern=r"SITE-\d{3}-W\d-V\d{2}"),
        "site_id": SITE,
        "wave": WAVE,
        "species_id": SPECIES,
        "detected": _i(True),
        "model_score": P_NULL,
        "event_count": _i(True),
        "quality_flags": _s(),
    },
    "ghost_habitat": {
        "site_id": SITE,
        "wave": WAVE,
        "canopy_fraction": P_NULL,
        "fragmentation": P_NULL,
        "disturbance_index": P_NULL,
        "water_availability": P_NULL,
        "quality_flags": _s(),
    },
    "ghost_truth": {
        "site_id": SITE,
        "species_id": SPECIES,
        "wave": WAVE,
        "occupied": _i(),
    },
    "ghost_occupancy": {
        "site_id": SITE,
        "species_id": SPECIES,
        "wave": WAVE,
        "site_set": _s(enum=GHOST_SETS),
        "psi": P,
        "psi_low": P,
        "psi_high": P,
        "p_detect": P,
        "naive_detected": _i(),
        "n_surveys": _i(),
        "method": _s(),
    },
    "ghost_trends": {
        "site_id": SITE,
        "species_id": SPECIES,
        "site_set": _s(enum=GHOST_SETS),
        "psi_early": P,
        "psi_late": P,
        "delta": _f(),
        "delta_low": _f(),
        "delta_high": _f(),
        "p_decline": P,
        "naive_early": P,
        "naive_late": P,
        "naive_delta": _f(),
        "label": _s(enum=GHOST_TRENDS),
        "reason": _s(),
    },
    "ghost_region_trends": {
        "region": _s(enum=GHOST_REGIONS),
        "species_id": _s(pattern=r"SP\d{2}|ALL"),
        "wave": WAVE,
        "site_set": _s(enum=GHOST_SETS + ("ALL",)),
        "naive_rate": P,
        "psi_mean": P,
        "psi_low": P,
        "psi_high": P,
        "n_sites": _i(),
    },
    "ghost_priority": {
        "site_id": SITE,
        "region": _s(enum=GHOST_REGIONS),
        "site_set": _s(enum=GHOST_SETS),
        "audit_cost": _i(),
        "priority": _f(),
        "rank": _i(),
        "breakdown_json": _s(),
    },
}
TABLES.update(GHOST_TABLES)

# Columns that identify a row; duplicates are an error.
KEYS: dict[str, list[str]] = {
    "observations": ["obs_id"],
    "splits": ["obs_id"],
    "audio_windows": ["unit_id"],
    "image_dets": ["unit_id"],
    "predictions": ["unit_id", "space"],
    "decisions": ["unit_id", "space"],
    "fused": ["fusion_group_id"],
    "clusters": ["unit_id", "space"],
    "eco_scores": ["obs_id", "species"],
    "ghost_sites": ["site_id"],
    "ghost_species": ["species_id"],
    "ghost_surveys": ["survey_id"],
    "ghost_detections": ["survey_id", "species_id"],
    "ghost_habitat": ["site_id", "wave"],
    "ghost_truth": ["site_id", "species_id", "wave"],
    "ghost_occupancy": ["site_id", "species_id", "wave"],
    "ghost_trends": ["site_id", "species_id"],
    "ghost_region_trends": ["region", "species_id", "wave", "site_set"],
    "ghost_priority": ["site_id"],
}


def arrow_schema(table: str) -> pa.Schema:
    """Arrow schema for a contract table."""
    return pa.schema([pa.field(name, col.type) for name, col in TABLES[table].items()])
