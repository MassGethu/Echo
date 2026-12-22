"""Build split-local audio stress sets and score them with the frozen noise gate."""

import argparse
from collections import Counter
from dataclasses import replace
import fcntl
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Generator, Iterator

import joblib
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.io import wavfile
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from tqdm import tqdm

from canopy.audio import stage
from canopy.common import (
    Config, file_obs_id, file_sha1, load_config, read_embeddings, read_json,
    read_table, stage_run, table_path, write_json, write_table,
)
from canopy.common.schemas import arrow_schema

SNR_LEVELS = (20, 10, 5, 0, -5)
OVERLAP_CAP = 100
MIX_SCHEMA = pa.schema([
    pa.field("obs_id", pa.string(), nullable=False),
    pa.field("kind", pa.string(), nullable=False),
    pa.field("snr_db", pa.float64()),
    pa.field("snr_db_measured", pa.float64()),
    pa.field("source_obs_id", pa.string(), nullable=False),
    pa.field("source_label", pa.string(), nullable=False),
    pa.field("other_obs_id", pa.string(), nullable=False),
    pa.field("other_label", pa.string()),
    pa.field("split", pa.string(), nullable=False),
    pa.field("seed", pa.int64(), nullable=False),
])


def mixture_config(reference: Config, split: str) -> Config:
    """Address the standalone mixture dataset for validation or upload inference."""
    if split not in {"val", "test"}:
        raise ValueError("mixtures require the val or test split")
    name = f"{reference.dataset_id}_mix_{split}"
    return replace(reference, data={**reference.data, "dataset_id": name, "root": str(Path("data") / name)})


def _candidates(config: Config, split: str) -> tuple[list[dict], list[dict]]:
    assignments = pq.read_table(
        table_path(config, "splits"), filters=[("split", "=", split), ("role", "in", ["known", "noise"])],
    ).to_pandas()
    clips = pq.read_table(
        table_path(config, "observations"), columns=["obs_id", "rel_path", "label"],
        filters=[("modality", "=", "audio"), ("readable", "=", True)],
    ).to_pandas()
    joined = assignments.merge(clips.dropna(subset=["rel_path"]), on="obs_id", validate="one_to_one").sort_values("obs_id")
    return (
        joined.loc[joined["role"].eq("known") & joined["label"].notna()].to_dict("records"),
        joined.loc[joined["role"].eq("noise")].to_dict("records"),
    )


def _rms(samples: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))


def _mix(source: np.ndarray, other: np.ndarray, snr_db: int | None) -> tuple[np.ndarray, float | None]:
    if snr_db is None:
        # Crop to the common duration so both species occupy the entire overlap.
        length = min(len(source), len(other))
        source, other = source[:length], other[:length]
    else:
        other = np.resize(other, len(source))
    source_rms, other_rms = _rms(source), _rms(other)
    if min(source_rms, other_rms) == 0:
        raise ValueError("cannot mix a silent component")
    target = 0 if snr_db is None else snr_db
    added = other * (source_rms / (other_rms * 10 ** (target / 20)))
    peak = np.max(np.abs(source + added))
    scale = min(1.0, 0.999 / peak) if peak else 1.0
    signal = (source * scale).astype(np.float32)
    noise = (added * scale).astype(np.float32)
    mixed = signal + noise
    # Measure the added component from the float32 waveform being saved.
    measured = float(20 * np.log10(_rms(signal) / _rms(mixed - signal))) if snr_db is not None else None
    return mixed, measured


def _decode(path: Path, rate: int) -> np.ndarray:
    from opensoundscape import Audio

    audio = Audio.from_file(path, load_metadata=False).resample(rate, resample_type="polyphase")
    if not len(audio.samples) or not np.isfinite(audio.samples).all() or not _rms(audio.samples):
        raise ValueError("empty, nonfinite or silent clip")
    return audio.samples


