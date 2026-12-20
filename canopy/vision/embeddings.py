"""Embed square-padded detection crops and score the known reference taxa."""

from __future__ import annotations

import fcntl
import json
from collections import defaultdict
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from PIL import Image, ImageOps
from tqdm import tqdm

from canopy.common import (
    Config, StageRun, load_config, read_embeddings, read_json, read_table, stage_parser,
    stage_run, table_path, write_embeddings, write_json, write_table,
)

from .benchmark import _CLASSIFIERS, _SSL_MODELS, _cached_snapshot, dino_inputs

_RANKS = ("genus", "family", "order")
_SPACES = {"bioclip": "bioclip_emb_row", "dinov2": "dino_emb_row"}
_CACHE_REVISION = 2


@dataclass(frozen=True)
class Encoders:
    """Loaded image and text encoders that a caller can reuse across uploads."""
    image: Callable[[list[Image.Image]], tuple[np.ndarray, np.ndarray]]
    text: Callable[[list[str]], np.ndarray]
    versions: dict[str, tuple[str, str]]
    dimensions: tuple[int, int]
    scale: float


def load_encoders(cfg: Config) -> Encoders:
    """Load the configured BioCLIP and DINOv2 from local snapshots."""
    import open_clip
    import torch
    from transformers import AutoImageProcessor, Dinov2Model

    settings = cfg["vision"]
    clip_id, _, checkpoint = _CLASSIFIERS[settings["classifier"]]
    dino_id, _ = _SSL_MODELS[settings["ssl_model"]]
    clip_path = _cached_snapshot(clip_id, ("open_clip_config.json", checkpoint))
    dino_path = _cached_snapshot(dino_id, ("config.json", "preprocessor_config.json", "model.safetensors"))
    device = cfg["device"]
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    torch.manual_seed(cfg["seed"])

    clip_source = f"local-dir:{clip_path}"
    clip, preprocess = open_clip.create_model_from_pretrained(clip_source, device=device)
    clip.eval()
    tokenizer = open_clip.get_tokenizer(clip_source)
    dino_preprocess = AutoImageProcessor.from_pretrained(dino_path, use_fast=False, local_files_only=True)
    dino = Dinov2Model.from_pretrained(dino_path, use_safetensors=True, local_files_only=True).to(device).eval()

    def images(crops: list[Image.Image]) -> tuple[np.ndarray, np.ndarray]:
        with torch.inference_mode():
            clip_batch = torch.stack([preprocess(crop) for crop in crops]).to(device)
            dino_batch = dino_inputs(dino_preprocess, crops).to(device)
            return (
                clip.encode_image(clip_batch, normalize=False).float().cpu().numpy(),
                dino(**dino_batch).last_hidden_state[:, 0].float().cpu().numpy(),
            )

    def text(prompts: list[str]) -> np.ndarray:
        with torch.inference_mode():
            return clip.encode_text(tokenizer(prompts).to(device), normalize=False).float().cpu().numpy()

    return Encoders(
        images, text, {"bioclip": (clip_id, clip_path.name), "dinov2": (dino_id, dino_path.name)},
        (clip.visual.output_dim, dino.config.hidden_size), float(clip.logit_scale.detach().exp().cpu()),
    )


def _key(label: str) -> str:
    return " ".join(label.replace("_", " ").replace("-", " ").casefold().split())


def _taxonomy(cfg: Config) -> dict[str, tuple]:
    spec = cfg["taxonomy"]
    if not spec:
        return {}
    columns = spec["columns"]
    table = pd.read_csv(cfg.root / spec["path"], dtype=str, keep_default_na=False)
    aliases = defaultdict(set)
    for row in table.to_dict("records"):
        species = row[columns["species"]].strip()
        if not species:
            continue
        names = (species, *(row.get(columns.get(rank), "").strip() or None for rank in _RANKS))
        for name in (species, row.get(columns.get("common"), "")):
            if _key(name):
                aliases[_key(name)].add(names)
    return {key: next(iter(names)) for key, names in aliases.items() if len(names) == 1}


def _reference(cfg: Config | None, run: StageRun) -> dict[str, list[str]]:
    if cfg is None:
        return {"species": [], **{rank: [] for rank in _RANKS}}
    splits = read_table(cfg, "splits")
    known_ids = splits.loc[(splits["role"] == "known") & (splits["split"] == "train"), "obs_id"]
    obs = read_table(cfg, "observations")
    names = obs.loc[
        (obs["modality"] == "image") & obs["obs_id"].isin(known_ids), "label"
    ].dropna().unique()
    lookup = _taxonomy(cfg)
    taxa = [lookup[_key(name)] for name in names if _key(name) in lookup]
    missing = sorted(name for name in names if _key(name) not in lookup)
    if missing:
        run.warn(f"Known training labels without species mapping: {', '.join(missing)}")
    return {
        rank: sorted({taxon[index] for taxon in taxa if taxon[index] is not None})
        for index, rank in enumerate(("species", *_RANKS))
    }


