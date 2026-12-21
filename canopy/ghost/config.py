"""Ghost config: ``configs/ghost/<name>.yaml`` (CONTRACT.md section 10.2)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from canopy.common.config import Config, ConfigError

TOP_KEYS = {"dataset_id", "raw_dir", "seed", "waves", "early_waves", "late_waves",
            "clean", "occupancy", "plan", "evaluate"}
SECTIONS = ("clean", "occupancy", "plan", "evaluate")  # owned by the stage; keys documented in its README
RAW_FILES = ("sites.csv", "species.csv", "surveys.csv", "detector_outputs.csv",
             "habitat_by_wave.csv", "reference_occupancy.csv")


def load_ghost_config(path: str | Path, artifacts_root: str | Path = "artifacts") -> Config:
    """Read and check a Ghost config. Returns the shared ``Config`` (``cfg.root`` is the raw folder)."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config not found: {path}")
    try:
        data: Any = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as error:
        raise ConfigError(f"{path} is not valid YAML: {error}") from error
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a mapping")
    unknown = sorted(set(data) - TOP_KEYS)
    if unknown:
        raise ConfigError(f"unknown key(s) in {path}: {', '.join(unknown)}")
    for key in ("dataset_id", "raw_dir"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ConfigError(f"'{key}' is required")
    if "/" in data["dataset_id"] or data["dataset_id"].startswith("."):
        raise ConfigError("'dataset_id' must be a plain folder name")
    data.setdefault("seed", 42)
    data.setdefault("waves", ["W0", "W1", "W2", "W3"])
    data.setdefault("early_waves", ["W0", "W1"])
    data.setdefault("late_waves", ["W2", "W3"])
    for key in ("early_waves", "late_waves"):
        if not set(data[key]) <= set(data["waves"]):
            raise ConfigError(f"'{key}' must be a subset of 'waves'")
    for section in SECTIONS:
        data.setdefault(section, {})
        if not isinstance(data[section], dict):
            raise ConfigError(f"'{section}' must be a mapping")
    data["root"] = data["raw_dir"]
    return Config(path=path, data=data, artifacts_root=Path(artifacts_root))