def _overlap_order(known: list[dict], rng: np.random.Generator) -> Generator[tuple[int, int], bool, None]:
    """Yield unused edges, prioritizing clip coverage and then species-pair coverage."""
    labels = np.array([row["label"] for row in known])
    groups = np.array([row["group_id"] for row in known])
    left, right = np.triu_indices(len(known), k=1)
    eligible = (labels[left] != labels[right]) & (groups[left] != groups[right])
    left, right = left[eligible], right[eligible]
    if not len(left):
        return

    species = np.unique(labels, return_inverse=True)[1]
    species_pairs = np.sort(np.column_stack((species[left], species[right])), axis=1)
    _, pair_index = np.unique(species_pairs, axis=0, return_inverse=True)
    pair_use = np.zeros(int(pair_index.max()) + 1, dtype=int)
    clip_use = np.zeros(len(known), dtype=int)
    first_use = np.zeros(len(known), dtype=int)
    used = np.zeros(len(left), dtype=bool)
    # Each lower-priority count is less than this base while producing the capped set.
    base = OVERLAP_CAP + 1

    while not used.all():
        left_use, right_use = clip_use[left], clip_use[right]
        priority = (np.maximum(left_use, right_use) * base + np.minimum(left_use, right_use)) * base
        priority += pair_use[pair_index]
        priority[used] = np.iinfo(priority.dtype).max
        choice = rng.choice(np.flatnonzero(priority == priority.min()))
        used[choice] = True
        a, b = int(left[choice]), int(right[choice])
        if first_use[a] > first_use[b] or (first_use[a] == first_use[b] and rng.integers(2)):
            a, b = b, a
        accepted = yield a, b
        if accepted:
            clip_use[[a, b]] += 1
            first_use[a] += 1
            pair_use[pair_index[choice]] += 1


def _pairs(
    known: list[dict], noise: list[dict], seed: int,
    samples: Callable[[str], np.ndarray | None], warn: Callable[[str], None],
) -> Iterator[tuple[dict, dict, int | None, np.ndarray, float | None]]:
    rng = np.random.default_rng(seed)
    if not noise:
        warn("No readable noise clips in the requested split")
    decodable = []
    for source in tqdm(known, desc="Noise mixtures", unit="clip"):
        signal = samples(source["rel_path"])
        if signal is None:
            continue
        decodable.append(source)
        # Fall back to another same-split clip if decoding or length matching fails.
        for index in rng.permutation(len(noise)):
            other = noise[index]
            background = samples(other["rel_path"])
            if background is None:
                continue
            try:
                levels = [_mix(signal, background, level) for level in SNR_LEVELS]
            except ValueError as error:
                warn(f"{source['obs_id']} + {other['obs_id']}: {error}")
                continue
            for level, (mixed, measured) in zip(SNR_LEVELS, levels, strict=True):
                yield source, other, level, mixed, measured
            break

    known = decodable
    if len({row["label"] for row in known}) < 2:
        warn("Fewer than two known species in the requested split; no overlaps")
        return
    if len({row["group_id"] for row in known}) < 2:
        warn("Fewer than two known recording groups in the requested split; no overlaps")
        return
    accepted_pairs = []
    rejected = set()

    def render(left, right):
        source, other = known[left], known[right]
        first, second = samples(source["rel_path"]), samples(other["rel_path"])
        if first is not None and second is not None:
            try:
                return _mix(first, second, None)
            except ValueError as error:
                warn(f"{source['obs_id']} + {other['obs_id']}: {error}")
        rejected.add(tuple(sorted((left, right))))
        return None

    candidates = _overlap_order(known, rng)
    candidate = next(candidates, None)
    while candidate is not None:
        accepted = render(*candidate) is not None
        if accepted:
            accepted_pairs.append(candidate)
            if len(accepted_pairs) == OVERLAP_CAP:
                break
        try:
            candidate = candidates.send(accepted)
        except StopIteration:
            break

    use = Counter(index for pair in accepted_pairs for index in pair)
    lower_bound = (2 * len(accepted_pairs) + len(known) - 1) // len(known)
    if max(use.values(), default=0) > max(2, lower_bound):
        while True:
            repaired = _minimum_reuse(known, len(accepted_pairs), rejected, rng)
            if all(render(*pair) is not None for pair in repaired):
                if max(Counter(i for pair in repaired for i in pair).values()) < max(use.values()):
                    accepted_pairs = repaired
                break

    for left, right in accepted_pairs:
        mixed, measured = render(left, right)
        yield known[left], known[right], None, mixed, measured
    if not accepted_pairs:
        warn("No decodable cross-species, cross-group overlap pairs")


