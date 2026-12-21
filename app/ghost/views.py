"""Ghost Population pages. Placeholder until the Vision owner builds them (CONTRACT.md section 10.6)."""
from __future__ import annotations

from django.conf import settings
from django.shortcuts import render

from canopy.common.validate import check_dataset


def artifacts_dir():
    """``artifacts/<GHOST_DATASET>``; falls back to the sample made by tests.fixtures.ghost.make_artifacts."""
    root = settings.CANOPY_ARTIFACTS
    for name in (settings.GHOST_DATASET, "ghost_sample"):
        if (root / name / "ghost_sites.parquet").is_file():
            return root / name
    return None


def index(request):
    folder = artifacts_dir()
    errors = check_dataset(folder) if folder else []
    return render(request, "ghost/index.html", {"folder": folder, "errors": errors})
