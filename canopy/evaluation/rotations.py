"""Plan isolated E13 rotations that reuse frozen encoder artifacts."""

from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from canopy.common import Config


@dataclass(frozen=True)
class Rotation:
    """A fresh split configuration and the immutable encoder input location."""

    config: Config
    embedding_source: Path


def plan_rotations(reference: Config) -> list[Rotation]:
    """Derive five seeded auto-holdout runs without rewriting the reference.

    The runner must rebuild splits, probes, noise scores, ecology and gates for
    each run. Only raw encoder vectors can be reused across the rotations.
    """
    seeds = np.random.SeedSequence(reference["seed"]).spawn(5)
    root = reference.artifacts_root / "rotations" / reference.dataset_id
    plans = []
    for index, child in enumerate(seeds, start=1):
        data = deepcopy(reference.data)
        data.update(dataset_id=f"rotation_{index:02d}", seed=int(child.generate_state(1)[0]))
        data["split"].update(holdout_val_species="auto", holdout_test_species="auto")
        path = root / data["dataset_id"] / "config.yaml"
        plans.append(Rotation(replace(reference, path=path, data=data, artifacts_root=root),
                              reference.artifacts / "embeddings"))
    return plans
