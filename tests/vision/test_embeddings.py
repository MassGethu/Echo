"""VIS-03 fixture checks with deterministic encoders and no checkpoints."""

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from canopy.common import check_dataset, file_obs_id, image_unit_id, load_config, read_json, read_table, write_table
from canopy.common.schemas import TABLES
from canopy.vision import embeddings


@pytest.fixture
def artifacts(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "taxonomy.csv").write_text(
        "common,species,genus,family,order\n"
        "bobcat,Lynx rufus,Lynx,Felidae,Carnivora\n"
        "coyote,Canis latrans,Canis,Canidae,Carnivora\n"
        "raccoon,Procyon lotor,Procyon,Procyonidae,Carnivora\n"
        "fox,Vulpes vulpes,Vulpes,Canidae,Carnivora\n"
    )
    config = tmp_path / "config.yaml"
    config.write_text(f"""dataset_id: vis03_fixture
root: {raw}
device: cpu
taxonomy:
  path: taxonomy.csv
  columns: {{common: common, species: species, genus: genus, family: family, order: order}}
""")
    cfg = load_config(config, tmp_path / "artifacts")
    crop_dir = cfg.artifacts / "crops"
    crop_dir.mkdir(parents=True)
    observations, splits, detections = [], [], []
    for index, (label, split, role, category) in enumerate([
        ("bobcat", "train", "known", "animal"), ("Canis latrans", "train", "known", "animal"),
        ("raccoon", "holdout_val", "heldout", "animal"), ("fox", "test", "known", "animal"),
        ("rabbit", "train", "known", "person"), ("empty", "val", "noise", "empty"),
        (None, "unlabelled", "unlabelled", "animal"),
    ]):
        path = f"{index}.jpg"
        obs_id = file_obs_id(cfg.dataset_id, path)
        obs = dict.fromkeys(TABLES["observations"])
        obs.update(obs_id=obs_id, dataset_id=cfg.dataset_id, modality="image", rel_path=path,
                   readable=True, label=label, label_source="table" if label else "none", label_conflict=False)
        observations.append(obs)
        splits.append(dict(obs_id=obs_id, group_id=path, split=split, role=role))
        empty = category == "empty"
        unit_id = image_unit_id(obs_id, -1 if empty else 0)
        crop = crop_dir / f"{unit_id}.jpg"
        if index == 6:
            crop.write_bytes(b"broken fixture")
        elif not empty:
            Image.new("RGB", (16, 6), "white").save(crop)
        det = dict.fromkeys(TABLES["image_dets"])
        det.update(unit_id=unit_id, obs_id=obs_id, det_idx=-1 if empty else 0,
                   det_category=category, blur_var=5.0, brightness=0.5, contrast=0.1,
                   quality=0.8, pt_top_labels=[], pt_top_scores=[], taxo_json="{}")
        if not empty:
            det.update(crop_path=str(crop), bbox_x=0.0, bbox_y=0.0, bbox_w=1.0, bbox_h=1.0,
                       bbox_area_frac=1.0, det_conf=0.8)
        detections.append(det)
    for name, rows in zip(("observations", "splits", "image_dets"), (observations, splits, detections)):
        write_table(cfg, name, rows)
    return cfg, detections


