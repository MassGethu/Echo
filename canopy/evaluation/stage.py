"""Evaluate frozen Canopy artifacts on test and holdout_test."""

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
import pyarrow.parquet as pq
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, confusion_matrix
from threadpoolctl import threadpool_limits

from canopy.brain.fusion_rows import primary_rows
from canopy.brain.spaces import discover
from canopy.common import Config, load_config, read_json, stage_parser, stage_run, table_path, write_json

from .metrics import auc, clustering, interval, recognition, unknown
from .fewshot import evaluate_fewshot
from .robustness import evaluate_mixtures


_CATEGORIES = ["KNOWN", "UNFAMILIAR", "NOISE", "AMBIGUOUS"]
_EXPERIMENTS = {
    "E1_known_recognition": "closed_set_probe",
    "E2_unknown_detection": "max_softmax_probability",
    "E3_four_category": "msp_only",
    "E4_noise_resilience": "no_noise_gate",
    "E7_clustering": "oracle_kmeans",
    "E8_fewshot": "no_new_class",
    "E9_prioritisation": "lowest_confidence_and_random",
    "E11_overlap": "single_label_argmax",
}


def _read(config: Config, name: str, columns=None, filters=None) -> list[dict]:
    path = table_path(config, name)
    return pq.read_table(path, columns=columns, filters=filters).to_pylist() if path.is_file() else []


def _missing(reason: str, baseline: str) -> dict:
    return {"status": "unavailable", "reason": reason, "n": 0, "n_groups": 0,
            "metrics": {}, "baseline": {"name": baseline, "metrics": {}}, "interval": None}


def _result(rows, metrics, baseline, baseline_metrics, metric_name, score, baseline_score, seed):
    groups = [row["group_id"] for row in rows]
    return {
        "status": "available", "n": len(groups), "n_groups": len(set(groups)), "metrics": metrics,
        "baseline": {"name": baseline, "metrics": baseline_metrics,
                     "interval": {"metric": metric_name, **interval(groups, baseline_score, seed)}},
        "interval": {"metric": metric_name, **interval(groups, score, seed)},
    }


def _known(rows, seed):
    examples = [row for row in rows if row["split"] == "test" and row["role"] == "known"
                and row["label"] is not None and row["top_label"] is not None]
    if not examples:
        return _missing("No labelled known test units with probe predictions.", "closed_set_probe")
    truth = np.array([row["label"] for row in examples])
    baseline = np.array([row["top_label"] for row in examples])
    gated = np.array([(row["species"] or ["__rejected__"])[0] if row["category"] == "KNOWN" else "__rejected__"
                      for row in examples])
    return _result(examples, recognition(truth, gated), "closed_set_probe", recognition(truth, baseline),
                   "accuracy", lambda ix: np.mean(truth[ix] == gated[ix]),
                   lambda ix: np.mean(truth[ix] == baseline[ix]), seed)


def _unknown(rows, seed):
    examples = [row for row in rows if row["role"] in {"known", "heldout"}
                and row["label"] is not None and row["msp"] is not None and row["msp_cutoff"] is not None
                and row["distance"] is not None]
    truth = np.array([row["split"] == "holdout_test" for row in examples], dtype=bool)
    if not truth.any() or truth.all():
        return _missing("Need known test and holdout_test probe rows with saved validation cutoffs.",
                        "max_softmax_probability")
    distance = np.array([row["distance"] for row in examples])
    msp = np.array([row["msp"] for row in examples])
    category = np.array([row["category"] for row in examples])
    accepted = msp >= np.array([row["msp_cutoff"] for row in examples])
    gated_correct = np.array([row["label"] in row["species"] for row in examples])
    probe_correct = np.array([row["label"] == row["top_label"] for row in examples])
    result = _result(examples, unknown(truth, distance, category == "UNFAMILIAR", category == "KNOWN", gated_correct),
                     "max_softmax_probability", unknown(truth, 1 - msp, ~accepted, accepted, probe_correct),
                     "auroc", lambda ix: auc(truth[ix], distance[ix]), lambda ix: auc(truth[ix], 1 - msp[ix]), seed)
    result["notes"] = "MSP uses its own per-space validation cutoff under the holdout false-acceptance cap."
    return result


