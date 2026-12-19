"""Download a seeded sample of individual LILA COCO Camera Traps images."""

import argparse
import csv
import json
import random
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.client import HTTPException
from io import StringIO
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image
from tqdm import tqdm

from canopy.common import Config, load_config


def _parse_metadata(path: Path) -> dict:
    if path.suffix == ".zip":
        with ZipFile(path) as archive:
            member, = (name for name in archive.namelist() if name.endswith(".json"))
            with archive.open(member) as stream:
                return json.load(stream)
    with path.open() as stream:
        return json.load(stream)


def _sample(metadata: dict, config: Config, args: argparse.Namespace) -> list[dict]:
    table, = config["tables"]
    columns = table["columns"]
    label_col = columns["label"]
    filename_col = table["file_key"]
    source_fields = [columns[k] for k in ("session_id", "site_id", "timestamp")]
    empty, = config["labels"]["noise_labels"]
    ignored = set(config["labels"]["ignore_labels"])
    names = {c["id"]: c["name"] for c in metadata["categories"]}
    annotations = defaultdict(set)
    for annotation in metadata["annotations"]:
        annotations[annotation["image_id"]].add(names[annotation["category_id"]])
    groups = defaultdict(dict)
    rng = random.Random(config["seed"])
    images = sorted(metadata["images"], key=lambda image: image["file_name"])
    rng.shuffle(images)
    for image in images:
        labels = annotations.get(image["id"], set())
        if len(labels) != 1 or not all(image.get(field) not in ("", None) for field in source_fields):
            continue
        label, = labels
        if label in ignored:
            continue
        source = PurePosixPath(image["file_name"])
        if source.is_absolute() or ".." in source.parts or "\\" in str(source):
            raise ValueError(f"Unsafe image filename: {source}")
        row = {filename_col: str(args.image_dir / source), label_col: label}
        row.update({field: image[field] for field in source_fields})
        groups[label].setdefault(image[source_fields[0]], row)

    per_class, extra = divmod(args.count - args.empty_count, args.classes)
    eligible = sorted(
        (label for label in groups if label != empty and len(groups[label]) >= per_class + bool(extra)),
        key=lambda label: (-len(groups[label]), label),
    )
    if len(eligible) < args.classes or len(groups[empty]) < args.empty_count:
        raise ValueError("Metadata has too few eligible sequence groups for the requested sample")
    selected = []
    for index, label in enumerate(eligible[:args.classes]):
        selected.extend(list(groups[label].values())[:per_class + (index < extra)])
    selected.extend(list(groups[empty].values())[:args.empty_count])
    return selected


def _fetch_image(base_url: str, root: Path, image_dir: PurePosixPath, filename: str) -> None:
    relative = PurePosixPath(filename)
    url = base_url.rstrip("/") + "/" + quote(str(relative.relative_to(image_dir)))
    destination = root / relative
    if destination.is_file():
        try:
            with Image.open(destination) as image:
                image.load()
            return
        except (OSError, ValueError):
            pass
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    for attempt in range(2):
        try:
            with urlopen(url, timeout=30) as response, partial.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            with Image.open(partial) as image:
                image.load()
            partial.replace(destination)
            return
        except (OSError, ValueError, HTTPException):
            partial.unlink(missing_ok=True)
            if attempt == 1:
                raise


def _download(rows: list[dict], args: argparse.Namespace, root: Path, filename_col: str) -> list[dict]:
    completed = set()
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        jobs = {
            executor.submit(_fetch_image, args.image_url, root, args.image_dir,
                            row[filename_col]): row[filename_col]
            for row in rows
        }
        for job in tqdm(as_completed(jobs), total=len(jobs), unit="image"):
            filename = jobs[job]
            try:
                job.result()
            except (OSError, ValueError, HTTPException) as error:
                tqdm.write(f"Download failed for {filename}: {error}")
            else:
                completed.add(filename)
    return [row for row in rows if row[filename_col] in completed]


