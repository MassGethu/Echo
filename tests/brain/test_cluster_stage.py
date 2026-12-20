"""BRN-04 case grouping and leakage boundaries on synthetic artifacts."""

import json

import numpy as np

from canopy.brain import cluster
from canopy.common import check_dataset, read_json, read_table, write_embeddings, write_json, write_table
from tests.fixtures.make_artifacts import make_artifacts, make_config


def _fixture(tmp_path):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    audio = read_table(cfg, "audio_windows").iloc[:24].copy()
    images = read_table(cfg, "image_dets").query("det_category == 'animal'").iloc[:12].copy()
    obs = read_table(cfg, "observations")
    single_source = audio.obs_id.iloc[12:].unique()
    obs.loc[obs.obs_id.isin(single_source), "session_id"] = "single-source"
    write_table(cfg, "observations", obs)
    audio["emb_row"] = np.arange(len(audio))
    audio["ssl_emb_row"] = None
    images["bioclip_emb_row"] = np.arange(len(images))
    images["dino_emb_row"] = np.arange(len(images))
    write_table(cfg, "audio_windows", audio)
    write_table(cfg, "image_dets", images)
    rng = np.random.default_rng(7)
    for space, n, dim in (("perch", 24, 4), ("bioclip", 12, 6), ("dinov2", 12, 8)):
        vectors = rng.normal(0, 0.01, (n, dim))
        vectors[:n // 2, 0] += 1
        vectors[n // 2:, 1] += 1
        write_embeddings(cfg, space, vectors, "fixture", "0")
    rows = []
    for frame, kind, space in ((audio, "audio", "perch"), (images, "image", "bioclip"), (images, "image", "dinov2")):
        for uid, obs_id in zip(frame.unit_id, frame.obs_id):
            category = "KNOWN" if space == "bioclip" and uid == images.iloc[0].unit_id else "UNFAMILIAR"
            rows.append(dict(unit_id=uid, obs_id=obs_id, unit_type=kind, space=space, category=category,
                             species=["fixture"] if category == "KNOWN" else [], confidence=0.2,
                             fallback_rank=None, fallback_name=None, fallback_score=None, gate_trace_json="[]",
                             score_breakdown_json=json.dumps(dict(distance=0.8, noise=0.2, quality=0.9)),
                             eco_plausibility=None, eco_flag="no_data", reason="fixture"))
    rows = [row for row in rows if not (row["space"] == "bioclip" and row["unit_id"] == images.iloc[1].unit_id)]
    write_table(cfg, "decisions", rows)
    thresholds = {name: dict(quality_min=0.1, noise_hi=0.9, noise_lo=0.2, p_min=0.8, margin_min=0.2,
                             d_known=0.4, d_unknown=0.6) for name in ("perch", "bioclip", "dinov2")}
    thresholds["primary_spaces"] = {"audio": "perch", "image": "bioclip"}
    write_json(cfg.artifacts / "models" / "thresholds.json", thresholds)
    return cfg, images.unit_id.tolist()


def test_clusters_use_primary_and_fallback_and_separate_incompatible_spaces(tmp_path):
    cfg, images = _fixture(tmp_path)
    cluster.run(cfg)
    output = read_table(cfg, "clusters").set_index("unit_id")
    assert images[0] not in output.index
    assert output.loc[images[1], "space"] == "dinov2"
    assert set(output.space) == {"perch", "bioclip", "dinov2"}
    audio = [case for case in read_json(cfg.artifacts / "cases.json") if case["space"] == "perch"]
    assert {case["status"] for case in audio} == {"pattern", "likely_artefact"}
    assert all(case["n_observations"] == case["size"] // 2 for case in audio)
    artefact = next(case for case in audio if case["status"] == "likely_artefact")
    assert artefact["n_sources"] == 1 and "one source" in artefact["next_step"]
    assert set(artefact["priority_breakdown"]) == set(cfg["priority_weights"])
    assert artefact["priority_breakdown"]["eco_unexpected"] is None
    assert np.isclose(artefact["priority"], sum(v for v in artefact["priority_contributions"].values() if v is not None))
    assert check_dataset(cfg.artifacts) == []


def test_cluster_projects_labels_only_for_holdout_val(tmp_path, monkeypatch):
    cfg, _ = _fixture(tmp_path)
    original = cluster.pq.read_table
    audio = read_table(cfg, "audio_windows")
    splits = read_table(cfg, "splits")
    groups = sorted(set(splits.loc[splits.obs_id.isin(audio.obs_id), "group_id"]))[:2]
    in_group = splits.group_id.isin(groups)
    ids = sorted(set(splits.loc[in_group, "obs_id"]) & set(audio.obs_id))
    splits.loc[in_group, ["split", "role"]] = ["holdout_val", "heldout"]
    write_table(cfg, "splits", splits)
    projected = []

    def checked(path, *args, **kwargs):
        if path.name == "splits.parquet":
            assert ("split", "=", "holdout_val") in kwargs["filters"]
        if path.name == "observations.parquet" and "label" in kwargs["columns"]:
            assert set(kwargs["filters"][0][2]) == set(ids)
            projected.extend(kwargs["filters"][0][2])
        return original(path, *args, **kwargs)

    monkeypatch.setattr(cluster.pq, "read_table", checked)
    cluster.run(cfg)
    assert sorted(projected) == ids


def test_zero_unfamiliar_outputs_empty_contract_artifacts(tmp_path):
    cfg, _ = _fixture(tmp_path)
    rows = read_table(cfg, "decisions").assign(category="AMBIGUOUS")
    write_table(cfg, "decisions", rows)
    cluster.run(cfg)
    assert read_table(cfg, "clusters").empty
    assert read_json(cfg.artifacts / "cases.json") == []
    assert check_dataset(cfg.artifacts) == []
