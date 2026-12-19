"""Config loading and id helpers."""
import re
from pathlib import Path

import pytest
import yaml

from canopy.common import ConfigError, audio_unit_id, file_obs_id, image_unit_id, load_config
from canopy.common.ids import UNIT_ID_PATTERN

BASE = {"dataset_id": "demo", "root": "data/demo"}


def load(tmp_path, **extra):
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump({**BASE, **extra}))
    return load_config(path)


def test_contract_example_loads_and_matches_defaults(tmp_path):
    text = Path("canopy-docs/CONTRACT.md").read_text(encoding="utf-8")
    example = re.search(r"## 4\. Config schema.*?```yaml\n(.*?)```", text, re.S).group(1)
    path = tmp_path / "example.yaml"
    path.write_text(example, encoding="utf-8")
    shown, defaults = load_config(path), load(tmp_path)
    for section in ("linkage", "split", "audio", "vision", "decide", "fusion", "cluster", "priority_weights"):
        assert shown[section] == defaults[section], section


def test_partial_section_keeps_other_defaults(tmp_path):
    cfg = load(tmp_path, audio={"top_k": 3}, cluster=None)
    assert cfg["audio"] == {"model": "perch_v2", "hop_fraction": 0.5, "top_k": 3}
    assert cfg["cluster"]["min_cluster_size"] == 5


@pytest.mark.parametrize("extra, message", [
    ({"sed": 1}, "sed"),
    ({"audio": {"modle": "x"}}, "modle"),
    ({"cluster": {"umap": {"neighbours": 3}}}, "neighbours"),
    ({"tables": [{"path": "a.csv", "colums": {}}]}, "colums"),
    ({"tables": [{"path": "a.csv", "columns": {"specie": "x"}}]}, "specie"),
    ({"tables": [{"file_key": "x"}]}, "path"),
    ({"audio": {"model": "whisper"}}, "audio.model"),
    ({"files": {"audio_glob": "*.wav"}}, "list"),
    ({"dataset_id": "../x"}, "dataset_id"),
    ({"split": {"fractions": {"train": 0.9}}}, "sum to 1"),
])
def test_mistakes_raise(tmp_path, extra, message):
    with pytest.raises(ConfigError, match=re.escape(message)):
        load(tmp_path, **extra)


def test_synonyms_accept_any_key(tmp_path):
    assert load(tmp_path, labels={"synonyms": {"Crow ": "Corvus"}})["labels"]["synonyms"] == {"Crow ": "Corvus"}


def test_ids():
    obs = file_obs_id("demo", Path("a/b.wav"))
    assert obs == file_obs_id("demo", "a/b.wav") != file_obs_id("other", "a/b.wav")
    units = [audio_unit_id(obs, 3), image_unit_id(obs, 2), image_unit_id(obs, -1)]
    assert [u[16:] for u in units] == ["_a0003", "_i02", "_i-1"]
    assert all(re.fullmatch(UNIT_ID_PATTERN, u) for u in units)
