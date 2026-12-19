"""Brain upload scoring uses fitted gates without mutating reference files."""

from hashlib import sha256

import numpy as np

from canopy.brain.infer import decide_upload
from canopy.common import audio_unit_id, check_dataset, file_obs_id, load_config, read_embeddings, read_table
from canopy.common import write_embeddings, write_table
from tests.brain.test_decide import fitted_fixture


def _snapshot(folder):
    return {
        path.relative_to(folder): (path.stat().st_mtime_ns, sha256(path.read_bytes()).hexdigest())
        for path in folder.rglob("*") if path.is_file()
    }


def test_upload_scores_known_and_withheld_vectors_without_reference_writes(tmp_path):
    reference = fitted_fixture(tmp_path)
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
        assert read_table(upload, "fused").fused_category.tolist() == [category]
        assert read_table(upload, "fused").branch.tolist() == ["single"]
        neighbours = read_table(upload, "predictions").iloc[0].nearest_ref_unit_ids
        assert len(neighbours) == 3 and set(neighbours) <= set(windows.index)
        assert _snapshot(reference.artifacts) == before
