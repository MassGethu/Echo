"""Read-only evaluation of CONTRACT §7.13 test mixtures."""

from collections import defaultdict
from dataclasses import replace
from typing import Sequence

import numpy as np
import pyarrow.parquet as pq

from canopy.brain.decide import decision_rows
from canopy.brain.fusion_rows import primary_rows, single_rows
from canopy.brain.infer import reference_predictions
from canopy.common import Config, table_path

from .metrics import interval


def pair_components(pairs: Sequence[tuple[str, str]]) -> list[str]:
    """Group overlap pairs connected by any shared source recording group."""
    parent: dict[str, str] = {}

    def root(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for a, b in pairs:
        x, y = sorted((root(a), root(b)))
        parent[y] = x
    return [root(a) for a, _ in pairs]


def _unavailable(reason: str, baseline: str) -> dict:
    return {"status": "unavailable", "reason": reason, "n": 0, "n_groups": 0,
            "metrics": {}, "baseline": {"name": baseline, "metrics": {}}, "interval": None}


def _comparison(groups: list[str], values: dict, baseline: dict, name: str, seed: int) -> dict:
    def summarise(flags):
        metrics, intervals = {}, {}
        for key, indicators in flags.items():
            flags_array = np.asarray(indicators, dtype=float)
            metrics[key] = float(flags_array.mean())
            intervals[key] = interval(groups, lambda indices: flags_array[indices].mean(), seed)
        return metrics, intervals

    metrics, intervals = summarise(values)
    base_metrics, base_intervals = summarise(baseline)
    return {"status": "available", "n": len(groups), "n_groups": len(set(groups)), "metrics": metrics,
            "intervals": intervals, "baseline": {"name": name, "metrics": base_metrics, "intervals": base_intervals}}


def _noise_outcomes(rows, verdicts):
    accuracy, safe, wrong = [], [], []
    for mix in rows:
        result = verdicts[mix["obs_id"]]
        known = result["fused_category"] == "KNOWN"
        correct = known and mix["source_label"].casefold() in {label.casefold() for label in result["fused_species"]}
        accuracy.append(correct)
        safe.append(correct or result["fused_category"] == "AMBIGUOUS")
        wrong.append(known and not correct)
    return {"accuracy": accuracy, "safe_outcome_rate": safe, "wrong_species_rate": wrong}


def _overlap_outcomes(rows, species_by_mix):
    both, one = [], []
    for mix in rows:
        target = {mix["source_label"].casefold(), mix["other_label"].casefold()}
        predicted = {label.casefold() for label in species_by_mix[mix["obs_id"]]}
        both.append(target <= predicted)
        one.append(bool(target & predicted))
    return {"recall_both_species": both, "recall_at_least_one": one}


def _argmax_species(predictions: list[dict]) -> dict[str, set[str]]:
    scores = defaultdict(lambda: defaultdict(float))
    for row in predictions:
        for label, probability in zip(row["probe_top_labels"], row["probe_top_probs"]):
            scores[row["obs_id"]][label] += probability
    return {obs: {min(values, key=lambda label: (-values[label], label))} for obs, values in scores.items() if values}


def evaluate_mixtures(config: Config, assignments: dict[str, dict], thresholds: dict, warn) -> tuple[dict, dict]:
    """Judge test mixtures entirely in memory using frozen probes and gates."""
    mix = replace(config, data={**config.data, "dataset_id": f"{config.dataset_id}_mix_test"})
    seed = config["seed"]
    manifest = mix.artifacts / "mixtures.parquet"
    e4 = _unavailable("No scored test noise mixtures with source groups.", "no_noise_gate")
    e11 = _unavailable("No scored test overlap pairs with source groups.", "single_label_argmax")
    if not manifest.is_file():
        reason = f"Missing {mix.dataset_id}/mixtures.parquet."
        return _unavailable(reason, "no_noise_gate"), _unavailable(reason, "single_label_argmax")
    if not all(table_path(mix, table).is_file() for table in ("observations", "audio_windows")):
        reason = "Mix-test observations or audio windows are missing."
        return _unavailable(reason, "no_noise_gate"), _unavailable(reason, "single_label_argmax")
    metadata = pq.read_table(manifest, filters=[("split", "=", "test")]).to_pylist()
    predictions = primary_rows(reference_predictions(config, mix), thresholds.get("primary_spaces", {}))
    fitted = [row for row in predictions if row["space"] in thresholds]
    if not fitted:
        reason = "No mix embeddings match a probe with frozen thresholds."
        return _unavailable(reason, "no_noise_gate"), _unavailable(reason, "single_label_argmax")
    primary = thresholds.get("primary_spaces", {})
    decisions = decision_rows(mix, fitted, thresholds, warn=warn)
    alt = decision_rows(mix, fitted, thresholds, warn=warn, ignore_audio_noise=True)
    full = {row["fusion_group_id"]: row for row in single_rows(mix, decisions, primary)}
    no_noise = {row["fusion_group_id"]: row for row in single_rows(mix, alt, primary)}
    by_snr = defaultdict(list)
    overlaps = []
    excluded = 0
    scored_ids = {row["obs_id"] for row in fitted}
    for row in sorted(metadata, key=lambda row: row["obs_id"]):
        source = assignments.get(row["source_obs_id"], {})
        other = assignments.get(row["other_obs_id"], {})
        if (row["obs_id"] not in scored_ids or not row["source_label"]
                or source.get("split") != "test" or other.get("split") != "test"):
            excluded += 1
            continue
        if row["kind"] == "noise" and row["snr_db"] is not None and source.get("role") == "known" and other.get("role") == "noise":
            by_snr[row["snr_db"]].append(row)
        elif (row["kind"] == "overlap" and row["other_label"]
              and row["source_label"].casefold() != row["other_label"].casefold()
              and source.get("role") == other.get("role") == "known"):
            overlaps.append(row)
        else:
            excluded += 1
    if excluded:
        warn(f"Excluded {excluded} mix-test rows with missing scores, labels or eligible test provenance.")
    if by_snr:
        by_level = {}
        space = sorted({row["space"] for row in fitted})
        for level, rows in sorted(by_snr.items(), reverse=True):
            groups = [assignments[row["source_obs_id"]]["group_id"] for row in rows]
            by_level[f"{level:g}"] = {"snr_db": level, **_comparison(
                groups, _noise_outcomes(rows, full), _noise_outcomes(rows, no_noise), "no_noise_gate", seed,
            )}
        # The dashboard expects one headline metric. Use the lowest SNR and
        # retain all levels separately so a pooled number cannot hide failures.
        lowest = by_level[f"{min(by_snr):g}"]
        e4 = {**lowest, "space": space[0] if len(space) == 1 else None, "by_snr": by_level,
              "notes": "Headline is the lowest available target SNR. Each mixed clip gets one verdict. Intervals resample original source recording groups."}
    if overlaps:
        by_mix = defaultdict(set)
        for decision in primary_rows(decisions, primary):
            if decision["category"] == "KNOWN":
                by_mix[decision["obs_id"]].update(decision["species"])
        groups = pair_components([(assignments[row["source_obs_id"]]["group_id"],
                                   assignments[row["other_obs_id"]]["group_id"]) for row in overlaps])
        e11 = _comparison(groups, _overlap_outcomes(overlaps, by_mix),
                          _overlap_outcomes(overlaps, _argmax_species(fitted)), "single_label_argmax", seed)
        e11["notes"] = ("Species are collected across accepted windows. The baseline chooses one clip-level argmax. "
                        "Pairs linked by any shared original recording group are resampled together.")
    return e4, e11
