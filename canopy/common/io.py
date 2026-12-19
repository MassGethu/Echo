"""Read and write artifacts in contract form. Writes are atomic."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .config import Config
from .schemas import TABLES, arrow_schema
from .validate import ContractError, check_table


def utc_now() -> str:
    """Current time as an ISO 8601 UTC string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def table_path(cfg: Config, table: str) -> Path:
    """Path of a contract table, e.g. ``artifacts/<ds>/splits.parquet``."""
    if table not in TABLES:
        raise KeyError(f"unknown contract table: {table}")
    return cfg.artifacts / f"{table}.parquet"


def _replace(path: Path, write) -> Path:
    """Write to a temporary sibling, then move it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{os.getpid()}.{path.name}")
    try:
        write(tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def write_table(cfg: Config, table: str, rows: pd.DataFrame | Iterable[dict]) -> Path:
    """Cast to the contract types, validate and write. Raises ``ContractError``."""
    path = table_path(cfg, table)
    schema = arrow_schema(table)
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(list(rows))
    if frame.empty and not len(frame.columns):
        arrow = schema.empty_table()
    else:
        missing = [c for c in schema.names if c not in frame.columns]
        extra = [c for c in frame.columns if c not in schema.names]
        if missing or extra:
            raise ContractError([f"{table}: missing columns {missing}, unexpected columns {extra}"])
        frame = frame[schema.names].copy()
        for field in schema:
            # pandas stores integers with gaps as floats; arrow will not cast NaN.
            if pa.types.is_integer(field.type):
                frame[field.name] = frame[field.name].astype("Int64")
        try:
            arrow = pa.Table.from_pandas(frame, schema=schema, preserve_index=False)
        except (pa.ArrowInvalid, pa.ArrowTypeError) as error:
            raise ContractError([f"{table}: {error}"]) from error
    errors = check_table(table, arrow)
    if errors:
        raise ContractError(errors)
    return _replace(path, lambda tmp: pq.write_table(arrow, tmp))


def read_table(cfg: Config, table: str) -> pd.DataFrame:
    """Read a contract table."""
    return pd.read_parquet(table_path(cfg, table))


def write_text(path: str | Path, text: str) -> Path:
    """Write a UTF-8 text file atomically."""
    return _replace(Path(path), lambda tmp: tmp.write_text(text, encoding="utf-8"))


def write_json(path: str | Path, payload: Any) -> Path:
    """Write JSON atomically. NaN and infinity are rejected, not written."""
    text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)
    return write_text(path, text)


def read_json(path: str | Path) -> Any:
    """Read a JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_embeddings(cfg: Config, space: str, vectors: np.ndarray, model: str, model_version: str) -> Path:
    """Write raw (not normalised) float32 vectors plus the sidecar (section 6)."""
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2:
        raise ContractError([f"embeddings/{space}: expected shape (N, D), got {vectors.shape}"])
    if not np.isfinite(vectors).all():
        raise ContractError([f"embeddings/{space}: contains NaN or infinity"])
    folder = cfg.artifacts / "embeddings"

    def save(tmp: Path) -> None:
        with open(tmp, "wb") as handle:
            np.save(handle, vectors)

    path = _replace(folder / f"{space}.npy", save)
    write_json(folder / f"{space}.json", {
        "space": space, "model": model, "model_version": model_version,
        "dim": int(vectors.shape[1]), "n": int(vectors.shape[0]),
        "created_at": utc_now(), "normalised": False,
    })
    return path


def read_embeddings(cfg: Config, space: str, normalise: bool = True) -> np.ndarray:
    """Load an embedding space, L2-normalised by default as consumers need."""
    vectors = np.load(cfg.artifacts / "embeddings" / f"{space}.npy")
    if not normalise:
        return vectors
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)
