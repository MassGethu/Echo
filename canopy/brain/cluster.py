"""Cluster unfamiliar verdicts and publish label-free investigation cases."""

from collections import defaultdict
import json
from math import log1p
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from sklearn.cluster import HDBSCAN
from sklearn.decomposition import PCA

from canopy.common import Config, is_fresh, load_config, read_json, stage_parser, stage_run
from canopy.common import table_path, write_json, write_table

from .cluster_support import measure_recurrence
from .cluster_selection import compare_granularity, observation_means
from .fit import model_paths
from .fusion_rows import primary_rows
from .spaces import discover, normalise


def _projection(vectors: np.ndarray) -> np.ndarray:
    """Use deterministic PCA display coordinates in the legacy umap columns."""
    dims = min(2, *vectors.shape)
    if len(vectors) == 1 or not np.any(vectors != vectors[0]):
        return np.zeros((len(vectors), 2))
    coords = PCA(n_components=dims, svd_solver="full").fit_transform(vectors)
    return np.pad(coords, ((0, 0), (0, 2 - dims)))


def _mean(values) -> float | None:
    observed = [value for value in values if value is not None]
    return float(np.mean(observed)) if observed else None


def _settings(config: Config, space: str) -> dict:
    """Return the space's own cluster settings, or the shared ones."""
    return config["cluster"]["spaces"].get(space, config["cluster"])


def _density(vectors: np.ndarray, settings: dict) -> tuple[np.ndarray, np.ndarray]:
    minimum = max(settings["min_cluster_size"], settings["min_samples"] or 1)
    if len(vectors) < minimum:
        return np.full(len(vectors), -1), np.zeros(len(vectors))
    dims = settings["pca_dims"]
    if dims and dims < min(vectors.shape):
        vectors = PCA(n_components=dims, svd_solver="full").fit_transform(vectors)
    model = HDBSCAN(min_cluster_size=settings["min_cluster_size"], min_samples=settings["min_samples"],
                    cluster_selection_method=settings["method"], allow_single_cluster=False, copy=True)
    return model.fit_predict(vectors), model.probabilities_


def _holdout_val_labels(config: Config, ids: list[str]) -> dict[str, str]:
    """Read labels only after selecting candidate holdout_val observation IDs."""
    splits, observations = (table_path(config, name) for name in ("splits", "observations"))
    if not ids or not splits.is_file() or not observations.is_file():
        return {}
    allowed = pq.read_table(splits, columns=["obs_id"], filters=[
        ("split", "=", "holdout_val"), ("role", "=", "heldout"), ("obs_id", "in", ids),
    ])["obs_id"].to_pylist()
    if not allowed:
        return {}
    return {row["obs_id"]: row["label"] for row in pq.read_table(
        observations, columns=["obs_id", "label"], filters=[("obs_id", "in", allowed)],
    ).to_pylist() if row["label"] is not None}


def _case(config, space, cluster_id, members, vectors, probabilities, metadata, thresholds):
    observations = defaultdict(list)
    for member in members:
        observations[member["obs_id"]].append(json.loads(member["score_breakdown_json"]))
    sources = {}
    for obs_id in observations:
        row = metadata.get(obs_id, {})
        sources[obs_id] = (f"session:{row['session_id']}" if row.get("session_id")
                           else f"site:{row['site_id']}" if row.get("site_id") else None)
    recurrence = measure_recurrence(observations, sources)
    counts = defaultdict(list)
    for member, vector in zip(members, vectors):
        counts[member["obs_id"]].append(vector)
    centroids = normalise(np.asarray([np.mean(group, axis=0) for group in counts.values()]))
    if len(centroids) > 1:
        pair_cosine = (np.square(centroids.sum(axis=0)).sum() - np.square(centroids).sum())
        coherence = float(np.clip((1 + pair_cosine / (len(centroids) * (len(centroids) - 1))) / 2, 0, 1))
    else:
        coherence = None
    quality, distance, noise, eco = (
        _mean(_mean(row.get(key) for row in entries) for entries in observations.values())
        for key in ("quality", "distance", "noise", "ecology")
    )
    size = _settings(config, space)["min_cluster_size"]
    terms = {
        "bio_reliability": None if noise is None else 1 - noise,
        "dissimilarity": None if distance is None else float(np.clip(distance / 2, 0, 1)),
        "recurrence": min(1.0, log1p(recurrence.observations) / log1p(2 * size)),
        "coherence": coherence, "source_diversity": recurrence.source_entropy, "quality": quality,
        "eco_unexpected": None if eco is None else 1 - eco, "noise_penalty": noise,
    }
    weights = config["priority_weights"]
    contributions = {
        key: None if value is None else (-1 if key == "noise_penalty" else 1) * weights[key] * value
        for key, value in terms.items()
    }
    priority = sum(value for value in contributions.values() if value is not None)
    cutoff = thresholds.get("d_known")
    if recurrence.sources == 1:
        status = "likely_artefact"
        reason = "All attributed observations come from one source. Check another deployment."
    elif (recurrence.sources >= 2 and recurrence.observations >= size and coherence is not None
          and cutoff is not None and coherence >= 1 - cutoff / 2):
        status = "pattern"
        reason = "Coherent evidence recurs across independently sourced observations."
    else:
        status = "candidate"
        reason = "Gather more independent observations or check whether the evidence is coherent."

    refs = model_paths(config, space)
    nearest = nearest_dist = None
    if refs["prototypes"].is_file() and refs["classes"].is_file():
        centre = normalise(centroids.mean(axis=0, keepdims=True))
        prototypes = np.load(refs["prototypes"])
        if len(prototypes) and prototypes.shape[1] == centre.shape[1]:
            similarities = (centre @ prototypes.T)[0]
            index = int(similarities.argmax())
            nearest = read_json(refs["classes"])["classes"][index]
            nearest_dist = float(np.clip(1 - similarities[index], 0, 2))
    meta = [metadata.get(obs, {}) for obs in observations]
    times = sorted(row["timestamp"] for row in meta if row.get("timestamp") is not None)
    ranked = sorted(zip(members, probabilities), key=lambda pair: (-pair[1], pair[0]["unit_id"]))
    representative_by_obs = {}
    for row, _ in ranked:
        representative_by_obs.setdefault(row["obs_id"], row["unit_id"])
    representatives = list(representative_by_obs.values())[:3]
    return {
        "case_id": f"{space}-{cluster_id:03d}", "space": space, "cluster_id": cluster_id,
        "size": len(members), "status": status, "coherence": coherence, "stability": None,
        "mean_membership": float(np.mean(probabilities)), "source_entropy": recurrence.source_entropy,
        "n_sources": recurrence.sources, "n_observations": recurrence.observations,
        "unknown_sources": recurrence.unknown_sources, "nearest_known": nearest, "nearest_known_dist": nearest_dist,
        "fallback": None, "time_span": [times[0].isoformat(), times[-1].isoformat()] if times else [],
        "sites": sorted({row["site_id"] for row in meta if row.get("site_id")}),
        "priority": priority, "priority_breakdown": terms, "priority_contributions": contributions,
        "representatives": representatives, "contradictions": [reason] if status == "likely_artefact" else [],
        "next_step": reason,
    }


