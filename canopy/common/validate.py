"""Check artifacts against CONTRACT.md.

Run ``python -m canopy.common <dataset_id>`` to check a dataset.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .schemas import KEYS, TABLES

LABELLED_SPLITS = {"train", "val", "test", "holdout_val", "holdout_test"}
EMB_COLUMNS = {
    "audio_windows": {"emb_row": ("perch", "birdnet"), "ssl_emb_row": ("audio_ssl",)},
    "image_dets": {"bioclip_emb_row": ("bioclip",), "dino_emb_row": ("dinov2",)},
}
EMPTY_IMAGE_NULLS = ["det_conf", "bbox_x", "bbox_y", "bbox_w", "bbox_h", "bbox_area_frac"]
SIDECAR_KEYS = {"space", "model", "model_version", "dim", "n", "created_at", "normalised"}
THRESHOLD_KEYS = {"quality_min", "noise_hi", "noise_lo", "p_min", "margin_min", "d_known", "d_unknown"}
CASE_KEYS = {
    "case_id", "space", "cluster_id", "size", "status", "coherence", "stability", "source_entropy",
    "n_sources", "nearest_known", "nearest_known_dist", "fallback", "time_span", "sites", "priority",
    "priority_breakdown", "representatives", "contradictions", "next_step",
}
CASE_STATUS = {"pattern", "candidate", "likely_artefact"}
EVAL_KEYS = {
    "dataset_id", "pipeline_version", "git_sha", "config_hash", "splits_hash", "created_at",
    "split_summary", "holdout", "experiments", "disclosures",
}
LOG_KEYS = {"started", "finished", "seconds", "n_in", "n_out", "warnings"}
# The Ghost Population (CONTRACT.md section 10)
CLEANING_KEYS = {"created_at", "inputs", "fixes", "rows_out"}
FIX_KEYS = {"file", "issue", "rows", "action"}
PLAN_KEYS = {"created_at", "budget", "min_per_region", "candidates", "method", "total_cost", "objective",
             "selected", "regions", "baselines"}
PLAN_SITE_KEYS = {"site_id", "region", "audit_cost", "priority", "reason"}
GHOST_EVAL_KEYS = {"created_at", "git_sha", "config_hash", "cv", "occupancy", "trends", "regions", "plan",
                   "disclosures"}
BINARY = {"ghost_truth": ["occupied"], "ghost_occupancy": ["naive_detected"], "ghost_detections": ["detected"]}


class ContractError(ValueError):
    """An artifact does not match CONTRACT.md."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
    except ValueError:
        return False
    return True


def check_table(name: str, table: pa.Table) -> list[str]:
    """Return contract violations inside one table."""
    spec, errors = TABLES[name], []
    missing = [c for c in spec if c not in table.column_names]
    extra = [c for c in table.column_names if c not in spec]
    if missing:
        errors.append(f"{name}: missing columns {missing}")
    if extra:
        errors.append(f"{name}: unexpected columns {extra}")

    for column, rule in spec.items():
        if column in missing:
            continue
        where, values = f"{name}.{column}", table.column(column)
        if pa.types.is_null(values.type):  # pandas writes an all-null column without a type
            if len(values) and not rule.null:
                errors.append(f"{where}: {len(values)} null value(s) not allowed")
            continue
        if not _same_type(values.type, rule.type):
            errors.append(f"{where}: type {values.type}, expected {rule.type}")
            continue
        if values.null_count and not rule.null:
            errors.append(f"{where}: {values.null_count} null value(s) not allowed")
        present = values.drop_null()
        if not len(present):
            continue
        if rule.enum:
            bad = sorted(set(pc.unique(present).to_pylist()) - set(rule.enum))
            if bad:
                errors.append(f"{where}: invalid value(s) {bad[:5]}")
        if rule.pattern:
            ok = pc.match_substring_regex(present.cast(pa.string()), f"^(?:{rule.pattern})$")
            if not pc.all(ok).as_py():
                errors.append(f"{where}: malformed id, e.g. {present.filter(pc.invert(ok))[0].as_py()!r}")
        if pa.types.is_floating(rule.type):
            if not pc.all(pc.is_finite(present)).as_py():
                errors.append(f"{where}: NaN or infinity; missing values must be null")
            elif rule.unit:
                low, high = pc.min(present).as_py(), pc.max(present).as_py()
                if low < 0 or high > 1:
                    errors.append(f"{where}: outside [0, 1] ({low:.4g} to {high:.4g})")
        if column.endswith("_json") and not all(_is_json(v) for v in present.to_pylist()):
            errors.append(f"{where}: invalid JSON")

    if errors:
        return errors
    frame = table.to_pandas()
    duplicated = int(frame.duplicated(KEYS[name]).sum())
    if duplicated:
        errors.append(f"{name}: {duplicated} duplicate row(s) for key {KEYS[name]}")
    return errors + _check_rules(name, frame)


