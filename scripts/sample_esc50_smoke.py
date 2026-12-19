"""Build a local smoke fixture from ESC-50 by Karol J. Piczak (CC BY-NC 3.0)."""

import argparse
import csv
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile


def main() -> None:
    """Copy selected clips, add ingestion edge cases, and zip the audio fixture."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Extracted ESC-50 directory")
    parser.add_argument("destination", type=Path, help="Local smoke dataset directory")
    parser.add_argument("archive", type=Path, help="Local zip output path")
    parser.add_argument("clips", nargs="+", help="ESC-50 filenames to copy")
    args = parser.parse_args()

    metadata = args.source / "meta" / "esc50.csv"
    with metadata.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        fields = reader.fieldnames
        rows = {row["filename"]: row for row in reader}
    names = [Path(clip).name for clip in args.clips]
    if len(set(names)) != len(names) or any(name not in rows for name in names):
        parser.error("Provide unique filenames present in ESC-50 metadata")

    audio = args.destination / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    files = []
    for name in names:
        clip = audio / name
        copyfile(args.source / "audio" / name, clip)
        files.append(clip)
    duplicate = audio / "esc50_smoke_duplicate.wav"
    copyfile(files[0], duplicate)
    corrupt = audio / "esc50_smoke_unreadable.wav"
    corrupt.write_bytes(b"Unreadable WAV fixture\n")

    # The corrupt clip has no metadata row; the duplicate retains its source group.
    table = args.destination / "esc50_smoke.csv"
    with table.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows[name] for name in names)
        writer.writerow({**rows[names[0]], "filename": duplicate.name})

    with ZipFile(args.archive, "w") as archive:
        for path in [*files, duplicate, corrupt, table]:
            archive.write(path, path.relative_to(args.destination))
        archive.write(args.source / "LICENSE", "ESC-50-LICENSE")
    print(f"{len(files) + 2} audio files, {len(names) + 1} metadata rows: {args.archive}")


if __name__ == "__main__":
    main()
