"""Config keys added in contract 1.10 and the species folds of E13."""
import numpy as np
import pandas as pd
import pytest
import yaml

from canopy.brain.cluster import _density, _settings
from canopy.common import load_config
from canopy.common.config import ConfigError
from canopy.evaluation.rotate import FOLDS, species_folds, without_shared_sessions


def _config(tmp_path, **extra):
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump({"dataset_id": "t", "root": "data", **extra}))
    return load_config(path)


def test_space_settings_override_only_their_space(tmp_path):
    cfg = _config(tmp_path, probe={"bioclip": {"C": 10}},
                  cluster={"min_samples": 3, "spaces": {"bioclip": {"method": "leaf"}}})
    assert cfg["probe"]["bioclip"] == {"C": 10, "class_weight": None}
    assert _settings(cfg, "bioclip")["method"] == "leaf" and _settings(cfg, "bioclip")["min_samples"] == 3
    assert _settings(cfg, "perch")["method"] == "eom"


@pytest.mark.parametrize("extra", [
    {"probe": {"bioclip": {"C": 0}}}, {"probe": {"bioclip": {"C": True}}}, {"probe": {"bioclip": {"class_weight": "x"}}},
    {"probe": {"bioclip": {"k": 1}}}, {"cluster": {"method": "x"}}, {"cluster": {"spaces": {"bioclip": {"method": "x"}}}},
])
def test_bad_settings_are_rejected(tmp_path, extra):
    with pytest.raises(ConfigError):
        _config(tmp_path, **extra)


def test_leaf_method_reaches_hdbscan(tmp_path):
    rng = np.random.default_rng(0)
    points = np.vstack([rng.normal(c, 0.1, (30, 2)) for c in ((0, 0), (1, 0), (20, 0))])
    base = _config(tmp_path)["cluster"]
    eom, leaf = (len(set(_density(points, {**base, "method": m})[0]) - {-1}) for m in ("eom", "leaf"))
    assert leaf >= 3 and leaf > eom


def test_each_species_is_hidden_once_and_no_session_is_in_both_hidden_sets(tmp_path):
    cfg = _config(tmp_path, split={"holdout_min_units": 2})
    rows = [{"obs_id": f"{s}-{i}", "label": f"s{s}", "modality": "audio" if s < 5 else "image", "is_noise_label": False,
             "session_id": f"g{(s + i) % 7}", "site_id": None, "timestamp": pd.NaT, "rel_path": f"{s}-{i}", "duplicate_of": None}
            for s in range(10) for i in range(4)]
    obs = pd.DataFrame(rows)
    folds = species_folds(cfg, obs)
    assert len(folds) == FOLDS and sorted(s for _, test in folds for s in test) == sorted(obs.label.unique())
    for val, test in folds:
        assert not set(val) & set(test)
        assert any(int(s[1:]) < 5 for s in test)
        left = without_shared_sessions(obs, cfg, val, test)
        assert not set(left[left.label.isin(val)].session_id) & set(left[left.label.isin(test)].session_id)
        assert left[left.label.isna()].index.isin(obs[obs.label.isin(val)].index).all()
