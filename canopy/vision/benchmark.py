"""Measure the configured vision models on one image on CPU or Apple MPS."""

import argparse
import os
import random
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter

_DETECTORS = {
    "MDV6-apa-rtdetr-c": (
        "MegaDetectorV6Apache", "Apache-2.0",
        ("MDV6-apa-rtdetr-c.pth", "ResNet18_vd_pretrained_from_paddle.pth"),
    ),
    "MDV6-mit-yolov9-c": ("MegaDetectorV6MIT", "MIT", ("MDV6-mit-yolov9-c.ckpt", "config_v9s.yaml")),
}
_CLASSIFIERS = {
    "bioclip2": ("imageomics/bioclip-2", "MIT", "open_clip_model.safetensors"),
    "bioclip1": ("imageomics/bioclip", "MIT", "open_clip_pytorch_model.bin"),
}
_SSL_MODELS = {"dinov2_small": ("facebook/dinov2-small", "Apache-2.0")}


def _cached_snapshot(repo_id: str, filenames: tuple[str, ...]) -> Path:
    from huggingface_hub import try_to_load_from_cache

    paths = [try_to_load_from_cache(repo_id, filename) for filename in filenames]
    missing = [name for name, path in zip(filenames, paths) if not isinstance(path, str)]
    if missing:
        raise FileNotFoundError(f"Missing cached files for {repo_id}: {', '.join(missing)}")
    return Path(paths[0]).parent


def _detector(settings: dict, path: Path, device: str, offline: bool) -> Callable[[], str]:
    import torch

    version = settings["detector"]
    factory, _, cache_files = _DETECTORS[version]
    weights = None
    if offline:
        cache = Path(torch.hub.get_dir()) / "checkpoints"
        missing = [str(cache / name) for name in cache_files if not (cache / name).is_file()]
        if missing:
            raise FileNotFoundError(f"Missing detector files: {', '.join(missing)}")
        weights = str(cache / cache_files[0])

    from PytorchWildlife.models import detection

    detector = getattr(detection, factory)(device=device, version=version, weights=weights)
    if factory == "MegaDetectorV6Apache":
        detector.model.eval()

    def run() -> str:
        result = detector.single_image_detection(
            str(path), det_conf_thres=settings["det_threshold"]
        )
        return f"detections={len(result['detections'])}"

    return run


def _bioclip(settings: dict, path: Path, device: str, offline: bool) -> Callable[[], str]:
    repo_id, _, checkpoint = _CLASSIFIERS[settings["classifier"]]
    model_id = f"hf-hub:{repo_id}"
    if offline:
        snapshot = _cached_snapshot(repo_id, ("open_clip_config.json", checkpoint))
        model_id = f"local-dir:{snapshot}"

    import open_clip
    from PIL import Image

    model, preprocess = open_clip.create_model_from_pretrained(model_id, device=device)
    model.eval()

    def run() -> str:
        with Image.open(path) as source:
            inputs = preprocess(source.convert("RGB")).unsqueeze(0).to(device)
        embedding = model.encode_image(inputs)
        return f"embedding_shape={tuple(embedding.shape)}"

    return run


def _dinov2(settings: dict, path: Path, device: str, offline: bool) -> Callable[[], str]:
    model_id, _ = _SSL_MODELS[settings["ssl_model"]]
    model_source = _cached_snapshot(
        model_id, ("config.json", "preprocessor_config.json", "model.safetensors")
    ) if offline else model_id

    from PIL import Image
    from transformers import AutoImageProcessor, Dinov2Model

    preprocess = AutoImageProcessor.from_pretrained(
        model_source, use_fast=False, local_files_only=offline
    )
    model = Dinov2Model.from_pretrained(
        model_source, local_files_only=offline, use_safetensors=True
    ).to(device).eval()

    def run() -> str:
        with Image.open(path) as source:
            inputs = preprocess(images=source.convert("RGB"), return_tensors="pt").to(device)
        embedding = model(**inputs).last_hidden_state[:, 0]
        return f"embedding_shape={tuple(embedding.shape)}"

    return run


def main() -> int:
    """Load models, warm up each on the supplied image and print seconds per image."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--device", choices=("cpu", "mps"), default="cpu")
    parser.add_argument("--offline", action="store_true", help="Load only cached model files")
    parser.add_argument("--model", action="append", choices=("detector", "classifier", "ssl_model"))
    args = parser.parse_args()
    if args.repeats < 1 or (args.threads is not None and args.threads < 1):
        parser.error("--repeats and --threads must be positive")
    if not args.image.is_file():
        parser.error(f"Image not found: {args.image}")

    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"

    from canopy.common import load_config
    import torch

    if args.device == "mps" and not torch.backends.mps.is_available():
        parser.error("MPS is unavailable in this PyTorch environment")

    if args.threads is not None:
        torch.set_num_threads(args.threads)
    config = load_config(args.config)
    settings = config["vision"]
    random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    models = {
        "detector": (_detector, _DETECTORS),
        "classifier": (_bioclip, _CLASSIFIERS),
        "ssl_model": (_dinov2, _SSL_MODELS),
    }
    print(
        f"dataset={config.dataset_id} device={args.device} offline={args.offline} "
        f"n_images=1 threads={torch.get_num_threads()} repeats={args.repeats} image={args.image}",
        flush=True,
    )
    failed = False
    for key in args.model or models:
        load, supported = models[key]
        name = settings[key]
        if name not in supported:
            parser.error(f"Unsupported {key}: {name}. Supported: {', '.join(supported)}")
        _, licence, *_ = supported[name]
        print(f"Loading {name} (license={licence})", flush=True)
        try:
            start = perf_counter()
            infer = load(settings, args.image, args.device, args.offline)
            if args.device == "mps":
                torch.mps.synchronize()
            load_seconds = perf_counter() - start
            with torch.inference_mode():
                infer()
                # Wall time on MPS must include all queued accelerator work.
                if args.device == "mps":
                    torch.mps.synchronize()
                samples = []
                for _ in range(args.repeats):
                    start = perf_counter()
                    output = infer()
                    if args.device == "mps":
                        torch.mps.synchronize()
                    samples.append(perf_counter() - start)
            print(
                f"{name} median={median(samples):.4f} s/image "
                f"samples={[round(sample, 4) for sample in samples]} "
                f"load={load_seconds:.2f}s license={licence} {output}",
                flush=True,
            )
            del infer
        except Exception as error:
            print(f"{name} FAILED: {type(error).__name__}: {error}", flush=True)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
