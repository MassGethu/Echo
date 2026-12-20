"""Detect objects and write crops and quality measures for each readable image."""

from __future__ import annotations

import fcntl
import os
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import islice
from math import ceil, floor, isfinite, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageOps
from tqdm import tqdm

from canopy.common import (
    Config, StageRun, image_unit_id, is_fresh, load_config, read_json, read_table,
    stage_parser, stage_run, table_path, write_json, write_table,
)

from .detector import DETECTORS, load_megadetector


@dataclass(frozen=True)
class Detection:
    """A detector category, confidence and pixel xyxy box in the oriented image."""

    category: str
    confidence: float
    xyxy: tuple[float, float, float, float]


_Detect = Callable[[list[Image.Image]], list[list[Detection]]]
_MAX_BOX_IOU = 0.7
_MAX_BOXES_PER_PHOTO = 3
_DETECTION_REVISION = 4


def _load_detector(cfg: Config, offline: bool) -> _Detect:
    import torch

    settings = cfg["vision"]
    version = settings["detector"]
    if version not in DETECTORS or DETECTORS[version][0] != "MegaDetectorV6Apache":
        raise ValueError(f"VIS-02 batching requires the configured Apache RT-DETR detector, got {version!r}")
    device = cfg["device"]
    if device == "auto":
        if torch.cuda.is_available():
            device = "cuda"
        elif torch.backends.mps.is_available():
            device = "mps"
        else:
            device = "cpu"
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    torch.manual_seed(cfg["seed"])
    model = load_megadetector(version, device, offline=offline)

    def detect(images: list[Image.Image]) -> list[list[Detection]]:
        # The upstream RT-DETR folder method loops over files. Its transform and
        # forward pass accept a true batch and preserve the oriented image sizes.
        pixels = torch.stack([model.transform(image) for image in images]).to(device)
        sizes = torch.tensor([image.size for image in images], device=device)
        with torch.inference_mode():
            labels, boxes, scores = model.model(pixels, sizes)
        results = []
        for labels_i, boxes_i, scores_i in zip(labels.cpu(), boxes.cpu(), scores.cpu(), strict=True):
            if not torch.isfinite(scores_i).all():
                raise ValueError("nonfinite detector score")
            accepted = scores_i > settings["det_threshold"]
            results.append([
                Detection(model.CLASS_NAMES[label], score, tuple(box))
                for label, box, score in zip(
                    labels_i[accepted].tolist(), boxes_i[accepted].tolist(),
                    scores_i[accepted].tolist(), strict=True,
                )
            ])
        return results

    return detect


def _quality(image: Image.Image, area: float | None) -> dict[str, float]:
    gray = np.asarray(image.convert("L"))
    blur = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    brightness = float(gray.mean() / 255)
    contrast = float(gray.std() / 255)
    # The four-neighbour Laplacian has range ±4 times the pixel range.
    components = [sqrt(blur) / (4 * 255), 1 - abs(2 * brightness - 1), 2 * contrast]
    if area is not None:
        components.append(area)
    return {
        "blur_var": blur,
        "brightness": brightness,
        "contrast": contrast,
        "quality": float(np.clip(np.mean(components), 0, 1)),
    }


def _box(detection: Detection, width: int, height: int) -> tuple[float, float, float, float]:
    if not all(isfinite(value) for value in (*detection.xyxy, detection.confidence)):
        raise ValueError("nonfinite detector output")
    x0, y0, x1, y1 = detection.xyxy
    left, right = max(0, x0), min(width, x1)
    top, bottom = max(0, y0), min(height, y1)
    if left >= right or top >= bottom:
        raise ValueError("empty detector box after clipping")
    return left, top, right, bottom


