"""Detection-corrected occupancy and trends for the Ghost Population challenge."""

from canopy.common import Config, read_json, write_json, write_table
from canopy.ghost import load_data

from .model import fit
from .replay import replay_report
from .summary import region_trends, trends

__all__ = ["fit", "region_trends", "run", "trends"]


def run(cfg: Config) -> None:
    """Read clean Ghost tables, fit on CAL truth and write occupancy, trends and the reference-design replay."""
    data = load_data(cfg)
    model = fit(data, cfg, data.cal_sites())
    occupancy = model.predict(data, data.sites["site_id"].tolist())
    site_summary = trends(occupancy, cfg)
    region_summary = region_trends(occupancy, data, cfg)
    clean_timestamp = read_json(cfg.artifacts / "cleaning_report.json")["created_at"]
    replay = replay_report(data, cfg, model, occupancy, region_summary, clean_timestamp)
    # The contract parquet contains only the published columns, without in-memory joint draws.
    occupancy.attrs.clear()
    write_table(cfg, "ghost_occupancy", occupancy)
    write_table(cfg, "ghost_trends", site_summary)
    write_table(cfg, "ghost_region_trends", region_summary)
    write_json(cfg.artifacts / "ghost_replay.json", replay)
