"""Generate a small, seeded, contract-valid set of artifacts.

Lets a role build before upstream stages exist::

    python -m tests.fixtures.make_artifacts          # writes artifacts/fixture/

Values are synthetic. Never report numbers computed from them.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from canopy.common import (
    Config, audio_unit_id, file_obs_id, image_unit_id, load_config, write_embeddings, write_json, write_table,
)

KNOWN = ["species_a", "species_b", "species_c"]
SPLIT_CYCLE = ["train", "train", "train", "val", "test"]
DIM = 32


def make_config(folder: Path, artifacts_root: Path | str = "artifacts") -> Config:
    """Write and load a minimal config for the fixture dataset."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "fixture.yaml"
    path.write_text("dataset_id: fixture\nroot: data/fixture\n", encoding="utf-8")
    return load_config(path, artifacts_root)


def _sources(modality: str) -> list[dict]:
    """One entry per observation: 10 groups per label, 2 observations each."""
    labels = [(s, "known") for s in KNOWN] + [("heldout_1", "heldout"), ("heldout_2", "heldout"), ("rain", "noise")]
    rows = []
    for label, role in labels:
        for group in range(10):
            split = SPLIT_CYCLE[group % 5]
            if role == "heldout":
                split = "holdout_val" if label == "heldout_1" else "holdout_test"
            for copy in range(2):
                rows.append({"modality": modality, "label": label, "role": role, "split": split,
                             "group_id": f"{modality}_{label}_{group}", "copy": copy})
    rows += [{"modality": modality, "label": None, "role": "unlabelled", "split": "unlabelled",
              "group_id": f"{modality}_unlabelled_{i}", "copy": 0} for i in range(6)]
    return rows


def make_artifacts(cfg: Config) -> Config:
    """Write ingest, split, audio and vision artifacts for ``cfg``."""
    rng = np.random.default_rng(cfg["seed"])
    observations, splits, windows, detections = [], [], [], []
    vectors: dict[str, list] = {"perch": [], "bioclip": [], "dinov2": []}
    centres = {s: {} for s in vectors}

    def embed(space: str, label: str | None) -> int:
        key = label or "unlabelled"
        centre = centres[space].setdefault(key, rng.normal(0, 1, DIM))
        vectors[space].append(centre + rng.normal(0, 0.35, DIM))
        return len(vectors[space]) - 1

    for i, src in enumerate(_sources("audio") + _sources("image")):
        audio = src["modality"] == "audio"
        rel = f"{src['modality']}/{src['group_id']}_{src['copy']}.{'wav' if audio else 'jpg'}"
        obs_id = file_obs_id(cfg.dataset_id, rel)
        has_meta = i % 7 != 0  # some records are incomplete on purpose
        observations.append({
            "obs_id": obs_id, "dataset_id": cfg.dataset_id, "modality": src["modality"], "rel_path": rel,
            "file_sha1": f"{i:040x}", "file_format": "wav" if audio else "jpeg", "readable": True,
            "read_error": None, "duration_s": 10.0 if audio else None, "sample_rate": 32000 if audio else None,
            "channels": 1 if audio else None, "width": None if audio else 640, "height": None if audio else 480,
            "timestamp": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(hours=5 * i) if has_meta else None,
            "timestamp_raw": None, "site_id": f"site_{i % 4}" if has_meta else None, "session_id": src["group_id"],
            "lat": None, "lon": None, "elevation_m": None, "habitat": ["shola", "grassland"][i % 2] if has_meta else None,
            "env_json": None, "label_raw": src["label"], "label": src["label"],
            "label_source": "table" if src["label"] else "none", "label_conflict": False,
            "is_noise_label": src["role"] == "noise" if src["label"] else None, "duplicate_of": None, "link_key": None,
        })
        splits.append({"obs_id": obs_id, "group_id": src["group_id"], "split": src["split"], "role": src["role"]})
        if audio:
            for w in range(2):
                windows.append({
                    "unit_id": audio_unit_id(obs_id, w), "obs_id": obs_id, "start_s": 5.0 * w, "end_s": 5.0 * w + 5,
                    "model": "fixture", "emb_row": embed("perch", src["label"]), "ssl_emb_row": None,
                    "rms_db": float(rng.normal(-30, 3)), "snr_db_est": float(rng.normal(12, 4)), "clipping_frac": 0.0,
                    "quality": float(rng.uniform(0.4, 1)), "noise_prob": None,
                    "pt_top_labels": ["x", "y"], "pt_top_scores": [0.6, 0.2],
                })
            continue
        empty = src["role"] == "noise"  # for images, noise means no animal
        unit = image_unit_id(obs_id, -1 if empty else 0)
        detections.append({
            "unit_id": unit, "obs_id": obs_id, "det_idx": -1 if empty else 0,
            "det_category": "empty" if empty else "animal", "det_conf": None if empty else float(rng.uniform(0.3, 1)),
            **{f"bbox_{k}": None if empty else v for k, v in zip("xywh", (0.2, 0.3, 0.4, 0.3))},
            "crop_path": None if empty else f"artifacts/{cfg.dataset_id}/crops/{unit}.jpg",
            "bioclip_emb_row": None if empty else embed("bioclip", src["label"]),
            "dino_emb_row": None if empty else embed("dinov2", src["label"]),
            "blur_var": float(rng.uniform(50, 500)), "brightness": float(rng.uniform(60, 180)),
            "contrast": float(rng.uniform(20, 70)), "bbox_area_frac": None if empty else 0.12,
            "quality": float(rng.uniform(0.4, 1)), "pt_top_labels": [] if empty else ["x"],
            "pt_top_scores": [] if empty else [0.5], "taxo_json": json.dumps({} if empty else {"genus": ["g", 0.5]}),
        })

    write_table(cfg, "observations", observations)
    write_table(cfg, "splits", splits)
    write_table(cfg, "audio_windows", windows)
    write_table(cfg, "image_dets", detections)
    for space, rows in vectors.items():
        write_embeddings(cfg, space, np.array(rows), model="fixture", model_version="0")
    write_json(cfg.artifacts / "FIXTURE.json", {"note": "synthetic values, never report results from this folder"})
    return cfg


if __name__ == "__main__":
    config = make_artifacts(make_config(Path("artifacts/fixture")))
    print(f"wrote {config.artifacts}")
