"""Profile stage: ``python -m canopy.ingest.profile --config configs/<name>.yaml``.

Reads ``observations.parquet`` and writes ``profile.json`` and ``profile.md``.
"""
from __future__ import annotations

import pandas as pd

from canopy.common import (
    Config, is_fresh, load_config, read_json, read_table, stage_parser, stage_run, table_path, utc_now, write_json,
    write_text,
)

from .linkage import summary
from .values import has_clock

CONTEXT = ["timestamp", "site_id", "session_id", "lat", "elevation_m", "habitat", "env_json", "label"]


def _counts(values: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in values.value_counts().items()}


def _iso(stamp: pd.Timestamp) -> str | None:
    return None if pd.isna(stamp) else stamp.isoformat()


def build_profile(cfg: Config, obs: pd.DataFrame, ingest_warnings: list[str]) -> dict:
    """Summary of one dataset. Coordinates are rounded: exact places can be sensitive."""
    files = obs[obs["modality"] != "table"]
    labels = _counts(obs.loc[obs["duplicate_of"].isna() & obs["readable"], "label"])
    times, dated = obs["timestamp"].dropna(), obs[obs["timestamp"].notna()]
    clocked = sum(map(has_clock, dated["timestamp_raw"]))
    warnings = list(ingest_warnings)
    if len(dated) > clocked:
        warnings.append(f"{len(dated) - clocked} timestamp(s) hold only a date; their hour is not real")
    if len(obs) and not labels:
        warnings.append("no labels found")
    place = obs.dropna(subset=["lat", "lon"])
    return {
        "dataset_id": cfg.dataset_id, "created_at": utc_now(), "n_observations": len(obs),
        "by_modality": {kind: {
            "n": len(rows), "readable": int(rows["readable"].sum()), "formats": _counts(rows["file_format"]),
            "duplicates": int(rows["duplicate_of"].notna().sum()), "hours": round(float(rows["duration_s"].sum()) / 3600, 3),
            "missing_rate": {c: round(float(rows[c].isna().mean()), 4) for c in CONTEXT},
        } for kind, rows in obs.groupby("modality")},
        "unreadable": files.loc[~files["readable"], ["rel_path", "read_error"]].head(20).to_dict("records"),
        "labels": {"n_labels": len(labels), "counts": labels, "conflicts": int(obs["label_conflict"].sum()),
                   "noise_observations": int(obs["is_noise_label"].eq(True).sum())},
        "time": {"first": _iso(times.min()), "last": _iso(times.max()), "n_dated": len(dated), "n_with_clock_time": clocked},
        "place": {"n_sites": int(obs["site_id"].nunique()), "n_sessions": int(obs["session_id"].nunique()),
                  "largest_sites": dict(list(_counts(obs["site_id"]).items())[:10]),
                  "lat_range": [round(float(v), 1) for v in (place["lat"].min(), place["lat"].max())] if len(place) else None,
                  "lon_range": [round(float(v), 1) for v in (place["lon"].min(), place["lon"].max())] if len(place) else None},
        "linkage": {"method_configured": cfg["linkage"]["method"], **summary(obs)},
        "warnings": warnings,
    }


def _table(header: list[str], rows: list[list]) -> list[str]:
    clean = lambda cell: str("" if cell is None else cell).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header),
            *("| " + " | ".join(map(clean, row)) + " |" for row in rows), ""]


def to_markdown(p: dict) -> str:
    """Human-readable profile."""
    out = [f"# Data profile: {p['dataset_id']}", "", f"{p['n_observations']} observations. Written {p['created_at']}.", "",
           "## Check these first", "", *([f"- {w}" for w in p["warnings"]] or ["- Nothing to report."]), "", "## Files", ""]
    kinds = p["by_modality"]
    out += _table(["Kind", "Observations", "Readable", "Duplicates", "Hours of audio", "Formats"], [
        [k, v["n"], v["readable"], v["duplicates"], v["hours"] if k == "audio" else "",
         ", ".join(f"{f} {n}" for f, n in v["formats"].items())] for k, v in kinds.items()])
    if p["unreadable"]:
        out += ["Files that cannot be decoded (first 20):", ""]
        out += _table(["File", "Error"], [[u["rel_path"], u["read_error"]] for u in p["unreadable"]])
    out += ["## Missing metadata", ""]
    out += _table(["Field", *kinds], [[c, *(f"{v['missing_rate'][c]:.0%}" for v in kinds.values())] for c in CONTEXT])
    labels, counts = p["labels"], list(p["labels"]["counts"].items())
    out += ["## Labels", "", f"{labels['n_labels']} labels, {labels['conflicts']} conflicts, "
            f"{labels['noise_observations']} noise observations. Counts leave out duplicates and unreadable files.", ""]
    out += _table(["Most common", "n"], counts[:20])
    if len(counts) > 20:
        out += _table(["Least common", "n"], counts[20:][-10:])
    time, place, linked = p["time"], p["place"], p["linkage"]
    out += ["## Time and place", "",
            f"- Dated: {time['n_dated']}, of which {time['n_with_clock_time']} with a time of day",
            f"- First and last (UTC): {time['first'] or 'none'} to {time['last'] or 'none'}",
            f"- Sites: {place['n_sites']}. Sessions: {place['n_sessions']}",
            f"- Area, rounded: latitude {place['lat_range']}, longitude {place['lon_range']}" if place["lat_range"] else "- No coordinates", "",
            "## Linked audio and images", "",
            f"Method: {linked['method_used']} (configured: {linked['method_configured']}). "
            f"{linked['n_multimodal_groups']} groups, {linked['n_linked_observations']} observations.", ""]
    if linked["samples"]:
        out += ["**A person must check these groups before linked fusion is used:**", ""]
        out += _table(["Group", "Kind", "File", "Site", "Time as given"], [
            [g["link_key"], m["modality"], m["rel_path"], m["site_id"], m["timestamp_raw"]]
            for g in linked["samples"] for m in g["members"]])
    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> None:
    """Write ``profile.json`` and ``profile.md``."""
    args = stage_parser("Profile an ingested dataset").parse_args(argv)
    cfg = load_config(args.config)
    source, log = table_path(cfg, "observations"), cfg.artifacts / "logs" / "ingest.json"
    outputs = [cfg.artifacts / "profile.json", cfg.artifacts / "profile.md"]
    if not source.is_file():
        raise SystemExit(f"{source} not found; run canopy.ingest.stage first")
    if not args.force and is_fresh(outputs, [cfg.path, source, log]):
        print(f"[profile] {cfg.dataset_id}: up to date")
        return
    with stage_run(cfg, "profile") as run:
        obs = read_table(cfg, "observations")
        run.n_in = len(obs)
        profile = build_profile(cfg, obs, read_json(log)["warnings"] if log.is_file() else [])
        write_json(outputs[0], profile)
        write_text(outputs[1], to_markdown(profile))
        run.n_out = len(outputs)


if __name__ == "__main__":
    main()
