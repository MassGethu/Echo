"""Load the clean Ghost tables written by ``canopy.ghost.clean`` (CONTRACT.md section 10.3)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from canopy.common.config import Config
from canopy.common.io import table_path

CLEAN_TABLES = ("ghost_sites", "ghost_species", "ghost_surveys", "ghost_detections", "ghost_habitat")


@dataclass
class GhostData:
    """The clean tables. ``truth`` holds CAL sites only, or is empty when not loaded."""

    sites: pd.DataFrame
    species: pd.DataFrame
    surveys: pd.DataFrame
    detections: pd.DataFrame
    habitat: pd.DataFrame
    truth: pd.DataFrame

    def cal_sites(self) -> list[str]:
        return sorted(self.sites.loc[self.sites["site_set"] == "CAL", "site_id"])

    def blind_sites(self) -> list[str]:
        return sorted(self.sites.loc[self.sites["site_set"] == "BLIND", "site_id"])

    def truth_for(self, sites) -> pd.DataFrame:
        """Truth rows for ``sites`` only. Use this so held-out CAL sites stay hidden."""
        return self.truth[self.truth["site_id"].isin(set(sites))].copy()


def load_data(cfg: Config, with_truth: bool = True) -> GhostData:
    """Read the clean tables. Raises ``FileNotFoundError`` if ``clean`` has not run."""
    missing = [t for t in CLEAN_TABLES if not table_path(cfg, t).is_file()]
    if missing:
        raise FileNotFoundError(f"run the clean stage first; missing {', '.join(missing)} in {cfg.artifacts}")
    frames = {t.removeprefix("ghost_"): pd.read_parquet(table_path(cfg, t)) for t in CLEAN_TABLES}
    truth_path = table_path(cfg, "ghost_truth")
    if with_truth and truth_path.is_file():
        truth = pd.read_parquet(truth_path)
    else:
        truth = pd.DataFrame({"site_id": [], "species_id": [], "wave": [], "occupied": []})
    return GhostData(truth=truth, **frames)
