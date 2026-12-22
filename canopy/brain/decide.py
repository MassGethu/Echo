"""Fit validation-only thresholds and turn unit evidence into verdicts."""

from collections import Counter, defaultdict
from dataclasses import asdict, replace
import json
from pathlib import Path

import pyarrow.parquet as pq

from canopy.common import Config, is_fresh, load_config, read_json, read_table, stage_parser, stage_run
from canopy.common import table_path, utc_now, write_json, write_table

from .gates import Evidence, Thresholds, Verdict, classify
from .ecology import load_ecology
from .spaces import discover
from .thresholds import FALSE_ACCEPTANCE_CAP, ValidationCase, fit_msp_cutoff, fit_thresholds


_UNIT_TABLES = {
    "audio": ("audio_windows", ["unit_id", "obs_id", "quality", "noise_prob", "model"]),
    "image": ("image_dets", ["unit_id", "obs_id", "quality", "det_category"]),
}
_GATES = ("animal_detection", "quality", "noise_high", "biological_evidence",
          "known_probability", "known_margin", "known_distance", "unfamiliar_probability", "unfamiliar_distance")


def _read(config: Config, name: str, ids: list[str] | None, columns=None) -> list[dict]:
    path = table_path(config, name)
    if not path.is_file() or ids == []:
        return []
    filters = None if ids is None else [("obs_id", "in", ids)]
    return pq.read_table(path, columns=columns, filters=filters).to_pylist()


def unit_evidence(config: Config, predictions: list[dict], ids: list[str] | None = None):
    """Join each unit's quality and biological evidence with its probe rows."""
    by_unit = defaultdict(list)
    for prediction in predictions:
        by_unit[prediction["unit_id"]].append(prediction)
    for kind, (table, columns) in _UNIT_TABLES.items():
        for unit in _read(config, table, ids, columns):
            detector_only = unit.get("det_category") not in (None, "animal")
            matches = [{}] if detector_only else by_unit.get(unit["unit_id"], [{}])
            for prediction in matches:
                probs = prediction.get("probe_top_probs", [])
                evidence = Evidence(
                    quality=unit["quality"], noise_prob=unit.get("noise_prob"),
                    top_prob=probs[0] if len(probs) else None, margin=prediction.get("margin"),
                    knn_dist=prediction.get("knn_dist"), detection=unit.get("det_category"),
                )
                yield kind, unit, prediction, evidence


def decision_rows(
    config: Config, predictions: list[dict], thresholds: dict, *, warn=print, ignore_audio_noise: bool = False,
) -> list[dict]:
    """Score each unit and space with fitted thresholds and explicit missing-evidence paths."""
    rows = []
    ecology = load_ecology(config)
    embedded = defaultdict(list)
    predicted = {row["unit_id"] for row in predictions}
    for mapped in discover(config):
        for unit_id in mapped.units().unit_id:
            if unit_id not in predicted:
                embedded[unit_id].append(mapped.name)
    omitted = Counter()
    for kind, unit, prediction, evidence in unit_evidence(config, predictions):
        if ignore_audio_noise and kind == "audio":
            evidence = replace(evidence, noise_prob=None)
        if evidence.detection not in (None, "animal"):
            space = "bioclip"
            verdict = Verdict("NOISE", "No animal was detected in this image unit.", [
                {"gate": "animal_detection", "value": evidence.detection, "threshold": "animal", "passed": False},
            ])
        else:
            if kind == "audio" and not prediction and not embedded.get(unit["unit_id"]):
                omitted[kind] += 1
                continue
            primary = thresholds.get("primary_spaces", {}).get(kind)
            space = prediction["space"] if prediction else min(
                embedded[unit["unit_id"]], key=lambda name: (name != primary, name), default=primary or "bioclip"
            )
            fitted = thresholds.get(space)
            if not prediction:
                verdict = Verdict("AMBIGUOUS", "No fitted species prediction is available for this unit.", [])
            elif fitted is None:
                verdict = Verdict("AMBIGUOUS", "There was insufficient validation evidence to fit the gates for this space.", [])
            else:
                settings = Thresholds(**{name: fitted[name] for name in Thresholds.__dataclass_fields__})
                verdict = classify(evidence, settings)
        trace = verdict.trace + [
            {"gate": gate, "value": None, "threshold": None, "passed": None}
            for gate in _GATES if gate not in {item["gate"] for item in verdict.trace}
        ]
        species = prediction.get("probe_top_labels", [])[:1] if verdict.category == "KNOWN" else []
        context = ecology.get((unit["obs_id"], species[0].casefold())) if species else None
        plausibility = context.plausibility if context else None
        # Confidence is a support score. Zero represents a verdict without a
        # numeric support signal, which §7.8 cannot represent as null.
        confidence = 0.0
        if verdict.category == "KNOWN":
            confidence = evidence.top_prob
        elif verdict.category == "UNFAMILIAR":
            if evidence.top_prob is not None and settings.p_min > 0:
                confidence = max(0.0, (settings.p_min - evidence.top_prob) / settings.p_min)
            if evidence.knn_dist is not None and settings.d_unknown < 2.0:
                distance_support = (evidence.knn_dist - settings.d_unknown) / (2.0 - settings.d_unknown)
                confidence = max(confidence, min(1.0, distance_support))
        elif verdict.category == "NOISE" and evidence.noise_prob is not None:
            confidence = evidence.noise_prob
        rows.append({
            "unit_id": unit["unit_id"], "obs_id": unit["obs_id"], "unit_type": kind, "space": space,
            "category": verdict.category, "species": species, "confidence": float(confidence),
            "fallback_rank": None, "fallback_name": None, "fallback_score": None,
            "gate_trace_json": json.dumps(trace, allow_nan=False),
            "score_breakdown_json": json.dumps({
                "probe": evidence.top_prob, "distance": evidence.knn_dist, "quality": evidence.quality,
                "noise": evidence.noise_prob, "ecology": plausibility,
            }, allow_nan=False),
            "eco_plausibility": plausibility,
            "eco_flag": ("unexpected" if context.relative_log_prior < 0 else "consistent") if context else "no_data",
            "reason": verdict.reason,
        })
    if omitted:
        counts = ", ".join(f"{kind}={count}" for kind, count in sorted(omitted.items()))
        warn(f"Skipped {sum(omitted.values())} units without embeddings ({counts})")
    return rows