def _blocks(values, size: int):
    iterator = iter(values)
    while batch := list(islice(iterator, size)):
        yield batch


def _norm(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), np.finfo(np.float32).eps)


def _scores(encoders: Encoders, vectors: np.ndarray, reference: dict[str, list[str]],
            batch_size: int) -> dict[str, np.ndarray]:
    scores = {}
    image = _norm(vectors)
    for rank, names in reference.items():
        if not names:
            continue
        text = np.concatenate([
            encoders.text([f"a photo of {name}" for name in group])
            for group in _blocks(names, batch_size)
        ])
        logits = encoders.scale * (image @ _norm(text).T)
        exps = np.exp(logits - logits.max(axis=1, keepdims=True))
        scores[rank] = exps / exps.sum(axis=1, keepdims=True)
    return scores


def _file_stamp(path: Path) -> list[int] | None:
    try:
        stat = path.stat()
        return [stat.st_size, stat.st_mtime_ns]
    except FileNotFoundError:
        return None


def _crop(path: Path) -> Image.Image:
    with Image.open(path) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
    width, height = rgb.size
    side = max(width, height)
    square = Image.new("RGB", (side, side))
    square.paste(rgb, ((side - width) // 2, (side - height) // 2))
    return square


def _encode(encoders: Encoders, batch: list[tuple[str, Image.Image]], run: StageRun):
    try:
        arrays = encoders.image([image for _, image in batch])
        if any(array.shape != (len(batch), dim) or not np.isfinite(array).all()
               for array, dim in zip(arrays, encoders.dimensions, strict=True)):
            raise ValueError("encoder returned incorrect shape or nonfinite values")
    except (RuntimeError, ValueError, OSError) as error:
        if len(batch) == 1:
            run.warn(f"{batch[0][0]}: embedding failed: {error}")
        else:
            run.warn(f"Embedding batch failed, retrying individually: {error}")
            for item in batch:
                yield from _encode(encoders, [item], run)
        return
    for (unit_id, _), clip, dino in zip(batch, *arrays, strict=True):
        yield unit_id, (clip, dino)


def _inputs(cfg: Config, reference: Config, detections: pd.DataFrame) -> tuple[dict, dict]:
    dependencies = [cfg.path, reference.path, table_path(reference, "observations"),
                    table_path(reference, "splits")]
    if reference["taxonomy"]:
        dependencies.append(reference.root / reference["taxonomy"]["path"])
    stamps = {str(path): _file_stamp(path) for path in dependencies}
    crops = {
        row.unit_id: [row.crop_path, _file_stamp(Path(row.crop_path))]
        for row in detections.itertuples(index=False)
        if row.det_idx >= 0 and isinstance(row.crop_path, str)
    }
    return stamps, crops


def _cached_vectors(cfg: Config, cache: dict, crops: dict, encoders: Encoders) -> dict:
    versions = {space: list(info) for space, info in encoders.versions.items()}
    if cache.get("versions") != versions:
        return {}
    arrays = [read_embeddings(cfg, space, normalise=False) for space in _SPACES]
    return {
        unit: tuple(array[index] for array in arrays)
        for index, unit in enumerate(cache["units"])
        if unit in crops and crops[unit][1] is not None and cache["crops"].get(unit) == crops[unit]
    }


def _add_scores(detections: pd.DataFrame, units: list[str], vectors: np.ndarray,
                encoders: Encoders, reference: dict[str, list[str]], top_k: int, batch_size: int) -> None:
    if not reference["species"]:
        return
    animal = detections["det_category"] == "animal"
    indices = [index for index, unit in enumerate(units) if animal.at[unit]]
    if not indices:
        return
    scores = _scores(encoders, vectors[indices], reference, batch_size)
    for offset, index in enumerate(indices):
        unit = units[index]
        species = scores["species"][offset]
        top = np.argsort(-species, kind="stable")[:top_k]
        detections.at[unit, "pt_top_labels"] = [reference["species"][i] for i in top]
        detections.at[unit, "pt_top_scores"] = [float(species[i]) for i in top]
        ranks = {}
        for rank in _RANKS:
            values = scores.get(rank)
            best = int(values[offset].argmax()) if values is not None else None
            ranks[rank] = [reference[rank][best], float(values[offset][best])] if best is not None else None
        detections.at[unit, "taxo_json"] = json.dumps(ranks, allow_nan=False)


def run_stage(cfg: Config, *, reference: Config | None = None, encoders: Encoders | None = None,
              force: bool = False, batch_size: int = 8) -> Path:
    """Embed the input crops, optionally using a separate reference and preloaded models."""
    if batch_size < 1 or cfg["vision"]["top_k"] < 1:
        raise ValueError("batch size and vision.top_k must be positive")
    output = table_path(cfg, "image_dets")
    marker = cfg.artifacts / "vision.embeddings.inputs.json"
    products = [cfg.artifacts / "embeddings" / f"{space}.{suffix}" for space in _SPACES
                for suffix in ("npy", "json")]
    cfg.artifacts.mkdir(parents=True, exist_ok=True)
    with (cfg.artifacts / ".vision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        detections = read_table(cfg, "image_dets").set_index("unit_id", drop=False)
        reference_cfg = reference or cfg
        dependencies, crops = _inputs(cfg, reference_cfg, detections)
        cache = read_json(marker) if marker.is_file() and not force else {}
        product_state = [_file_stamp(path) for path in products]
        if cache.get("products") != product_state or cache.get("revision") != _CACHE_REVISION:
            cache = {}
        if encoders is not None and cache.get("versions") != {
            space: list(info) for space, info in encoders.versions.items()
        }:
            cache = {}
        if (cache and cache["dependencies"] == dependencies and cache["crops"] == crops
                and cache["table"] == _file_stamp(output)):
            print(f"[vision_embeddings] up to date: {output}")
            return output
        with stage_run(cfg, "vision_embeddings") as run:
            if not table_path(reference_cfg, "splits").is_file():
                reference_cfg = None
            roster = _reference(reference_cfg, run)
            run.n_in = len(crops)
            for column in _SPACES.values():
                detections[column] = None
            for column in ("pt_top_labels", "pt_top_scores"):
                detections[column] = [[] for _ in range(len(detections))]
            detections["taxo_json"] = "{}"

            versions, units = {}, []
            if crops:
                if encoders is None:
                    encoders = load_encoders(cfg)
                versions = {space: list(info) for space, info in encoders.versions.items()}
                vectors = _cached_vectors(cfg, cache, crops, encoders) if cache else {}
                pending = [unit for unit in crops if unit not in vectors]
                decoded = 0
                for group in _blocks(tqdm(pending, unit="crop", delay=10), batch_size):
                    batch = []
                    for unit in group:
                        try:
                            batch.append((unit, _crop(Path(crops[unit][0]))))
                        except (OSError, ValueError, Image.DecompressionBombError) as error:
                            run.warn(f"{unit}: skipped unreadable crop: {error}")
                    if batch:
                        decoded += len(batch)
                        vectors.update(_encode(encoders, batch, run))
                units = [unit for unit in crops if unit in vectors]
                if decoded and not units:
                    raise RuntimeError("No crop embeddings were produced; see the vision_embeddings log")
                arrays = [
                    np.stack([vectors[unit][index] for unit in units]).astype(np.float32, copy=False)
                    if units else np.empty((0, dim), dtype=np.float32)
                    for index, dim in enumerate(encoders.dimensions)
                ]
                _add_scores(detections, units, arrays[0], encoders, roster, cfg["vision"]["top_k"], batch_size)
                for column in _SPACES.values():
                    detections.loc[units, column] = list(range(len(units)))
                marker.unlink(missing_ok=True)
                for space, array in zip(_SPACES, arrays, strict=True):
                    write_embeddings(cfg, space, array, *encoders.versions[space])
            else:
                run.warn("No detection crops to embed")
                marker.unlink(missing_ok=True)
                for path in products:
                    path.unlink(missing_ok=True)

            write_table(cfg, "image_dets", detections)
            write_json(marker, {"revision": _CACHE_REVISION, "dependencies": dependencies, "crops": crops, "units": units,
                                "versions": versions, "table": _file_stamp(output),
                                "products": [_file_stamp(path) for path in products]})
            run.n_out = len(units)
    return output


def main(argv: list[str] | None = None) -> int:
    """Run cache-only Vision embeddings on the existing detection artifact."""
    parser = stage_parser(__doc__)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args(argv)
    if args.limit is not None:
        parser.error("limit the detection input with a separate pipeline trial")
    run_stage(load_config(args.config), force=args.force, batch_size=args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
