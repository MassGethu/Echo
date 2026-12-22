"""Config loading: defaults, strict keys, resolved paths (CONTRACT.md section 4)."""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """The config file is missing, malformed or has unknown keys."""


DEFAULTS: dict[str, Any] = {
    "dataset_id": None,
    "root": None,
    "device": "auto",
    "seed": 42,
    "files": {
        "audio_glob": ["**/*.wav", "**/*.mp3", "**/*.flac", "**/*.ogg"],
        "image_glob": ["**/*.jpg", "**/*.jpeg", "**/*.png"],
        "label_from": "none",
        "label_regex": None,
    },
    "tables": [],
    "taxonomy": None,
    "labels": {"synonyms": {}, "noise_labels": [], "ignore_labels": []},
    "linkage": {"method": "auto", "time_window_s": 300},
    "split": {
        "group_priority": ["session_id", "site_date", "source_file", "obs_id"],
        "holdout_val_species": "auto",
        "holdout_test_species": "auto",
        "holdout_min_units": 20,
        "holdout_species_per_set": 2,
        "fractions": {"train": 0.6, "val": 0.2, "test": 0.2},
    },
    "audio": {"model": "perch_v2", "hop_fraction": 0.5, "top_k": 5},
    "vision": {
        "detector": "MDV6-apa-rtdetr-c",
        "det_threshold": 0.2,
        "classifier": "bioclip2",
        "ssl_model": "dinov2_small",
        "crop_padding": 0.1,
        "top_k": 5,
    },
    "probe": {},  # per embedding space: {C, class_weight}; scikit-learn's defaults where not given
    "decide": {"thresholds": "auto", "quality_min": "auto", "noise_hi": "auto", "noise_lo": "auto"},
    "fusion": {"eco_lambda": 0.3},
    "cluster": {
        "min_cluster_size": 5,
        "min_samples": None,
        "pca_dims": 32,
        "method": "eom",  # or "leaf", which does not merge neighbouring groups
        "umap": {"n_neighbors": 15, "min_dist": 0.1},
        "spaces": {},  # per embedding space: its own min_cluster_size, min_samples, pca_dims or method
    },
    "evaluation": {"unseen_after": None},
    "priority_weights": {
        "bio_reliability": 0.20,
        "dissimilarity": 0.20,
        "recurrence": 0.15,
        "coherence": 0.15,
        "source_diversity": 0.15,
        "quality": 0.10,
        "eco_unexpected": 0.05,
        "noise_penalty": 0.20,
    },
}

TABLE_DEFAULTS: dict[str, Any] = {
    "path": None,
    "file_key": None,
    "id_key": None,
    "columns": {},
    "extra_columns": [],
    "timestamp_format": None,
    "timezone": "Asia/Kolkata",
}
TABLE_COLUMNS = {"label", "timestamp", "site_id", "session_id", "lat", "lon", "habitat", "elevation_m"}
TAXONOMY_DEFAULTS: dict[str, Any] = {"path": None, "columns": {}}
TAXONOMY_COLUMNS = {"species", "common", "genus", "family", "order", "class"}

CHOICES = {
    ("device",): {"auto", "cpu", "cuda", "mps"},
    ("files", "label_from"): {"table", "folder", "filename_regex", "none"},
    ("linkage", "method"): {"auto", "id", "site_time", "none"},
    ("audio", "model"): {"perch_v2", "birdnet"},
    ("vision", "classifier"): {"bioclip2", "bioclip1"},
}


def _merge(defaults: dict, given: Any, where: str) -> dict:
    """Overlay ``given`` on ``defaults``; unknown keys raise."""
    if not isinstance(given, dict):
        raise ConfigError(f"'{where or 'config'}' must be a mapping, got {type(given).__name__}")
    unknown = sorted(str(k) for k in given if k not in defaults)
    if unknown:
        raise ConfigError(f"unknown key(s) in '{where or 'config'}': {', '.join(unknown)}")
    merged = copy.deepcopy(defaults)
    for key, value in given.items():
        path = f"{where}.{key}" if where else key
        default = defaults[key]
        if isinstance(default, dict) and default:
            # `section:` with nothing under it means "use the defaults". Mappings
            # that are empty by default (synonyms, column maps) take any keys here.
            merged[key] = merged[key] if value is None else _merge(default, value, path)
        elif isinstance(default, list) and not isinstance(value, list):
            raise ConfigError(f"'{path}' must be a list")
        else:
            merged[key] = value
    return merged