def _same_type(actual: pa.DataType, expected: pa.DataType) -> bool:
    """Compare types, ignoring width and list field names."""
    if pa.types.is_timestamp(expected):
        return pa.types.is_timestamp(actual) and actual.tz == "UTC"
    if pa.types.is_list(expected):
        is_list = pa.types.is_list(actual) or pa.types.is_large_list(actual)
        return is_list and (pa.types.is_null(actual.value_type) or _same_type(actual.value_type, expected.value_type))
    if pa.types.is_string(expected):
        return pa.types.is_string(actual) or pa.types.is_large_string(actual)
    if pa.types.is_integer(expected):
        return pa.types.is_integer(actual)
    if pa.types.is_floating(expected):
        return pa.types.is_floating(actual)
    return actual == expected


def _check_rules(name: str, df: pd.DataFrame) -> list[str]:
    """Rules that span several columns of one table."""
    errors = []
    if "unit_id" in df and "obs_id" in df and len(df):
        if (df["unit_id"].str.rsplit("_", n=1).str[0] != df["obs_id"]).any():
            errors.append(f"{name}: unit_id does not start with its obs_id")
    if name == "splits":
        counts = df[df["split"].isin(LABELLED_SPLITS)].groupby("group_id")["split"].nunique()
        crossing = counts[counts > 1].index.tolist()
        if crossing:
            errors.append(f"splits: {len(crossing)} group(s) cross splits, e.g. {crossing[0]!r}")
        heldout = df["role"] == "heldout"
        in_holdout = df["split"].isin(["holdout_val", "holdout_test"])
        if (heldout & ~in_holdout & (df["split"] != "excluded")).any():
            errors.append("splits: held-out species outside the holdout splits")
        if (in_holdout & ~heldout).any():
            errors.append("splits: holdout splits contain rows that are not held-out species")
    if name == "image_dets":
        empty = df["det_category"] == "empty"
        if (empty != (df["det_idx"] == -1)).any():
            errors.append("image_dets: det_idx -1 and det_category 'empty' must go together")
        if df.loc[~empty, EMPTY_IMAGE_NULLS].isna().any().any():
            errors.append("image_dets: detections need det_conf and bbox values")
        if df.loc[empty, EMPTY_IMAGE_NULLS].notna().any().any():
            errors.append("image_dets: empty images must have null det_conf and bbox")
    if name == "decisions":
        if (df.loc[df["category"] == "KNOWN", "species"].str.len() == 0).any():
            errors.append("decisions: KNOWN needs at least one species")
    for column in BINARY.get(name, []):
        if not df[column].dropna().isin([0, 1]).all():
            errors.append(f"{name}.{column}: values must be 0 or 1")
    if name == "ghost_occupancy" and ((df["psi_low"] > df["psi"] + 1e-9) | (df["psi"] > df["psi_high"] + 1e-9)).any():
        errors.append("ghost_occupancy: need psi_low <= psi <= psi_high")
    if name == "ghost_trends":
        if ((df["delta_low"] > df["delta"] + 1e-9) | (df["delta"] > df["delta_high"] + 1e-9)).any():
            errors.append("ghost_trends: need delta_low <= delta <= delta_high")
        if df[["delta", "delta_low", "delta_high", "naive_delta"]].abs().gt(1 + 1e-9).any().any():
            errors.append("ghost_trends: deltas must lie in [-1, 1]")
    if name in ("ghost_sites", "ghost_priority") and (df["audit_cost"] < 1).any():
        errors.append(f"{name}: audit_cost must be at least 1")
    for labels, scores in (("pt_top_labels", "pt_top_scores"), ("probe_top_labels", "probe_top_probs")):
        if labels in df and (df[labels].str.len() != df[scores].str.len()).any():
            errors.append(f"{name}: {labels} and {scores} differ in length")
    return errors


