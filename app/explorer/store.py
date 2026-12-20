"""Read a dataset's artifacts. This is the only place the app touches pipeline files."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings

from canopy.common import Config, ConfigError, load_config, read_json
from canopy.pipeline import infer

# Which stage writes each file, for pages that are waiting for it.
WRITTEN_BY = {
    "observations.parquet": "ingest", "audio_windows.parquet": "audio", "image_dets.parquet": "vision",
    "splits.parquet": "split", "predictions.parquet": "predict", "decisions.parquet": "decide",
    "clusters.parquet": "cluster", "cases.json": "cluster", "eval.json": "evaluate",
}


@lru_cache(maxsize=64)
def _load(path: str, mtime_ns: int) -> Any:
    """Parsed file, kept until it changes on disk. Callers must not modify it."""
    return pd.read_parquet(path) if path.endswith(".parquet") else read_json(path)


def clean(value: Any) -> Any:
    """None for pandas' several kinds of missing value."""
    if value is None or value is pd.NaT or value is pd.NA or (isinstance(value, float) and math.isnan(value)):
        return None
    return value


def records(frame: pd.DataFrame) -> list[dict]:
    """Rows as plain dicts with None for missing values."""
    return [{k: clean(v) for k, v in row.items()} for row in frame.to_dict("records")]


class Dataset:
    """Artifacts of one dataset. Every accessor returns None while the file does not exist."""

    def __init__(self, cfg: Config, reference: Dataset | None = None):
        self.cfg = cfg
        self.reference = reference  # for an uploaded file: the dataset it is compared with
        self.id = f"{reference.id}~{cfg.dataset_id}" if reference else cfg.dataset_id

    @property
    def home(self) -> Dataset:
        """The dataset the page menu belongs to."""
        return self.reference or self

    @property
    def is_sample(self) -> bool:
        """True if the decisions are made up to develop the app."""
        return (self.home.cfg.artifacts / "FIXTURE.json").exists()

    def file(self, name: str) -> Any:
        path = self.cfg.artifacts / name
        try:
            return _load(str(path), path.stat().st_mtime_ns)
        except FileNotFoundError:
            return None

    def missing(self, *names: str) -> list[dict]:
        """Files a page still needs, with the stage that writes them."""
        return [{"file": n, "stage": WRITTEN_BY[n]} for n in names if not (self.cfg.artifacts / n).exists()]

    def observation(self, obs_id: str) -> dict | None:
        table = self.file("observations.parquet")
        if table is None:
            return None
        rows = records(table[table["obs_id"] == obs_id])
        return rows[0] if rows else None

    def media_path(self, obs: dict) -> Path | None:
        """The raw file, only if it really lies inside the dataset's folder."""
        if not obs.get("rel_path"):
            return None
        root = (settings.CANOPY_REPO / self.cfg.root).resolve()
        path = (root / obs["rel_path"]).resolve()
        return path if path.is_relative_to(root) and path.is_file() else None

    def units(self) -> pd.DataFrame:
        """One row per audio window or image detection, with its decision if there is one."""
        parts = []
        audio, image = self.file("audio_windows.parquet"), self.file("image_dets.parquet")
        if audio is not None:
            parts.append(audio[["unit_id", "obs_id", "start_s", "end_s", "quality"]].assign(unit_type="audio"))
        if image is not None:
            parts.append(image[["unit_id", "obs_id", "bbox_x", "bbox_y", "bbox_w", "bbox_h", "quality"]]
                         .assign(unit_type="image"))
        if not parts:
            return pd.DataFrame(columns=["unit_id", "obs_id", "unit_type", "category"])
        units = pd.concat(parts, ignore_index=True)
        decisions = self.file("decisions.parquet")
        if decisions is None:
            return units.assign(category=None)
        # A unit can be decided in more than one space; show the primary one, as fusion does (canopy.brain.fusion_rows).
        primary = (self.home.file("models/thresholds.json") or {}).get("primary_spaces", {})
        other = decisions["space"].ne(decisions["unit_type"].map(primary))
        best = decisions.assign(_other=other).sort_values(["_other", "space"], kind="stable")
        best = best.drop_duplicates("unit_id").drop(columns="_other")
        return units.merge(best.drop(columns=["obs_id", "unit_type"]), on="unit_id", how="left")

    def unit(self, unit_id: str) -> dict | None:
        units = self.units()
        rows = records(units[units["unit_id"] == unit_id])
        if not rows:
            return None
        row = rows[0]
        for key in ("gate_trace_json", "score_breakdown_json"):
            row[key.removesuffix("_json")] = json.loads(row[key]) if row.get(key) else None
        row["guesses"] = self._pretrained(row)
        return row

    def _pretrained(self, unit: dict) -> dict:
        """What the ready-made models say, before anything we fitted."""
        table = self.file("audio_windows.parquet" if unit["unit_type"] == "audio" else "image_dets.parquet")
        row = records(table[table["unit_id"] == unit["unit_id"]])[0]
        names = zip(row["pt_top_labels"], row["pt_top_scores"]) if row["pt_top_labels"] is not None else []
        return {"noise": row.get("noise_prob"), "detected": row.get("det_category"), "detection": row.get("det_conf"),
                "names": [{"name": n.replace("_", " "), "score": s} for n, s in names][:3]}

    def nearest(self, unit_id: str, space: str | None) -> list[str]:
        """The closest labelled examples the decision was compared with."""
        table = self.file("predictions.parquet")
        if table is None:
            return []
        rows = table[(table["unit_id"] == unit_id) & (table["space"] == space)]
        return list(rows.iloc[0]["nearest_ref_unit_ids"]) if len(rows) else []


def configs() -> dict[str, Config]:
    """Datasets that have a valid config, by id."""
    found = {}
    for path in sorted(Path(settings.CANOPY_CONFIGS).glob("*.yaml")):
        try:
            cfg = load_config(path, settings.CANOPY_ARTIFACTS)
        except ConfigError:
            continue  # the pipeline reports a broken config; the app just cannot open it
        found[cfg.dataset_id] = cfg
    return found


def open_dataset(dataset_id: str) -> Dataset | None:
    """A dataset by id, or one uploaded file by ``<dataset_id>~<upload_id>``."""
    found = configs()
    if dataset_id in found:
        return Dataset(found[dataset_id])
    parent, _, upload_id = dataset_id.rpartition("~")
    upload = infer.open_upload(found[parent], upload_id) if parent in found else None
    return Dataset(upload, Dataset(found[parent])) if upload else None
