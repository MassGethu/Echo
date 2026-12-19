"""Read metadata tables and join their rows to files."""
from __future__ import annotations

import json
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable

import pandas as pd

from canopy.common import Config, ConfigError

from .values import Problems, env_value, number, text, timestamp_parser

Warn = Callable[[str], None]
FIELDS = ("timestamp", "timestamp_raw", "site_id", "session_id", "lat", "lon", "elevation_m", "habitat", "event_id")


def column_name(name: Any) -> str:
    """Normalised column name: trimmed, lower case, spaces to underscores."""
    return "_".join(str(name).strip().lower().split())


def _read_delimited(path: Path) -> pd.DataFrame:
    data = path.read_bytes()
    try:
        encoding, body = "utf-8-sig", data.decode("utf-8-sig")
    except UnicodeDecodeError:
        encoding, body = "cp1252", data.decode("cp1252", errors="replace")
    header = body.split("\n", 1)[0]
    separator = "\t" if path.suffix.lower() == ".tsv" else max(",;\t|", key=header.count)
    return pd.read_csv(path, sep=separator, dtype=str, keep_default_na=False, encoding=encoding,
                       encoding_errors="replace", skipinitialspace=True)


def _read_json(path: Path) -> pd.DataFrame:
    body = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        return pd.DataFrame([json.loads(line) for line in body.splitlines() if line.strip()], dtype=object)
    payload = json.loads(body)
    if isinstance(payload, dict):
        lists = [v for v in payload.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if len(lists) != 1:
            raise ConfigError(f"{path}: expected one list of records, found {len(lists)}; convert it to CSV first")
        payload = lists[0]
    return pd.DataFrame(payload, dtype=object)


def read_frame(path: Path, warn: Warn) -> pd.DataFrame:
    """Read CSV, TSV, XLSX, JSON, JSONL or Parquet with normalised column names."""
    if not path.is_file():
        raise ConfigError(f"table not found: {path}")
    kind = path.suffix.lower()
    if kind in {".csv", ".tsv", ".txt"}:
        frame = _read_delimited(path)
    elif kind in {".xlsx", ".xlsm"}:
        frame = pd.read_excel(path, dtype=object)
    elif kind in {".json", ".jsonl", ".ndjson"}:
        frame = _read_json(path)
    elif kind == ".parquet":
        frame = pd.read_parquet(path).astype(object)
    else:
        raise ConfigError(f"{path}: unsupported table type {kind!r}")
    frame.columns = [column_name(c) for c in frame.columns]
    repeated = frame.columns[frame.columns.duplicated()].unique().tolist()
    if repeated:
        warn(f"{path.name}: repeated column(s) {repeated}; the first of each is used")
        frame = frame.loc[:, ~frame.columns.duplicated()]
    return frame.reset_index(drop=True)


def read_records(cfg: Config, spec: dict, warn: Warn, problems: Problems) -> list[dict]:
    """Rows of one configured table, with parsed values. Exact duplicate rows are dropped."""
    frame = read_frame(cfg.root / spec["path"], warn)
    name = Path(spec["path"]).name
    wanted = {k: column_name(v) for k, v in spec["columns"].items() if v}
    keys = {k: column_name(spec[k]) for k in ("file_key", "id_key") if spec[k]}
    extra = [column_name(c) for c in spec["extra_columns"]]
    absent = sorted({*wanted.values(), *keys.values(), *extra} - set(frame.columns))
    if absent:
        raise ConfigError(f"{name}: column(s) {absent} not found; the table has {sorted(frame.columns)}")

    raw_labels = frame[wanted["label"]].tolist() if "label" in wanted else None
    for column in frame.columns:
        frame[column] = pd.Series([text(v) for v in frame[column]], dtype=object, index=frame.index)
    repeated = frame.duplicated()
    if repeated.any():
        warn(f"{name}: {int(repeated.sum())} duplicate row(s) dropped")

    times = frame[wanted["timestamp"]].tolist() if "timestamp" in wanted else []
    parse_time = timestamp_parser(times, spec["timestamp_format"], spec["timezone"], warn, f"{name}.timestamp")
    limits = {"lat": (-90.0, 90.0), "lon": (-180.0, 180.0), "elevation_m": (-500.0, 9000.0)}
    records = []
    for index, row in enumerate(frame.to_dict("records")):
        if repeated.iat[index]:
            continue
        get = lambda key: row[wanted[key]] if key in wanted else None  # noqa: E731
        record = {"table": spec["path"], "row_index": index, "file": row.get(keys.get("file_key")),
                  "event_id": row.get(keys.get("id_key")), "label_raw": None, "timestamp_raw": get("timestamp"),
                  "site_id": get("site_id"), "session_id": get("session_id"), "habitat": get("habitat"),
                  "env": {c: env_value(row[c]) for c in extra if row[c] is not None}}
        record["timestamp"] = problems.check(f"{name}.timestamp", get("timestamp"), parse_time(get("timestamp")))
        for key, (low, high) in limits.items():
            record[key] = problems.check(f"{name}.{key}", get(key), number(get(key), low, high))
        if record["lat"] is None or record["lon"] is None:
            record["lat"] = record["lon"] = None  # half a position is not a position
        elif record["lat"] == 0 and record["lon"] == 0:
            record["lat"] = record["lon"] = problems.check(f"{name}.lat/lon", "0, 0", None)
        if raw_labels is not None and isinstance(raw_labels[index], str) and raw_labels[index].strip():
            record["label_raw"] = raw_labels[index]
        elif raw_labels is not None:
            record["label_raw"] = get("label")
        records.append(record)
    return records


def _path_spelling(path: str) -> str:
    key = path.replace("\\", "/")
    while key.startswith("./"):
        key = key[2:]
    return key.strip("/")


def _path_key(path: str) -> str:
    """Comparable form of a path: forward slashes, one Unicode form, no case."""
    return unicodedata.normalize("NFC", _path_spelling(path)).casefold()


class FileIndex:
    """Find files by relative path, trailing path, name, or name without extension."""

    def __init__(self, rel_paths: Iterable[str]):
        self.exact: dict[str, list[str]] = defaultdict(list)
        self.names: dict[str, list[str]] = defaultdict(list)
        self.stems: dict[str, list[str]] = defaultdict(list)
        for rel in rel_paths:
            key = _path_key(rel)
            name = key.rsplit("/", 1)[-1]
            self.exact[key].append(rel)
            self.names[name].append(rel)
            self.stems[name.rsplit(".", 1)[0]].append(rel)

    def find(self, value: str) -> tuple[str | None, bool]:
        """Return ``(rel_path, ambiguous)``. Ambiguous names are never guessed."""
        spelling = _path_spelling(value)
        key = _path_key(value)
        candidates = self.exact.get(key)
        if candidates:
            spelled = [c for c in candidates if _path_spelling(c) == spelling]
            candidates = spelled or candidates
        else:
            name = key.rsplit("/", 1)[-1]
            candidates = self.names.get(name) or self.stems.get(name, [])
            if "/" in key and len(candidates) > 1:
                tail = [c for c in candidates if f"/{_path_key(c)}".endswith(f"/{key}") or f"/{key}".endswith(f"/{_path_key(c)}")]
                candidates = tail or candidates
            elif len(candidates) > 1:
                spelled = [c for c in candidates if c.rsplit("/", 1)[-1] == spelling]
                candidates = spelled or candidates
        return (candidates[0], False) if len(candidates) == 1 else (None, len(candidates) > 1)

    def by_stem(self, value: str) -> list[str]:
        """All files whose name without extension equals ``value``."""
        return self.stems.get(_path_key(value), [])


def _merge(target: dict, record: dict) -> None:
    """Fill gaps in ``target``; values that are already there win."""
    if target.get("timestamp") is None and record["timestamp_raw"] is not None:
        target["timestamp"], target["timestamp_raw"] = record["timestamp"], record["timestamp_raw"]
    if target.get("lat") is None:
        target["lat"], target["lon"] = record["lat"], record["lon"]
    for field in FIELDS:
        if target.get(field) is None:
            target[field] = record[field]
    target.setdefault("env", {}).update({k: v for k, v in record["env"].items() if k not in target["env"]})
    if record["label_raw"] is not None:
        target.setdefault("labels", []).append(record["label_raw"])


def join(cfg: Config, rel_paths: list[str], warn: Warn) -> tuple[dict[str, dict], list[dict]]:
    """Join all tables to files.

    Returns metadata per relative path and the rows that matched no file. Tables
    with a ``file_key`` go first, because tables with only an ``id_key`` need the
    event ids those bring. Without any, the id is compared with the file name.
    """
    index, problems = FileIndex(rel_paths), Problems()
    meta: dict[str, dict] = {}
    unmatched: list[dict] = []
    for spec in sorted(cfg["tables"], key=lambda t: t["file_key"] is None):
        name, seen, repeats, ambiguous, matched = Path(spec["path"]).name, set(), 0, 0, 0
        events = defaultdict(list)
        for rel, row in meta.items():
            if row.get("event_id"):
                events[row["event_id"]].append(rel)
        records = read_records(cfg, spec, warn, problems)
        for record in records:
            targets: list[str] = []
            if record["file"]:
                rel, unclear = index.find(record["file"])
                targets, ambiguous = [rel] if rel else [], ambiguous + unclear
            elif record["event_id"]:
                targets = events.get(record["event_id"]) or index.by_stem(record["event_id"])
            if not targets:
                unmatched.append(record)
                continue
            matched += 1
            for rel in targets:
                repeats += rel in seen
                seen.add(rel)
                _merge(meta.setdefault(rel, {}), record)
        print(f"  {name}: {matched} of {len(records)} rows matched {len(seen)} files")
        if spec["file_key"] or spec["id_key"]:
            if len(records) - matched:
                warn(f"{name}: {len(records) - matched} row(s) matched no file and are kept as table observations")
            if ambiguous:
                warn(f"{name}: {ambiguous} row(s) name a file that exists in several folders; not joined")
            if repeats:
                warn(f"{name}: {repeats} further row(s) describe a file already described; first values are kept")
    problems.report(warn)
    if cfg["tables"] and (bare := len(set(rel_paths) - set(meta))):
        warn(f"{bare} file(s) have no metadata row")
    return meta, unmatched