def _check_columns(columns: Any, allowed: set[str], where: str) -> None:
    if not isinstance(columns, dict):
        raise ConfigError(f"'{where}' must be a mapping")
    unknown = sorted(str(k) for k in columns if k not in allowed)
    if unknown:
        raise ConfigError(f"unknown column name(s) in '{where}': {', '.join(unknown)}")


@dataclass(frozen=True)
class Config:
    """Validated config. Read values with ``cfg["audio"]["model"]``."""

    path: Path
    data: dict[str, Any]
    artifacts_root: Path = Path("artifacts")

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    @property
    def dataset_id(self) -> str:
        return self.data["dataset_id"]

    @property
    def root(self) -> Path:
        """Raw data folder, relative to the directory the command is run from."""
        return Path(self.data["root"])

    @property
    def artifacts(self) -> Path:
        """``artifacts/<dataset_id>``."""
        return self.artifacts_root / self.dataset_id

    @property
    def hash(self) -> str:
        """Stable hash of the resolved values (recorded in ``eval.json``)."""
        text = json.dumps(self.data, sort_keys=True, default=str)
        return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def load_config(path: str | Path, artifacts_root: str | Path = "artifacts") -> Config:
    """Read a YAML config, fill defaults and reject unknown keys."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config not found: {path}")
    try:
        given = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as error:
        raise ConfigError(f"{path} is not valid YAML: {error}") from error

    data = _merge(DEFAULTS, given, "")
    for key in ("dataset_id", "root"):
        if not data[key]:
            raise ConfigError(f"'{key}' is required")
    if Path(str(data["dataset_id"])).name != str(data["dataset_id"]) or data["dataset_id"] in {".", ".."}:
        raise ConfigError("'dataset_id' must be a plain folder name")

    data["tables"] = [_merge(TABLE_DEFAULTS, t, f"tables[{i}]") for i, t in enumerate(data["tables"])]
    for i, table in enumerate(data["tables"]):
        if not table["path"]:
            raise ConfigError(f"'tables[{i}].path' is required")
        _check_columns(table["columns"], TABLE_COLUMNS, f"tables[{i}].columns")
    if data["taxonomy"] is not None:
        data["taxonomy"] = _merge(TAXONOMY_DEFAULTS, data["taxonomy"], "taxonomy")
        _check_columns(data["taxonomy"]["columns"], TAXONOMY_COLUMNS, "taxonomy.columns")
    for keys, allowed in CHOICES.items():
        value: Any = data
        for key in keys:
            value = value[key]
        if value not in allowed:
            raise ConfigError(f"'{'.'.join(keys)}' must be one of {sorted(allowed)}, got {value!r}")
    for space, options in data["probe"].items():
        options = data["probe"][space] = _merge({"C": 1.0, "class_weight": None}, options, f"probe.{space}")
        if isinstance(options["C"], bool) or not isinstance(options["C"], (int, float)) or not 0 < options["C"] < float("inf"):
            raise ConfigError(f"'probe.{space}.C' must be a positive number")
        if options["class_weight"] not in (None, "balanced"):
            raise ConfigError(f"'probe.{space}.class_weight' must be 'balanced' or empty")
    shared = {key: data["cluster"][key] for key in ("min_cluster_size", "min_samples", "pca_dims", "method")}
    for space, options in data["cluster"]["spaces"].items():
        data["cluster"]["spaces"][space] = _merge(shared, options, f"cluster.spaces.{space}")
    for options in (shared, *data["cluster"]["spaces"].values()):
        if options["method"] not in ("eom", "leaf"):
            raise ConfigError("'cluster' method must be 'eom' or 'leaf'")
    if abs(sum(data["split"]["fractions"].values()) - 1.0) > 1e-6:
        raise ConfigError("'split.fractions' must sum to 1")
    return Config(path=path, data=data, artifacts_root=Path(artifacts_root))
