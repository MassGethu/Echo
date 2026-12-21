"""Coordinate generation for the read-only regional SVGs."""
from itertools import groupby

import pandas as pd

COLUMNS = ("naive_rate", "psi_mean", "psi_low", "psi_high")
REPLAY_COLUMNS = dict(zip((*COLUMNS, "replay_raw"),
                          ("observed_raw", "corrected", "corrected_low", "corrected_high", "replay_raw")))


def _y(value):
    return 134 - 110 * float(value)


def _point(x, y):
    return f"{x},{y:.2f}"


def _segments(points, *fields):
    groups = groupby(points, key=lambda point: all(point[field] is not None for field in fields))
    return [list(group) for present, group in groups if present]


def region_chart(region: str, rows: pd.DataFrame, waves: tuple[str, ...], replay: dict | None = None) -> dict:
    """Describe the plot and an accessible table without bridging missing values."""
    points = []
    for i, (wave, row) in enumerate(rows.iterrows()):
        point = {"x": 45 + 75 * i, "wave": wave, **{
            key: row[key] if pd.notna(row[key]) else None for key in COLUMNS
        }, "replay_raw": None}
        # Use the observed and corrected values paired with a replay when supplied.
        replay_wave = (replay or {}).get(wave) or {}
        point.update({key: replay_wave[source] for key, source in REPLAY_COLUMNS.items()
                      if source in replay_wave})
        points.append(point)
    bounds = []
    for segment in _segments(points, "psi_low", "psi_high"):
        upper = [_point(point["x"], _y(point["psi_high"])) for point in segment]
        lower = [_point(point["x"], _y(point["psi_low"])) for point in reversed(segment)]
        if len(segment) == 1:
            x = segment[0]["x"]
            upper = [_point(x - 3, _y(segment[0]["psi_high"])), _point(x + 3, _y(segment[0]["psi_high"]))]
            lower = [_point(x + 3, _y(segment[0]["psi_low"])), _point(x - 3, _y(segment[0]["psi_low"]))]
        bounds.append(" ".join(upper + lower))
    series = []
    for field, key in (("naive_rate", "raw"), ("psi_mean", "corrected"), ("replay_raw", "replay")):
        segments = _segments(points, field)
        if not segments:
            continue
        xy = [[(point["x"], _y(point[field])) for point in segment] for segment in segments]
        series.append({"key": key, "paths": [" ".join(_point(x, y) for x, y in group) for group in xy],
                       "dots": [{"x": x, "y": f"{y:.2f}"} for group in xy for x, y in group]})
    values = [{key: value * 100 if key in REPLAY_COLUMNS and value is not None else value
               for key, value in point.items()} for point in points]
    last = (replay or {}).get("W3") or {}
    observed, unchanged = last.get("observed_raw"), last.get("replay_raw")
    gap = None if observed is None or unchanged is None else round(100 * (observed - unchanged), 1)
    return {"region": region, "series": series, "bounds": bounds, "values": values,
            "has_replay": any(point["replay_raw"] is not None for point in points), "gap": gap,
            "gap_size": None if gap is None else abs(gap),
            "points": points, "ticks": [(24, "100%"), (79, "50%"), (134, "0%")],
            "change_x": points[waves.index("W2")]["x"]}
