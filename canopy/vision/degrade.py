"""Build a split-specific image degradation dataset for offline evaluation."""

from __future__ import annotations

import argparse
import fcntl
import random
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from tqdm import tqdm

from canopy.common import (
    Config, StageRun, file_obs_id, file_sha1, image_unit_id, load_config,
    read_json, read_table, stage_run, table_path, write_json, write_table,
)

from . import embeddings
from .stage import _quality

_LEVELS = {"blur": (1.0, 3.0, 6.0), "brightness": (0.6, 0.3), "occlusion": (0.25, 0.5)}
_SPLITS = ("val", "test")
_REVISION = 1
_SCHEMA = pa.schema([
    ("obs_id", pa.string()), ("kind", pa.string()), ("level", pa.float64()),
    ("source_obs_id", pa.string()), ("source_label", pa.string()), ("split", pa.string()),
    ("seed", pa.int64()),
])


def _degrade(image: Image.Image, kind: str, level: float, position: float) -> Image.Image:
    if kind == "blur":
        return image.filter(ImageFilter.GaussianBlur(level))
    if kind == "brightness":
        return ImageEnhance.Brightness(image).enhance(level)
    # Reuse the position across levels so the larger mask covers the smaller one.
    result = image.copy()
    width = max(1, round(image.width * level))
    left = round((image.width - width) * position)
    ImageDraw.Draw(result).rectangle((left, 0, left + width - 1, image.height - 1), fill=(0, 0, 0))
    return result


