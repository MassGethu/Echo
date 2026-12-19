"""Ingest and profile on small messy datasets built on the fly."""
from __future__ import annotations

import json
import os
import shutil

import numpy as np
import pandas as pd
import pytest
import soundfile as sf
import yaml
from PIL import Image

from canopy.common import ConfigError, check_dataset, load_config, read_json, read_table
from canopy.ingest import profile, stage
from canopy.ingest.files import matches, sniff
from canopy.ingest.tables import FileIndex
from canopy.ingest.values import has_clock, number, text, timestamp_parser


def wav(path, seconds=0.5, seed=0, **kw):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.random.default_rng(seed).normal(0, 0.1, int(16000 * seconds)), 16000, **kw)


def jpg(path, seed=0, **kw):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.random.default_rng(seed).integers(0, 255, (24, 32, 3), np.uint8)).save(path, **kw)


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run ingest in a temporary repo root; returns observations indexed by path."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "raw").mkdir()

    def go(*args, **config):
        path = tmp_path / "c.yaml"
        if config or not path.exists():
            path.write_text(yaml.safe_dump({"dataset_id": "t", "root": "raw", **config}))
        stage.main(["--config", str(path), *args])
        cfg = load_config(path)
        assert check_dataset(cfg.artifacts) == []
        obs = read_table(cfg, "observations")
        return obs.set_index(obs["rel_path"].fillna(obs["modality"]))

    go.root = tmp_path / "raw"
    go.artifacts = tmp_path / "artifacts" / "t"
    go.warnings = lambda: "\n".join(read_json(go.artifacts / "logs" / "ingest.json")["warnings"])
    return go


