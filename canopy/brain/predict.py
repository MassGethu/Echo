"""Score units in every split using the fitted species probes."""

import joblib
import numpy as np
import pyarrow.parquet as pq
import pandas as pd
from scipy.special import softmax, xlogy

from canopy.common import Config, is_fresh, load_config, read_json, stage_parser, stage_run, table_path, write_table

from .fit import _labelled, known_assignments, logits, model_paths, recording_weights
from .spaces import Space, discover, normalise


# Cosine distance is bounded by two. A group with no independent references
# gets no neighbour IDs and the most conservative possible distance.
MAX_DISTANCE = 2.0


def score_space(reference: Config, reference_space: Space, query_space: Space, *, exclude_train_group: bool) -> list[dict]:
    """Score query vectors using fitted reference models and train neighbours."""
    paths = model_paths(reference, reference_space.name)
    probe = joblib.load(paths["probe"])
    classes = read_json(paths["classes"])["classes"]
    temperature = read_json(paths["temperature"])["temperature"]
    prototypes = np.load(paths["prototypes"])
    indices = np.load(paths["index"])
    assignments = known_assignments(reference, "train")
    train = _labelled(reference, reference_space, assignments).set_index("row").loc[indices]
    refs = reference_space.vectors(indices)
    weights = recording_weights(train)
    labels = train.label.to_numpy()
    ref_groups = train.group_id.to_numpy()
    ref_ids = train.unit_id.to_numpy()
    # Any training observation sharing a known reference group requires the
    # same exclusion, even if the observation itself has a different role.
    units = query_space.units().sort_values("unit_id")
    if exclude_train_group:
        train_groups = pq.read_table(
            table_path(reference, "splits"), columns=["obs_id", "group_id"], filters=[("split", "=", "train")],
        ).to_pandas().set_index("obs_id").group_id
        units["train_group"] = units.obs_id.map(train_groups)
    else:
        units["train_group"] = pd.NA
    output = []
    for group, rows in units.groupby("train_group", dropna=False, sort=False):
        independent = np.ones(len(refs), dtype=bool)
        group_prototypes = prototypes
        if isinstance(group, str) and (ref_groups == group).any():
            independent = ref_groups != group
            means = []
            for label in classes:
                mask = independent & (labels == label)
                if mask.any():
                    means.append(np.average(refs[mask], weights=weights[mask], axis=0))
            group_prototypes = normalise(np.asarray(means)) if means else prototypes[:0]
        candidates = np.flatnonzero(independent)
        for start in range(0, len(rows), 128):
            batch = rows.iloc[start:start + 128]
            vectors = query_space.vectors(batch.row.to_numpy())
            probabilities = softmax(logits(probe, vectors) / temperature, axis=1)
            similarity = vectors @ refs[candidates].T
            order = np.argsort(-similarity, axis=1, kind="stable")[:, :3]
            nearest = candidates[order]
            knn = (1 - np.take_along_axis(similarity, order, axis=1).mean(axis=1)
                   if len(candidates) else np.full(len(batch), MAX_DISTANCE))
            proto = (1 - (vectors @ group_prototypes.T).max(axis=1)
                     if len(group_prototypes) else np.full(len(batch), MAX_DISTANCE))
            for i, unit in enumerate(batch.itertuples(index=False)):
                probs = probabilities[i]
                ranked = np.argsort(-probs, kind="stable")
                output.append({
                    "unit_id": unit.unit_id, "obs_id": unit.obs_id,
                    "unit_type": query_space.unit_type, "space": query_space.name,
                    "probe_top_labels": [classes[index] for index in ranked],
                    "probe_top_probs": probs[ranked].tolist(),
                    "margin": float(probs[ranked[0]] - probs[ranked[1]]),
                    "entropy": float(-xlogy(probs, probs).sum()),
                    "knn_dist": float(np.clip(knn[i], 0, MAX_DISTANCE)),
                    "proto_dist": float(np.clip(proto[i], 0, MAX_DISTANCE)),
                    "nearest_ref_unit_ids": ref_ids[nearest[i]].tolist(),
                })
    return output


def run(config: Config, force: bool = False) -> None:
    """Write the §7.7 prediction table without computing test metrics."""
    with stage_run(config, "predict") as log:
        output = []
        base_inputs = [config.path, table_path(config, "observations"), table_path(config, "splits")]
        inputs = base_inputs.copy()
        usable = []
        for space in discover(config):
            source = [*base_inputs, space.table, space.path, space.path.with_suffix(".json")]
            paths = list(model_paths(config, space.name).values())
            if not is_fresh(paths, source):
                log.warn(f"{space.name}: no current fitted probe")
                continue
            usable.append(space)
            inputs.extend([space.table, space.path, space.path.with_suffix(".json"), *paths])
        if usable and not force and is_fresh([table_path(config, "predictions")], inputs):
            return
        for space in usable:
            output.extend(score_space(config, space, space, exclude_train_group=True))
        output.sort(key=lambda row: (row["space"], row["unit_id"]))
        write_table(config, "predictions", output)
        log.n_in = log.n_out = len(output)


def main() -> None:
    """Run species prediction from the pipeline or command line."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config), force=args.force)


if __name__ == "__main__":
    main()
