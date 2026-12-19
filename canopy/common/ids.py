"""Identifier helpers (CONTRACT.md section 5)."""
from __future__ import annotations

import hashlib
from pathlib import Path, PurePath

OBS_ID_PATTERN = r"[0-9a-f]{16}"
UNIT_ID_PATTERN = OBS_ID_PATTERN + r"_(a\d{4,}|i\d{2,}|i-1)"


def _sha16(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def file_obs_id(dataset_id: str, rel_path: str | PurePath) -> str:
    """Observation id for a file. ``rel_path`` is relative to the config root."""
    rel = rel_path.as_posix() if isinstance(rel_path, PurePath) else str(rel_path)
    return _sha16(f"{dataset_id}/{rel}")


def table_obs_id(dataset_id: str, table_path: str, row_index: int) -> str:
    """Observation id for a metadata row that matches no file."""
    return _sha16(f"{dataset_id}/table/{table_path}#{row_index}")


def audio_unit_id(obs_id: str, idx: int) -> str:
    """Unit id for the ``idx``-th audio window."""
    return f"{obs_id}_a{idx:04d}"


def image_unit_id(obs_id: str, idx: int) -> str:
    """Unit id for an image detection; ``idx = -1`` means no detection."""
    return f"{obs_id}_i-1" if idx == -1 else f"{obs_id}_i{idx:02d}"


def file_sha1(path: str | Path) -> str:
    """SHA-1 of the file bytes, read in chunks."""
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
