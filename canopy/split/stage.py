"""CLI stage for writing leakage-safe split artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .splitter import SplitConfig, build_splits


def _config_from_mapping(raw: dict[str, Any]) -> SplitConfig:
    split = raw.get("split", {})
    return SplitConfig(
        seed=int(raw["seed"]),
        group_priority=tuple(split.get("group_priority", SplitConfig.group_priority)),
        holdout_min_units=int(split.get("holdout_min_units", 3)),
        holdout_species_per_split=int(split.get("holdout_species_per_split", 2)),
        val_fraction=float(split.get("val_fraction", 0.2)),
        test_fraction=float(split.get("test_fraction", 0.2)),
        ignore_labels=tuple(split.get("ignore_labels", ())),
    )


def run_stage(config_path: Path, force: bool = False) -> Path:
    """Read observations and write split artifacts plus an auditable stage log.

    Inputs are the YAML config and its ``observations_path`` (or the default
    artifact path).  Outputs are Contract §7.3 parquet/CSV/summary files and
    ``artifacts/<dataset_id>/logs/split.json``.  Existing fresh outputs are
    retained unless ``force`` is requested.
    """
    raw = yaml.safe_load(config_path.read_text())
    dataset_id = str(raw["dataset_id"])
    artifact_dir = Path(raw.get("artifact_dir", "artifacts")) / dataset_id
    observations_path = Path(raw.get("observations_path", artifact_dir / "observations.parquet"))
    output_path = artifact_dir / "splits.parquet"
    if output_path.exists() and not force and output_path.stat().st_mtime >= observations_path.stat().st_mtime:
        return output_path

    started = time.time()
    observations = pd.read_parquet(observations_path)
    result = build_splits(observations, _config_from_mapping(raw))
    artifact_dir.mkdir(parents=True, exist_ok=True)
    result.splits.to_parquet(output_path, index=False)
    split_csv = Path("configs/splits") / f"{dataset_id}_splits.csv"
    split_csv.parent.mkdir(parents=True, exist_ok=True)
    result.splits.to_csv(split_csv, index=False)
    (artifact_dir / "splits_summary.json").write_text(json.dumps(result.summary, indent=2, default=str) + "\n")
    logs = artifact_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "split.json").write_text(
        json.dumps(
            {
                "started": started,
                "finished": time.time(),
                "seconds": round(time.time() - started, 3),
                "n_in": len(observations),
                "n_out": len(result.splits),
                "warnings": result.summary["warnings"],
                "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
            },
            indent=2,
        )
        + "\n"
    )
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create grouped Canopy splits")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Accepted for stage API compatibility; splitting uses all rows.")
    args = parser.parse_args()
    if args.limit is not None:
        raise SystemExit("split does not accept --limit because it can invalidate group boundaries")
    print(run_stage(args.config, force=args.force))


if __name__ == "__main__":
    main()