def _four_categories(rows, seed):
    expected = {"known": "KNOWN", "heldout": "UNFAMILIAR", "noise": "NOISE"}
    examples = [row for row in rows if row["role"] in expected
                and (row["role"] == "noise" or row["label"] is not None)
                and (row["msp"] is None or row["msp_cutoff"] is not None)]
    if set(row["role"] for row in examples) != set(expected):
        return _missing("Need known, holdout and noise test decisions with available validation cutoffs.",
                        "msp_only")
    truth = np.array([expected[row["role"]] for row in examples])
    gated = np.array([row["category"] for row in examples])
    msp_rule = np.array(["AMBIGUOUS" if row["msp"] is None else
                         "KNOWN" if row["msp"] >= row["msp_cutoff"] else "UNFAMILIAR" for row in examples])
    gated_match = np.array([row["label"] in row["species"] for row in examples])
    probe_match = np.array([row["label"] == row["top_label"] for row in examples])

    def score(guess, match, indices):
        result = []
        for label in _CATEGORIES:
            actual, predicted = truth[indices] == label, guess[indices] == label
            total = actual.sum() + predicted.sum()
            correct = actual & predicted
            if label == "KNOWN":
                correct &= match[indices]
            result.append(2 * correct.sum() / total if total else 0.0)
        return float(np.mean(result))

    def metrics(guess, match):
        return {"macro_f1": score(guess, match, np.arange(len(truth))), "confusion_labels": _CATEGORIES,
                "confusion_matrix": confusion_matrix(truth, guess, labels=_CATEGORIES).tolist(),
                "misidentified_known": int(np.sum((truth == "KNOWN") & (guess == "KNOWN") & ~match))}

    report = _result(examples, metrics(gated, gated_match), "msp_only", metrics(msp_rule, probe_match), "macro_f1",
                     lambda ix: score(gated, gated_match, ix), lambda ix: score(msp_rule, probe_match, ix), seed)
    report.update(degraded_inputs_included=[],
                  notes="Degraded test inputs are not included. Category matrix and species-aware macro-F1 are reported separately.")
    return report


def _clusters(config, rows, memberships, seed):
    selected = {(row["unit_id"], row["space"]): row for row in rows
                if row["split"] == "holdout_test" and row["category"] == "UNFAMILIAR" and row["label"] is not None}
    by_space = {}
    for space in discover(config) if memberships else []:
        matches = [(selected[key], member["cluster_id"]) for member in memberships
                   if (key := (member["unit_id"], member["space"])) in selected and key[1] == space.name]
        if len(matches) < 2:
            continue
        examples, predicted = zip(*matches)
        labels = np.array([row["label"] for row in examples])
        index = space.units(sorted({row["obs_id"] for row in examples})).set_index("unit_id").row
        if not all(row["unit_id"] in index.index for row in examples):
            continue
        vectors = space.vectors(index.loc[[row["unit_id"] for row in examples]].to_numpy())
        with threadpool_limits(limits=1):
            oracle = KMeans(n_clusters=len(set(labels)), random_state=seed, n_init=10).fit_predict(vectors)
        predicted = np.asarray(predicted)

        def ari(ix, guesses):
            ix = ix[guesses[ix] >= 0]
            return float(adjusted_rand_score(labels[ix], guesses[ix])) if len(ix) >= 2 else None

        by_space[space.name] = _result(examples, clustering(labels, predicted), "oracle_kmeans",
                                       clustering(labels, oracle), "ari", lambda ix: ari(ix, predicted),
                                       lambda ix: ari(ix, oracle), seed)
    if not by_space:
        return _missing("No scored holdout_test unfamiliar cluster membership with vectors.", "oracle_kmeans")
    space = min(by_space, key=lambda name: (-by_space[name]["n"], name))
    return {**by_space[space], "space": space, "by_space": by_space,
            "notes": "Headline uses the best-covered space by sample count. K-means receives the true species count only as an evaluation oracle."}


