"""Fixture coverage for split isolation and deterministic VIS-05 artifacts."""

from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from canopy.common import check_dataset, file_obs_id, image_unit_id, load_config, write_table
from canopy.common.schemas import TABLES
from canopy.vision import degrade, embeddings


def test_degrade_uses_only_strongest_known_crop_in_requested_split(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text(f"dataset_id: fixture\nroot: {tmp_path}\nseed: 19\n")
    cfg = load_config(path, tmp_path / "artifacts")
    observations, splits, detections, ids = [], [], [], {}
    for split, role, name, boxes in (
        ("val", "known", "val", [("person", 0.99, 32), ("animal", 0.4, 64), ("animal", 0.8, 200)]),
        ("val", "known", "missing", [("vehicle", 0.9, 160)]),
        ("val", "noise", "noise", [("animal", 0.9, 160)]),
        ("test", "known", "test", [("animal", 0.5, 100)]),
        ("holdout_val", "heldout", "holdout", [("animal", 0.9, 160)]),
    ):
        rel_path = f"{name}.jpg"
        obs_id = ids[name] = file_obs_id(cfg.dataset_id, rel_path)
        row = dict.fromkeys(TABLES["observations"])
        row.update(obs_id=obs_id, dataset_id=cfg.dataset_id, modality="image", rel_path=rel_path,
                   label=name, readable=True, label_source="table", label_conflict=False)
        observations.append(row)
        splits.append(dict(obs_id=obs_id, group_id=name, split=split, role=role))
        for index, (category, score, color) in enumerate(boxes):
            unit = image_unit_id(obs_id, index)
            crop = tmp_path / f"{unit}.jpg"
            Image.new("RGB", (24, 16), (color,) * 3).save(crop)
            det = dict.fromkeys(TABLES["image_dets"])
            det.update(obs_id=obs_id, unit_id=unit, det_idx=index, det_category=category, det_conf=score,
                       crop_path=str(crop), bbox_x=0.1, bbox_y=0.1, bbox_w=0.5, bbox_h=0.4,
                       bbox_area_frac=0.2, blur_var=0.0, brightness=color / 255, contrast=0.0,
                       quality=0.5, pt_top_labels=[], pt_top_scores=[], taxo_json="{}")
            detections.append(det)
    for table, rows in zip(("observations", "splits", "image_dets"), (observations, splits, detections)):
        write_table(cfg, table, rows)

    calls = []

    def image(crops):
        calls.append(len(crops))
        means = np.array([np.asarray(crop).mean() for crop in crops], dtype=np.float32)
        return np.stack((means, means), axis=1), means[:, None]

    monkeypatch.setattr(embeddings, "load_encoders", lambda _: embeddings.Encoders(
        image, lambda prompts: np.ones((len(prompts), 2), dtype=np.float32),
        {"bioclip": ("clip", "r1"), "dinov2": ("dino", "r1")}, (2, 1), 1.0,
    ))
    folder = degrade.run_stage(cfg, "val", batch_size=4)
    assert folder.name == "fixturedegval"
    assert not check_dataset(folder)
    assert not (folder / "splits.parquet").exists()
    variants = pd.read_parquet(folder / "degradations.parquet")
    assert list(variants) == ["obs_id", "kind", "level", "source_obs_id", "source_label", "split", "seed"]
    assert variants["source_obs_id"].unique().tolist() == [ids["val"]]
    assert variants["source_label"].unique().tolist() == ["val"]
    assert variants["split"].unique().tolist() == ["val"]
    assert variants["seed"].unique().tolist() == [19]
    assert list(zip(variants["kind"], variants["level"])) == [
        ("blur", 1), ("blur", 3), ("blur", 6), ("brightness", 0.6), ("brightness", 0.3),
        ("occlusion", 0.25), ("occlusion", 0.5),
    ]
    obs = pd.read_parquet(folder / "observations.parquet")
    dets = pd.read_parquet(folder / "image_dets.parquet")
    assert obs["obs_id"].tolist() == dets["obs_id"].tolist() == variants["obs_id"].tolist()
    assert dets["det_conf"].unique().tolist() == [0.8]
    assert dets["bbox_area_frac"].unique().tolist() == [0.2]
    with Image.open(Path(dets.iloc[0]["crop_path"])) as crop:
        assert crop.getpixel((0, 0)) == (200, 200, 200)
    assert dets["bioclip_emb_row"].tolist() == dets["dino_emb_row"].tolist() == list(range(7))
    for row in obs.itertuples():
        assert row.obs_id == file_obs_id(folder.name, row.rel_path)
        assert (folder / row.rel_path).is_file()
    assert calls == [4, 3]

    data = [folder / name for name in ("observations.parquet", "image_dets.parquet", "degradations.parquet",
                                       "embeddings/bioclip.npy", "embeddings/dinov2.npy")]
    data.extend(Path(name) for name in dets["crop_path"])
    prior = [file.read_bytes() for file in data]
    degrade.run_stage(cfg, "val", batch_size=4)
    assert calls == [4, 3]
    degrade.run_stage(cfg, "val", force=True, batch_size=4)
    assert calls == [4, 3, 4, 3]
    assert [file.read_bytes() for file in data] == prior
    test_folder = degrade.run_stage(cfg, "test")
    assert pd.read_parquet(test_folder / "degradations.parquet")["source_obs_id"].unique().tolist() == [ids["test"]]


def test_occlusion_is_nested_and_keeps_crop_dimensions():
    clean = Image.new("RGB", (24, 16), "white")
    mild = degrade._degrade(clean, "occlusion", 0.25, 0.6)
    severe = degrade._degrade(clean, "occlusion", 0.5, 0.6)
    mild_mask, severe_mask = [np.asarray(image)[:, :, 0] == 0 for image in (mild, severe)]
    assert mild.size == severe.size == clean.size
    assert mild_mask.mean() == 0.25 and severe_mask.mean() == 0.5
    assert severe_mask[mild_mask].all()
