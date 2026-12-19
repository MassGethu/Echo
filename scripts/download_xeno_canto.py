"""Download a bounded, attributed sample through the Xeno-canto v3 API."""

import argparse
import csv
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urljoin, urlsplit

import requests
import soundfile as sf
import yaml


XC = "https://xeno-canto.org"
FIELDS = [
    "filename", "species", "recording_id", "recordist", "date", "time",
    "timestamp", "site_id", "lat", "lon", "quality", "license", "source_url",
]


def _get(session, url, key, query=None):
    if (urlsplit(url).scheme, urlsplit(url).netloc) != ("https", "xeno-canto.org"):
        raise ValueError("unexpected Xeno-canto URL")
    params = {"key": key}
    if query is not None:
        params.update(query)
    try:
        response = session.get(url, params=params, timeout=35, allow_redirects=False)
    except requests.RequestException as error:
        raise RuntimeError(f"Xeno-canto request failed: {type(error).__name__}") from None
    if response.status_code != 200:
        raise RuntimeError(f"Xeno-canto API returned HTTP {response.status_code}")
    return response


def _timestamp(date, time):
    try:
        return datetime.fromisoformat(f"{date} {time}").isoformat(sep=" ")
    except ValueError:
        return None


def _download(session, record, key, output):
    import io

    media = _get(session, urljoin(XC, record["file"]), key)
    with sf.SoundFile(io.BytesIO(media.content)) as source:
        samples = source.read(frames=source.samplerate * 60, dtype="float32")
        if not len(samples):
            raise ValueError("empty recording")
        with TemporaryDirectory(dir=output.parent) as directory:
            staged = Path(directory) / output.name
            sf.write(staged, samples, source.samplerate, subtype="PCM_16")
            staged.replace(output)


def _write_proxy_config(base: Path, target: Path, subsets: list[Path]) -> None:
    config = yaml.safe_load(base.read_text())
    config["dataset_id"] += "_xc"
    root = Path(config["root"]).resolve()
    for subset in subsets:
        relative = subset.resolve().relative_to(root)
        config["files"]["audio_glob"].append((relative / "audio/*.wav").as_posix())
        config["tables"].append({
            "path": (relative / "recordings.csv").as_posix(),
            "file_key": "filename",
            "columns": {
                "label": "species", "session_id": "recording_id", "timestamp": "timestamp",
                "site_id": "site_id", "lat": "lat", "lon": "lon",
            },
            "extra_columns": ["recordist", "quality", "license", "source_url", "date", "time"],
            "timezone": "Asia/Kolkata",
        })
    target.write_text(yaml.safe_dump(config, sort_keys=False))


def main() -> None:
    """Fetch quality A/B recordings, cap clips at 60 seconds and write attribution."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--box", required=True, help="lat_min,lon_min,lat_max,lon_max")
    parser.add_argument("--per-species", type=int, default=20)
    parser.add_argument("--base-config", type=Path)
    parser.add_argument("--output-config", type=Path)
    parser.add_argument("--additional-subset", type=Path, action="append", default=[])
    parser.add_argument("species", nargs="+")
    args = parser.parse_args()
    key = next((line.partition("=")[2].strip().strip('"').strip("'")
                for line in Path(".env").read_text().splitlines()
                if line.startswith("XENO_CANTO_API_KEY=")), "")
    if not key or args.per_species < 1:
        parser.error("set XENO_CANTO_API_KEY in .env and use a positive sampling limit")
    if bool(args.base_config) != bool(args.output_config):
        parser.error("--base-config and --output-config must be used together")

    audio = args.output / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    metadata = args.output / "recordings.csv"
    existing = {}
    if metadata.is_file():
        with metadata.open(newline="", encoding="utf-8") as stream:
            existing = {row["recording_id"]: row for row in csv.DictReader(stream)}

    with requests.Session() as session, metadata.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if handle.tell() == 0:
            writer.writeheader()
        for species in args.species:
            count = sum(row["species"] == species and (audio / row["filename"]).is_file()
                        for row in existing.values())
            page = 1
            while count < args.per_species:
                payload = _get(session, f"{XC}/api/3/recordings", key, {
                    "query": f'sp:"{species}" box:{args.box}', "page": page,
                }).json()
                for record in payload.get("recordings", []):
                    identifier = str(record["id"])
                    license_url = urljoin("https://creativecommons.org", record.get("lic") or "")
                    license_code = urlsplit(license_url).path.split("/")
                    if (
                        record.get("q") not in {"A", "B"} or not record.get("file")
                        or not identifier.isdecimal() or len(license_code) < 3
                        or urlsplit(license_url).hostname != "creativecommons.org"
                        or license_code[2] not in {"by", "by-nc", "by-sa", "by-nc-sa"}
                    ):
                        continue
                    filename = f"XC{identifier}.wav"
                    output = audio / filename
                    if identifier in existing and output.is_file():
                        continue
                    try:
                        _download(session, record, key, output)
                    except RuntimeError as error:
                        if "HTTP 429" in str(error) or "request failed" in str(error):
                            raise
                        print(f"XC{identifier}: {error}", flush=True)
                        continue
                    except (ValueError, sf.LibsndfileError) as error:
                        print(f"XC{identifier}: skipped ({type(error).__name__})", flush=True)
                        continue
                    date, time = record.get("date"), record.get("time")
                    row = dict(
                        filename=filename, species=species, recording_id=identifier,
                        recordist=record.get("rec"), date=date, time=time,
                        timestamp=_timestamp(date, time), site_id=record.get("loc"),
                        lat=record.get("lat"), lon=record.get("lon"), quality=record["q"],
                        license=license_url, source_url=f"{XC}/{identifier}",
                    )
                    if identifier not in existing:
                        writer.writerow(row)
                        handle.flush()
                        existing[identifier] = row
                    count += 1
                    if count == args.per_species:
                        break
                    sleep(0.5)
                if page >= int(payload.get("numPages", 1)):
                    break
                page += 1
            print(f"{species}: {count} clips", flush=True)
    if args.output_config:
        _write_proxy_config(args.base_config, args.output_config, [args.output, *args.additional_subset])


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
