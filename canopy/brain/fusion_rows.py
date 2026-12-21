"""Shared one-source fusion for batch and upload verdicts."""

from collections import Counter, defaultdict
import json


import pyarrow.parquet as pq

from canopy.common import Config, table_path


def primary_rows(decisions: list[dict], primary_spaces: dict[str, str | None]) -> list[dict]:
    """Pick the primary verdict per unit, falling back to the first space by name."""
    by_unit = defaultdict(list)
    for row in decisions:
        by_unit[row["unit_id"]].append(row)
    output = []
    for choices in by_unit.values():
        primary = primary_spaces.get(choices[0]["unit_type"])
        output.append(min(choices, key=lambda choice: (choice["space"] != primary, choice["space"])))
    return output


def _representative(rows: list[dict]) -> dict:
    return min(rows, key=lambda row: (-row["confidence"], row["unit_id"]))


def _audio_verdict(rows: list[dict]) -> dict:
    clips = [row for row in rows if row["category"] != "NOISE"]
    if not clips:
        best = _representative(rows)
        return {**best, "reason": f"All {len(rows)} clips agreed on noise. {best['reason']}"}

    species_votes = Counter(
        row["species"][0] for row in clips if row["category"] == "KNOWN" and len(row["species"])
    )
    qualifying = {species for species, n in species_votes.items() if 2 * n >= len(clips)}
    if len(qualifying) == 1:
        species = qualifying.pop()
        best = _representative([
            row for row in clips if row["category"] == "KNOWN"
            and len(row["species"]) and row["species"][0] == species
        ])
        return {**best, "reason": (
            f"{species_votes[species]} of {len(clips)} non-noise clips agreed on {species}. {best['reason']}"
        )}

    counts = Counter(row["category"] for row in clips)
    n = max(counts.values())
    leaders = [category for category, count in counts.items() if count == n]
    if len(leaders) > 1 or leaders[0] == "KNOWN":
        ambiguous = [row for row in clips if row["category"] == "AMBIGUOUS"]
        if len(leaders) > 1:
            reason = f"The leading categories tied at {n} of {len(clips)} non-noise clips each."
        elif len(qualifying) > 1:
            reason = f"Two species each had {len(clips) // 2} of {len(clips)} non-noise clips."
        else:
            reason = f"No species agreed across half of the {len(clips)} non-noise clips."
        confidence = _representative(ambiguous)["confidence"] if ambiguous else 0.0
        return {**clips[0], "category": "AMBIGUOUS", "species": [], "confidence": confidence, "reason": reason}

    best = _representative([row for row in clips if row["category"] == leaders[0]])
    return {**best, "reason": f"{n} of {len(clips)} non-noise clips agreed. {best['reason']}"}


def _image_verdict(rows: list[dict], detections: dict) -> dict:
    def rank(row: dict) -> tuple:
        category, confidence = detections.get(row["unit_id"], (None, None))
        return category != "animal", -(confidence if confidence is not None else -1), row["unit_id"]

    best = min(rows, key=rank)
    category, _ = detections.get(best["unit_id"], (None, None))
    if category == "animal":
        reason = "The clearest animal box was used."
    elif category in ("person", "vehicle"):
        reason = "The clearest available box was used."
    else:
        return best
    return {**best, "reason": f"{reason} {best['reason']}"}


def single_rows(config: Config, decisions: list[dict], primary_spaces: dict[str, str | None]) -> list[dict]:
    """Combine primary unit verdicts within each file using its modality's rule."""
    detections = {}
    path = table_path(config, "image_dets")
    if path.is_file():
        image_dets = pq.read_table(path, columns=["unit_id", "det_category", "det_conf"]).to_pylist()
        detections = {row["unit_id"]: (row["det_category"], row["det_conf"]) for row in image_dets}
    by_obs = defaultdict(list)
    for row in primary_rows(decisions, primary_spaces):
        by_obs[row["obs_id"]].append(row)
    output = []
    for obs_id, rows in sorted(by_obs.items()):
        best = _image_verdict(rows, detections) if rows[0]["unit_type"] == "image" else _audio_verdict(rows)
        output.append({
            "fusion_group_id": obs_id, "branch": "single",
            "member_unit_ids": sorted({row["unit_id"] for row in rows}),
            "modalities": sorted({row["unit_type"] for row in rows}),
            "fused_category": best["category"], "fused_species": list(best["species"]),
            "fused_confidence": best["confidence"], "weights_json": json.dumps({best["unit_type"]: 1}),
            "conflict": False, "conflict_resolution": None, "reason": best["reason"],
        })
    return output
