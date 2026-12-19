"""Find audio and images that record the same event (DATA.md section 4)."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from .values import has_clock

SAME_PLACE_M = 50.0


def _groups(keys: list[str | None], modality: list[str]) -> list[str | None]:
    """Keep only the keys whose group holds both audio and images."""
    kinds = defaultdict(set)
    for key, kind in zip(keys, modality):
        if key is not None:
            kinds[key].add(kind)
    return [k if k is not None and {"audio", "image"} <= kinds[k] else None for k in keys]


def by_id(rows: list[dict]) -> list[str | None]:
    """Link rows that share an event id."""
    keys = [f"id:{r['event_id']}" if r["event_id"] and r["readable"] else None for r in rows]
    return _groups(keys, [r["modality"] for r in rows])


def by_site_time(rows: list[dict], window_s: float) -> list[str | None]:
    """Attach each image to the nearest recording at the same place and time.

    Each recording is its own group. Joining neighbours in a chain would merge a
    whole day at a busy camera into one event. Dates without a time are skipped:
    they would all fall at midnight and link things hours apart.
    """
    def usable(row: dict, modality: str) -> bool:
        return row["modality"] == modality and row["readable"] and row["timestamp"] is not None \
            and has_clock(row["timestamp_raw"])

    audio = [i for i, r in enumerate(rows) if usable(r, "audio")]
    keys: list[str | None] = [None] * len(rows)
    if not audio:
        return keys
    column = lambda name: np.array([np.nan if rows[i][name] is None else rows[i][name] for i in audio], float)  # noqa: E731
    start = np.array([rows[i]["timestamp"].timestamp() for i in audio])
    end, lat, lon = start + np.nan_to_num(column("duration_s")), column("lat"), column("lon")
    sites = np.array([rows[i]["site_id"] or "" for i in audio], dtype=object)
    for i, row in enumerate(rows):
        if not usable(row, "image"):
            continue
        here = (sites == row["site_id"]) if row["site_id"] else np.zeros(len(audio), bool)
        if row["lat"] is not None:
            north = (lat - row["lat"]) * 111_320
            east = (lon - row["lon"]) * 111_320 * np.cos(np.radians(row["lat"]))
            here = here | (np.hypot(north, east) <= SAME_PLACE_M)  # NaN compares as False
        when = row["timestamp"].timestamp()
        gap = np.where(here, np.maximum(0, np.maximum(start - when, when - end)), np.inf)
        best = int(gap.argmin())
        if gap[best] <= window_s:
            key = f"time:{rows[audio[best]]['obs_id']}"
            keys[i] = keys[audio[best]] = key
    return keys


def link(rows: list[dict], method: str, window_s: float) -> list[str | None]:
    """Link key per row. ``auto`` uses the first method that links audio to images."""
    none: list[str | None] = [None] * len(rows)
    if method == "none":
        return none
    if method in ("auto", "id") and (any(keys := by_id(rows)) or method == "id"):
        return keys
    return by_site_time(rows, window_s)


def summary(observations: pd.DataFrame) -> dict:
    """Linkage section of the profile, with groups for a person to inspect."""
    linked = observations[observations["link_key"].notna()]
    groups = linked.groupby("link_key")
    columns = ["modality", "rel_path", "site_id", "timestamp_raw"]
    samples = [{"link_key": key, "members": [
        {c: None if pd.isna(v) else v for c, v in member.items()} for member in group[columns].head(6).to_dict("records")
    ]} for key, group in list(groups)[:5]]
    kinds = groups["modality"].nunique()
    method = linked["link_key"].iat[0].split(":", 1)[0] if len(linked) else "none"
    return {"method_used": {"id": "id", "time": "site_time"}.get(method, "none"), "n_link_groups": int(len(kinds)),
            "n_multimodal_groups": int((kinds > 1).sum()), "n_linked_observations": int(len(linked)), "samples": samples}