def _csv(rows: list[dict], fields: list[str]) -> str:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def _smoke_rows(rows: list[dict], label_col: str, empty: str) -> list[dict]:
    counts = Counter(row[label_col] for row in rows)
    classes = [label for label in counts if label != empty and counts[label] >= 3][:3]
    if len(classes) < 3 or counts[empty] < 2:
        raise ValueError("Smoke bundle needs three animal classes and two empty frames")
    chosen = []
    for label in classes:
        chosen.extend([row for row in rows if row[label_col] == label][:3])
    chosen.extend([row for row in rows if row[label_col] == empty][:2])
    return chosen


def _write_smoke(path: Path, rows: list[dict], root: Path, table: dict, fields: list[str]) -> None:
    key = table["file_key"]
    rows = [row.copy() for row in rows]
    duplicate = rows[0].copy()
    duplicate[key] = str(PurePosixPath(rows[0][key]).with_stem(PurePosixPath(rows[0][key]).stem + "-duplicate"))
    unreadable = str(PurePosixPath(duplicate[key]).with_name("unreadable-fixture.jpg"))
    rows[-1][table["columns"]["timestamp"]] = None
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
        for row in rows:
            archive.write(root / row[key], row[key])
        archive.write(root / rows[0][key], duplicate[key])
        archive.writestr(unreadable, b"Canopy intentional unreadable-image fixture\n")
        manifest = rows + [duplicate, {key: unreadable}]
        archive.writestr(table["path"], _csv(manifest, fields))
    temporary.replace(path)
    print(f"{path}: {len(manifest)} images (includes duplicate and unreadable fixtures)", flush=True)


def main() -> int:
    """Read verified COCO metadata and write sampled images, a CSV and an optional smoke ZIP."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--image-url", required=True)
    parser.add_argument("--image-dir", type=PurePosixPath, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--classes", type=int, required=True)
    parser.add_argument("--empty-count", type=int, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--smoke-zip", type=Path)
    args = parser.parse_args()
    if not (0 < args.empty_count < args.count and 0 < args.classes <= args.count - args.empty_count and args.workers > 0):
        parser.error("Provide positive worker, class and empty counts with room for each class")
    if args.image_dir.is_absolute() or ".." in args.image_dir.parts:
        parser.error("--image-dir must be inside the configured dataset root")
    config = load_config(args.config)
    root = config.root
    table, = config["tables"]
    file_key = table["file_key"]
    empty, = config["labels"]["noise_labels"]
    selected = _sample(_parse_metadata(args.metadata), config, args)
    fields = list(selected[0])
    existing = {path for pattern in config["files"]["image_glob"] for path in root.glob(pattern)}
    expected = {root / row[file_key] for row in selected}
    if existing - expected:
        parser.error("Use a fresh config root when changing an existing sample selection")

    first = _smoke_rows(selected, table["columns"]["label"], empty) if args.smoke_zip else []
    rest = [row for row in selected if row not in first]
    downloaded = _download(first, args, root, file_key) if first else []
    smoke_ready = args.smoke_zip and len(downloaded) == len(first)
    if smoke_ready:
        _write_smoke(args.smoke_zip, downloaded, root, table, fields)
    downloaded.extend(_download(rest, args, root, file_key))
    manifest = root / table["path"]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest.with_suffix(".tmp")
    temporary.write_text(_csv(downloaded, fields), encoding="utf-8")
    temporary.replace(manifest)
    counts = Counter(row[table["columns"]["label"]] for row in downloaded)
    print(f"{manifest}: {len(downloaded)}/{len(selected)} rows; {dict(counts)}")
    if args.smoke_zip and not smoke_ready:
        selected_smoke = _smoke_rows(downloaded, table["columns"]["label"], empty)
        _write_smoke(args.smoke_zip, selected_smoke, root, table, fields)
    return int(len(downloaded) != len(selected))


if __name__ == "__main__":
    raise SystemExit(main())