def _sources(cfg: Config, split: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    splits = read_table(cfg, "splits")
    known = splits.loc[splits["split"].eq(split) & splits["role"].eq("known"), "obs_id"]
    observations = read_table(cfg, "observations").set_index("obs_id", drop=False)
    sources = observations.loc[
        observations.index.isin(known) & observations["modality"].eq("image")
        & observations["readable"] & observations["label"].notna()
    ].sort_index()
    detections = read_table(cfg, "image_dets")
    strongest = (
        detections.loc[detections["obs_id"].isin(sources.index) & detections["det_category"].eq("animal")]
        .sort_values(["obs_id", "det_conf", "det_idx"], ascending=[True, False, True])
        .drop_duplicates("obs_id")
        .set_index("obs_id")
    )
    return sources, strongest


def _materialize(cfg: Config, target: Config, split: str, sources: pd.DataFrame,
                 strongest: pd.DataFrame, run: StageRun) -> list[str]:
    observations, detections, records, products = [], [], [], []
    run.n_in = len(sources)
    for directory in ("images", "crops"):
        (target.artifacts / directory).mkdir(exist_ok=True)
    with TemporaryDirectory(dir=target.artifacts) as scratch:
        temporary = Path(scratch)
        for source_id, obs in tqdm(sources.iterrows(), total=len(sources), unit="photo", delay=10):
            if source_id not in strongest.index or pd.isna(strongest.at[source_id, "crop_path"]):
                run.warn(f"{source_id}: no animal crop")
                continue
            row = strongest.loc[source_id].to_dict()
            try:
                with Image.open(row["crop_path"]) as file:
                    image = file.convert("RGB")
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                run.warn(f"{source_id}: unreadable animal crop: {error}")
                continue
            position = random.Random(f"{cfg['seed']}:{source_id}").random()
            for kind, levels in _LEVELS.items():
                for level in levels:
                    result = _degrade(image, kind, level, position)
                    relative = Path("images") / f"{source_id}_{kind}_{level:g}.jpg"
                    obs_id = file_obs_id(target.dataset_id, relative)
                    unit_id = image_unit_id(obs_id, 0)
                    crop = Path("crops") / f"{unit_id}.jpg"
                    temp_image, temp_crop = temporary / relative.name, temporary / crop.name
                    result.save(temp_image, quality=95)
                    with Image.open(temp_image) as saved:
                        quality = _quality(saved, row["bbox_area_frac"])
                    temp_crop.hardlink_to(temp_image)
                    temp_image.replace(target.artifacts / relative)
                    temp_crop.replace(target.artifacts / crop)
                    products.extend((relative.as_posix(), crop.as_posix()))
                    observations.append(dict(
                        obs.to_dict(), obs_id=obs_id, dataset_id=target.dataset_id,
                        rel_path=relative.as_posix(), file_sha1=file_sha1(target.artifacts / relative),
                        file_format="jpeg", width=result.width, height=result.height,
                        duplicate_of=None, link_key=None,
                    ))
                    # Keep detector evidence and area from the source photo fixed across E5 levels.
                    detections.append(dict(
                        row, obs_id=obs_id, unit_id=unit_id, det_idx=0,
                        crop_path=str(target.artifacts / crop), bioclip_emb_row=None,
                        dino_emb_row=None, pt_top_labels=[], pt_top_scores=[], taxo_json="{}", **quality,
                    ))
                    records.append(dict(obs_id=obs_id, kind=kind, level=level, source_obs_id=source_id,
                                        source_label=obs["label"], split=split, seed=cfg["seed"]))
        write_table(target, "observations", observations)
        write_table(target, "image_dets", detections)
        metadata = temporary / "degradations.parquet"
        pq.write_table(pa.Table.from_pylist(records, schema=_SCHEMA), metadata)
        metadata.replace(target.artifacts / metadata.name)
    run.n_out = len(records)
    return products


def run_stage(cfg: Config, split: str, *, force: bool = False, batch_size: int = 8) -> Path:
    """Write variants and embeddings for known images from one split. Return the output folder."""
    if split not in _SPLITS:
        raise ValueError("degradation split must be val or test")
    if batch_size < 1:
        raise ValueError("batch size must be positive")
    dataset_id = f"{cfg.dataset_id}deg{split}"
    target = replace(cfg, data={**cfg.data, "dataset_id": dataset_id,
                                "root": str(cfg.artifacts_root / dataset_id)})
    target.artifacts.mkdir(parents=True, exist_ok=True)
    marker = target.artifacts / "vision.degrade.inputs.json"
    with (target.artifacts / ".degrade.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if table_path(target, "splits").exists():
            raise ValueError(f"{target.artifacts} already contains splits.parquet")
        sources, strongest = _sources(cfg, split)
        inputs = [table_path(cfg, table) for table in ("observations", "splits", "image_dets")]
        inputs.extend(Path(path) for path in strongest["crop_path"].dropna())
        state = {"revision": _REVISION, "config": cfg.hash,
                 "inputs": {str(path): embeddings._file_stamp(path) for path in inputs}}
        cached = read_json(marker) if marker.is_file() and not force else {}
        products = cached.get("products", {})
        if (cached.get("state") != state or not products or not table_path(target, "image_dets").is_file()
                or any(embeddings._file_stamp(target.artifacts / path) != stamp
                       for path, stamp in products.items())):
            marker.unlink(missing_ok=True)
            with stage_run(target, "vision_degrade") as run:
                files = _materialize(cfg, target, split, sources, strongest, run)
            files.extend(("observations.parquet", "degradations.parquet"))
            write_json(marker, {"state": state, "products": {
                path: embeddings._file_stamp(target.artifacts / path) for path in files
            }})
        embeddings.run_stage(target, reference=cfg, force=force, batch_size=batch_size)
    return target.artifacts


def main(argv: list[str] | None = None) -> int:
    """Parse options and build a validation or test degradation dataset."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--split", required=True, choices=_SPLITS)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args(argv)
    target = run_stage(load_config(args.config), args.split, force=args.force, batch_size=args.batch_size)
    levels = pd.read_parquet(target / "degradations.parquet", columns=["obs_id", "kind", "level"])
    quality = pd.read_parquet(target / "image_dets.parquet", columns=["obs_id", "quality"])
    summary = levels.merge(quality, on="obs_id", validate="one_to_one").groupby(["kind", "level"])
    print(summary["quality"].agg(n="size", mean_quality="mean").to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
