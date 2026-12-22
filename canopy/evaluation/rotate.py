"""E13: five folds over species. Each species is hidden from training once; the frozen embeddings are reused.

Each rotation gets its own split, probes, noise gate, thresholds and clusters in
``artifacts/rotations/<dataset_id>/``. The main results are only read, never written.
Ecology is left out: it needs the reference-data build and does not decide a category.
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import canopy.audio.fit as audio_fit
from canopy.brain import cluster, decide, fit, fuse, predict
from canopy.common import Config, load_config, read_json, read_table, write_json, write_table
from canopy.split.splitter import _groups, build_splits, settings_from_config

from . import stage
from .rotations import plan_rotations

FOLDS = 5
TABLES = ("audio_windows.parquet", "image_dets.parquet")


def species_folds(reference: Config, observations: pd.DataFrame) -> list[tuple[list[str], list[str]]]:
    """Return (validation, test) hidden species per fold: test is one fold, validation the next.

    Species with recordings are dealt out first so that every fold can test sound.
    """
    settings = settings_from_config(reference)
    known = observations[observations.label.notna() & (observations.is_noise_label != True)]  # noqa: E712
    counts = known.groupby("label").obs_id.size()
    eligible = sorted(counts[counts >= settings.holdout_min_units].index)
    np.random.default_rng(reference["seed"]).shuffle(eligible)
    heard = set(known[known.modality == "audio"].label)
    ordered = [s for s in eligible if s in heard] + [s for s in eligible if s not in heard]
    folds = [ordered[i::FOLDS] for i in range(FOLDS)]
    return [(folds[(i + 1) % FOLDS], test) for i, test in enumerate(folds)]


def without_shared_sessions(observations: pd.DataFrame, config: Config, val: list[str], test: list[str]) -> pd.DataFrame:
    """Hide the labels of validation-species files whose session also holds a test species.

    The splitter then excludes those files, so no session is in both hidden sets.
    """
    sessions = observations.obs_id.map(_groups(observations, settings_from_config(config))[0])
    shared = observations.label.isin(val) & sessions.isin(set(sessions[observations.label.isin(test)]))
    print(f"excluded {int(shared.sum())} of {int(observations.label.isin(val).sum())} validation-species files")
    return observations.assign(label=observations.label.mask(shared))


def run_rotation(reference: Config, index: int) -> dict:
    """Run rotation ``index`` (0 to 4) from split to evaluation and return its eval report."""
    plan = plan_rotations(reference)[index]
    config = plan.config
    observations = read_table(reference, "observations").assign(dataset_id=config.dataset_id)
    val, test = species_folds(reference, observations)[index]
    config.data["split"].update(holdout_val_species=val, holdout_test_species=test)
    observations = without_shared_sessions(observations, config, val, test)
    shutil.rmtree(config.artifacts, ignore_errors=True)
    (config.artifacts / "logs").mkdir(parents=True)
    config.path.write_text(yaml.safe_dump(config.data, sort_keys=False), encoding="utf-8")
    write_table(config, "observations", observations)
    split = build_splits(observations, config)
    write_table(config, "splits", split.splits)
    write_json(config.artifacts / "splits_summary.json", split.summary)
    for name in TABLES:
        if (reference.artifacts / name).is_file():
            shutil.copy(reference.artifacts / name, config.artifacts / name)
    shutil.copytree(plan.embedding_source, config.artifacts / "embeddings")
    audio_fit.run(config, force=True)
    fit.run(config, force=True)
    predict.run(config, force=True)
    decide.run(config, force=True)
    fuse.run(config)
    cluster.run(config, force=True)
    stage.run(config)
    return read_json(config.artifacts / "eval.json")


def summarise(reference: Config) -> dict:
    """Average the folds for ``eval.json``. ``evaluate`` drops the summary when the config has changed."""
    folds = []
    for plan in plan_rotations(reference):
        used = load_config(plan.config.path)
        same = {**used.data, "split": reference["split"], "dataset_id": reference.dataset_id, "seed": reference["seed"]}
        if same != reference.data:
            raise ValueError(f"{plan.config.path} was run with other settings; run every fold again")
        folds.append(read_json(plan.config.artifacts / "eval.json"))
    by_space, always = {}, []
    for key in folds[0]["experiments"]["E2_unknown_detection"]["by_space"]:
        space = key.rpartition("/")[2]
        metrics, baseline = {}, {}
        for experiment, entry, names in (
            ("E1_known_recognition", key, ("macro_f1",)),
            ("E2_unknown_detection", key, ("auroc", "false_acceptance_rate", "known_accuracy_after_rejection", "known_coverage")),
            ("E7_clustering", space, ("purity", "ari", "coverage")),
        ):
            results = [fold["experiments"][experiment]["by_space"][entry] for fold in folds]
            for name in names:
                values = [result["metrics"][name] for result in results]
                metrics[name] = float(np.mean(values))
                others = [result.get("baseline", {}).get("metrics", {}).get(name) for result in results]
                # Each experiment has its own baseline, so only the unknown-detection one is shown here.
                if experiment == "E2_unknown_detection" and None not in others:
                    baseline[name] = float(np.mean(others))
                if name in ("false_acceptance_rate", "ari"):
                    pick = max if name == "false_acceptance_rate" else min
                    metrics[f"{name}_worst_fold"] = float(pick(values))
                    if name in baseline:
                        baseline[f"{name}_worst_fold"] = float(pick(others))
        always.append(f"{np.mean([f['experiments']['E1_known_recognition']['by_space'][key]['baseline']['metrics']['macro_f1'] for f in folds]):.3f} for {key.partition('/')[0]}")
        by_space[key] = {
            "status": "available", "space": space, "n": sum(
                fold["experiments"]["E2_unknown_detection"]["by_space"][key]["n"] for fold in folds),
            "metrics": metrics, "baseline": {"name": "max_softmax_probability", "metrics": baseline},
        }
    return {
        "config_hash": reference.hash, "folds": [fold["holdout"]["test_species"] for fold in folds],
        "experiment": {
            "status": "available", "by_space": by_space, "n_folds": len(folds),
            "notes": f"Mean over {len(folds)} folds. Each species with enough files is hidden from training once. "
                     "Settings were chosen on the main validation split, not on these folds. "
                     f"Always naming a species has a macro-F1 of {' and '.join(always)}.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--index", type=int, choices=range(FOLDS), help="run one fold")
    action.add_argument("--summarise", action="store_true", help="write rotations.json once all folds have run")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.summarise:
        path = config.artifacts / "rotations.json"
        write_json(path, summarise(config))
        print(path)
    else:
        print("done", args.index + 1, run_rotation(config, args.index)["holdout"])


if __name__ == "__main__":
    main()