def test_embeddings_and_known_taxonomy_come_from_separate_batched_inputs(artifacts, monkeypatch):
    cfg, source = artifacts
    batches, prompts, loads = [], [], []

    def image(crops):
        batches.append(len(crops))
        for crop in crops:
            assert crop.size == (16, 16)
            assert crop.getpixel((0, 0)) == (0, 0, 0)
            assert crop.getpixel((0, 5)) == (255, 255, 255)
            assert crop.getpixel((15, 10)) == (255, 255, 255)
        return np.tile([3, 4], (len(crops), 1)), np.tile([2, 3, 4], (len(crops), 1))

    def text(values):
        prompts.extend(values)
        return np.tile([0, 1], (len(values), 1))

    def load(_cfg):
        loads.append(True)
        return embeddings.Encoders(image, text, {"bioclip": ("clip-fixture", "r1"),
                                                  "dinov2": ("dino-fixture", "r2")}, (2, 3), 1.0)

    monkeypatch.setattr(embeddings, "load_encoders", load)
    output = embeddings.run_stage(cfg, batch_size=2)
    table = read_table(cfg, "image_dets")
    assert batches == [2, 2, 1]
    assert len(loads) == 1
    assert set(prompts) == {
        "a photo of Lynx rufus", "a photo of Canis latrans",
        "a photo of Lynx", "a photo of Canis", "a photo of Felidae",
        "a photo of Canidae", "a photo of Carnivora",
    }
    assert set(table.iloc[2].pt_top_labels) == {"Lynx rufus", "Canis latrans"}
    assert sum(table.iloc[0].pt_top_scores) == pytest.approx(1.0)
    assert set(json.loads(table.iloc[0].taxo_json)) == {"genus", "family", "order"}
    assert table.iloc[4].pt_top_labels.tolist() == []
    assert table.iloc[5].taxo_json == "{}"
    assert table.iloc[:5]["bioclip_emb_row"].tolist() == list(range(5))
    assert table.iloc[5:]["dino_emb_row"].isna().all()
    clip_path = cfg.artifacts / "embeddings/bioclip.npy"
    clip = np.load(clip_path)
    assert clip.shape == (5, 2) and clip.dtype == np.float32
    assert clip[0].tolist() == [3, 4]
    sidecar = read_json(cfg.artifacts / "embeddings/dinov2.json")
    assert (sidecar["dim"], sidecar["n"], sidecar["normalised"], sidecar["model_version"]) == (3, 5, False, "r2")
    assert not check_dataset(cfg.artifacts)
    assert any("unreadable crop" in warning for warning in
               read_json(cfg.artifacts / "logs/vision_embeddings.json")["warnings"])

    stamps = output.stat().st_mtime_ns, clip_path.stat().st_mtime_ns
    embeddings.run_stage(cfg, batch_size=2)
    assert stamps == (output.stat().st_mtime_ns, clip_path.stat().st_mtime_ns)
    assert len(loads) == 1

    Image.new("RGB", (16, 6), "white").save(Path(source[6]["crop_path"]))
    embeddings.run_stage(cfg, batch_size=2)
    assert batches == [2, 2, 1, 1]
    assert len(read_table(cfg, "image_dets")["bioclip_emb_row"].dropna()) == 6
    assert not check_dataset(cfg.artifacts)


def test_upload_with_reference_and_without_splits_reuses_models(artifacts, monkeypatch, tmp_path):
    from canopy.pipeline import worker
    from canopy.vision import stage

    reference, source = artifacts
    loads, batches, prompts = [], [], []

    def image(crops):
        batches.append(len(crops))
        return np.ones((len(crops), 2)), np.ones((len(crops), 3))

    def text(values):
        prompts.extend(values)
        return np.ones((len(values), 2))

    def load(cfg):
        loads.append(cfg.dataset_id)
        return embeddings.Encoders(image, text, {"bioclip": ("clip", "r1"),
                                                 "dinov2": ("dino", "r1")}, (2, 3), 1.0)

    def upload(name):
        path = tmp_path / f"{name}.yaml"
        path.write_text(f"dataset_id: {name}\nroot: {tmp_path}\ndevice: cpu\n")
        cfg = load_config(path, tmp_path / "uploads")
        write_table(cfg, "image_dets", source[:1])
        return cfg

    monkeypatch.setattr(stage, "_load_detector", lambda *_: object())
    monkeypatch.setattr(stage, "run_stage", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(embeddings, "load_encoders", load)
    warm, measure = worker.vision()
    warm(reference)
    first, second = upload("first"), upload("second")
    measure(reference, first)
    measure(reference, second)
    assert loads == [reference.dataset_id]
    assert not (first.artifacts / "splits.parquet").exists()
    assert np.load(second.artifacts / "embeddings/bioclip.npy").shape == (1, 2)
    assert set(read_table(first, "image_dets").iloc[0].pt_top_labels) == {"Lynx rufus", "Canis latrans"}
    assert "a photo of Procyon lotor" not in prompts

    unscored = upload("unscored")
    embeddings.run_stage(unscored, encoders=load(reference))
    row = read_table(unscored, "image_dets").iloc[0]
    assert row.bioclip_emb_row == 0 and row.dino_emb_row == 0
    assert row.pt_top_labels.tolist() == [] and row.taxo_json == "{}"
    assert batches == [1, 1, 1]


def test_dinov2_preprocess_keeps_both_edges_of_square():
    from transformers import BitImageProcessor
    from canopy.vision.benchmark import dino_inputs

    processor = BitImageProcessor(
        size={"shortest_edge": 12}, crop_size={"height": 8, "width": 8},
        do_rescale=False, do_normalize=False, resample=Image.Resampling.NEAREST,
    )
    square = Image.new("RGB", (8, 8), "green")
    square.paste((255, 0, 0), (0, 0, 1, 8))
    square.paste((0, 0, 255), (7, 0, 8, 8))
    default = processor(images=[square], return_tensors="pt").pixel_values
    full = dino_inputs(processor, [square]).pixel_values
    assert tuple(full.shape) == (1, 3, 8, 8)
    assert not default[0, 0, :, 0].any() and not default[0, 2, :, -1].any()
    assert (full[0, 0, :, 0] == 255).all() and (full[0, 2, :, -1] == 255).all()