def validation_thresholds(config: Config, warn) -> dict:
    """Read only val and holdout_val split rows and fit thresholds per prediction space."""
    path = table_path(config, "splits")
    result = {"fitted_on": "val+holdout_val", "objective": "species-aware four-category macro-F1 under holdout false-acceptance cap",
              "created_at": utc_now(), "primary_spaces": {"audio": None, "image": None}}
    if not path.is_file():
        warn("No validation split table is available")
        return result
    split_rows = pq.read_table(path, columns=["obs_id", "split", "role"], filters=[
        ("split", "in", ["val", "holdout_val"]),
    ]).to_pylist()
    assignments = {row["obs_id"]: row for row in split_rows}
    ids = list(assignments)
    predictions = _read(config, "predictions", ids)
    known_ids = [row["obs_id"] for row in split_rows if row["role"] == "known"]
    labels = {row["obs_id"]: row["label"] for row in _read(config, "observations", known_ids, ["obs_id", "label"])}
    cases = defaultdict(list)
    image_without_probe = []
    image_spaces = set()
    kinds = {}
    for kind, unit, prediction, evidence in unit_evidence(config, predictions, ids):
        assignment = assignments[unit["obs_id"]]
        expected = {"known": "KNOWN", "heldout": "UNFAMILIAR", "noise": "NOISE"}.get(assignment["role"])
        if expected is None:
            continue
        label = labels.get(unit["obs_id"])
        top_labels = prediction.get("probe_top_labels") or []
        species_correct = label is not None and bool(top_labels) and label == top_labels[0]
        row = ValidationCase(evidence, assignment["split"], expected, species_correct)
        if prediction:
            cases[prediction["space"]].append(row)
            kinds[prediction["space"]] = kind
            if kind == "image":
                image_spaces.add(prediction["space"])
        elif kind == "image" and expected == "NOISE":
            image_without_probe.append(row)
    for space in sorted(cases):
        examples = cases[space] + (image_without_probe if space in image_spaces else [])
        try:
            fitted = fit_thresholds(examples, max_false_acceptance=FALSE_ACCEPTANCE_CAP)
            msp_cutoff = fit_msp_cutoff(examples, max_false_acceptance=FALSE_ACCEPTANCE_CAP)
        except ValueError as error:
            warn(f"{space}: {error}")
            continue
        result[space] = {
            **asdict(fitted.thresholds), "macro_f1": fitted.macro_f1,
            "msp_cutoff": msp_cutoff,
            "holdout_false_acceptance": fitted.holdout_false_acceptance,
            "false_acceptance_cap": FALSE_ACCEPTANCE_CAP,
            "false_acceptance_cap_met": fitted.holdout_false_acceptance <= FALSE_ACCEPTANCE_CAP,
            "degraded_val_used": False,
            "counts_by_split": dict(Counter(case.split for case in examples)),
            "counts_by_category": dict(Counter(case.category for case in examples)),
        }
    for kind in result["primary_spaces"]:
        fitted_spaces = [space for space, unit_type in kinds.items() if unit_type == kind and space in result]
        if fitted_spaces:
            result["primary_spaces"][kind] = min(fitted_spaces, key=lambda space: (-result[space]["macro_f1"], space))
    if not cases:
        warn("No validation predictions are available for fitting")
    return result


def run(config: Config, force: bool = False) -> None:
    """Write fitted threshold metadata and a decision row for each available unit."""
    target = config.artifacts / "models" / "thresholds.json"
    decisions = table_path(config, "decisions")
    sources = [Path(__file__).with_name(name) for name in ("gates.py", "thresholds.py", "ecology.py")]
    inputs = [config.path, __file__, *sources, *[
        table_path(config, name) for name in ("splits", "observations", "predictions", "audio_windows", "image_dets", "eco_scores")
    ]]
    if not force and is_fresh([target, decisions], inputs):
        return
    with stage_run(config, "decide") as log:
        thresholds = validation_thresholds(config, log.warn)
        predictions = _read(config, "predictions", None)
        rows = decision_rows(config, predictions, thresholds, warn=log.warn)
        write_json(target, thresholds)
        write_table(config, "decisions", rows)
        log.n_in, log.n_out = len(predictions), len(rows)


def main() -> None:
    """Run the decision stage using the shared configuration."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config), force=args.force)


if __name__ == "__main__":
    main()
