"""Which module runs each stage, where it runs and what it must produce (CONTRACT.md section 3)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def model_env() -> dict[str, str]:
    """Environment for a module: finds the package, and model files in ``models_cache/`` if it exists."""
    env = {**os.environ, "PYTHONUNBUFFERED": "1",
           "PYTHONPATH": os.pathsep.join(filter(None, [str(REPO), os.environ.get("PYTHONPATH")]))}
    for name, folder in (("TORCH_HOME", "torch"), ("HF_HOME", "huggingface")):
        if (REPO / "models_cache" / folder).is_dir():
            env.setdefault(name, str(REPO / "models_cache" / folder))
    return env


@dataclass(frozen=True)
class Step:
    """One module run. ``modality`` means: only if the dataset has such files."""

    stage: str
    module: str
    owner: str
    env: str = "core"
    modality: str | None = None
    outputs: tuple[str, ...] = ()  # files that must exist afterwards, below artifacts/<dataset_id>/

    @property
    def source(self) -> Path:
        return REPO / (self.module.replace(".", "/") + ".py")

    @property
    def python(self) -> Path:
        """Interpreter of the step's environment."""
        return REPO / f".venv-{self.env}" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def problem(self) -> str | None:
        """Why this step cannot run at all, or None."""
        if not self.source.is_file():
            return f"{self.module} does not exist yet (owner: {self.owner})"
        if not self.python.is_file():
            return f"{self.module} needs .venv-{self.env}; create it and install requirements-{self.env}.txt"
        return None


# `ecology` and `fit` list no outputs: both may correctly write nothing, e.g. without metadata or noise labels.
STEPS = (
    Step("ingest", "canopy.ingest.stage", "Integrator", outputs=("observations.parquet",)),
    Step("profile", "canopy.ingest.profile", "Integrator", outputs=("profile.json", "profile.md")),
    Step("split", "canopy.split.stage", "Brain", outputs=("splits.parquet", "splits_summary.json")),
    Step("ecology", "canopy.ecology.stage", "Data"),
    Step("audio", "canopy.audio.stage", "Audio", "audio", "audio", ("audio_windows.parquet",)),
    Step("vision", "canopy.vision.stage", "Vision", "vision", "image", ("image_dets.parquet",)),
    Step("fit", "canopy.audio.fit", "Audio", "audio", "audio"),
    Step("fit", "canopy.brain.fit", "Brain"),
    Step("predict", "canopy.brain.predict", "Brain", outputs=("predictions.parquet",)),
    Step("decide", "canopy.brain.decide", "Brain", outputs=("decisions.parquet",)),
    Step("fuse", "canopy.brain.fuse", "Brain", outputs=("fused.parquet",)),
    Step("cluster", "canopy.brain.cluster", "Brain", outputs=("clusters.parquet", "cases.json")),
    Step("evaluate", "canopy.evaluation.stage", "Brain", outputs=("eval.json",)),
)
