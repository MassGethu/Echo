"""Ingest stage: ``python -m canopy.ingest.stage --config configs/<name>.yaml``."""
from __future__ import annotations

import json
import os
from collections import defaultdict

import numpy as np

from canopy.common import (
    Config, ConfigError, StageRun, file_obs_id, is_fresh, load_config, stage_parser, stage_run, table_obs_id,
    table_path, write_table,
)
from canopy.common.schemas import TABLES

from .files import MediaFile, discover, inspect_all, walk
from .labels import Labeller, path_labeller
from .linkage import link
from .tables import join

EMPTY = dict.fromkeys(TABLES["observations"])


def _spread(items: list, limit: int | None) -> list:
    """At most ``limit`` items spread over the list, so ``--limit`` is not all one folder."""
    if limit is None or len(items) <= limit:
        return items
    return [items[i] for i in np.linspace(0, len(items) - 1, limit).astype(int)] if limit > 0 else []


def _mark_duplicates(rows: list[dict], run: StageRun) -> None:
    """Point repeated bytes at their first file; differing labels are a conflict."""
    same = defaultdict(list)
    for row in rows:
        if row["file_sha1"]:
            same[row["file_sha1"]].append(row)
    copies = conflicts = 0
    for group in same.values():
        copies += len(group) - 1
        disagree = len({r["label"] for r in group if r["label"]}) > 1
        conflicts += disagree
        for i, row in enumerate(group):
            row["duplicate_of"] = group[0]["obs_id"] if i else None
            row["label_conflict"] = row["label_conflict"] or disagree
    if copies:
        run.warn(f"{copies} exact duplicate file(s)")
    if conflicts:
        run.warn(f"{conflicts} set(s) of identical files carry different labels")


def ingest(cfg: Config, run: StageRun, files: list[MediaFile], limit: int | None = None) -> list[dict]:
    """Build the rows of ``observations.parquet``."""
    meta, unmatched = join(cfg, [f.rel_path for f in files], run.warn)
    path_label, path_source = path_labeller(cfg)
    raw = [label for m in meta.values() for label in m.get("labels", [])]
    raw += [r["label_raw"] for r in unmatched if r["label_raw"]]
    raw += [label for f in files if (label := path_label(f.rel_path))]
    labeller = Labeller(cfg, raw, run.warn)

    chosen = [f for kind in ("audio", "image") for f in _spread([f for f in files if f.modality == kind], limit)]
    run.n_in = len(chosen)
    rows = []
    for file, facts in zip(chosen, inspect_all(cfg.root, chosen)):
        found = meta.get(file.rel_path, {})
        rows.append({**EMPTY, **facts, **{k: v for k, v in found.items() if k not in ("labels", "env")},
                     **labeller.resolve(found.get("labels", []), path_label(file.rel_path), path_source),
                     "obs_id": file_obs_id(cfg.dataset_id, file.rel_path), "modality": file.modality,
                     "rel_path": file.rel_path, "file_format": file.format, "env": found.get("env"),
                     "event_id": found.get("event_id")})
    _mark_duplicates(rows, run)
    for record in _spread(unmatched, limit):
        run.n_in += 1
        rows.append({**EMPTY, **{k: v for k, v in record.items() if k in EMPTY},
                     **labeller.resolve([record["label_raw"]] if record["label_raw"] else [], None, "none"),
                     "obs_id": table_obs_id(cfg.dataset_id, record["table"], record["row_index"]), "modality": "table",
                     # Nothing to decode, so nothing failed; CONTRACT 7.1 does not allow null here.
                     "readable": True, "env": record["env"], "event_id": record["event_id"]})

    for row, key in zip(rows, link(rows, cfg["linkage"]["method"], cfg["linkage"]["time_window_s"])):
        env = row.pop("env")
        row.pop("event_id")
        row.update(link_key=key, dataset_id=cfg.dataset_id,
                   env_json=json.dumps(env, ensure_ascii=False, sort_keys=True) if env else None)

    for count, message in (
        (sum(f.mismatch for f in chosen), "file(s) hold another kind of media than their extension says"),
        (sum(r["modality"] != "table" and not r["readable"] for r in rows), "file(s) cannot be decoded"),
        (sum(r["label_conflict"] for r in rows), "observation(s) have conflicting labels"),
    ):
        if count:
            run.warn(f"{count} {message}")
    return rows


def main(argv: list[str] | None = None) -> None:
    """Write ``observations.parquet`` unless it is newer than the config, tables and files."""
    args = stage_parser("Ingest raw files and metadata tables").parse_args(argv)
    cfg = load_config(args.config)
    if not cfg.root.is_dir():
        raise ConfigError(f"data folder not found: {cfg.root} (run from the repo root)")
    output = table_path(cfg, "observations")
    rel_paths, folders = walk(cfg.root)
    files = discover(cfg.root, rel_paths, cfg["files"]["audio_glob"], cfg["files"]["image_glob"])
    # Folder times reveal files that were deleted or copied in with an old date.
    inputs = [cfg.path, *folders, *(cfg.root / f.rel_path for f in files), *(cfg.root / t["path"] for t in cfg["tables"])]
    if cfg["taxonomy"] and cfg["taxonomy"]["path"]:
        inputs.append(cfg.root / cfg["taxonomy"]["path"])
    if not args.force and args.limit is None and is_fresh([output], inputs):
        print(f"[ingest] {cfg.dataset_id}: up to date")
        return
    with stage_run(cfg, "ingest") as run:
        if not files and not cfg["tables"]:
            raise ConfigError(f"no files in {cfg.root} match the globs and no tables are configured")
        rows = ingest(cfg, run, files, args.limit)
        write_table(cfg, "observations", rows)
        run.n_out = len(rows)
        if args.limit is not None:
            os.utime(output, (0, 0))  # a partial result must never count as up to date


if __name__ == "__main__":
    main()
