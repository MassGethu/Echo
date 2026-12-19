"""Make an unassigned ESC-50 observations fixture while ingestion is unavailable."""

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha1
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import yaml


SCHEMA = pa.schema([
    ("obs_id", pa.string()), ("dataset_id", pa.string()), ("modality", pa.string()),
    ("rel_path", pa.string()), ("file_sha1", pa.string()), ("file_format", pa.string()),
    ("readable", pa.bool_()), ("read_error", pa.string()), ("duration_s", pa.float64()),
    ("sample_rate", pa.int64()), ("channels", pa.int64()), ("width", pa.int64()),
    ("height", pa.int64()), ("timestamp", pa.timestamp("us", tz="UTC")),
    ("timestamp_raw", pa.string()), ("site_id", pa.string()), ("session_id", pa.string()),
    ("lat", pa.float64()), ("lon", pa.float64()), ("elevation_m", pa.float64()),
    ("habitat", pa.string()), ("env_json", pa.string()), ("label_raw", pa.string()),
    ("label", pa.string()), ("label_source", pa.string()), ("label_conflict", pa.bool_()),
    ("is_noise_label", pa.bool_()), ("duplicate_of", pa.string()), ("link_key", pa.string()),
])


def main() -> None:
    """Write the configured observations fixture from extracted ESC-50 metadata."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--include-corrupt", action="store_true")
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text())
    root = Path(config["root"])
    dataset = config["dataset_id"]
    rows = []
    if args.include_corrupt:
        path = root / ".aud02_fixture/unreadable.wav"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"intentionally undecodable fixture\n")
        # Reported readable so the stage's independent decoding is exercised.
        rows.append({"rel_path": path.relative_to(root).as_posix(), "label_source": "none"})
    paths = {p.name: p.relative_to(root).as_posix()
             for pattern in config["files"]["audio_glob"] for p in root.glob(pattern)}
    for table in config["tables"]:
        with (root / table["path"]).open(newline="") as stream:
            for record in csv.DictReader(stream):
                columns = table["columns"]
                label = record[columns["label"]]
                timestamp = record.get(columns.get("timestamp")) or None
                timezone_local = ZoneInfo(table["timezone"])
                latitude = record.get(columns.get("lat")) or None
                longitude = record.get(columns.get("lon")) or None
                rows.append({
                    "rel_path": paths[record[table["file_key"]]],
                    "label": label,
                    "label_raw": label,
                    "label_source": "table",
                    "session_id": record[columns["session_id"]],
                    "is_noise_label": label in config["labels"]["noise_labels"],
                    "timestamp_raw": timestamp,
                    "timestamp": datetime.fromisoformat(timestamp).replace(
                        tzinfo=timezone_local
                    ).astimezone(timezone.utc) if timestamp else None,
                    "site_id": record.get(columns.get("site_id")) or None,
                    "lat": float(latitude) if latitude else None,
                    "lon": float(longitude) if longitude else None,
                })
    for row in rows:
        path = root / row["rel_path"]
        row.update(
            obs_id=sha1(f"{dataset}/{row['rel_path']}".encode()).hexdigest()[:16],
            dataset_id=dataset, modality="audio", readable=True, label_conflict=False,
            file_sha1=sha1(path.read_bytes()).hexdigest(),
            file_format="wav" if row["label_source"] == "table" else None,
        )
    target = Path("artifacts") / dataset / "observations.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        metadata = pq.read_schema(target).metadata or {}
        if metadata.get(b"canopy_fixture") != b"aud02":
            parser.error(f"refusing to overwrite existing ingestion output: {target}")
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA.with_metadata({
        "canopy_fixture": "aud02",
    })), target)
    print(f"{target}: {len(rows)} unassigned observations")


if __name__ == "__main__":
    main()
