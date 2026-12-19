"""Exercise split boundaries using the shared synthetic artifact fixture."""

import json
from types import SimpleNamespace

import numpy as np
import pyarrow.parquet as pq
import pytest

from canopy.audio import fit, stage
from canopy.common import check_dataset, read_embeddings, read_table, table_path, write_embeddings, write_table
from tests.fixtures.make_artifacts import DIM, make_artifacts, make_config


class EstimatorSpy:
    """Record estimator inputs without fitting a model to synthetic data."""

    training = None
    inference = None

    def __init__(self, random_state):
        self.random_state = random_state

    def fit(self, vectors, labels):
        type(self).training = vectors, labels

    def predict_proba(self, vectors):
        type(self).inference = vectors
        return np.full((len(vectors), 2), 0.5)


def _stub_audio_model(cfg, monkeypatch, failed_obs_id=None):
    original = pq.read_table(table_path(cfg, "audio_windows")).to_pylist()
    by_obs = {row["obs_id"]: row for row in original}
    model = SimpleNamespace(
        preprocessor=SimpleNamespace(sample_rate=32000, sample_duration=5),
        embedding_size=DIM,
        classes=original[0]["pt_top_labels"],
        batch_forward=lambda samples, targets: {
            "embedding": np.zeros((len(samples), DIM)),
            "label": np.zeros((len(samples), 2)),
        },
    )

    def prepare(row, *args):
        if row["obs_id"] == failed_obs_id:
            raise ValueError("fixture decode failure")
        yield by_obs[row["obs_id"]].copy(), None

    monkeypatch.setattr(stage, "_load_model", lambda: (model, "fixture"))
    monkeypatch.setattr(stage, "_prepare", prepare)
    return by_obs


def test_stage_embeds_evaluation_splits(tmp_path, monkeypatch):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    by_obs = _stub_audio_model(cfg, monkeypatch)
    full_outputs = [
        table_path(cfg, "audio_windows"),
        cfg.artifacts / "embeddings/perch.npy",
        cfg.artifacts / "embeddings/perch.json",
    ]
    before = [path.read_bytes() for path in full_outputs]
    stage._run(cfg, limit=1, force=True)
    preview = cfg.artifacts / "audio-preview/1"
    assert pq.read_table(preview / "audio_windows.parquet").num_rows == 1
    assert [path.read_bytes() for path in full_outputs] == before

    stage._run(cfg, limit=None, force=True)

    windows = read_table(cfg, "audio_windows")
    actual = set(windows["obs_id"])
    splits = read_table(cfg, "splits")
    for name in ("test", "holdout_test"):
        expected = set(splits.loc[splits["split"].eq(name), "obs_id"]) & set(by_obs)
        assert expected and expected <= actual
    assert check_dataset(cfg.artifacts) == []


def test_fit_receives_only_train_but_scores_every_window(tmp_path, monkeypatch):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    embeddings = read_embeddings(cfg, "perch")
    joined = read_table(cfg, "audio_windows").merge(read_table(cfg, "splits"), on="obs_id")
    train = joined.loc[joined["split"].eq("train") & joined["role"].isin(["known", "noise"])]
    monkeypatch.setattr(fit, "LogisticRegression", EstimatorSpy)

    fit.run(cfg)

    vectors, labels = EstimatorSpy.training
    np.testing.assert_array_equal(vectors, embeddings[train["emb_row"].to_numpy()])
    np.testing.assert_array_equal(labels, train["role"].eq("noise").to_numpy())
    np.testing.assert_array_equal(EstimatorSpy.inference, embeddings)
    assert read_table(cfg, "audio_windows")["noise_prob"].notna().all()
    assert check_dataset(cfg.artifacts) == []


def test_fit_rejects_partial_canonical_embeddings(tmp_path):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    windows = read_table(cfg, "audio_windows")
    vectors = read_embeddings(cfg, "perch", normalise=False)
    keep = windows["obs_id"] != windows["obs_id"].iloc[-1]
    write_table(cfg, "audio_windows", windows.loc[keep])
    write_embeddings(cfg, "perch", vectors[keep.to_numpy()], "fixture", "fixture")

    with pytest.raises(ValueError, match="missing 1 readable audio observations"):
        fit.run(cfg)


def test_fit_skips_recording_that_failed_audio_preparation(tmp_path, monkeypatch, capsys):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    failed = read_table(cfg, "audio_windows")["obs_id"].iloc[0]
    _stub_audio_model(cfg, monkeypatch, failed_obs_id=failed)
    monkeypatch.setattr(fit, "LogisticRegression", EstimatorSpy)
    stage._run(cfg, limit=None, force=True)

    fit.run(cfg)

    windows = read_table(cfg, "audio_windows")
    assert failed not in set(windows["obs_id"])
    assert windows["noise_prob"].notna().all()
    assert "Skipping 1 readable audio observation(s) that failed audio preparation." in capsys.readouterr().out


@pytest.mark.parametrize("missing_role", ["noise", "known"])
def test_missing_train_role_clears_old_gate(tmp_path, monkeypatch, capsys, missing_role):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    splits = read_table(cfg, "splits")
    splits.loc[splits["split"].eq("train") & splits["role"].eq(missing_role), ["role", "split"]] = [
        "ignored", "excluded",
    ]
    write_table(cfg, "splits", splits)
    windows = read_table(cfg, "audio_windows")
    write_table(cfg, "audio_windows", windows.assign(noise_prob=0.5))
    old_model = cfg.artifacts / "models/noise_clf_perch.joblib"
    old_model.parent.mkdir()
    old_model.write_bytes(b"stale fixture")

    def unexpected_fit(*args):
        pytest.fail("a missing train role must prevent fitting")

    monkeypatch.setattr(fit, "_fit_train", unexpected_fit)
    fit.run(cfg)
    assert "Noise gate unavailable" in capsys.readouterr().out
    assert not old_model.exists()
    assert read_table(cfg, "audio_windows")["noise_prob"].isna().all()


@pytest.mark.parametrize("missing_role", ["noise", "known"])
def test_missing_val_role_keeps_predictions(tmp_path, monkeypatch, capsys, missing_role):
    cfg = make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))
    splits = read_table(cfg, "splits")
    splits.loc[splits["split"].eq("val") & splits["role"].eq(missing_role), ["role", "split"]] = [
        "ignored", "excluded",
    ]
    write_table(cfg, "splits", splits)
    monkeypatch.setattr(fit, "LogisticRegression", EstimatorSpy)

    fit.run(cfg)

    output = capsys.readouterr().out
    assert "Validation metrics unavailable" in output
    metrics = json.loads(next(line for line in output.splitlines() if line.startswith("{")))["val"]
    assert all(metrics[key] is None for key in ("precision", "recall", "pr_auc"))
    assert (cfg.artifacts / "models/noise_clf_perch.joblib").exists()
    assert read_table(cfg, "audio_windows")["noise_prob"].notna().all()