def _iou(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return overlap / (area_a + area_b - overlap)


def _keep_boxes(detections: list[Detection], width: int, height: int
                ) -> list[tuple[Detection, tuple[float, float, float, float]]]:
    kept = []
    # A higher-scoring non-animal prediction must never suppress an animal box.
    for detection in sorted(detections, key=lambda det: (det.category != "animal", -det.confidence)):
        box = _box(detection, width, height)
        if not any(_iou(box, previous) > _MAX_BOX_IOU for _, previous in kept):
            kept.append((detection, box))
    return kept[:_MAX_BOXES_PER_PHOTO]


def _rows(obs_id: str, image: Image.Image, detections: list[Detection],
          padding: float, crop_dir: Path, temporary: Path) -> list[dict]:
    width, height = image.size
    rows = []
    kept = _keep_boxes(detections, width, height)
    for index, (detection, (x0, y0, x1, y1)) in enumerate(kept):
        w, h = x1 - x0, y1 - y0
        crop = image.crop((
            max(0, floor(x0 - padding * w)), max(0, floor(y0 - padding * h)),
            min(width, ceil(x1 + padding * w)), min(height, ceil(y1 + padding * h)),
        ))
        unit_id = image_unit_id(obs_id, index)
        crop_path = crop_dir / f"{unit_id}.jpg"
        crop.save(temporary / crop_path.name)
        area = w * h / (width * height)
        rows.append(dict(
            unit_id=unit_id, obs_id=obs_id, det_idx=index, det_category=detection.category,
            det_conf=detection.confidence, bbox_x=x0 / width, bbox_y=y0 / height,
            bbox_w=w / width, bbox_h=h / height, crop_path=str(crop_path), bbox_area_frac=area,
            **_quality(crop, area),
        ))
    if not rows:
        rows.append(dict(
            unit_id=image_unit_id(obs_id, -1), obs_id=obs_id, det_idx=-1, det_category="empty",
            det_conf=None, bbox_x=None, bbox_y=None, bbox_w=None, bbox_h=None,
            crop_path=None, bbox_area_frac=None, **_quality(image, None),
        ))
    for row in rows:
        row.update(bioclip_emb_row=None, dino_emb_row=None, pt_top_labels=[], pt_top_scores=[], taxo_json="{}")
    return rows


def _infer(detect: _Detect, items: list[tuple[str, Image.Image]],
           run: StageRun) -> Iterator[tuple[str, Image.Image, list[Detection]]]:
    images = [image for _, image in items]
    try:
        predictions = detect(images)
        if len(predictions) != len(images):
            raise ValueError("detector returned a different batch size")
    except (RuntimeError, ValueError, OSError) as error:
        if len(images) > 1:
            run.warn(f"Batch inference failed, retrying individually: {error}")
            for item in items:
                yield from _infer(detect, [item], run)
        else:
            run.warn(f"{items[0][0]}: inference failed: {error}")
        return
    for (obs_id, image), detections in zip(items, predictions, strict=True):
        yield obs_id, image, detections


def _process(cfg: Config, observations: pd.DataFrame, crop_dir: Path, temporary: Path,
             run: StageRun, batch_size: int, offline: bool, progress: tqdm) -> list[dict]:
    rows = []
    detector = None
    decoded = 0
    observations = iter(observations.itertuples(index=False))
    while group := list(islice(observations, batch_size)):
        items = []
        for obs in group:
            if not obs.readable or not isinstance(obs.rel_path, str):
                run.warn(f"{obs.obs_id}: skipped unreadable image: {obs.read_error or obs.rel_path}")
                continue
            path = Path(obs.rel_path)
            try:
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError("image path is outside the configured root")
                with Image.open(cfg.root / path) as source:
                    image = ImageOps.exif_transpose(source).convert("RGB")
                items.append((obs.obs_id, image))
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
                run.warn(f"{obs.obs_id} ({path}): skipped unreadable image: {error}")
        if items:
            decoded += len(items)
            if detector is None:
                detector = _load_detector(cfg, offline)
            for obs_id, image, detections in _infer(detector, items, run):
                try:
                    rows.extend(_rows(obs_id, image, detections, cfg["vision"]["crop_padding"], crop_dir, temporary))
                except (OSError, ValueError, cv2.error) as error:
                    run.warn(f"{obs_id}: could not write detections: {error}")
        progress.update(len(group))
    if decoded and not rows:
        raise RuntimeError("No image could be processed by the detector; see the vision log")
    return rows


def run_stage(cfg: Config, *, force: bool = False, limit: int | None = None,
              batch_size: int = 8, offline: bool = False) -> Path:
    """Read observations and publish detection rows, JPEG crops and a stage log."""
    if batch_size < 1 or (limit is not None and limit < 1):
        raise ValueError("batch size and limit must be positive")
    settings = cfg["vision"]
    if not 0 <= settings["det_threshold"] <= 1 or not isfinite(settings["crop_padding"]) or settings["crop_padding"] < 0:
        raise ValueError("det_threshold must be in [0, 1] and crop_padding must be finite and nonnegative")
    source = table_path(cfg, "observations")
    output = table_path(cfg, "image_dets")
    crop_dir = cfg.artifacts / "crops"
    marker = cfg.artifacts / "vision.inputs.json"
    marker.parent.mkdir(parents=True, exist_ok=True)
    with (marker.parent / ".vision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prior = read_table(cfg, "image_dets") if output.is_file() else None
        old_crops = set(prior["crop_path"].dropna().map(Path)) if prior is not None else set()
        if (not force and source.is_file() and crop_dir.is_dir() and is_fresh([output, marker], [source, cfg.path])
                and read_json(marker) == {"limit": limit, "revision": _DETECTION_REVISION}
                and all(path.is_file() for path in old_crops)):
            print(f"[vision] up to date: {output}")
            return output
        with stage_run(cfg, "vision") as run:
            frame = read_table(cfg, "observations")
            images = frame.loc[frame["modality"] == "image"]
            if limit is not None:
                images = images.head(limit)
            run.n_in = len(images)
            if images.empty:
                run.warn("No image observations")
            crop_dir.mkdir(exist_ok=True)
            with TemporaryDirectory(prefix=".vision-", dir=cfg.artifacts) as folder:
                temporary = Path(folder)
                with tqdm(total=len(images), unit="image", mininterval=1, delay=10) as progress:
                    rows = _process(cfg, images, crop_dir, temporary, run, batch_size, offline, progress)
                new_crops = {Path(row["crop_path"]) for row in rows if row["crop_path"] is not None}
                marker.unlink(missing_ok=True)
                for path in new_crops:
                    os.replace(temporary / path.name, path)
                write_table(cfg, "image_dets", rows)
            for path in old_crops - new_crops:
                if path.parent == crop_dir and path.suffix == ".jpg":
                    path.unlink(missing_ok=True)
            write_json(marker, {"limit": limit, "revision": _DETECTION_REVISION})
            run.n_out = len(rows)
    return output


def main(argv: list[str] | None = None) -> int:
    """Run detection and embeddings, with an optional detection-only mode."""
    parser = stage_parser(__doc__)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--offline", action="store_true", help="require cached detector weights")
    parser.add_argument("--detections-only", action="store_true", help="stop after detection and cropping")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    run_stage(cfg, force=args.force, limit=args.limit,
              batch_size=args.batch_size, offline=args.offline)
    if not args.detections_only:
        from .embeddings import run_stage as embed

        embed(cfg, force=args.force, batch_size=args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
