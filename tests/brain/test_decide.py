"""Decision stage tests with contract fixtures and explicit missing evidence."""

import json

from canopy.brain import decide, fit, predict
from canopy.common import check_dataset, read_json, read_table, write_table
from tests.fixtures.make_artifacts import make_artifacts, make_config


def fitted_fixture(tmp_path):
    """Prepare the synthetic noise outputs that the audio gate would supply."""
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    windows = read_table(cfg, "audio_windows")
    splits = read_table(cfg, "splits").set_index("obs_id")
    windows["noise_prob"] = windows.obs_id.map(splits.role).map({"noise": 0.9}).fillna(0.1)
    write_table(cfg, "audio_windows", windows)
    fit.run(cfg)
    predict.run(cfg)
    decide.run(cfg)
    return cfg


def test_decisions_and_missing_evidence(tmp_path):
    cfg = fitted_fixture(tmp_path)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    assert {"bioclip", "dinov2", "perch"} <= thresholds.keys()
    assert set(thresholds["perch"]["counts_by_split"]) == {"val", "holdout_val"}
    windows = read_table(cfg, "audio_windows")
    windows.loc[0, "noise_prob"] = None
    write_table(cfg, "audio_windows", windows)
    images = read_table(cfg, "image_dets")
    photo = images.loc[images.det_category.eq("animal")].iloc[0].unit_id
    empty = images.loc[images.det_category.eq("empty")].iloc[0].unit_id
    predictions = read_table(cfg, "predictions")
    write_table(cfg, "predictions", predictions[predictions.unit_id.ne(photo)])
    decide.run(cfg, force=True)
    results = read_table(cfg, "decisions")
    for unit_id, category in ((photo, "AMBIGUOUS"), (empty, "NOISE"),
                              (windows.iloc[0].unit_id, "AMBIGUOUS")):
        row = results.loc[results.unit_id.eq(unit_id)].iloc[0]
        assert row.category == category
        assert row.reason and len(json.loads(row.gate_trace_json)) == 8
    assert check_dataset(cfg.artifacts) == []


def test_insufficient_validation_declines_to_fit(tmp_path):
    cfg = fitted_fixture(tmp_path)
    splits = read_table(cfg, "splits")
    write_table(cfg, "splits", splits[~splits.split.eq("holdout_val")])
    decide.run(cfg, force=True)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    assert "perch" not in thresholds
    audio = read_table(cfg, "decisions").query("unit_type == 'audio'")
    assert set(audio.category) == {"AMBIGUOUS"}