def _minimum_reuse(known, count, rejected, rng):
    """Minimize maximum endpoint use at a fixed number of distinct pairs."""
    labels = np.array([row["label"] for row in known])
    groups = np.array([row["group_id"] for row in known])
    left, right = np.triu_indices(len(known), k=1)
    eligible = (labels[left] != labels[right]) & (groups[left] != groups[right])
    left, right = left[eligible], right[eligible]
    for a, b in rejected:
        eligible = (left != a) | (right != b)
        left, right = left[eligible], right[eligible]

    n, m = len(known), len(left)
    edges, clips = np.arange(m), np.arange(n)
    matrix = coo_matrix(
        (np.r_[np.ones(3 * m), -np.ones(n)],
         (np.r_[left, right, np.full(m, n), clips], np.r_[edges, edges, edges, np.full(n, m)])),
        shape=(n + 1, m + 1),
    ).tocsc()
    # The sum of seeded tie-break costs is below one, so the cap dominates.
    result = milp(
        np.r_[rng.random(m) / (count + 1), 1.0],
        integrality=np.ones(m + 1),
        bounds=Bounds(0, np.r_[np.ones(m), count]),
        constraints=LinearConstraint(matrix, np.r_[np.full(n, -np.inf), count], np.r_[np.zeros(n), count]),
        options={"mip_rel_gap": 0.0},
    )
    if not result.success:
        raise RuntimeError(f"Overlap selection failed: {result.message}")
    return list(zip(left[result.x[:m] > 0.5], right[result.x[:m] > 0.5], strict=True))



