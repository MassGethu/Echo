"""Create the small, seeded Contract §7.1 observations fixture for BRN-01."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


FIXTURE_PATH = Path(__file__).with_name("observations.parquet")


def _row(index: int, *, label: str | None, session: str, duplicate_of: str | None = None, noise: bool | None = False, readable: bool = True) -> dict[str, object]:
    """Return a full Contract §7.1 row with intentional nulls preserved."""
    return {
        "obs_id": f"obs{index:012d}",
        "dataset_id": "brain_fixture_v1",
        "modality": "audio" if index % 2 else "image",
        "rel_path": f"raw/{session}/item-{index}.wav",
        "file_sha1": f"sha1-{index:08d}",
        "file_format": "wav",
        "readable": readable,
        "read_error": None if readable else "fixture decode error",
        "duration_s": 5.0 if index % 2 else None,
        "sample_rate": 32000 if index % 2 else None,
        "channels": 1 if index % 2 else None,
        "width": None if index % 2 else 640,
        "height": None if index % 2 else 480,
        "timestamp": pd.Timestamp("2026-12-19T12:00:00Z") + pd.Timedelta(minutes=index),
        "timestamp_raw": f"2026-12-{(index % 9) + 1:02d}T12:00:00Z",
        "site_id": f"site-{index % 3}",
        "session_id": session,
        "lat": 11.4,
        "lon": 76.7,
        "elevation_m": 2200.0,
        "habitat": "shola",
        "env_json": '{"rain": false}',
        "label_raw": label,
        "label": label,
        "label_source": "table" if label else "none",
        "label_conflict": False,
        "is_noise_label": noise,
        "duplicate_of": duplicate_of,
        "link_key": None,
    }


def build_fixture(path: Path = FIXTURE_PATH) -> Path:
    """Write deterministic labelled, noise, unlabelled, duplicate and bad rows."""
    rows: list[dict[str, object]] = []
    index = 1
    for species in ("Aquila fasciata", "Buceros bicornis", "Elephas maximus", "Panthera tigris"):
        for group in range(3):
            rows.append(_row(index, label=species, session=f"{species[:3]}-{group}"))
            index += 1
    rows.append(_row(index, label="Aquila fasciata", session="duplicate-metadata", duplicate_of="obs000000000001"))
    index += 1
    for group in range(3):
        rows.append(_row(index, label="environmental_noise", session=f"noise-{group}", noise=True))
        index += 1
    rows.append(_row(index, label=None, session="unlabelled-0", noise=None))
    index += 1
    rows.append(_row(index, label="Aquila fasciata", session="bad-0", readable=False))
    frame = pd.DataFrame(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
    return path


if __name__ == "__main__":
    print(build_fixture())
