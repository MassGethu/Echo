"""Contract and file-level checks for VIS-02 without model weights."""

from pathlib import Path

import pytest
from PIL import Image

from canopy.common import (
    check_dataset, file_obs_id, load_config, read_json, read_table, write_table,
)
from canopy.common.schemas import TABLES
from canopy.vision import stage
from canopy.vision.stage import Detection, run_stage


@pytest.fixture
def sample(tmp_path):
    raw = tmp_path / "images"
    raw.mkdir()
    config = tmp_path / "config.yaml"
    config.write_text(
        f"dataset_id: vision_fixture\nroot: {raw}\ndevice: cpu\nvision:\n  crop_padding: 0\n",
        encoding="utf-8",
    )
    cfg = load_config(config, tmp_path / "artifacts")
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (60, 30), "red").save(raw / "two.jpg", exif=exif)
    Image.new("RGB", (30, 60), "blue").save(raw / "empty.jpg")
    (raw / "broken.jpg").write_bytes(b"corrupt image fixture")
    ids = {name: file_obs_id(cfg.dataset_id, name) for name in ("two.jpg", "empty.jpg", "broken.jpg")}
    rows = []
    for name, obs_id in ids.items():
        row = dict.fromkeys(TABLES["observations"])
        row.update(obs_id=obs_id, dataset_id=cfg.dataset_id, modality="image", rel_path=name,
                   readable=True, label_source="none", label_conflict=False)
        rows.append(row)
    write_table(cfg, "observations", rows)
    write_table(cfg, "splits", [
        {"obs_id": ids["two.jpg"], "group_id": "group-1", "split": "test", "role": "known"},
        {"obs_id": ids["empty.jpg"], "group_id": "group-2", "split": "val", "role": "noise"},
        {"obs_id": ids["broken.jpg"], "group_id": "group-3", "split": "excluded", "role": "ignored"},
    ])
    return cfg, ids


def test_batches_oriented_images_and_writes_contract_rows(sample, monkeypatch):
    cfg, ids = sample
    calls = []

    def detect(images):
        calls.append([image.size for image in images])
        assert images[0].getpixel((0, 0))[0] > images[0].getpixel((0, 0))[2]
        return [
            [Detection("animal", 0.9, (-2, 0, 10, 10)),
             Detection("animal", 0.8, (20, 45, 35, 62))],
            [],
        ]

    monkeypatch.setattr(stage, "_load_detector", lambda *_: detect)
    output = run_stage(cfg, batch_size=2, offline=True)
    rows = read_table(cfg, "image_dets")
    assert calls == [[(30, 60), (30, 60)]]
    assert rows["unit_id"].tolist() == [
        f'{ids["two.jpg"]}_i00', f'{ids["two.jpg"]}_i01', f'{ids["empty.jpg"]}_i-1',
    ]
    assert rows.iloc[1]["bbox_y"] == pytest.approx(0.75)
    assert rows.iloc[1]["bbox_area_frac"] == pytest.approx(150 / 1800)
    with Image.open(rows.iloc[1]["crop_path"]) as crop:
        assert crop.size == (10, 15)
    empty = rows.iloc[2]
    assert empty["det_category"] == "empty"
    assert empty[["det_conf", "bbox_x", "bbox_y", "bbox_w", "bbox_h", "crop_path",
                  "bbox_area_frac", "bioclip_emb_row", "dino_emb_row"]].isna().all()
    assert empty["pt_top_labels"].tolist() == []
    assert empty["pt_top_scores"].tolist() == []
    assert empty["taxo_json"] == "{}"
    assert not check_dataset(cfg.artifacts)
    log = read_json(cfg.artifacts / "logs/vision.json")
    assert log["n_in"] == 3 and log["n_out"] == 3
    assert any(ids["broken.jpg"] in warning for warning in log["warnings"])

    stamp = output.stat().st_mtime_ns
    run_stage(cfg, batch_size=2, offline=True)
    assert output.stat().st_mtime_ns == stamp
    assert len(calls) == 1

    Path(rows.iloc[0]["crop_path"]).unlink()
    run_stage(cfg, batch_size=2, offline=True)
    assert len(calls) == 2
    assert Path(rows.iloc[0]["crop_path"]).is_file()


def test_full_run_replaces_limited_result_and_retries_failed_batch(sample, monkeypatch):
    cfg, _ = sample
    sizes = []

    def detect(images):
        sizes.append(len(images))
        if len(images) > 1:
            raise RuntimeError("intentional batch failure")
        return [[]]

    monkeypatch.setattr(stage, "_load_detector", lambda *_: detect)
    run_stage(cfg, limit=1)
    assert len(read_table(cfg, "image_dets")) == 1
    run_stage(cfg)
    assert sizes == [1, 2, 1, 1]
    assert len(read_table(cfg, "image_dets")) == 2
    assert any("retrying individually" in warning
               for warning in read_json(cfg.artifacts / "logs/vision.json")["warnings"])


