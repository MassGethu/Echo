"""Contract tests: run before asking for review (CONTRACT.md section 9)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from canopy.common import (
    ContractError, check_dataset, is_fresh, read_embeddings, read_json, read_table, stage_run, table_path, write_table,
)
from canopy.common.schemas import TABLES
from tests.fixtures.make_artifacts import make_artifacts, make_config

REAL = sorted(p for p in Path("artifacts").glob("*") if p.is_dir())


@pytest.mark.parametrize("folder", REAL, ids=lambda p: p.name)
def test_real_artifacts_match_contract(folder):
    assert check_dataset(folder) == []


@pytest.fixture
def cfg(tmp_path):
    return make_artifacts(make_config(tmp_path, tmp_path / "artifacts"))


def overwrite(cfg, table, change):
    """Write a deliberately broken table, bypassing write_table's checks."""
    frame = change(read_table(cfg, table))
    frame.to_parquet(table_path(cfg, table), index=False)
    return "\n".join(check_dataset(cfg.artifacts))


def test_fixture_is_valid(cfg):
    assert check_dataset(cfg.artifacts) == []


def test_integer_column_with_gaps_keeps_its_type(cfg):
    schema = pq.read_schema(table_path(cfg, "observations"))
    assert str(schema.field("sample_rate").type) == "int64"
    assert read_table(cfg, "observations")["sample_rate"].isna().any()


@pytest.mark.parametrize("table, change, message", [
    ("splits", lambda d: d.drop(columns="role"), "missing columns"),
    ("splits", lambda d: d.assign(extra=1), "unexpected columns"),
    ("splits", lambda d: d.assign(split="training"), "invalid value"),
    ("splits", lambda d: d.assign(obs_id="nope"), "malformed id"),
    ("splits", lambda d: d.assign(group_id="one"), "cross splits"),
    ("splits", lambda d: d.assign(split="train"), "held-out species outside"),
    ("splits", lambda d: pd.concat([d, d.head(1)]), "duplicate row"),
    ("audio_windows", lambda d: d.assign(quality=1.5), "outside [0, 1]"),
    ("audio_windows", lambda d: d.assign(start_s="0"), "expected double"),
    ("audio_windows", lambda d: d.assign(emb_row=10**6), "outside the embedding file"),
    ("audio_windows", lambda d: d.assign(model=None), "null value"),
    ("image_dets", lambda d: d.assign(bbox_x=0.1), "empty images must have null"),
    ("image_dets", lambda d: d.assign(taxo_json="{"), "invalid JSON"),
])
def test_violations_are_reported(cfg, table, change, message):
    assert message in overwrite(cfg, table, change)


def test_write_table_rejects_bad_rows_and_keeps_the_old_file(cfg):
    before = table_path(cfg, "splits").read_bytes()
    with pytest.raises(ContractError):
        write_table(cfg, "splits", read_table(cfg, "splits").assign(role="bird"))
    assert table_path(cfg, "splits").read_bytes() == before


@pytest.mark.parametrize("table", TABLES)
def test_empty_tables_are_valid(cfg, table):
    write_table(cfg, table, [])
    assert list(read_table(cfg, table).columns) == list(TABLES[table])


def test_embeddings_are_stored_raw_and_normalised_on_read(cfg):
    assert np.allclose(np.linalg.norm(read_embeddings(cfg, "perch"), axis=1), 1, atol=1e-5)
    assert not np.allclose(np.linalg.norm(read_embeddings(cfg, "perch", normalise=False), axis=1), 1)


def test_stage_log_is_written_on_failure(cfg):
    with pytest.raises(RuntimeError), stage_run(cfg, "demo") as run:
        run.n_in = 3
        raise RuntimeError("boom")
    log = read_json(cfg.artifacts / "logs" / "demo.json")
    assert log["n_in"] == 3 and "boom" in log["warnings"][0]


def test_is_fresh(tmp_path):
    import os
    source, output = tmp_path / "in", tmp_path / "out"
    source.touch()
    assert not is_fresh([output], [source])
    output.touch()
    os.utime(source, (1, 1))
    assert is_fresh([output], [source])
    os.utime(output, (0, 0))
    assert not is_fresh([output], [source])
