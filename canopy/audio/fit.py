"""Fit the Perch noise gate on train and score all audio windows."""

import fcntl
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import auc, precision_recall_curve, precision_score, recall_score

from canopy.common import Config, load_config, read_embeddings, read_json, read_table, write_table
from canopy.common import is_fresh, stage_parser, stage_run, table_path


def _labelled(splits: Path, windows: pd.DataFrame, split: str) -> pd.DataFrame:
    assignments = pq.read_table(
        splits, columns=["obs_id", "group_id", "role"],
        filters=[("split", "=", split), ("role", "in", ["noise", "known"])],
    ).to_pandas()
    return windows[["obs_id", "emb_row"]].merge(assignments, on="obs_id", validate="many_to_one")


def _fit_train(train: pd.DataFrame, embeddings: np.ndarray, seed: int) -> LogisticRegression:
    model = LogisticRegression(random_state=seed)
    model.fit(embeddings[train["emb_row"].to_numpy()], train["role"].eq("noise").to_numpy())
    return model


def _counts(rows: pd.DataFrame) -> dict[str, int]:
    return {
        "windows": len(rows),
        "clips": int(rows["obs_id"].nunique()),
        "groups": int(rows["group_id"].nunique()),
        "noise_clips": int(rows.loc[rows["role"].eq("noise"), "obs_id"].nunique()),
        "known_clips": int(rows.loc[rows["role"].eq("known"), "obs_id"].nunique()),
    }


def _validation_metrics(val: pd.DataFrame, probabilities: np.ndarray) -> dict[str, float | int]:
    clips = val.assign(probability=probabilities[val["emb_row"].to_numpy()]).groupby("obs_id").agg(
        probability=("probability", "mean"), role=("role", "first"),
    )
    labels = clips["role"].eq("noise")
    predicted = clips["probability"].ge(0.5)
    precision, recall, _ = precision_recall_curve(labels, clips["probability"])
    return {
        **_counts(val),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "pr_auc": float(auc(recall, precision)),
    }


def run(config: Config, force: bool = False) -> None:
    """Fit on labelled train windows, report clip-level val and publish probabilities."""
    if config["audio"]["model"] != "perch_v2":
        raise ValueError("The noise gate expects the Perch embedding space")
    splits = table_path(config, "splits")
    observations = table_path(config, "observations")
    windows_path = table_path(config, "audio_windows")
    embedding_path = config.artifacts / "embeddings/perch.npy"
    model_path = config.artifacts / "models/noise_clf_perch.joblib"
    inputs = [splits, observations, windows_path, embedding_path]
    for path in inputs:
        if not path.is_file():
            raise FileNotFoundError(f"missing input: {path}")

    (config.artifacts / "logs").mkdir(exist_ok=True)
    with (config.artifacts / "logs/.audio.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with stage_run(config, "audio_fit") as log:
            windows = read_table(config, "audio_windows")
            readable = pq.read_table(
                observations, columns=["obs_id"],
                filters=[("modality", "=", "audio"), ("readable", "=", True)],
            )
            missing = set(readable["obs_id"].to_pylist()) - set(windows["obs_id"])
            if missing:
                cache_path = embedding_path.parent / ".perch_cache.json"
                manifest = read_json(cache_path) if cache_path.is_file() else {}
                failed = set(manifest.get("failed_obs_ids", [])) & set(manifest.get("signatures", {}))
                unexplained = missing - failed
                if unexplained:
                    raise ValueError(
                        f"audio_windows is missing {len(unexplained)} readable audio observations. "
                        "Run the full audio stage before fitting."
                    )
                log.warn(f"Skipping {len(missing)} readable audio observation(s) that failed audio preparation.")
            train = _labelled(splits, windows, "train")
            val = _labelled(splits, windows, "val")
            roles = {"noise", "known"}
            log.n_in = len(train)
            log.n_out = len(windows)
            report = {"train": _counts(train), "val": _counts(val)}
            if set(train["role"]) != roles:
                log.warn("Noise gate unavailable: train lacks embedded clips in both the noise and known roles.")
                model_path.unlink(missing_ok=True)
                if windows["noise_prob"].notna().any():
                    write_table(config, "audio_windows", windows.assign(noise_prob=None))
                report["val"].update(precision=None, recall=None, pr_auc=None)
                print(json.dumps(report, sort_keys=True))
                return
            has_validation_roles = set(val["role"]) == roles
            if not has_validation_roles:
                log.warn("Validation metrics unavailable: val lacks embedded clips in both the noise and known roles.")
            if not force and is_fresh([model_path], [*inputs, config.path]):
                print("audio_fit: skipped (current noise classifier)")
                return
            embeddings = read_embeddings(config, "perch")
            indices = windows["emb_row"].to_numpy()
            if not np.array_equal(np.sort(indices), np.arange(len(embeddings))):
                raise ValueError("audio_windows emb_row must reference each Perch embedding exactly once")
            if set(train["group_id"]) & set(val["group_id"]):
                raise ValueError("train and val share recording groups")

            model = _fit_train(train, embeddings, config["seed"])
            # All-row inference is permitted. Only the validation view reaches metrics.
            probabilities = model.predict_proba(embeddings)[:, 1]
            if has_validation_roles:
                report["val"] = _validation_metrics(val, probabilities)
            else:
                report["val"].update(precision=None, recall=None, pr_auc=None)
            windows["noise_prob"] = probabilities[indices]
            model_path.parent.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=model_path.parent) as temporary:
                staged = Path(temporary) / model_path.name
                joblib.dump(model, staged)
                write_table(config, "audio_windows", windows)
                staged.replace(model_path)
            print(json.dumps(report, sort_keys=True))


def main() -> None:
    """Run the noise classifier stage against an existing split and Perch artifacts."""
    parser = stage_parser(__doc__)
    args = parser.parse_args()
    if args.limit is not None:
        parser.error("audio fit requires the full embedding artifact")
    run(load_config(args.config), force=args.force)


if __name__ == "__main__":
    main()
