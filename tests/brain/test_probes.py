"""BRN-02 fixture tests for fit isolation, calibration and all-split prediction."""

import joblib
import numpy as np
import pandas as pd
from scipy.special import softmax

from canopy.brain import fit, predict
from canopy.common import check_dataset, read_embeddings, read_json, read_table, write_embeddings, write_table
from tests.fixtures.make_artifacts import make_artifacts, make_config


def test_fit_and_predict_arbitrary_audio_space(tmp_path):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    vectors = read_embeddings(cfg, "perch", normalise=False)
    write_embeddings(cfg, "custom_space", vectors, "fixture", "0")
    fit.run(cfg)
    paths = fit.model_paths(cfg, "custom_space")
    probe = joblib.load(paths["probe"])
    report = read_json(paths["temperature"])
    splits = read_table(cfg, "splits")
    audio = read_table(cfg, "audio_windows").merge(splits, on="obs_id")
    train = audio.query("split == 'train' and role == 'known'")
    val = audio.query("split == 'val' and role == 'known'")
    assert report["fitted_on"] == "val"
    assert report["n_val"] == len(val)
    assert report["nll_after"] <= report["nll_before"]
    assert all(0 <= report[key] <= 1 for key in ("ece_before", "ece_after"))
    assert set(np.load(paths["index"])) == set(train.emb_row)
    assert set(probe.classes_) == {"species_a", "species_b", "species_c"}

    observations = read_table(cfg, "observations")
    test = audio[audio.split.isin(["test", "holdout_test"])]
    observations.loc[observations.obs_id.isin(test.obs_id), "label"] = "changed_test_label"
    write_table(cfg, "observations", observations)
    vectors[test.emb_row] = 100
    write_embeddings(cfg, "custom_space", vectors, "fixture", "0")
    fit.run(cfg, force=True)
    np.testing.assert_array_equal(joblib.load(paths["probe"]).coef_, probe.coef_)
    assert read_json(paths["temperature"]) == report

    predict.run(cfg)
    assert check_dataset(cfg.artifacts) == []
    predictions = read_table(cfg, "predictions")
    custom = predictions[predictions.space.eq("custom_space")]
    assert set(custom.unit_id) == set(audio.unit_id)
    images = read_table(cfg, "image_dets")
    for space in ("bioclip", "dinov2"):
        column = "dino_emb_row" if space == "dinov2" else "bioclip_emb_row"
        assert set(predictions.loc[predictions.space.eq(space), "unit_id"]) == set(
            images.loc[images[column].notna(), "unit_id"]
        )
    groups = audio.set_index("unit_id").group_id
    for row in custom.itertuples():
        assert len(row.nearest_ref_unit_ids) == 3
        assert set(row.nearest_ref_unit_ids) <= set(train.unit_id)
        assert groups[row.unit_id] not in groups.loc[row.nearest_ref_unit_ids].tolist()
        assert np.isclose(sum(row.probe_top_probs), 1)


def test_recording_weights_are_equal_per_observation():
    rows = pd.DataFrame({"obs_id": ["short", "long", "long", "long"]})
    totals = rows.assign(weight=fit.recording_weights(rows)).groupby("obs_id").weight.sum()
    assert np.isclose(totals["short"], totals["long"])


def test_temperature_stays_bounded_with_perfectly_separable_validation():
    scores = np.array([[2.0, 0.0], [0.0, 2.0], [3.0, 0.0], [0.0, 3.0]])
    report = fit.calibrate(scores, np.array([0, 1, 0, 1]), np.ones(4))
    assert report["temperature"] == report["temperature_min"] == 0.5
    assert report["temperature_min_reached"] is True
    assert np.all(softmax(scores / report["temperature"], axis=1).max(axis=1) < 1)
