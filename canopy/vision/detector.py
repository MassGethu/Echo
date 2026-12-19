"""MegaDetector loading shared by the benchmark and detection stage."""

from pathlib import Path

DETECTORS = {
    "MDV6-apa-rtdetr-c": (
        "MegaDetectorV6Apache", "Apache-2.0",
        ("MDV6-apa-rtdetr-c.pth", "ResNet18_vd_pretrained_from_paddle.pth"),
    ),
    "MDV6-mit-yolov9-c": (
        "MegaDetectorV6MIT", "MIT", ("MDV6-mit-yolov9-c.ckpt", "config_v9s.yaml"),
    ),
}


def load_megadetector(version: str, device: str, *, offline: bool = False):
    """Load the configured detector, or report the missing checkpoint files in offline mode."""
    import torch

    factory, _, cache_files = DETECTORS[version]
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
    return detector
