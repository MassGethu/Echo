"""Measure the configured vision models on one image on CPU."""

import argparse
import random
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter

import yaml

_DETECTORS = {
    "MDV6-apa-rtdetr-c": ("MegaDetectorV6Apache", "Apache-2.0"),
    "MDV6-mit-yolov9-c": ("MegaDetectorV6MIT", "MIT"),
}
_CLASSIFIERS = {"bioclip2": ("hf-hub:imageomics/bioclip-2", "MIT")}
_SSL_MODELS = {"dinov2_small": ("facebook/dinov2-small", "Apache-2.0")}


def _detector(settings: dict, path: Path) -> Callable[[], str]:
    from PytorchWildlife.models import detection

    version = settings["detector"]
    factory, _ = _DETECTORS[version]
    detector = getattr(detection, factory)(device="cpu", version=version)
    detector.model.eval()

    def run() -> str:
        result = detector.single_image_detection(
            str(path), det_conf_thres=settings["det_threshold"]
        )
        return f"detections={len(result['detections'])}"

    return run


def _bioclip(settings: dict, path: Path) -> Callable[[], str]:
    import open_clip
    from PIL import Image

    model_id, _ = _CLASSIFIERS[settings["classifier"]]
    model, _, preprocess = open_clip.create_model_and_transforms(model_id, device="cpu")
    model.eval()

    def run() -> str:
        with Image.open(path) as source:
            inputs = preprocess(source.convert("RGB")).unsqueeze(0)
        embedding = model.encode_image(inputs)
        return f"embedding_shape={tuple(embedding.shape)}"

    return run


def _dinov2(settings: dict, path: Path) -> Callable[[], str]:
    from PIL import Image
    from transformers import AutoImageProcessor, Dinov2Model

    model_id, _ = _SSL_MODELS[settings["ssl_model"]]
    preprocess = AutoImageProcessor.from_pretrained(model_id, use_fast=False)
    model = Dinov2Model.from_pretrained(model_id).eval()

    def run() -> str:
        with Image.open(path) as source:
            inputs = preprocess(images=source.convert("RGB"), return_tensors="pt")
        embedding = model(**inputs).last_hidden_state[:, 0]
        return f"embedding_shape={tuple(embedding.shape)}"

    return run


def main() -> int:
    """Load models, warm up each on the supplied image and print CPU seconds per image."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--threads", type=int)
    parser.add_argument("--model", action="append", choices=("detector", "classifier", "ssl_model"))
    args = parser.parse_args()
    if args.repeats < 1 or (args.threads is not None and args.threads < 1):
        parser.error("--repeats and --threads must be positive")
    if not args.image.is_file():
        parser.error(f"Image not found: {args.image}")

    import torch

    if args.threads is not None:
        torch.set_num_threads(args.threads)
    config = yaml.safe_load(args.config.read_text())
    settings = config["vision"]
    random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    models = {
        "detector": (_detector, _DETECTORS),
        "classifier": (_bioclip, _CLASSIFIERS),
        "ssl_model": (_dinov2, _SSL_MODELS),
    }
    print(
        f"dataset={config['dataset_id']} device=cpu n_images=1 threads={torch.get_num_threads()} "
        f"repeats={args.repeats} image={args.image}",
        flush=True,
    )
    failed = False
    for key in args.model or models:
        load, supported = models[key]
        name = settings[key]
        if name not in supported:
            parser.error(f"Unsupported {key}: {name}. Supported: {', '.join(supported)}")
        _, licence = supported[name]
        print(f"Loading {name} (license={licence})", flush=True)
        try:
            start = perf_counter()
            infer = load(settings, args.image)
            load_seconds = perf_counter() - start
            with torch.inference_mode():
                infer()
                samples = []
                for _ in range(args.repeats):
                    start = perf_counter()
                    output = infer()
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