def test_messy_dataset(run):
    root = run.root
    wav(root / "a/good.wav", seed=1)
    shutil.copy(root / "a/good.wav", root / "a/good_copy.wav")
    (root / "a/broken.wav").write_bytes(b"RIFF____WAVE not audio")
    (root / "a/empty.wav").write_bytes(b"")
    jpg(root / "b/really_a_photo.wav", format="JPEG")
    jpg(root / "b/cut.jpg", seed=2)
    data = (root / "b/cut.jpg").read_bytes()
    (root / "b/cut.jpg").write_bytes(data[: len(data) // 2])
    jpg(root / "b/UPPER.JPG", seed=3)
    (root / "a/._good.wav").write_bytes(b"macOS side file")
    (root / "meta.csv").write_text(
        " File Name ,Species,When,Lat,Lon,Temp,Place\n"
        "good.wav,Rain,2026-01-02 06:30,11.4,76.7,21.5,S1\n"
        "good_copy.wav,rain ,2026-01-02 06:30,11.4,76.7,21.5,S1\n"
        "broken.wav,frog,,,,,\n"
        "UPPER.JPG,unknown,not a date,911,76.7,n/a,S2\n"
        "lost.wav,frog,2026-01-02,11.4,76.7,,S1\n"
        "lost.wav,frog,2026-01-02,11.4,76.7,,S1\n", encoding="utf-8-sig")
    obs = run(tables=[{"path": "meta.csv", "file_key": "File Name", "extra_columns": ["Temp"], "columns": {
        "label": "Species", "timestamp": "When", "lat": "Lat", "lon": "Lon", "site_id": "Place"}}],
        labels={"noise_labels": ["rain"]}, files={"label_from": "table"})

    good, copy = obs.loc["a/good.wav"], obs.loc["a/good_copy.wav"]
    assert good["readable"] and good["duration_s"] == 0.5 and good["sample_rate"] == 16000
    assert good["label"] == copy["label"] == "rain" and good["is_noise_label"] and good["label_raw"] == "Rain"
    assert good["timestamp"] == pd.Timestamp("2026-01-02 01:00", tz="UTC")  # 06:30 in India
    assert json.loads(good["env_json"]) == {"temp": 21.5}
    assert pd.isna(good["duplicate_of"]) and copy["duplicate_of"] == good["obs_id"]

    for name in ("a/broken.wav", "a/empty.wav", "b/cut.jpg"):
        assert not obs.loc[name, "readable"] and obs.loc[name, "read_error"], name
    photo = obs.loc["b/really_a_photo.wav"]
    assert (photo["modality"], photo["file_format"], photo["width"]) == ("image", "jpeg", 32)

    bare = obs.loc["b/UPPER.JPG"]
    assert bare["readable"] and bare["timestamp_raw"] == "not a date" and bare["label_raw"] == "unknown"
    assert bare[["label", "timestamp", "lat", "lon", "env_json", "is_noise_label"]].isna().all()
    assert (obs["modality"] == "table").sum() == 1  # the repeated row is dropped, the lost file is kept
    assert len(obs) == 8
    for part in ("1 exact duplicate", "1 duplicate row", "3 file(s) cannot be decoded", "another kind of media",
                 "meta.csv.timestamp: 1", "meta.csv.lat: 1", "matched no file", "3 file(s) have no metadata row"):
        assert part in run.warnings(), part

    profile.main(["--config", "c.yaml"])
    result, page = read_json(run.artifacts / "profile.json"), (run.artifacts / "profile.md").read_text()
    assert result["by_modality"]["audio"]["readable"] == 2 and result["labels"]["counts"] == {"rain": 1, "frog": 1}
    assert result["time"] == {**result["time"], "n_dated": 3, "n_with_clock_time": 2}
    assert "a/broken.wav" in page and "hold only a date" in page


def test_label_conflicts_and_precedence(run):
    wav(run.root / "frog/1.wav", seed=1)
    wav(run.root / "cricket/2.wav", seed=2)
    shutil.copy(run.root / "frog/1.wav", run.root / "cricket/3.wav")
    (run.root / "m.csv").write_text("f,s\n1.wav,Bull_Frog\n2.wav,toad\n")
    obs = run(files={"label_from": "folder"}, labels={"synonyms": {"bull frog": "frog"}},
              tables=[{"path": "m.csv", "file_key": "f", "columns": {"label": "s"}}])
    one, two, three = (obs.loc[p] for p in ("frog/1.wav", "cricket/2.wav", "cricket/3.wav"))
    assert (one["label"], one["label_source"]) == ("frog", "table")
    assert (two["label"], two["label_source"], two["label_conflict"]) == ("toad", "table", True)
    assert (three["label"], three["label_source"]) == ("cricket", "folder")
    assert one["label_conflict"] and three["label_conflict"]  # the same bytes carry two labels


def test_taxonomy_and_filename_labels(run):
    for i, name in enumerate(["nilgiri-langur_1.jpg", "Semnopithecus_johnii_2.jpg", "myna_3.jpg"]):
        jpg(run.root / name, seed=i)
    (run.root / "tax.csv").write_text("sci,en\nSemnopithecus johnii,Nilgiri Langur\nA b,Myna\nC d,myna\n")
    obs = run(files={"label_from": "filename_regex", "label_regex": r"^(?P<label>.+)_\d"},
              taxonomy={"path": "tax.csv", "columns": {"species": "sci", "common": "en"}})
    assert obs.loc["nilgiri-langur_1.jpg", "label"] == obs.loc["Semnopithecus_johnii_2.jpg", "label"] == "Semnopithecus johnii"
    assert obs.loc["myna_3.jpg", "label"] == "myna"  # one name, two species: not guessed
    assert "shared by several species" in run.warnings()


def test_several_labels_for_one_file_are_a_conflict(run):
    jpg(run.root / "x.jpg")
    (run.root / "m.csv").write_text("f,s,site\nx.jpg,deer,\nx.jpg,boar,S1\n")
    row = run(tables=[{"path": "m.csv", "file_key": "f", "columns": {"label": "s", "site_id": "site"}}]).loc["x.jpg"]
    assert (row["label"], row["label_conflict"], row["site_id"]) == ("deer", True, "S1")


@pytest.mark.parametrize("kind", ["csv", "semicolon", "tsv", "xlsx", "json", "parquet", "cp1252"])
def test_table_formats(run, kind):
    wav(run.root / "1.wav")
    frame = pd.DataFrame({"File": ["1.wav"], "Site": ["Café"], "Rec": [12], "When": ["2026-03-04 05:06"]})
    path = run.root / f"m.{kind if kind in ('tsv', 'xlsx', 'json', 'parquet') else 'csv'}"
    {"csv": lambda: frame.to_csv(path, index=False), "semicolon": lambda: frame.to_csv(path, index=False, sep=";"),
     "cp1252": lambda: frame.to_csv(path, index=False, encoding="cp1252"),
     "tsv": lambda: frame.to_csv(path, index=False, sep="\t"), "xlsx": lambda: frame.to_excel(path, index=False),
     "json": lambda: frame.to_json(path, orient="records"), "parquet": lambda: frame.to_parquet(path)}[kind]()
    row = run(tables=[{"path": path.name, "file_key": "file", "columns": {
        "site_id": "site", "session_id": "rec", "timestamp": "when"}}]).loc["1.wav"]
    assert (row["site_id"], row["session_id"]) == ("Café", "12")
    assert row["timestamp"] == pd.Timestamp("2026-03-03 23:36", tz="UTC")


@pytest.mark.parametrize("config, message", [
    ({"tables": [{"path": "m.csv", "file_key": "nope"}]}, "nope"),
    ({"tables": [{"path": "absent.csv"}]}, "not found"),
    ({"tables": [{"path": "m.csv", "file_key": "f", "timezone": "Asia/Ooty"}]}, "Asia/Ooty"),
    ({"files": {"label_from": "filename_regex", "label_regex": "abc"}}, "group"),
])
def test_config_mistakes_are_explained(run, config, message):
    wav(run.root / "1.wav")
    (run.root / "m.csv").write_text("f\n1.wav\n")
    with pytest.raises(ConfigError, match=message):
        run(**config)


def test_names_in_several_folders_are_never_guessed():
    index = FileIndex(["a/1.wav", "b/1.wav", "b/2.wav", "c/XC7.mp3"])
    assert index.find("1.wav") == (None, True)
    assert index.find("B\\1.WAV") == ("b/1.wav", False)
    assert index.find("/old/disk/a/1.wav") == ("a/1.wav", False)
    assert index.find("XC7") == ("c/XC7.mp3", False)
    assert index.find("9.wav") == (None, False)


def test_case_colliding_paths_prefer_exact_spelling():
    index = FileIndex(["audio/Bird.wav", "audio/bird.wav", "audio/Frog.wav"])
    assert index.find("audio/Bird.wav") == ("audio/Bird.wav", False)
    assert index.find("bird.wav") == ("audio/bird.wav", False)
    assert index.find(r"AUDIO\BIRD.WAV") == (None, True)
    assert index.find("audio/FROG.wav") == ("audio/Frog.wav", False)


def linked_tree(run):
    for name in ("r1.wav", "r2.wav"):
        wav(run.root / name, seconds=2, seed=len(name) + int(name[1]))
    for i in range(1, 6):
        jpg(run.root / f"p{i}.jpg", seed=i)


def test_link_by_site_and_time(run):
    linked_tree(run)
    (run.root / "m.csv").write_text(
        "f,site,when,lat,lon\n"
        "r1.wav,S1,2026-01-02 06:00,11.40000,76.70000\n"
        "r2.wav,S1,2026-01-02 07:00,11.40000,76.70000\n"
        "p1.jpg,S1,2026-01-02 06:04,,\n"                     # same site, 4 minutes later
        "p2.jpg,CAM9,2026-01-02 06:58,11.40020,76.70000\n"  # 22 m away
        "p3.jpg,S1,2026-01-02 06:30,,\n"                     # between the two, too far in time
        "p4.jpg,S2,2026-01-02 06:00,11.50000,76.70000\n"    # another place
        "p5.jpg,S1,2026-01-02,,\n")                          # date only
    table = {"path": "m.csv", "file_key": "f", "columns": {
        "site_id": "site", "timestamp": "when", "lat": "lat", "lon": "lon"}}
    obs = run(tables=[table])
    keys = obs["link_key"]
    assert keys["r1.wav"] == keys["p1.jpg"] and keys["r2.wav"] == keys["p2.jpg"] and keys["r1.wav"] != keys["r2.wav"]
    assert keys[["p3.jpg", "p4.jpg", "p5.jpg"]].isna().all()
    profile.main(["--config", "c.yaml"])
    linkage = read_json(run.artifacts / "profile.json")["linkage"]
    assert (linkage["method_used"], linkage["n_multimodal_groups"]) == ("site_time", 2)
    assert run(tables=[table], linkage={"method": "none"})["link_key"].isna().all()


def test_dates_without_a_time_never_link(run):
    linked_tree(run)
    (run.root / "m.csv").write_text("f,site,when\n" + "".join(f"{f},S1,2026-01-02\n" for f in ("r1.wav", "p1.jpg")))
    obs = run(tables=[{"path": "m.csv", "file_key": "f", "columns": {"site_id": "site", "timestamp": "when"}}])
    assert obs["link_key"].isna().all()


def test_link_by_event_id_with_event_level_metadata(run):
    linked_tree(run)
    (run.root / "media.csv").write_text("f,event\nr1.wav,E1\np1.jpg,E1\np2.jpg,E2\n")
    (run.root / "events.csv").write_text("event,habitat\nE1,shola\nE2,grassland\nE3,tea\n")
    obs = run(tables=[{"path": "events.csv", "id_key": "event", "columns": {"habitat": "habitat"}},
                      {"path": "media.csv", "file_key": "f", "id_key": "event"}])
    assert obs.loc["r1.wav", "link_key"] == obs.loc["p1.jpg", "link_key"] == "id:E1"
    assert obs.loc["r1.wav", "habitat"] == "shola" and obs.loc["p2.jpg", "habitat"] == "grassland"
    assert pd.isna(obs.loc["p2.jpg", "link_key"]) and (obs["modality"] == "table").sum() == 1


def test_skips_when_fresh_and_never_trusts_a_limited_run(run, capsys):
    for i in range(6):
        wav(run.root / f"{i}.wav", seed=i)
    assert len(run("--limit", "2")) == 2
    assert len(run()) == 6
    capsys.readouterr()
    run()
    assert "up to date" in capsys.readouterr().out
    (run.root / "0.wav").unlink()
    stamp = (run.artifacts / "observations.parquet").stat().st_mtime + 5
    os.utime(run.root, (stamp, stamp))
    assert len(run()) == 5


def test_globs_and_magic_numbers():
    assert matches("a/b/X.WAV", "**/*.wav") and matches("x.wav", "**/*.wav") and matches("audio/x.wav", "audio/*.wav")
    assert not matches("audio/deep/x.wav", "audio/*.wav") and not matches("x.mp3", "**/*.wav")
    assert sniff(b"RIFF0000WAVEfmt ") == "wav" and sniff(b"\xff\xfb\x90\x00") == "mp3" and sniff(b"hello") is None


def parse(values, fmt=None, zone="Asia/Kolkata"):
    warnings = []
    parser = timestamp_parser(values, fmt, zone, warnings.append, "t")
    return [None if (p := parser(v)) is None else p.tz_convert(zone).strftime("%Y-%m-%d %H:%M") for v in values], warnings


def test_day_and_month_order():
    assert parse(["05/06/2026 10:00", "25/06/2026 10:00"]) == (["2026-06-05 10:00", "2026-06-25 10:00"], [])
    assert parse(["05/06/2026", "05/25/2026"]) == (["2026-05-06 00:00", "2026-05-25 00:00"], [])
    values, warnings = parse(["05/06/2026"])
    assert values == ["2026-06-05 00:00"] and "cannot tell day from month" in warnings[0]
    values, warnings = parse(["05/06/2026", "25/06/2026", "06/25/2026"])
    assert values == [None, "2026-06-25 00:00", "2026-06-25 00:00"] and "mixes" in warnings[0]
    assert parse(["2026-06-05 10:00", "2026:06:05 10:00:00"])[0] == ["2026-06-05 10:00"] * 2


def test_incomplete_or_impossible_times_stay_empty():
    bad = ["2026", "2026-05", "Jan 2026", "10:30", "1970-01-01", "2199-01-01", "2026-02-30", "soon"]
    assert parse(bad)[0] == [None] * len(bad)
    # 01:30 happened twice and 02:30 never on these clock-change days.
    assert parse(["2025-11-02 01:30", "2025-03-09 02:30"], zone="America/Los_Angeles")[0] == [None, None]
    assert parse(["2026-01-02T03:04:05Z"])[0] == ["2026-01-02 08:34"]
    assert parse(["20260102_0304"], "%Y%m%d_%H%M")[0] == ["2026-01-02 03:04"]


def test_small_values():
    assert has_clock("2026-01-02 06:30") and has_clock("20260102_063000") and not has_clock("2026-01-02")
    assert number("nan") is None and number("2240 m") is None and number("11.4") == 11.4
    assert text(12.0) == "12" and text(" N/A ") is None and text(pd.Timestamp("2026-01-02")) == "2026-01-02"


def test_profile_without_any_metadata(run):
    wav(run.root / "1.wav")
    run()
    profile.main(["--config", "c.yaml"])
    result = read_json(run.artifacts / "profile.json")
    assert result["time"]["n_with_clock_time"] == 0 and "no labels found" in result["warnings"]
