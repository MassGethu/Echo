"""Extract a species-level Caltech taxonomy from LILA's public category mapping."""

import argparse
import csv
from pathlib import Path


def main() -> None:
    """Write the configured Caltech taxonomy CSV from a local LILA reference CSV."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    fields = ("common_name", "scientific_name", "genus", "family", "order", "class")
    with args.source.open(encoding="utf-8-sig", newline="") as stream:
        rows = [
            (row["query"], row["scientific_name"], *(row[field] for field in fields[2:]))
            for row in csv.DictReader(stream)
            if row["dataset_name"] == "Caltech Camera Traps"
            and row["taxonomy_level"] == "species" and row["scientific_name"]
        ]
    if not rows:
        raise ValueError("No Caltech species rows found in the LILA mapping")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)
    print(f"{args.output}: {len(rows)} species mappings")


if __name__ == "__main__":
    main()
