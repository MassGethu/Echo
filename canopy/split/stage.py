"""CLI stage for writing leakage-safe split artifacts."""
from __future__ import annotations

from pathlib import Path

from canopy.common import is_fresh, load_config, read_table, stage_parser, stage_run, write_json, write_table

from .splitter import build_splits


def run_stage(config_path: str | Path, force: bool = False) -> Path:
    """Write Contract §7.3 split artifacts from a shared validated config.

    Reads ``observations.parquet`` from the configured artifact directory and
    writes the split table, committed CSV, summary and standard stage log.
    """
    cfg = load_config(config_path)
    output = cfg.artifacts / "splits.parquet"
    source = cfg.artifacts / "observations.parquet"
    if not force and is_fresh([output], [cfg.path, source]):
        return output
    with stage_run(cfg, "split") as run:
        observations = read_table(cfg, "observations")
        run.n_in = len(observations)
        result = build_splits(observations, cfg)
        output = write_table(cfg, "splits", result.splits)
        csv_path = Path("configs/splits") / f"{cfg.dataset_id}_splits.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        result.splits.to_csv(csv_path, index=False)
        write_json(cfg.artifacts / "splits_summary.json", result.summary)
        run.n_out = len(result.splits)
        run.warnings.extend(result.summary["warnings"])
    return output


def main() -> None:
    parser = stage_parser("Create grouped Canopy splits")
    args = parser.parse_args()
    if args.limit is not None:
        raise SystemExit("split does not accept --limit because it can invalidate group boundaries")
    print(run_stage(args.config, force=args.force))


if __name__ == "__main__":
    main()
