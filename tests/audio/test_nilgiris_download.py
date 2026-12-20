"""Local regression tests for regional audio selection and resuming."""

import csv
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from scripts import download_nilgiris_audio as regional


def _record(identifier, person, day="2025-10-01"):
    return {"id": identifier, "rec": person, "date": day, "file": f"/{identifier}/download",
            "lic": "https://creativecommons.org/licenses/by-nc-sa/4.0/", "length": "0:04"}


def _wav(value):
    output = BytesIO()
    sf.write(output, np.full(8000 * 4, value, dtype=np.int16), 8000, format="WAV", subtype="PCM_16")
    return output.getvalue()


def test_regional_rank_prefers_recent_and_diverse():
    cutoff = date(2025, 9, 1)
    present = regional.Counter({"repeated": 2})
    days = regional.Counter({date(2025, 10, 1): 1})
    recent = _record(1, "New")
    repeated = _record(2, "Repeated")
    older = _record(3, "New", "2025-08-31")
    key = lambda record: regional._rank(record, present, days, cutoff)
    assert sorted([older, repeated, recent], key=key) == [recent, repeated, older]


def test_download_resume_keeps_canonical_names_and_skips_identical_audio(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path(".env").write_text("XENO_CANTO_API_KEY=synthetic-test-value\n")
    Path("species.csv").write_text(
        'scientific_name,class,recording_count,source_names\n'
        'Acritillas indica,Aves,0,"[""Iole indica""]"\n'
    )
    records = {str(i): _record(i, f"Recordist {i}") for i in (1, 2, 3)}
    records["3"]["length"] = "0:02"
    downloads = []

    def catalogue(session, key, target, names, box, cutoff):
        assert names == ["Acritillas indica", "Iole indica"]
        return records

    def download(record, key):
        downloads.append(record["id"])
        return None, _wav(100)

    monkeypatch.setattr(regional, "_catalogue", catalogue)
    monkeypatch.setattr(regional, "_download", download)
    monkeypatch.setattr(sys, "argv", [
        "download_nilgiris_audio", "--species-list", "species.csv", "--output", "regional",
        "--box", "8,72,22,80", "--target", "10", "--recent-from", "2025-09-01",
        "--output-config", "regional.yaml",
    ])
    regional.main()
    regional.main()

    assert downloads == [1, 2]
    with Path("regional/recordings.csv").open(newline="") as source:
        row, = csv.DictReader(source)
    assert row["species"] == "Acritillas indica"
    assert row["filename"] == "audio/Acritillas indica/XC1.wav"
    assert Path("regional", row["filename"]).is_file()
    report = json.loads(Path(".regional-checkpoint/report-10.json").read_text())
    assert report["skipped"] == {"exact duplicate audio": 1, "under 3 seconds": 1}
    assert report["species"]["Acritillas indica"]["recent"] == 1