def test_all_failed_inference_keeps_existing_output(sample, monkeypatch):
    cfg, _ = sample
    monkeypatch.setattr(stage, "_load_detector", lambda *_: lambda images: [[] for _ in images])
    output = run_stage(cfg)
    old = output.read_bytes()

    def fail(_images):
        raise RuntimeError("intentional detector failure")

    monkeypatch.setattr(stage, "_load_detector", lambda *_: fail)
    with pytest.raises(RuntimeError, match="No image could be processed"):
        run_stage(cfg, force=True)
    assert output.read_bytes() == old


def test_rtdetr_adapter_batches_with_width_height_and_configured_cutoff(sample, monkeypatch):
    import torch

    cfg, _ = sample
    cutoff = cfg["vision"]["det_threshold"]

    class Backend:
        CLASS_NAMES = {1: "person", 2: "vehicle"}

        def transform(self, image):
            return torch.zeros(3, 4, 4)

        def model(self, batch, sizes):
            assert tuple(batch.shape) == (2, 3, 4, 4)
            assert sizes.tolist() == [[30, 60], [60, 30]]
            assert torch.is_inference_mode_enabled()
            return (
                torch.tensor([[2, 1], [1, 2]]),
                torch.tensor([[[1, 2, 3, 4], [0, 0, 10, 10]],
                              [[0, 0, 10, 10], [11, 12, 20, 23]]]),
                torch.tensor([[0.8, cutoff], [0.1, 0.7]]),
            )

    def load(version, device, *, offline):
        assert version == cfg["vision"]["detector"]
        assert device == "cpu" and offline
        return Backend()

    monkeypatch.setattr(stage, "load_megadetector", load)
    result = stage._load_detector(cfg, True)([
        Image.new("RGB", (30, 60)), Image.new("RGB", (60, 30)),
    ])
    assert [[d.category for d in rows] for rows in result] == [["vehicle"], ["vehicle"]]
    assert result[1][0].xyxy == (11, 12, 20, 23)


@pytest.mark.parametrize("non_animal", ["person", "vehicle"])
@pytest.mark.parametrize("reverse", [False, True])
def test_suppression_prefers_animal_over_stronger_overlap(tmp_path, non_animal, reverse):
    image = Image.new("RGB", (40, 20))
    detections = [Detection(non_animal, 0.9, (0, 0, 10, 10)),
                  Detection("animal", 0.5, (0, 0, 10, 10))]
    if reverse:
        detections.reverse()
    rows = stage._rows("0000000000000000", image, detections, 0, tmp_path, tmp_path)
    assert [(row["det_category"], row["det_conf"]) for row in rows] == [("animal", 0.5)]


def test_suppression_keeps_strongest_same_category_and_separate_boxes(tmp_path):
    image = Image.new("RGB", (40, 20))
    rows = stage._rows(
        "0000000000000000", image,
        [Detection("animal", 0.5, (0, 0, 10, 10)),
         Detection("animal", 0.9, (0, 0, 10, 10)),
         Detection("vehicle", 0.6, (0, 0, 7, 10)),
         Detection("person", 0.8, (20, 0, 30, 10))],
        0, tmp_path, tmp_path,
    )
    assert [row["det_category"] for row in rows] == ["animal", "person", "vehicle"]
    assert [row["det_conf"] for row in rows] == [0.9, 0.8, 0.6]


@pytest.mark.parametrize(("extra_animals", "expected"), [
    ([], [("animal", 0.4), ("vehicle", 0.98), ("person", 0.97)]),
    ([Detection("animal", 0.3, (20, 0, 30, 10)),
      Detection("animal", 0.6, (30, 0, 40, 10)),
      Detection("animal", 0.5, (40, 0, 50, 10))],
     [("animal", 0.6), ("animal", 0.5), ("animal", 0.4)]),
])
def test_box_cap_applies_after_suppression_with_animals_first(tmp_path, extra_animals, expected):
    image = Image.new("RGB", (80, 20))
    rows = stage._rows(
        "0000000000000000", image,
        [Detection("person", 0.99, (0, 0, 10, 10)),
         Detection("person", 0.97, (60, 0, 70, 10)),
         Detection("animal", 0.4, (0, 0, 10, 10)),
         Detection("animal", 0.35, (0, 0, 10, 10)),
         Detection("vehicle", 0.98, (50, 0, 60, 10)),
         Detection("vehicle", 0.96, (70, 0, 80, 10)),
         *extra_animals],
        0, tmp_path, tmp_path,
    )
    assert [(row["det_category"], row["det_conf"]) for row in rows] == expected