def run(config: Config, force: bool = False) -> None:
    """Cluster by space and choose audio granularity using only holdout_val."""
    decisions = table_path(config, "decisions")
    observations = table_path(config, "observations")
    threshold_path = config.artifacts / "models" / "thresholds.json"
    case_path = config.artifacts / "cases.json"
    selection_path = config.artifacts / "models" / "cluster_selection.json"
    spaces = discover(config) if decisions.is_file() else []
    inputs = [config.path, __file__, Path(__file__).with_name("cluster_selection.py"),
              decisions, observations, table_path(config, "splits"), threshold_path]
    for space in spaces:
        inputs.extend([space.path, space.table, space.path.with_suffix(".json"), *model_paths(config, space.name).values()])
    if not force and is_fresh([table_path(config, "clusters"), case_path, selection_path], inputs):
        return
    with stage_run(config, "cluster") as report:
        thresholds = read_json(threshold_path) if threshold_path.is_file() else {}
        columns = ["unit_id", "obs_id", "unit_type", "space", "category", "score_breakdown_json"]
        picked = primary_rows(pq.read_table(decisions, columns=columns).to_pylist(), thresholds.get("primary_spaces", {})) if decisions.is_file() else []
        candidates = defaultdict(list)
        for row in picked:
            if row["category"] == "UNFAMILIAR":
                candidates[row["space"]].append(row)
        report.n_in = sum(map(len, candidates.values()))
        metadata = {}
        if candidates and observations.is_file():
            ids = sorted({row["obs_id"] for rows in candidates.values() for row in rows})
            metadata = {row["obs_id"]: row for row in pq.read_table(
                observations, columns=["obs_id", "session_id", "site_id", "timestamp"],
                filters=[("obs_id", "in", ids)],
            ).to_pylist()}
        output, cases, selection = [], [], {}
        mapped = {space.name: space for space in spaces}
        for name, rows in sorted(candidates.items()):
            if name not in mapped:
                report.warn(f"{name}: no embedding space for {len(rows)} unfamiliar units")
                continue
            space = mapped[name]
            settings = _settings(config, name)
            unit_rows = space.units(sorted({row["obs_id"] for row in rows})).set_index("unit_id").row
            members = sorted((row for row in rows if row["unit_id"] in unit_rows.index), key=lambda row: row["unit_id"])
            if len(members) != len(rows):
                report.warn(f"{name}: {len(rows) - len(members)} unfamiliar units have no mapped vector")
            if not members:
                continue
            vectors = space.vectors(unit_rows.loc[[row["unit_id"] for row in members]].to_numpy())
            xy = _projection(vectors)
            if space.unit_type == "audio":
                ids = [row["obs_id"] for row in members]
                validation = _holdout_val_labels(config, sorted(set(ids)))
                selection[name] = compare_granularity(vectors, ids, validation, lambda vec: _density(vec, settings))
                print(f"cluster {name}: {selection[name]}")
            if selection.get(name, {}).get("selected") == "observation_mean":
                means, inverse = observation_means(vectors, ids)
                labels, probabilities = _density(means, settings)
                labels, probabilities = labels[inverse], probabilities[inverse]
            else:
                labels, probabilities = _density(vectors, settings)
            for row, label, probability, (x, y) in zip(members, labels, probabilities, xy):
                output.append({"unit_id": row["unit_id"], "space": name, "cluster_id": int(label),
                               "membership_prob": float(probability), "umap_x": float(x), "umap_y": float(y)})
            for label in sorted(set(labels) - {-1}):
                mask = labels == label
                cases.append(_case(config, name, int(label), [row for row, keep in zip(members, mask) if keep],
                                   vectors[mask], probabilities[mask], metadata, thresholds.get(name, {})))
        if output:
            print("cluster: display coordinates use PCA")
        write_table(config, "clusters", output)
        write_json(case_path, sorted(cases, key=lambda case: (-case["priority"], case["case_id"])))
        write_json(selection_path, selection)
        report.n_out = len(output)


def main() -> None:
    """Run the cluster stage from the pipeline or command line."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config), force=args.force)


if __name__ == "__main__":
    main()
