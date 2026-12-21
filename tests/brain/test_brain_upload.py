"""Brain upload scoring uses fitted gates without mutating reference files."""

from hashlib import sha256

from pandas.testing import assert_frame_equal

from canopy.brain import fuse
import json

import numpy as np

from canopy.brain.infer import decide_upload
from canopy.common import audio_unit_id, check_dataset, file_obs_id, image_unit_id, load_config, read_embeddings, read_table
from canopy.common import read_json, write_embeddings, write_json, write_table
from tests.brain.test_decide import fitted_fixture


def _snapshot(folder):
    return {
        path.relative_to(folder): (path.stat().st_mtime_ns, sha256(path.read_bytes()).hexdigest())
        for path in folder.rglob("*") if path.is_file()
    }


def test_upload_scores_known_and_withheld_vectors_without_reference_writes(tmp_path):
    reference = fitted_fixture(tmp_path, with_noise_gate=False)
    before = _snapshot(reference.artifacts)
    obs = read_table(reference, "observations").set_index("obs_id")
    windows = read_table(reference, "audio_windows").set_index("unit_id")
    decisions = read_table(reference, "decisions").query("space == 'perch'")
    assignments = read_table(reference, "splits")[["obs_id", "split"]]
    decisions = decisions.merge(assignments, on="obs_id")
    vectors = read_embeddings(reference, "perch", normalise=False)
    for split, category in (("val", "KNOWN"), ("holdout_val", "UNFAMILIAR")):
        candidate = decisions[(decisions.split == split) & (decisions.category == category)].iloc[0]
        name = f"upload_{split}"
        path = tmp_path / f"{name}.yaml"
        path.write_text(f"dataset_id: {name}\nroot: data/{name}\n")
        upload = load_config(path, reference.artifacts_root)
        source = obs.loc[candidate.obs_id].to_dict()
        uid = file_obs_id(name, source["rel_path"])
        source.update(obs_id=uid, dataset_id=name, label=None, label_raw=None, label_source="none")
        write_table(upload, "observations", [source])
        window = windows.loc[candidate.unit_id].to_dict()
        row = window["emb_row"]
        window.update(obs_id=uid, unit_id=audio_unit_id(uid, 0), emb_row=0, ssl_emb_row=None)
        write_table(upload, "audio_windows", [window])
        write_embeddings(upload, "perch", np.asarray(vectors[[row]]), "fixture", "0")
        decide_upload(reference, upload)
        assert check_dataset(upload.artifacts) == []
        assert read_table(upload, "decisions").category.tolist() == [category]
        decision = read_table(upload, "decisions").iloc[0]
        trace = {gate["gate"]: gate for gate in json.loads(decision.gate_trace_json)}
        assert trace["noise_high"]["passed"] is None
        assert trace["biological_evidence"]["passed"] is None
        assert read_table(upload, "fused").fused_category.tolist() == [category]
        assert read_table(upload, "fused").branch.tolist() == ["single"]
        neighbours = read_table(upload, "predictions").iloc[0].nearest_ref_unit_ids
        assert len(neighbours) == 3 and set(neighbours) <= set(windows.index)
        assert _snapshot(reference.artifacts) == before


def test_upload_photo_uses_primary_despite_secondary_known(tmp_path):
    reference = fitted_fixture(tmp_path)
    path = reference.artifacts / "models" / "thresholds.json"
    thresholds = read_json(path)
    primary = thresholds["primary_spaces"]["image"]
    secondary = ({"bioclip", "dinov2"} - {primary}).pop()
    thresholds[primary].update(quality_min=0, d_known=0, d_unknown=0)
    thresholds[secondary].update(quality_min=0, p_min=0, margin_min=0, d_known=2)
    write_json(path, thresholds)
    before = _snapshot(reference.artifacts)

    config = tmp_path / "photo.yaml"
    config.write_text("dataset_id: upload_photo\nroot: data/upload_photo\n")
    upload = load_config(config, reference.artifacts_root)
    images = read_table(reference, "image_dets")
    detection = images[images.det_category.eq("animal")].iloc[0].to_dict()
    source = read_table(reference, "observations").set_index("obs_id").loc[detection["obs_id"]].to_dict()
    oid = file_obs_id(upload.dataset_id, source["rel_path"])
    source.update(dataset_id=upload.dataset_id, obs_id=oid, label=None, label_raw=None, label_source="none")
    write_table(upload, "observations", [source])
    for space, column in (("bioclip", "bioclip_emb_row"), ("dinov2", "dino_emb_row")):
        vector = read_embeddings(reference, space, normalise=False)[[int(detection[column])]]
        write_embeddings(upload, space, vector, "fixture", "0")
        detection[column] = 0
    detection.update(obs_id=oid, unit_id=image_unit_id(oid, 0), crop_path=None)
    write_table(upload, "image_dets", [detection])
    decide_upload(reference, upload)
    decisions = read_table(upload, "decisions").set_index("space")
    assert decisions.loc[primary, "category"] == "UNFAMILIAR"
    assert decisions.loc[primary, "confidence"] > 0
    assert decisions.loc[secondary, "category"] == "KNOWN"
    assert read_table(upload, "fused").fused_category.tolist() == ["UNFAMILIAR"]
    assert check_dataset(upload.artifacts) == []
    assert _snapshot(reference.artifacts) == before

    uploaded = read_table(upload, "fused")
    write_json(upload.artifacts / "models" / "thresholds.json", thresholds)
    fuse.run(upload)
    assert_frame_equal(uploaded, read_table(upload, "fused"))
