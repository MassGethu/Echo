"""Build a resumable, deduplicated regional Xeno-canto audio collection."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

import numpy as np
import requests
from requests.adapters import HTTPAdapter
import soundfile as sf
from urllib3.util import Retry
import yaml

from canopy.common import write_json, write_text
from scripts.download_xeno_canto import XC, _get, _timestamp


FIELDS = ["filename", "species", "recording_id", "recordist", "date", "time", "timestamp",
          "site_id", "lat", "lon", "quality", "license", "source_url", "recordist_date"]
PRIORITY = ("Psilopogon haemacephalus", "Centropus sinensis")
LICENCE = re.compile(r"/licenses/(?:by|by-nc|by-sa|by-nc-sa)/(?:[1-4]\.0|2\.5)(?:/[a-z]{2})?/?")
SPECIES = re.compile(r"[A-Za-z]+(?: [A-Za-z.-]+)+")


def _session():
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=2, backoff_factor=1, status_forcelist=(429, 502, 503, 504),
    )))
    return session


def _day(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


def _species(path):
    with path.open(newline="", encoding="utf-8") as source:
        rows = [row for row in csv.DictReader(source) if row["class"] in {"Aves", "Amphibia"}]
    names = [row["scientific_name"] for row in rows]
    if len(names) != len(set(names)) or any(not SPECIES.fullmatch(name) for name in names):
        raise ValueError("reference list must contain unique, valid species names")
    return sorted(rows, key=lambda row: (
        PRIORITY.index(row["scientific_name"]) if row["scientific_name"] in PRIORITY else 2,
        int(row["recording_count"] or 0) != 0,
    ))


def _catalogue(session, key, target, names, box, cutoff):
    descriptor = [names, box, cutoff.isoformat()]
    if target.is_file():
        saved = json.loads(target.read_text())
        if saved["query"] == descriptor:
            return saved["records"]
    records = {}
    accepted = {name.casefold() for name in names}
    for name in names:
        for recent in ("", f' year:">{cutoff.year - 1}"'):
            page = 1
            while True:
                payload = _get(session, f"{XC}/api/3/recordings", key, {
                    "query": f'sp:"{name}" box:{box}{recent}', "page": page,
                }).json()
                for record in payload.get("recordings", []):
                    published_name = f"{record.get('gen')} {record.get('sp')}".casefold()
                    if published_name in accepted:
                        records[str(record["id"])] = record
                if page >= int(payload.get("numPages", 1)):
                    break
                page += 1
    write_json(target, {"query": descriptor, "records": records})
    return records


def _metadata(record, species):
    identifier = str(record["id"])
    day, time = record.get("date"), record.get("time")
    return {
        "filename": f"audio/{species}/XC{identifier}.wav",
        "species": species, "recording_id": identifier, "recordist": record.get("rec"),
        "date": day, "time": time, "timestamp": _timestamp(day, time), "site_id": record.get("loc"),
        "lat": record.get("lat"), "lon": record.get("lon"), "quality": record.get("q"),
        "license": urljoin("https://creativecommons.org", record.get("lic") or ""),
        "source_url": f"{XC}/{identifier}",
        "recordist_date": f"{record['rec']} | {day}" if _day(day) else None,
    }


def _allowed_licence(url):
    licence = urlsplit(urljoin("https://creativecommons.org", url or ""))
    return (
        (licence.scheme, licence.netloc) == ("https", "creativecommons.org")
        and LICENCE.fullmatch(licence.path) is not None
        and not (licence.query or licence.fragment)
    )


def _eligible(record):
    if not str(record["id"]).isdecimal() or not record.get("file") or not (record.get("rec") or "").strip():
        return "incomplete attribution or unavailable media"
    if not _allowed_licence(record.get("lic")):
        return "licence"
    length = re.fullmatch(r"(\d+):(\d{2})", record.get("length") or "")
    if length and int(length[1]) * 60 + int(length[2]) < 3:
        return "under 3 seconds"
    return None


def _download(record, key):
    try:
        with _session() as session:
            response = _get(session, urljoin(XC, record["file"]), key)
            with sf.SoundFile(BytesIO(response.content)) as source:
                rate = source.samplerate
                samples = source.read(frames=rate * 60, dtype="int16", always_2d=True)
    except (RuntimeError, ValueError, sf.LibsndfileError) as error:
        if isinstance(error, RuntimeError) and ("HTTP 429" in str(error) or "request failed" in str(error)):
            raise
        return "media or decode error", None
    if len(samples) < 3 * rate:
        return "under 3 seconds", None
    result = BytesIO()
    sf.write(result, samples, rate, format="WAV", subtype="PCM_16")
    return None, result.getvalue()


def _digest(data):
    with sf.SoundFile(BytesIO(data)) as handle:
        digest = sha256(f"{handle.samplerate}:{handle.channels}:".encode())
        for block in handle.blocks(blocksize=65536, dtype="int16", always_2d=True):
            digest.update(np.asarray(block, dtype="<i2").tobytes())
        return digest.hexdigest()


def _csv_text(rows):
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _rank(record, people, days, cutoff):
    person = record["rec"].strip().casefold()
    day = _day(record.get("date"))
    return (
        not (day and day >= cutoff), people[person], days[day] if day else float("inf"),
        {"A": 0, "B": 1}.get(record.get("q"), 2), int(record["id"]),
    )


def _write_config(root, target):
    config = {
        "dataset_id": "nilgiris_regional_audio", "root": str(root), "device": "cpu",
        "files": {"audio_glob": ["audio/*/*.wav"], "image_glob": [], "label_from": "table"},
        "tables": [{
            "path": "recordings.csv", "file_key": "filename",
            "columns": {"label": "species", "session_id": "recordist_date", "timestamp": "timestamp",
                        "site_id": "site_id", "lat": "lat", "lon": "lon"},
            "extra_columns": ["recordist", "recording_id", "date", "time", "quality", "license", "source_url"],
            "timezone": "Asia/Kolkata",
        }],
        "linkage": {"method": "none"},
    }
    write_text(target, yaml.safe_dump(config, sort_keys=False))


def main() -> None:
    """Import existing clips, select diverse recordings and report the saved collection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--species-list", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--existing", type=Path, action="append", default=[])
    parser.add_argument("--box", required=True)
    parser.add_argument("--target", type=int, choices=(10, 40), required=True)
    parser.add_argument("--recent-from", type=date.fromisoformat, required=True)
    parser.add_argument("--max-bytes", type=int, default=6_000_000_000)
    parser.add_argument("--output-config", type=Path, required=True)
    args = parser.parse_args()
    if not 0 < args.max_bytes <= 6_000_000_000:
        parser.error("--max-bytes must be positive and at most 6000000000")
    taxa = _species(args.species_list)
    aliases = {row["scientific_name"]: list(dict.fromkeys(
        [row["scientific_name"], *json.loads(row["source_names"] or "[]")]
    )) for row in taxa}
    canonical = {alias.casefold(): name for name, values in aliases.items() for alias in values}
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    state = root.with_name(f".{root.name}-checkpoint")
    (state / "catalogue").mkdir(parents=True, exist_ok=True)
    metadata = root / "recordings.csv"
    progress = state / "rejected.json"
    rejected = json.loads(progress.read_text()) if progress.is_file() else {}
    rows, identifiers, digests = [], set(), set()
    used_bytes = sum(path.stat().st_size for path in root.rglob("*.wav"))

    def reject(identifier, reason):
        rejected[identifier] = reason
        write_json(progress, rejected)

    def retain(row, data):
        nonlocal used_bytes
        identifier = row["recording_id"]
        digest = _digest(data)
        if digest in digests:
            reject(identifier, "exact duplicate audio")
            return True
        path = root / row["filename"]
        previous = path.stat().st_size if path.is_file() else 0
        next_csv = _csv_text([*rows, row])
        if used_bytes - previous + len(data) + len(next_csv.encode("utf-8")) > args.max_bytes:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        staged = path.with_suffix(".part")
        staged.write_bytes(data)
        staged.replace(path)
        used_bytes += len(data) - previous
        rows.append(row)
        identifiers.add(identifier)
        digests.add(digest)
        write_text(metadata, next_csv)
        return True

    if metadata.exists():
        with metadata.open(newline="", encoding="utf-8") as source:
            rows.extend(csv.DictReader(source))
        if used_bytes + metadata.stat().st_size > args.max_bytes:
            raise ValueError("existing collection exceeds the requested byte budget")
        for row in rows:
            identifiers.add(row["recording_id"])
            digests.add(_digest((root / row["filename"]).read_bytes()))
    for subset in args.existing:
        with (subset / "recordings.csv").open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                identifier = row["recording_id"]
                name = canonical.get(row["species"].casefold())
                if not name or identifier in identifiers or identifier in rejected:
                    continue
                if (not identifier.isdecimal() or row["filename"] != f"XC{identifier}.wav"
                    or row["source_url"] != f"{XC}/{identifier}" or not row["recordist"].strip()):
                    reject(identifier, "incomplete attribution or unavailable media")
                    continue
                if not _allowed_licence(row["license"]):
                    reject(identifier, "licence")
                    continue
                path = subset / "audio" / row["filename"]
                info = sf.info(path)
                if info.frames < 3 * info.samplerate:
                    reject(identifier, "under 3 seconds")
                    continue
                row.update(species=name, filename=f"audio/{name}/XC{identifier}.wav",
                           recordist_date=f"{row['recordist']} | {row['date']}" if _day(row["date"]) else None)
                if not retain(row, path.read_bytes()):
                    break
    if not metadata.exists():
        write_text(metadata, _csv_text(rows))
    _write_config(root, args.output_config)

    key = next((line.partition("=")[2].strip().strip('"').strip("'")
                for line in Path(".env").read_text().splitlines()
                if line.startswith("XENO_CANTO_API_KEY=")), "")
    if not key:
        parser.error("set XENO_CANTO_API_KEY in .env")

    catalogues = {}
    limit_reached = False
    with _session() as session, ThreadPoolExecutor(max_workers=4) as pool:
        for index, reference in enumerate(taxa, 1):
            name = reference["scientific_name"]
            records = _catalogue(session, key, state / "catalogue" / f"{name}.json",
                                 aliases[name], args.box, args.recent_from)
            catalogues[name] = len(records)
            current = [row for row in rows if row["species"] == name]
            people = Counter(row["recordist"].strip().casefold() for row in current)
            days = Counter(_day(row["date"]) for row in current)
            candidates = []
            for identifier, record in records.items():
                if identifier in identifiers or identifier in rejected:
                    continue
                reason = _eligible(record)
                if reason:
                    reject(identifier, reason)
                else:
                    candidates.append(record)
            count = len(current)
            while candidates and count < args.target and not limit_reached:
                batch = []
                for _ in range(min(4, args.target - count, len(candidates))):
                    record = min(candidates, key=lambda item: _rank(item, people, days, args.recent_from))
                    candidates.remove(record)
                    batch.append(record)
                    people[record["rec"].strip().casefold()] += 1
                    days[_day(record.get("date"))] += 1
                for record, (reason, data) in zip(batch, pool.map(lambda item: _download(item, key), batch)):
                    identifier = str(record["id"])
                    if reason:
                        reject(identifier, reason)
                    elif not retain(_metadata(record, name), data):
                        limit_reached = True
                        break
                    count += identifier in identifiers
            recent = sum(row["species"] == name and (_day(row["date"]) or date.min) >= args.recent_from for row in rows)
            print(f"{index}/{len(taxa)} {name}: {count} clips, {recent} recent, {len(records)} API candidates", flush=True)
            if limit_reached:
                print(f"Stopped before exceeding the {args.max_bytes}-byte collection budget.", flush=True)
                break

    report = {
        "target": args.target, "wav_bytes": used_bytes,
        "collection_bytes": used_bytes + metadata.stat().st_size, "limit_reached": limit_reached,
        "species": {name: {
            "total": sum(row["species"] == name for row in rows),
            "recent": sum(row["species"] == name and (_day(row["date"]) or date.min) >= args.recent_from for row in rows),
            "api_candidates": catalogues.get(name),
        } for name in aliases},
        "skipped": dict(Counter(rejected.values())),
    }
    write_json(state / f"report-{args.target}.json", report)
    print(f"{len(rows)} clips, {used_bytes} WAV bytes, skipped {report['skipped']}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
