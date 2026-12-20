"""Mixture construction stays within its requested split and preserves target SNR."""

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from canopy.audio import mixtures
from canopy.common import Config, file_obs_id, write_table
from canopy.common.schemas import arrow_schema


@pytest.mark.parametrize("level", mixtures.SNR_LEVELS)
@pytest.mark.parametrize("noise_length", [320, 2400])
def test_snr_in_saved_waveform(tmp_path, level, noise_length):
    # Orthogonal components let us recover the source gain from the saved waveform.
    source = np.tile([0.9, -0.9, 0.9, -0.9], 400)
    noise = np.tile([0.8, 0.8, -0.8, -0.8], noise_length // 4)
    wave, reported = mixtures._mix(source, noise, level)
    path = tmp_path / "mixed.wav"
    sf.write(path, wave, 16000, subtype="FLOAT")
    saved, _ = sf.read(path)
    fitted_source = source * (np.dot(saved, source) / np.dot(source, source))
    measured = 20 * np.log10(np.linalg.norm(fitted_source) / np.linalg.norm(saved - fitted_source))
    assert measured == pytest.approx(level, abs=0.5)
    assert reported == pytest.approx(measured, abs=1e-4)
    assert np.max(np.abs(saved)) <= 1
    assert len(saved) == len(source)


@pytest.mark.parametrize("requested", ["val", "test"])
def test_clips_and_noise_stay_in_the_requested_split(tmp_path, monkeypatch, requested):
    monkeypatch.chdir(tmp_path)
    root = Path("data/reference")
    root.mkdir(parents=True)
    reference = Config(Path("reference.yaml"), {"root": str(root), "seed": 17, "dataset_id": "ref"})
    observations, assignments = [], []
    allowed_known, allowed_noise = set(), set()
    for split in ("train", "val", "test", "holdout_val", "holdout_test", "excluded"):
        sources = [
            ("known", "dog", "g1", True), ("known", "cow", "g2", True),
            ("noise", "rain", "g3", True), ("noise", "wind", "g4", True),
            ("known", "cat", "g5", False), ("noise", "rain", "g6", False),
        ]
        for index, (role, label, group, readable) in enumerate(sources):
            filename = f"{split}-{index}.wav"
            obs_id = file_obs_id("ref", filename)
            row = dict.fromkeys(arrow_schema("observations").names)
            row.update(obs_id=obs_id, dataset_id="ref", modality="audio", rel_path=filename,
                       readable=readable, label=label, label_source="table", label_conflict=False)
            observations.append(row)
            assignment_role = role
            if split.startswith("holdout"):
                assignment_role = "heldout"
            elif split == "excluded":
                assignment_role = "ignored"
            assignments.append({"obs_id": obs_id, "group_id": f"{split}-{group}",
                                "split": split, "role": assignment_role})
            if split == requested and readable:
                (allowed_known if role == "known" else allowed_noise).add(obs_id)
                samples = np.tile([0.25, -0.1, 0.1, -0.2], 40)
                sf.write(root / filename, samples, 16000, subtype="FLOAT")
    write_table(reference, "observations", observations)
    write_table(reference, "splits", assignments)
    output = mixtures.mixture_config(reference, requested)
    output.root.mkdir(parents=True)
    monkeypatch.setattr(mixtures, "_decode", lambda path, rate: sf.read(path)[0])
    known, noise = mixtures._candidates(reference, requested)
    assert {row["obs_id"] for row in known} == allowed_known
    assert {row["obs_id"] for row in noise} == allowed_noise
    warnings = []
    generated, rows = mixtures._generate(reference, output, requested, known, noise, 16000, warnings.append)
    assert not warnings
    assert len(generated) == len(rows) == 11
    assert {row["split"] for row in rows} == {requested}
    assert {row["source_obs_id"] for row in rows} == allowed_known
    for obs_id in allowed_known:
        series = [row for row in rows if row["kind"] == "noise" and row["source_obs_id"] == obs_id]
        assert {row["snr_db"] for row in series} == set(mixtures.SNR_LEVELS)
        chosen, = {row["other_obs_id"] for row in series}
        assert chosen in allowed_noise
    pair, = [row for row in rows if row["kind"] == "overlap"]
    assert {pair["source_obs_id"], pair["other_obs_id"]} == allowed_known
    assert pair["source_label"] != pair["other_label"]
    assert pair["snr_db"] is None and pair["snr_db_measured"] is None
    repeated = mixtures._generate(reference, output, requested, known, noise, 16000, warnings.append)
    assert repeated == (generated, rows)


def test_overlap_filters_groups_and_respects_cap(monkeypatch):
    known = [
        dict(label="dog", group_id="a", rel_path="dog"),
        dict(label="cat", group_id="a", rel_path="cat-a"),
        dict(label="cat", group_id="b", rel_path="cat-b"),
        dict(label="cat", group_id="c", rel_path="cat-c"),
    ]
    monkeypatch.setattr(mixtures, "OVERLAP_CAP", 1)
    voice = np.array([0.1, 0.3, -0.5], dtype=np.float32)
    pairs = list(mixtures._pairs(known, [], 17, lambda _: voice, lambda _: None))
    (source, other, level, _, measured), = pairs
    assert source["label"] != other["label"]
    assert source["group_id"] != other["group_id"]
    assert level is None and measured is None


def test_bad_clip_warns_and_single_species_still_gets_noise(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    reference = Config(Path("reference.yaml"), {"root": "data/ref", "seed": 1, "dataset_id": "ref"})
    output = mixtures.mixture_config(reference, "val")
    output.root.mkdir(parents=True)
    known = [
        dict(obs_id="bad", label="dog", group_id="a", rel_path="bad.wav"),
        dict(obs_id="good", label="dog", group_id="b", rel_path="good.wav"),
    ]
    noise = [dict(obs_id="noise", label="rain", group_id="c", rel_path="rain.wav")]

    def decode(path, rate):
        if path.name == "bad.wav":
            raise RuntimeError("broken audio")
        return np.array([0.1, 0.3, -0.5], dtype=np.float32)

    monkeypatch.setattr(mixtures, "_decode", decode)
    warnings = []
    observations, rows = mixtures._generate(reference, output, "val", known, noise, 16000, warnings.append)
    assert len(observations) == len(rows) == 5
    assert {row["source_obs_id"] for row in rows} == {"good"}
    assert {row["kind"] for row in rows} == {"noise"}
    assert any("bad.wav: broken audio" in message for message in warnings)
    assert any("Fewer than two known species" in message for message in warnings)
