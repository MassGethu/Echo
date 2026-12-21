"""Detection-corrected occupancy and trends for the Ghost Population challenge."""

from canopy.common import Config, write_table
from canopy.ghost import load_data

from .model import fit
from .summary import region_trends, trends

__all__ = ["fit", "region_trends", "run", "trends"]


def run(cfg: Config) -> None:
    """Read clean Ghost tables, fit on CAL truth and write the three occupancy artifacts."""
    data = load_data(cfg)
    occupancy = fit(data, cfg, data.cal_sites()).predict(data, data.sites["site_id"].tolist())
    site_summary = trends(occupancy, cfg)
    region_summary = region_trends(occupancy, data, cfg)
    # The contract parquet contains only the published columns, without in-memory joint draws.
    occupancy.attrs.clear()
    write_table(cfg, "ghost_occupancy", occupancy)
    write_table(cfg, "ghost_trends", site_summary)
    write_table(cfg, "ghost_region_trends", region_summary)
