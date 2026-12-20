"""User-confirmed classes affect upload verdicts without replacing base probes."""

import pytest

from canopy.brain.fewshot import learn_class, unlearn_class
from canopy.brain.infer import decide_upload
from canopy.common import audio_unit_id, check_dataset, file_obs_id, load_config, read_embeddings, read_table
from canopy.common import write_embeddings, write_table
from tests.brain.test_brain_upload import _snapshot
from tests.brain.test_decide import fitted_fixture


def test_learned_class_changes_a_matching_upload_then_unlearn_restores_verdict(tmp_path):
    reference = fitted_fixture(tmp_path)
    decisions = read_table(reference, "decisions")
    splits = read_table(reference, "splits")[["obs_id", "split"]]
    decision = decisions.merge(splits, on="obs_id").query(
        "space == 'perch' and category == 'UNFAMILIAR' and split == 'holdout_val'"
    ).iloc[0]
    cfg_path = tmp_path / "learned-upload.yaml"
    cfg_path.write_text("dataset_id: learned_upload\nroot: data/learned_upload\n")
    upload = load_config(cfg_path, reference.artifacts_root)
    obs = read_table(reference, "observations").set_index("obs_id").loc[decision.obs_id].to_dict()
    oid = file_obs_id(upload.dataset_id, obs["rel_path"])
    obs.update(obs_id=oid, dataset_id=upload.dataset_id, label=None, label_raw=None, label_source="none")
    write_table(upload, "observations", [obs])
    window = read_table(reference, "audio_windows").set_index("unit_id").loc[decision.unit_id].to_dict()
    vectors = read_embeddings(reference, "perch", normalise=False)
    write_embeddings(upload, "perch", vectors[[window["emb_row"]]], "fixture", "0")
    window.update(obs_id=oid, unit_id=audio_unit_id(oid, 0), emb_row=0)
    write_table(upload, "audio_windows", [window])

    decide_upload(reference, upload)
    assert read_table(upload, "fused").fused_category.tolist() == ["UNFAMILIAR"]
    original = _snapshot(reference.artifacts)
    entry = learn_class(reference, "Confirmed species", "perch-001", [decision.unit_id], "perch")
    assert entry["support_unit_ids"] == [decision.unit_id] and entry["prototype_row"] == 0
    with pytest.raises(ValueError, match="already exists"):
        learn_class(reference, "confirmed species", "perch-001", [decision.unit_id], "perch")
    with_learned = _snapshot(reference.artifacts)
    assert all(with_learned[path] == content for path, content in original.items())
    decide_upload(reference, upload)
    assert read_table(upload, "fused").iloc[0].fused_species.tolist() == ["Confirmed species"]
    assert _snapshot(reference.artifacts) == with_learned
    assert unlearn_class(reference, "confirmed species", "perch")
    assert not unlearn_class(reference, "confirmed species", "perch")
    decide_upload(reference, upload)
    assert read_table(upload, "fused").fused_category.tolist() == ["UNFAMILIAR"]
    assert check_dataset(upload.artifacts) == []
