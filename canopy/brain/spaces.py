"""Resolve embedding rows from the modality artifacts."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from canopy.common import Config, read_json, table_path


@dataclass(frozen=True)
class Space:
    """A named vector array and its row mapping in a unit table."""

    name: str
    path: Path
    table: Path
    unit_type: str
    column: str
    model: str | None = None

    def units(self, ids: list[str] | None = None) -> pd.DataFrame:
        """Read mapped units, optionally restricted to selected observations."""
        columns = ["unit_id", "obs_id", self.column]
        if self.model is not None:
            columns.append("model")
        filters = [] if ids is None else [("obs_id", "in", ids)]
        if self.model is not None:
            filters.append(("model", "=", self.model))
        return pq.read_table(self.table, columns=columns, filters=filters or None).to_pandas().dropna(
            subset=[self.column]
        ).rename(columns={self.column: "row"})

    def vectors(self, rows: np.ndarray) -> np.ndarray:
        """Read and normalise only the referenced vectors."""
        array = np.load(self.path, mmap_mode="r")
        indices = np.asarray(rows, dtype=np.int64)
        if array.ndim != 2 or (indices < 0).any() or (indices >= len(array)).any():
            raise ValueError(f"{self.name}: invalid embedding array or row indices")
        vectors = np.asarray(array[indices], dtype=np.float64)
        if not np.isfinite(vectors).all():
            raise ValueError(f"{self.name}: embedding rows contain non-finite values")
        return normalise(vectors)


def normalise(rows: np.ndarray) -> np.ndarray:
    """Normalise nonzero row vectors to unit length."""
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-12)


def discover(config: Config) -> list[Space]:
    """Map named arrays using contract columns and the audio model sidecar."""
    audio = table_path(config, "audio_windows")
    image = table_path(config, "image_dets")
    image_columns = pq.read_schema(image).names if image.is_file() else []
    audio_columns = pq.read_schema(audio).names if audio.is_file() else []
    spaces = []
    for path in sorted((config.artifacts / "embeddings").glob("*.npy")):
        name = path.stem
        column = "dino_emb_row" if name == "dinov2" else f"{name}_emb_row"
        if column in image_columns:
            spaces.append(Space(name, path, image, "image", column))
        elif column in audio_columns or (name == "audio_ssl" and "ssl_emb_row" in audio_columns):
            spaces.append(Space(name, path, audio, "audio", column if column in audio_columns else "ssl_emb_row"))
        elif audio_columns and path.with_suffix(".json").is_file():
            model = read_json(path.with_suffix(".json"))["model"]
            spaces.append(Space(name, path, audio, "audio", "emb_row", model))
    return spaces
