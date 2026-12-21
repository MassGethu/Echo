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


def test_overlap_balances_clip_coverage_before_species_pairs():
    from collections import Counter
    from itertools import combinations

    labels = ["cat", "cow", "dog", "sheep"]
    known = [
        dict(label=label, group_id=f"group-{label}-{index}", rel_path=f"{label}-{index}")
        for label in labels for index in range(10)
    ]
    voice = np.array([0.1, 0.3, -0.5], dtype=np.float32)

    def select(seed):
        return [
            (left["rel_path"], right["rel_path"], tuple(sorted((left["label"], right["label"]))))
            for left, right, *_ in mixtures._pairs(known, [], seed, lambda _: voice, lambda _: None)
        ]

    pairs = select(17)
    assert len(pairs) == mixtures.OVERLAP_CAP
    assert len({frozenset((left, right)) for left, right, _ in pairs}) == len(pairs)
    clip_use = Counter(clip for left, right, _ in pairs for clip in (left, right))
    assert len(clip_use) == len(known)
    assert max(clip_use.values()) - min(clip_use.values()) <= 2
    first_use = Counter(left for left, _, _ in pairs)
    assert len(first_use) == len(known)
    assert max(first_use.values()) <= 4
    species_use = Counter(species for _, _, species in pairs)
    assert set(species_use) == set(combinations(labels, 2))
    assert max(species_use.values()) - min(species_use.values()) <= 2
    assert pairs == select(17)
    assert pairs != select(18)


def test_overlap_cap_two_when_split_permits():
    from collections import Counter

    known = [
        dict(label=f"species-{i % 4}", group_id=f"group-{i}", rel_path=str(i))
        for i in range(100)
    ]
    voice = np.array([0.1, 0.3, -0.5], dtype=np.float32)
    pairs = list(mixtures._pairs(known, [], 17, lambda _: voice, lambda _: None))
    assert len(pairs) == 100
    assert max(Counter(row["rel_path"] for left, right, *_ in pairs for row in (left, right)).values()) == 2