def _priority(rows, memberships, cases, seed):
    cases = sorted(cases, key=lambda row: (row["space"], row["cluster_id"]))
    case_index = {(case["space"], case["cluster_id"]): i for i, case in enumerate(cases)}
    selected = {(row["unit_id"], row["space"]): row for row in rows}
    examples, assigned = [], []
    for member in memberships:
        row = selected.get((member["unit_id"], member["space"]))
        case = case_index.get((member["space"], member["cluster_id"]))
        if row is not None and case is not None and row["msp"] is not None and row["label"] is not None:
            examples.append(row)
            assigned.append(case)
    if not examples:
        return _missing("No test-side case members with labels and probe scores.", "lowest_confidence_and_random")
    relevant_rows = np.array([row["role"] == "heldout" for row in examples])
    scores = np.array([row["msp"] for row in examples])
    assigned = np.asarray(assigned)
    priority = np.array([case["priority"] for case in cases])
    random = np.random.default_rng(seed).random(len(cases))

    def ranking(ix, method):
        membership = assigned[ix]
        counts = np.bincount(membership, minlength=len(cases))
        active = np.flatnonzero(counts)
        held_out = np.bincount(membership, weights=relevant_rows[ix], minlength=len(cases))
        confidence = np.bincount(membership, weights=scores[ix], minlength=len(cases))
        order_score = {"priority": -priority[active], "lowest_confidence": confidence[active] / counts[active],
                       "random": random[active]}[method]
        order = active[np.argsort(order_score, kind="stable")]
        relevant = held_out[order] > counts[order] / 2
        ranks = np.flatnonzero(relevant) + 1
        return {**{f"precision_at_{k}": float(relevant[:k].mean()) for k in (3, 5, 10)},
                "mean_rank": float(ranks.mean()) if len(ranks) else None, "n_cases": len(order)}

    ix = np.arange(len(examples))
    report = _result(examples, ranking(ix, "priority"), "lowest_confidence", ranking(ix, "lowest_confidence"),
                     "precision_at_3", lambda indices: ranking(indices, "priority")["precision_at_3"],
                     lambda indices: ranking(indices, "lowest_confidence")["precision_at_3"], seed)
    report["additional_baselines"] = [{
        "name": "random", "metrics": ranking(ix, "random"),
        "interval": {"metric": "precision_at_3", **interval(
            [row["group_id"] for row in examples], lambda indices: ranking(indices, "random")["precision_at_3"], seed
        )},
    }]
    report["notes"] = "A case is relevant when a majority of its labelled test-side members are held-out. Rankings cap k at available cases."
    return report


