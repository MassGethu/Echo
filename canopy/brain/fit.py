"""Fit Canopy species probes and calibrate them on known validation observations."""

from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize_scalar
from scipy.special import log_softmax, softmax
from sklearn.linear_model import LogisticRegression

from canopy.common import Config, is_fresh, load_config, read_json, stage_parser, stage_run, table_path, write_json

from .spaces import Space, discover, normalise

# Allow up to tenfold logit sharpening while bounding the separable-val collapse.
MIN_TEMPERATURE = 0.1


def known_assignments(config: Config, split: str) -> pd.DataFrame:
    """Read the known assignments for one explicitly permitted fitting split."""
    if split not in ("train", "val"):
        raise ValueError("Species fitting only accepts train or val")
    return pq.read_table(
        table_path(config, "splits"), columns=["obs_id", "group_id"],
        filters=[("split", "=", split), ("role", "=", "known")],
    ).to_pandas()


def _labelled(config: Config, space: Space, assignments: pd.DataFrame) -> pd.DataFrame:
    ids = assignments.obs_id.tolist()
    labels = pq.read_table(
        table_path(config, "observations"), columns=["obs_id", "label"],
        filters=[("obs_id", "in", ids)],
    ).to_pandas()
    return (space.units(ids).merge(assignments, on="obs_id", validate="many_to_one")
            .merge(labels, on="obs_id", validate="many_to_one").dropna(subset=["label"])
            .sort_values(["row", "unit_id"]))


def recording_weights(rows: pd.DataFrame) -> np.ndarray:
    """Give each observation equal total weight, scaled to mean unit weight one."""
    weights = 1.0 / rows.groupby("obs_id").obs_id.transform("size").to_numpy()
    return weights / weights.mean()


def logits(probe: LogisticRegression, vectors: np.ndarray) -> np.ndarray:
    """Return one logit per class, including for binary probes."""
    scores = probe.decision_function(vectors)
    return np.column_stack([np.zeros(len(scores)), scores]) if scores.ndim == 1 else scores


def _ece(probabilities: np.ndarray, target: np.ndarray, weights: np.ndarray) -> float:
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == target
    bins = np.minimum((confidence * 10).astype(int), 9)
    gap = np.bincount(bins, weights=weights * (correct - confidence), minlength=10)
    return float(np.abs(gap).sum() / weights.sum())


def calibrate(scores: np.ndarray, target: np.ndarray, weights: np.ndarray) -> dict:
    """Minimise validation NLL within the temperature range and report ECE."""
    def nll(log_temperature: float) -> float:
        log_probs = log_softmax(scores / np.exp(log_temperature), axis=1)
        return float(-np.average(log_probs[np.arange(len(target)), target], weights=weights))

    lower = float(np.log(MIN_TEMPERATURE))
    result = minimize_scalar(nll, bounds=(lower, 5), method="bounded")
    candidates = [0.0, lower]
    if result.success:
        candidates.append(float(result.x))
    optimum = min(candidates, key=nll)
    at_floor = optimum == lower
    temperature = MIN_TEMPERATURE if at_floor else float(np.exp(optimum))
    return {
        "temperature": temperature, "fitted_on": "val", "ece_bins": 10,
        "temperature_min": MIN_TEMPERATURE, "temperature_min_reached": at_floor,
        "ece_before": _ece(softmax(scores, axis=1), target, weights),
        "ece_after": _ece(softmax(scores / temperature, axis=1), target, weights),
        "nll_before": nll(0), "nll_after": nll(optimum),
    }


def model_paths(config: Config, name: str) -> dict[str, Path]:
    """Return the BRN-02 artifact paths for a space."""
    root = config.artifacts / "models"
    return {
        "probe": root / f"probe_{name}.joblib",
        "temperature": root / f"temperature_{name}.json",
        "prototypes": root / f"prototypes_{name}.npy",
        "classes": root / f"prototypes_{name}.json",
        "index": root / f"knn_index_{name}.npy",
    }


def run(config: Config, force: bool = False) -> None:
    """Write probes, validation temperatures, prototypes and train reference indices."""
    with stage_run(config, "fit") as log:
        spaces = discover(config)
        if not spaces:
            log.warn("No mapped embedding spaces are available")
            return
        train_assignments = known_assignments(config, "train")
        val_assignments = known_assignments(config, "val")
        if set(train_assignments.group_id) & set(val_assignments.group_id):
            raise ValueError("Known train and val share groups")
        inputs = [config.path, table_path(config, "observations"), table_path(config, "splits")]
        for space in spaces:
            paths = model_paths(config, space.name)
            if not force and is_fresh(paths.values(), [*inputs, space.table, space.path, space.path.with_suffix(".json")]):
                cached = read_json(paths["temperature"])
                if cached.get("temperature_min") == MIN_TEMPERATURE:
                    if cached.get("temperature_min_reached"):
                        log.warn(f"{space.name}: cached fit reached temperature floor {MIN_TEMPERATURE}")
                    continue
            train = _labelled(config, space, train_assignments)
            if train.label.nunique() < 2:
                log.warn(f"{space.name}: need at least two embedded train-known classes")
                continue
            indices = train.row.to_numpy(dtype=np.int64)
            if len(set(indices)) != len(indices):
                raise ValueError(f"{space.name}: duplicate training embedding rows")
            x = space.vectors(indices)
            weights = recording_weights(train)
            probe = LogisticRegression(max_iter=3000, random_state=config["seed"], **config["probe"].get(space.name, {}))
            probe.fit(x, train.label, sample_weight=weights)
            classes = probe.classes_.tolist()
            prototypes = []
            for label in classes:
                mask = train.label.eq(label).to_numpy()
                prototypes.append(np.average(x[mask], axis=0, weights=weights[mask]))
            val = _labelled(config, space, val_assignments)
            eligible = val[val.label.isin(classes)]
            if eligible.empty:
                log.warn(f"{space.name}: no validation units for fitted classes; using temperature 1")
                report = {"temperature": 1.0, "fitted_on": None, "ece_before": None, "ece_after": None,
                          "temperature_min": MIN_TEMPERATURE, "temperature_min_reached": False}
            else:
                target = pd.Index(classes).get_indexer(eligible.label)
                scores = logits(probe, space.vectors(eligible.row.to_numpy()))
                report = calibrate(scores, target, recording_weights(eligible))
                if report["temperature_min_reached"]:
                    log.warn(f"{space.name}: validation calibration reached temperature floor {MIN_TEMPERATURE}")
            report.update(n_val=len(eligible), n_val_observations=int(eligible.obs_id.nunique()),
                          n_val_unseen_class=len(val) - len(eligible), n_train=len(train))
            print(f"{space.name}: {report}")
            folder = paths["probe"].parent
            folder.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=folder) as temporary:
                staged = {key: Path(temporary) / path.name for key, path in paths.items()}
                joblib.dump(probe, staged["probe"])
                np.save(staged["prototypes"], normalise(np.asarray(prototypes)))
                np.save(staged["index"], indices)
                write_json(staged["classes"], {"classes": classes})
                write_json(staged["temperature"], report)
                for key in paths:
                    staged[key].replace(paths[key])
            log.n_in += len(train)
            log.n_out += 1


def main() -> None:
    """Run species probe fitting from the pipeline or command line."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config), force=args.force)


if __name__ == "__main__":
    main()
