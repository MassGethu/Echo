"""Build Canopy audio-window artifacts with batched Perch 2.0 CPU inference."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from tqdm import tqdm
import yaml

from canopy.audio.windows import quality_metrics, window_starts


WINDOW_SCHEMA = pa.schema([
    ("unit_id", pa.string()),
    ("obs_id", pa.string()),
    ("start_s", pa.float64()),
    ("end_s", pa.float64()),
    ("model", pa.string()),
    ("emb_row", pa.int64()),
    ("ssl_emb_row", pa.int64()),
    ("rms_db", pa.float64()),
    ("snr_db_est", pa.float64()),
    ("clipping_frac", pa.float64()),
    ("quality", pa.float64()),
    ("noise_prob", pa.float64()),
    ("pt_top_labels", pa.list_(pa.string())),
    ("pt_top_scores", pa.list_(pa.float64())),
])
BATCH_SIZE = 16


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _signature(row: dict, root: Path) -> list:
    path = row["rel_path"]
    try:
        stat = (root / path).stat() if path else None
    except OSError:
        stat = None
    return [
        path, row["readable"], row["read_error"],
        stat.st_size if stat else None, stat.st_mtime_ns if stat else None,
    ]


def _prepare(row, root, rate, length, hop, model_name):
    from bioacoustics_model_zoo.utils import perch_normalize
    from opensoundscape import Audio
    from opensoundscape.sample import AudioSample

    path = row["rel_path"]
    if not row["readable"] or not path:
        raise ValueError(row["read_error"] or "audio is marked unreadable or lacks a path")
    native = Audio.from_file(root / path, load_metadata=False)
    if not len(native.samples) or not np.isfinite(native.samples).all():
        raise ValueError("audio is empty or contains nonfinite samples")
    audio = native.resample(rate, resample_type="polyphase")
    if not len(audio.samples) or not np.isfinite(audio.samples).all():
        raise ValueError("resampled audio is empty or contains nonfinite samples")
    for index, start in enumerate(window_starts(len(audio.samples), length, hop)):
        end = min(start + length, len(audio.samples))
        start_s = start / rate
        end_s = min(end / rate, native.duration)
        left = min(round(start_s * native.sample_rate), len(native.samples) - 1)
        right = max(left + 1, round(end_s * native.sample_rate))
        metrics = quality_metrics(native.samples[left:right], native.sample_rate)
        clip = audio.samples[start:end]
        pad = length - len(clip)
        clip = np.pad(clip, (pad // 2, pad - pad // 2))
        sample = AudioSample(source=None)
        sample.data = perch_normalize(Audio(clip.astype(np.float32, copy=False), rate))
        yield {
            "unit_id": f"{row['obs_id']}_a{index:04d}",
            "obs_id": row["obs_id"],
            "start_s": start_s,
            "end_s": end_s,
            "model": model_name,
            **metrics,
        }, sample


def _predict(model, pending, top_k, dim):
    windows, samples = zip(*pending)
    outputs = model.batch_forward(
        samples, targets=[model.embedding_outputs_key, model.class_outputs_key]
    )
    embedding = np.asarray(outputs[model.embedding_outputs_key], dtype=np.float32)
    scores = outputs[model.class_outputs_key]
    classes = np.asarray(model.classes)
    if embedding.shape != (len(windows), dim) or scores.shape != (len(windows), len(classes)):
        raise RuntimeError("Perch returned an unexpected embedding or score shape")
    if not (np.isfinite(embedding).all() and np.isfinite(scores).all()):
        raise RuntimeError("Perch returned nonfinite outputs")
    top = np.argsort(-scores, axis=1, kind="stable")[:, :top_k]
    for window, indices, logits in zip(windows, top, scores):
        window["pt_top_labels"] = classes[indices].tolist()
        # The independent sigmoid keeps the pretrained ranking and bounds each score.
        window["pt_top_scores"] = np.exp(-np.logaddexp(0.0, -logits[indices])).tolist()
    return windows, embedding


def _atomic_json(path: Path, value: dict) -> None:
    with TemporaryDirectory(dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_text(json.dumps(value, indent=2) + "\n")
        staged.replace(path)


def _run(config: dict, destination: Path, limit: int | None, force: bool) -> None:
    started, clock = _now(), perf_counter()
    root = Path(config["root"])
    settings = config.get("audio", {})
    model_name = settings.get("model", "perch_v2")
    hop_fraction = float(settings.get("hop_fraction", 0.5))
    top_k = int(settings.get("top_k", 5))
    if model_name != "perch_v2" or config.get("device", "cpu") not in {"cpu", "auto"}:
        raise ValueError("AUD-02 supports Perch 2.0 ONNX on CPU (device cpu or auto)")
    if not 0 < hop_fraction <= 1 or top_k < 1:
        raise ValueError("audio.hop_fraction must be in (0, 1] and top_k must be positive")

    inputs = pq.read_table(
        destination / "observations.parquet",
        columns=["obs_id", "modality", "rel_path", "readable", "read_error"],
        filters=[("modality", "=", "audio")],
    ).to_pylist()
    split_store = destination / "splits.parquet"
    if split_store.is_file():
        excluded = pq.read_table(
            split_store, columns=["obs_id"], filters=[("split", "in", ["test", "holdout_test"])]
        )
        test_ids = set(excluded["obs_id"].to_pylist())
        inputs = [row for row in inputs if row["obs_id"] not in test_ids]
    inputs = inputs[:limit]
    signatures = {row["obs_id"]: _signature(row, root) for row in inputs}
    if len(signatures) != len(inputs):
        raise ValueError("observations contain duplicate audio obs_id values")
    cache_settings = [2, str(root.resolve()), model_name, hop_fraction, top_k]

    table_path = destination / "audio_windows.parquet"
    embedding_path = destination / "embeddings/perch.npy"
    sidecar_path = embedding_path.with_suffix(".json")
    cache_path = destination / "logs/audio_cache.json"
    log_path = destination / "logs/audio.json"
    warnings = []
    previous = {}
    cached_windows = defaultdict(list)
    cached_embeddings = None
    if not force and all(path.is_file() for path in (table_path, embedding_path, sidecar_path, cache_path)):
        previous = json.loads(cache_path.read_text())
        if previous["settings"] == cache_settings:
            if previous["order"] == list(signatures) and previous["signatures"] == signatures:
                _atomic_json(log_path, {
                    "started": started, "finished": _now(), "seconds": perf_counter() - clock,
                    "n_in": len(inputs), "n_out": previous["n_out"], "warnings": previous["warnings"],
                })
                print(f"audio: skipped ({previous['n_out']} cached windows)")
                return
            cached_embeddings = np.load(embedding_path, mmap_mode="r", allow_pickle=False)
            for window in pq.read_table(table_path, schema=WINDOW_SCHEMA).to_pylist():
                cached_windows[window["obs_id"]].append(window)

    from bioacoustics_model_zoo import Perch2ONNX
    from bioacoustics_model_zoo.perch_v2_onnx import PERCH2_ONNX_HF_HANDLES

    model = Perch2ONNX()
    if model.ort_session.get_providers() != ["CPUExecutionProvider"]:
        raise RuntimeError("Perch must use the ONNX Runtime CPU provider")
    rate = model.preprocessor.sample_rate
    length = round(model.preprocessor.sample_duration * rate)
    hop = max(1, round(length * hop_fraction))
    dim = model.embedding_size
    revision = PERCH2_ONNX_HF_HANDLES["with_classifier"]["revision"]
    rows_by_obs = defaultdict(list)
    pending = []

    def flush() -> None:
        if pending:
            windows, embeddings = _predict(model, pending, top_k, dim)
            for window, embedding in zip(windows, embeddings):
                rows_by_obs[window["obs_id"]].append((window, embedding))
            pending.clear()

    for row in tqdm(inputs, desc="Perch audio", unit="file", mininterval=1):
        obs_id = row["obs_id"]
        if (
            obs_id in cached_windows and previous.get("revision") == revision
            and previous["signatures"].get(obs_id) == signatures[obs_id]
        ):
            rows_by_obs[obs_id] = [
                (window, cached_embeddings[window["emb_row"]]) for window in cached_windows[obs_id]
            ]
            continue
        try:
            prepared = list(_prepare(row, root, rate, length, hop, model_name))
        except Exception as error:
            warnings.append(f"{obs_id} ({row['rel_path']}): {type(error).__name__}: {error}")
            continue
        for item in prepared:
            pending.append(item)
            if len(pending) == BATCH_SIZE:
                flush()
    flush()

    windows, vectors = [], []
    for obs_id in signatures:
        for window, vector in rows_by_obs[obs_id]:
            window["emb_row"] = len(vectors)
            windows.append(window)
            vectors.append(vector)
    embeddings = np.stack(vectors) if vectors else np.empty((0, dim), dtype=np.float32)
    sidecar = {
        "space": "perch", "model": model_name, "model_version": revision, "dim": dim,
        "n": len(windows), "created_at": _now(), "normalised": False,
    }
    with TemporaryDirectory(dir=destination) as temporary:
        staging = Path(temporary)
        pq.write_table(pa.Table.from_pylist(windows, schema=WINDOW_SCHEMA), staging / table_path.name)
        np.save(staging / embedding_path.name, embeddings, allow_pickle=False)
        (staging / sidecar_path.name).write_text(json.dumps(sidecar, indent=2) + "\n")
        cache_path.unlink(missing_ok=True)
        for path in (embedding_path, sidecar_path, table_path):
            (staging / path.name).replace(path)

    _atomic_json(cache_path, {
        "settings": cache_settings, "revision": revision, "signatures": signatures,
        "order": list(signatures), "n_out": len(windows), "warnings": warnings,
    })
    _atomic_json(log_path, {
        "started": started, "finished": _now(), "seconds": perf_counter() - clock,
        "n_in": len(inputs), "n_out": len(windows), "warnings": warnings,
    })
    print(f"audio: {len(windows)} windows from {len(inputs)} observations ({len(warnings)} skipped)")


def main() -> None:
    """Read observations and write the window table, embedding matrix and stage log."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    config = yaml.safe_load(args.config.read_text())
    destination = Path("artifacts") / config["dataset_id"]
    if not (destination / "observations.parquet").is_file():
        parser.error(f"missing input: {destination / 'observations.parquet'}")
    (destination / "logs").mkdir(exist_ok=True)
    (destination / "embeddings").mkdir(exist_ok=True)
    with (destination / "logs/.audio.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _run(config, destination, args.limit, args.force)


if __name__ == "__main__":
    main()