def _per_space(rows, evaluate, baseline: str) -> dict:
    """Report independent strata and pick a headline by sample count."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["unit_type"], row["space"]].append(row)
    strata = {}
    for (unit_type, space), examples in sorted(groups.items()):
        strata[f"{unit_type}/{space}"] = {**evaluate(examples), "unit_type": unit_type, "space": space}
    if not strata:
        return {**_missing("No eligible test decisions.", baseline), "by_space": {}}
    headline = min(strata, key=lambda key: (strata[key]["status"] != "available", -strata[key]["n"], key))
    return {**strata[headline], "by_space": strata}


def _snapshot(config: Config, paths: list[Path]) -> dict:
    root = Path(__file__).resolve().parents[2]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False)
    split = table_path(config, "splits")
    summary_path = config.artifacts / "splits_summary.json"
    summary = read_json(summary_path) if summary_path.is_file() else {}
    return {
        "dataset_id": config.dataset_id, "pipeline_version": "v1-prefog", "git_sha": commit.stdout.strip() or None,
        "config_hash": config.hash, "splits_hash": sha256(split.read_bytes()).hexdigest() if split.is_file() else None,
        "created_at": datetime.fromtimestamp(max((path.stat().st_mtime for path in paths if path.is_file()),
                                                 default=0), timezone.utc).isoformat(),
        "split_summary": summary, "holdout": summary.get("holdout", {}),
        "disclosures": [
            "Held-out species and older files may appear in pretrained model training data.",
            "Intervals resample observation groups while keeping fitted models and cluster assignments fixed.",
        ],
    }


def run(config: Config) -> None:
    """Write repeatable experiment metrics or explicit unavailable records."""
    with stage_run(config, "evaluate") as log:
        filters = [("split", "in", ["test", "holdout_test"])]
        assignments = {row["obs_id"]: row for row in _read(config, "splits", filters=filters)
                       if row["role"] in {"known", "heldout", "noise"}}
        matches = [("obs_id", "in", sorted(assignments))]
        thresholds_path = config.artifacts / "models" / "thresholds.json"
        thresholds = read_json(thresholds_path) if thresholds_path.is_file() else {}
        decisions = primary_rows(_read(config, "decisions", filters=matches), thresholds.get("primary_spaces", {}))
        labels = {row["obs_id"]: row["label"] for row in _read(config, "observations", ["obs_id", "label"], matches)}
        predictions = {(row["unit_id"], row["space"]): row for row in _read(config, "predictions", filters=matches)}
        rows = []
        for decision in decisions:
            probe = predictions.get((decision["unit_id"], decision["space"]), {})
            rows.append({
                **decision, **assignments[decision["obs_id"]], "label": labels.get(decision["obs_id"]),
                "msp": next(iter(probe.get("probe_top_probs") or []), None),
                "top_label": next(iter(probe.get("probe_top_labels") or []), None),
                "msp_cutoff": thresholds.get(decision["space"], {}).get("msp_cutoff"), "distance": probe.get("knn_dist"),
            })
        case_path = config.artifacts / "cases.json"
        memberships = _read(config, "clusters")
        cases = read_json(case_path) if case_path.is_file() else []
        seed = config["seed"]
        paths = [config.path, thresholds_path, case_path, config.artifacts / "splits_summary.json", *[
            table_path(config, name) for name in ("splits", "observations", "decisions", "predictions", "clusters")
        ], *sorted((config.artifacts / "embeddings").glob("*.npy"))]
        mix_folder = config.artifacts.with_name(f"{config.dataset_id}_mix_test")
        paths.extend([mix_folder / name for name in ("mixtures.parquet", "observations.parquet", "audio_windows.parquet")])
        paths.extend(sorted((mix_folder / "embeddings").glob("*.npy")))
        report = _snapshot(config, paths)
        report["experiments"] = {
            "E1_known_recognition": _per_space(rows, lambda group: _known(group, seed), "closed_set_probe"),
            "E2_unknown_detection": _per_space(rows, lambda group: _unknown(group, seed), "max_softmax_probability"),
            "E3_four_category": _per_space(rows, lambda group: _four_categories(group, seed), "msp_only"),
            "E7_clustering": _clusters(config, rows, memberships, seed),
            "E8_fewshot": evaluate_fewshot(config, rows, thresholds),
            "E9_prioritisation": _per_space(rows, lambda group: _priority(group, memberships, cases, seed),
                                             "lowest_confidence_and_random"),
        } if assignments else {name: _missing("No test or holdout_test split rows.", baseline)
                               for name, baseline in _EXPERIMENTS.items()}
        e4, e11 = evaluate_mixtures(config, assignments, thresholds, log.warn)
        report["experiments"].update(E4_noise_resilience=e4, E11_overlap=e11)
        e3 = report["experiments"]["E3_four_category"]
        e3["degraded_inputs_included"] = ["audio_noise"] if e4["status"] == "available" else []
        e3["degraded_audio"] = {"status": e4["status"], "by_snr": e4.get("by_snr", {}),
                               **({"reason": e4["reason"]} if "reason" in e4 else {})}
        if e3["degraded_inputs_included"]:
            e3["notes"] = "The headline covers the ordinary four-category test set. Noisy audio appears separately by SNR under degraded_audio."
        rotations_path = config.artifacts / "rotations.json"
        if rotations_path.is_file():
            rotations = read_json(rotations_path)
            if rotations["config_hash"] == config.hash:
                report["experiments"]["E13_holdout_rotation"] = rotations["experiment"]
            else:
                log.warn("rotations.json was made with other settings and is left out")
        if case_path.is_file() and not cases:
            log.warn("No discovery cases available for test-side ranking")
        write_json(config.artifacts / "eval.json", report)
        log.n_in, log.n_out = len(rows), len(report["experiments"])


def main() -> None:
    """Run the evaluation stage against existing artifacts."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config))


if __name__ == "__main__":
    main()