def _load_json(path: Path, errors: list[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        errors.append(f"{path.name}: invalid JSON ({error})")
        return None


def _missing_keys(payload, keys: set[str], where: str) -> list[str]:
    if not isinstance(payload, dict):
        return [f"{where}: expected an object"]
    missing = sorted(keys - payload.keys())
    return [f"{where}: missing keys {missing}"] if missing else []


def check_dataset(artifacts: str | Path) -> list[str]:
    """Validate every artifact present in ``artifacts/<dataset_id>``."""
    folder, errors = Path(artifacts), []
    frames: dict[str, pd.DataFrame] = {}
    for name in TABLES:
        path = folder / f"{name}.parquet"
        if path.is_file():
            table = pq.read_table(path)
            found = check_table(name, table)
            errors += found
            if not found:
                frames[name] = table.to_pandas()

    rows_in: dict[str, int] = {}
    for path in sorted((folder / "embeddings").glob("*.npy")):
        where, sidecar = f"embeddings/{path.stem}", path.with_suffix(".json")
        vectors = np.load(path, mmap_mode="r")
        rows_in[path.stem] = vectors.shape[0]
        if vectors.ndim != 2 or vectors.dtype != np.float32:
            errors.append(f"{where}: expected float32 (N, D), got {vectors.dtype} {vectors.shape}")
            continue
        if not sidecar.is_file():
            errors.append(f"{where}: sidecar JSON missing")
            continue
        meta = _load_json(sidecar, errors)
        if meta is None:
            continue
        problems = _missing_keys(meta, SIDECAR_KEYS, where)
        if not problems and (meta["n"], meta["dim"]) != vectors.shape:
            problems = [f"{where}: sidecar says ({meta['n']}, {meta['dim']}), file has {vectors.shape}"]
        errors += problems

    if "observations" in frames:
        known = set(frames["observations"]["obs_id"])
        for name, df in frames.items():
            if "obs_id" in df and not set(df["obs_id"]) <= known:
                errors.append(f"{name}: obs_id values missing from observations")
    for name, columns in EMB_COLUMNS.items():
        for column, spaces in columns.items():
            used = frames[name][column].dropna() if name in frames else pd.Series(dtype=float)
            if not len(used):
                continue
            available = [rows_in[s] for s in spaces if s in rows_in]
            if not available:
                errors.append(f"{name}.{column}: no embedding file for {' or '.join(spaces)}")
            elif used.min() < 0 or used.max() >= max(available):
                errors.append(f"{name}.{column}: row {int(used.max())} outside the embedding file")

    for path in sorted((folder / "logs").glob("*.json")):
        payload = _load_json(path, errors)
        if payload is not None:
            errors += _missing_keys(payload, LOG_KEYS, f"logs/{path.name}")
    if (path := folder / "models" / "thresholds.json").is_file():
        payload = _load_json(path, errors)
        if isinstance(payload, dict):
            for space, values in payload.items():
                if space not in {"fitted_on", "objective", "created_at", "primary_spaces"}:
                    errors += _missing_keys(values, THRESHOLD_KEYS, f"thresholds.json[{space}]")
    if (path := folder / "cases.json").is_file():
        payload = _load_json(path, errors)
        if payload is not None and not isinstance(payload, list):
            errors.append("cases.json: expected a list")
        for case in payload if isinstance(payload, list) else []:
            problems = _missing_keys(case, CASE_KEYS, "cases.json")
            if not problems and case["status"] not in CASE_STATUS:
                problems = [f"cases.json: invalid status {case['status']!r}"]
            errors += problems
    errors += _check_ghost(folder, frames)
    if (path := folder / "eval.json").is_file():
        payload = _load_json(path, errors)
        if payload is not None:
            errors += _missing_keys(payload, EVAL_KEYS, "eval.json")
    return errors


def _check_ghost(folder: Path, frames: dict[str, pd.DataFrame]) -> list[str]:
    """Rules across the Ghost Population tables and JSON files (CONTRACT.md section 10)."""
    errors: list[str] = []
    sites = frames.get("ghost_sites")
    if sites is not None:
        known = set(sites["site_id"])
        for name, df in frames.items():
            if name.startswith("ghost_") and name != "ghost_sites" and "site_id" in df:
                if not set(df["site_id"]) <= known:
                    errors.append(f"{name}: site_id values missing from ghost_sites")
        if "ghost_truth" in frames:
            blind = set(sites.loc[sites["site_set"] == "BLIND", "site_id"])
            if blind & set(frames["ghost_truth"]["site_id"]):
                errors.append("ghost_truth: contains BLIND sites")
    if (path := folder / "cleaning_report.json").is_file():
        payload = _load_json(path, errors)
        if payload is not None:
            errors += _missing_keys(payload, CLEANING_KEYS, "cleaning_report.json")
            for fix in payload.get("fixes", []) if isinstance(payload, dict) else []:
                errors += _missing_keys(fix, FIX_KEYS, "cleaning_report.json fixes")
    if (path := folder / "field_plan.json").is_file():
        payload = _load_json(path, errors)
        if payload is not None:
            problems = _missing_keys(payload, PLAN_KEYS, "field_plan.json")
            for site in payload.get("selected", []) if isinstance(payload, dict) and not problems else []:
                problems += _missing_keys(site, PLAN_SITE_KEYS, "field_plan.json selected")
            if not problems:
                chosen = payload["selected"]
                cost = sum(site["audit_cost"] for site in chosen)
                if cost != payload["total_cost"] or cost > payload["budget"]:
                    problems.append(f"field_plan.json: cost {cost}, total_cost {payload['total_cost']}, "
                                    f"budget {payload['budget']}")
                if len({site["site_id"] for site in chosen}) != len(chosen):
                    problems.append("field_plan.json: a site is selected twice")
                for region in ("NORTH", "CENTRAL", "SOUTH"):
                    if sum(site["region"] == region for site in chosen) < payload["min_per_region"]:
                        problems.append(f"field_plan.json: fewer than {payload['min_per_region']} sites in {region}")
                if sites is not None:
                    costs = dict(zip(sites["site_id"], sites["audit_cost"]))
                    if any(costs.get(site["site_id"]) != site["audit_cost"] for site in chosen):
                        problems.append("field_plan.json: audit_cost differs from ghost_sites")
            errors += problems
    if (path := folder / "ghost_eval.json").is_file():
        payload = _load_json(path, errors)
        if payload is not None:
            errors += _missing_keys(payload, GHOST_EVAL_KEYS, "ghost_eval.json")
    return errors


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. Returns 1 when anything violates the contract."""
    parser = argparse.ArgumentParser(prog="python -m canopy.common", description="Validate artifacts against CONTRACT.md")
    parser.add_argument("dataset_id")
    parser.add_argument("--artifacts-root", default="artifacts")
    args = parser.parse_args(argv)
    folder = Path(args.artifacts_root) / args.dataset_id
    if not folder.is_dir():
        print(f"no artifacts at {folder}", file=sys.stderr)
        return 1
    errors = check_dataset(folder)
    print("\n".join(errors) if errors else f"{folder}: contract OK")
    return 1 if errors else 0

