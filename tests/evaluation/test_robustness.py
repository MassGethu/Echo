"""Contract §7.13 read-only scoring and dependence-aware bootstrap checks."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from canopy.common import audio_unit_id, file_obs_id, read_embeddings, read_json, read_table, write_embeddings, write_table
from canopy.evaluation import stage
from canopy.evaluation.robustness import evaluate_mixtures, pair_components
from tests.brain.test_brain_upload import _snapshot
from tests.brain.test_decide import fitted_fixture


def _mix_fixture(reference):
    mix = replace(reference, data={**reference.data, "dataset_id": f"{reference.dataset_id}_mix_test"})
    decisions = read_table(reference, "decisions")
    split = read_table(reference, "splits")
    observations = read_table(reference, "observations").set_index("obs_id")
    windows = read_table(reference, "audio_windows").set_index("unit_id")
    embeddings = read_embeddings(reference, "perch", normalise=False)
    known = decisions.merge(split[["obs_id", "split", "role"]], on="obs_id").query(
        "space == 'perch' and split == 'test' and role == 'known' and category == 'KNOWN'"
    )
    chosen = {}
    for row in known.itertuples():
        label = observations.loc[row.obs_id, "label"]
        if label in row.species:
            chosen.setdefault(label, row)
    one, two, three = list(chosen.values())[:3]
    noise = split.query("split == 'test' and role == 'noise'").iloc[0].obs_id
    mix_obs, mix_windows, mix_vectors, manifest = [], [], [], []

    def add(kind, source, other_obs_id, members, snr=None, score=0.1):
        rel_path = f"mix-{len(manifest)}.wav"
        oid = file_obs_id(mix.dataset_id, rel_path)
        obs = observations.loc[source.obs_id].to_dict()
        obs.update(obs_id=oid, dataset_id=mix.dataset_id, rel_path=rel_path, label=None,
                   label_raw=None, label_source="none")
        mix_obs.append(obs)
        for index, member in enumerate(members):
            window = windows.loc[member.unit_id].to_dict()
            mix_vectors.append(embeddings[window["emb_row"]])
            window.update(obs_id=oid, unit_id=audio_unit_id(oid, index), emb_row=len(mix_vectors) - 1,
                          noise_prob=score)
            mix_windows.append(window)
        manifest.append(dict(obs_id=oid, kind=kind, snr_db=snr, snr_db_measured=snr,
                             source_obs_id=source.obs_id, source_label=observations.loc[source.obs_id, "label"],
                             other_obs_id=other_obs_id, other_label=observations.loc[other_obs_id, "label"],
                             split="test", seed=reference["seed"]))

    for snr, score in ((0.0, 0.96), (10.0, 0.1)):
        for source in (one, two):
            add("noise", source, noise, [source], snr, score)
    add("overlap", one, two.obs_id, [one, two])
    add("overlap", two, three.obs_id, [two, three])
    write_table(mix, "observations", mix_obs)
    write_table(mix, "audio_windows", mix_windows)
    write_embeddings(mix, "perch", np.asarray(mix_vectors), "fixture", "0")
    pq.write_table(pa.Table.from_pylist(manifest), mix.artifacts / "mixtures.parquet")
    return mix


def test_test_mix_is_read_only_and_intervals_follow_recording_dependencies(tmp_path: Path):
    reference = fitted_fixture(tmp_path)
    mix = _mix_fixture(reference)
    before_ref, before_mix = _snapshot(reference.artifacts), _snapshot(mix.artifacts)
    split = read_table(reference, "splits")
    assignments = split.set_index("obs_id").to_dict("index")
    thresholds = read_json(reference.artifacts / "models" / "thresholds.json")
    noise, overlap = evaluate_mixtures(reference, assignments, thresholds, pytest_warning)
    assert _snapshot(reference.artifacts) == before_ref
    assert _snapshot(mix.artifacts) == before_mix
    assert noise["by_snr"]["0"]["metrics"] == {"accuracy": 0, "safe_outcome_rate": 0, "wrong_species_rate": 0}
    assert noise["by_snr"]["0"]["baseline"]["metrics"]["accuracy"] == 1
    assert noise["by_snr"]["10"]["n_groups"] == 2
    assert overlap["metrics"]["recall_both_species"] == 1
    assert overlap["baseline"]["metrics"]["recall_both_species"] == 0
    assert overlap["n_groups"] == 1 and overlap["intervals"]["recall_both_species"]["low"] is None
    stage.run(reference)
    path = reference.artifacts / "eval.json"
    first = path.read_bytes()
    stage.run(reference)
    assert path.read_bytes() == first and _snapshot(mix.artifacts) == before_mix
    report = read_json(path)["experiments"]
    assert report["E3_four_category"]["degraded_inputs_included"] == ["audio_noise"]
    assert set(report["E3_four_category"]["degraded_audio"]["by_snr"]) == {"0", "10"}


def pytest_warning(message):
    raise AssertionError(message)


def test_overlap_components_join_transitive_shared_recordings():
    labels = pair_components([("a", "b"), ("c", "d"), ("b", "c"), ("x", "y")])
    assert len(set(labels[:3])) == 1 and labels[3] != labels[0]
