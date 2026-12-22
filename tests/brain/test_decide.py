"""Decision stage tests with contract fixtures and explicit missing evidence."""

import json

import pyarrow.parquet as pq

from canopy.brain import decide, fit, predict
from canopy.common import check_table, read_json, read_table, table_path, write_table
from tests.fixtures.make_artifacts import make_artifacts, make_config


def fitted_fixture(tmp_path, *, with_noise_gate=True):
    """Prepare the synthetic noise outputs that the audio gate would supply."""
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    windows = read_table(cfg, "audio_windows")
    splits = read_table(cfg, "splits").set_index("obs_id")
    if with_noise_gate:
        windows["noise_prob"] = windows.obs_id.map(splits.role).map({"noise": 0.9}).fillna(0.1)
    write_table(cfg, "audio_windows", windows)
    fit.run(cfg)
    predict.run(cfg)
    decide.run(cfg)
    return cfg


def assert_table_contract(cfg, *names):
    for name in names:
        assert check_table(name, pq.read_table(table_path(cfg, name))) == []


def test_decisions_and_missing_evidence(tmp_path):
    cfg = fitted_fixture(tmp_path)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    assert {"bioclip", "dinov2", "perch"} <= thresholds.keys()
    assert set(thresholds["perch"]["counts_by_split"]) == {"val", "holdout_val"}
    assert thresholds["primary_spaces"]["audio"] == "perch"
    assert thresholds["primary_spaces"]["image"] == min(
        ("bioclip", "dinov2"), key=lambda space: (-thresholds[space]["macro_f1"], space)
    )
    assert thresholds["perch"]["false_acceptance_cap"] == 0.2
    assert thresholds["perch"]["false_acceptance_cap_met"]
    assert not thresholds["perch"]["degraded_val_used"]
    windows = read_table(cfg, "audio_windows")
    windows.loc[0, "noise_prob"] = None
    write_table(cfg, "audio_windows", windows)
    images = read_table(cfg, "image_dets")
    photo = images.loc[images.det_category.eq("animal")].iloc[0].unit_id
    empty = images.loc[images.det_category.eq("empty")].iloc[0].unit_id
    images.loc[images.unit_id.eq(photo), ["bioclip_emb_row", "dino_emb_row"]] = None
    write_table(cfg, "image_dets", images)
    predictions = read_table(cfg, "predictions")
    write_table(cfg, "predictions", predictions[predictions.unit_id.ne(photo)])
    decide.run(cfg, force=True)
    results = read_table(cfg, "decisions")
    photo_row = results.loc[results.unit_id.eq(photo)].iloc[0]
    assert (photo_row.space, photo_row.category) == (thresholds["primary_spaces"]["image"], "AMBIGUOUS")
    assert photo_row.confidence == 0
    empty_row = results.loc[results.unit_id.eq(empty)].iloc[0]
    assert (empty_row.space, empty_row.category) == ("bioclip", "NOISE")
    audio = results.loc[results.unit_id.eq(windows.iloc[0].unit_id)].iloc[0]
    trace = {entry["gate"]: entry for entry in json.loads(audio.gate_trace_json)}
    assert audio.reason and len(trace) == 9
    assert trace["noise_high"]["passed"] is None
    assert trace["biological_evidence"]["passed"] is None
    assert_table_contract(cfg, "decisions")


def test_unfamiliar_support_increases_with_distance_when_noise_is_unmeasured(tmp_path):
    cfg = fitted_fixture(tmp_path, with_noise_gate=False)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    windows = read_table(cfg, "audio_windows").iloc[:2]
    predictions = read_table(cfg, "predictions")
    selected = predictions[predictions.unit_id.isin(windows.unit_id)].copy()
    cutoff = thresholds["perch"]["d_unknown"]
    selected["knn_dist"] = [cutoff + (2 - cutoff) / 4, cutoff + (2 - cutoff) / 2]
    rows = {row["unit_id"]: row for row in decide.decision_rows(cfg, selected.to_dict("records"), thresholds)}
    scores = [rows[uid]["confidence"] for uid in selected.unit_id]
    assert all(rows[uid]["category"] == "UNFAMILIAR" for uid in selected.unit_id)
    assert 0 < scores[0] < scores[1] <= 1


def test_insufficient_validation_declines_to_fit(tmp_path):
    cfg = fitted_fixture(tmp_path)
    splits = read_table(cfg, "splits")
    write_table(cfg, "splits", splits[~splits.split.eq("holdout_val")])
    decide.run(cfg, force=True)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    assert "perch" not in thresholds
    audio = read_table(cfg, "decisions").query("unit_type == 'audio'")
    assert set(audio.category) == {"AMBIGUOUS"}


def test_probability_only_unfamiliar_trace_and_support(tmp_path):
    cfg = fitted_fixture(tmp_path, with_noise_gate=False)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    thresholds["perch"]["p_min"] = .8
    records = read_table(cfg, "predictions").query("space == 'perch'").head(1).to_dict("records")
    records[0].update(probe_top_probs=[.4], knn_dist=None)
    target = records[0]["unit_id"]
    row = next(row for row in decide.decision_rows(cfg, records, thresholds) if row["unit_id"] == target)
    trace = {entry["gate"]: entry["passed"] for entry in json.loads(row["gate_trace_json"])}
    assert row["category"] == "UNFAMILIAR"
    assert row["confidence"] == .5
    assert trace["unfamiliar_probability"] and trace["unfamiliar_distance"] is None