def _signature(path: Path) -> list[int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return [stat.st_size, stat.st_mtime_ns]


def _generate(
    reference: Config, output: Config, split: str, known: list[dict], noise: list[dict],
    rate: int, warn: Callable[[str], None],
) -> tuple[list[dict], list[dict]]:
    @lru_cache(maxsize=16)
    def samples(rel_path: str) -> np.ndarray | None:
        try:
            return _decode(reference.root / rel_path, rate)
        except Exception as error:
            warn(f"{rel_path}: {error}")
            return None

    observations, mixtures = [], []
    with TemporaryDirectory(dir=output.root) as temporary:
        for source, other, level, mixed, measured in _pairs(known, noise, reference["seed"], samples, warn):
            kind = "overlap" if level is None else "noise"
            name = f"{kind}-{source['obs_id']}-{other['obs_id']}-{level}.wav"
            path = Path(temporary) / name
            try:
                # Float32 retains the measured SNR. The writer omits timestamped WAV chunks.
                wavfile.write(path, rate, mixed)
            except (OSError, RuntimeError) as error:
                warn(f"{name}: {error}")
                continue
            digest = file_sha1(path)
            target = output.root / name
            if not target.is_file() or file_sha1(target) != digest:
                path.replace(target)
            else:
                path.unlink()
            obs_id = file_obs_id(output.dataset_id, name)
            row = dict.fromkeys(arrow_schema("observations").names)
            row.update(
                obs_id=obs_id, dataset_id=output.dataset_id, modality="audio", rel_path=name, file_sha1=digest,
                file_format="wav", readable=True, duration_s=len(mixed) / rate, sample_rate=rate, channels=1,
                label_source="none", label_conflict=False,
            )
            observations.append(row)
            mixtures.append({
                "obs_id": obs_id, "kind": kind, "snr_db": level, "snr_db_measured": measured,
                "source_obs_id": source["obs_id"], "source_label": source["label"],
                "other_obs_id": other["obs_id"], "other_label": other["label"],
                "split": split, "seed": reference["seed"],
            })
    return observations, mixtures


def run(reference: Config, split: str, force: bool = False) -> Config:
    """Generate or reuse mixture WAVs and contract artifacts without fitting models."""
    output = mixture_config(reference, split)
    output.root.mkdir(parents=True, exist_ok=True)
    (output.artifacts / "logs").mkdir(parents=True, exist_ok=True)
    manifest = output.artifacts / "mixtures.parquet"
    cache_path = output.artifacts / ".mixtures_cache.json"
    gate = reference.artifacts / "models/noise_clf_perch.joblib"
    with (output.artifacts / "logs/.mixtures.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with stage_run(output, "mixtures") as log:
            if not gate.is_file():
                raise FileNotFoundError(f"Run audio fit on the reference dataset first: {gate}")
            known, noise = _candidates(reference, split)
            log.n_in = len(known) + len(noise)
            signature = [
                reference.hash, str(reference.root.resolve()), file_sha1(Path(__file__)), file_sha1(gate),
                {name: file_sha1(table_path(reference, name)) for name in ("splits", "observations")},
                {r["rel_path"]: _signature(reference.root / r["rel_path"]) for r in known + noise},
            ]
            cache = read_json(cache_path) if cache_path.is_file() else {}
            expected = [manifest, table_path(output, "observations"), table_path(output, "audio_windows"),
                        output.artifacts / "embeddings/perch.npy", output.artifacts / "embeddings/perch.json"]
            if (
                not force and cache.get("signature") == signature and all(p.is_file() for p in expected)
                and all(_signature(output.root / name) == stat for name, stat in cache["files"].items())
            ):
                log.n_out = cache["count"]
                print(f"mixtures: cached {log.n_out} WAVs, counts={cache['counts']}, overlap cap={OVERLAP_CAP}")
                return output

            cache_path.unlink(missing_ok=True)
            loaded_model = stage._load_model()
            observations, rows = _generate(
                reference, output, split, known, noise, loaded_model[0].preprocessor.sample_rate, log.warn,
            )
            write_table(output, "observations", observations)
            stage.run(output, force=force, loaded_model=loaded_model)
            windows = read_table(output, "audio_windows")
            if not windows.empty:
                vectors = read_embeddings(output, "perch")[windows["emb_row"].to_numpy()]
                probabilities = joblib.load(gate).predict_proba(vectors)[:, 1]
                write_table(output, "audio_windows", windows.assign(noise_prob=probabilities))
            with TemporaryDirectory(dir=output.artifacts) as temporary:
                staged = Path(temporary) / manifest.name
                pq.write_table(pa.Table.from_pylist(rows, schema=MIX_SCHEMA), staged)
                staged.replace(manifest)
            files = {r["rel_path"]: _signature(output.root / r["rel_path"]) for r in observations}
            for name in cache.get("files", {}).keys() - files.keys():
                (output.root / name).unlink(missing_ok=True)
            counts = Counter(str(r["snr_db"]) if r["kind"] == "noise" else "overlap" for r in rows)
            log.n_out = len(rows)
            print(f"mixtures: counts={dict(counts)}, overlap cap={OVERLAP_CAP}")
            write_json(cache_path, {"signature": signature, "files": files, "count": len(rows), "counts": dict(counts),
                                    "overlap_cap": OVERLAP_CAP})
    return output


def main() -> None:
    """Run the split-specific mixture stage from a reference config."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--split", choices=("val", "test"), required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    run(load_config(args.config), args.split, force=args.force)


if __name__ == "__main__":
    main()
