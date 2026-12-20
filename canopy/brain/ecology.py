"""Look up existing ecological evidence for species already recognised."""

from collections import defaultdict
from dataclasses import dataclass

import pyarrow.parquet as pq

from canopy.common import Config, table_path


@dataclass(frozen=True)
class EcologyEvidence:
    """Relative plausibility and a prior relative to the best supported species."""

    plausibility: float
    relative_log_prior: float


def load_ecology(config: Config) -> dict[tuple[str, str], EcologyEvidence]:
    """Read optional ecology output without fitting or filling missing values."""
    path = table_path(config, "eco_scores")
    if not path.is_file():
        return {}
    grouped = defaultdict(list)
    for row in pq.read_table(path, columns=["obs_id", "species", "eco_plausibility", "log_prior"]).to_pylist():
        grouped[row["obs_id"]].append(row)
    result = {}
    for obs_id, rows in grouped.items():
        best = max(row["log_prior"] for row in rows)
        for row in rows:
            result[obs_id, row["species"].casefold()] = EcologyEvidence(
                row["eco_plausibility"], row["log_prior"] - best,
            )
    return result
