"""Shared one-source fusion for batch and upload verdicts."""

from collections import defaultdict
import json


_PRIORITY = {"NOISE": 0, "AMBIGUOUS": 1, "UNFAMILIAR": 2, "KNOWN": 3}


def single_rows(decisions: list[dict]) -> list[dict]:
    """Combine units from one observation into one single-source verdict."""
    by_obs = defaultdict(list)
    for row in decisions:
        by_obs[row["obs_id"]].append(row)
    output = []
    for obs_id, rows in sorted(by_obs.items()):
        best = max(rows, key=lambda row: (_PRIORITY[row["category"]], row["confidence"]))
        output.append({
            "fusion_group_id": obs_id, "branch": "single",
            "member_unit_ids": sorted({row["unit_id"] for row in rows}),
            "modalities": sorted({row["unit_type"] for row in rows}),
            "fused_category": best["category"], "fused_species": list(best["species"]),
            "fused_confidence": best["confidence"], "weights_json": json.dumps({best["unit_type"]: 1}),
            "conflict": False, "conflict_resolution": None, "reason": best["reason"],
        })
    return output
