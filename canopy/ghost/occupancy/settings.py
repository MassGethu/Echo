"""Defaults for the occupancy section of a Ghost config."""

from dataclasses import dataclass

from canopy.common import Config


@dataclass(frozen=True)
class Settings:
    interval: float = 0.90
    bootstrap: int = 24
    draws: int = 768
    use_scores: bool = True
    evidence_weight: float = 0.8
    regularization: float = 0.1
    em_iterations: int = 25
    refit_iterations: int = 5
    direction_probability: float = 0.60
    min_change: float = 0.0
    max_interval_width: float = 1.25
    min_naive_change: float = 0.25

    @classmethod
    def from_config(cls, cfg: Config) -> "Settings":
        """Read occupancy options and validate their supported ranges."""
        result = cls(**cfg["occupancy"])
        if not 0 < result.interval < 1:
            raise ValueError("occupancy.interval must be between 0 and 1")
        if result.bootstrap < 0 or result.draws < max(1, result.bootstrap) or min(
                result.em_iterations, result.refit_iterations) < 1:
            raise ValueError("require draws >= max(1, bootstrap) and EM iterations >= 1")
        if not isinstance(result.use_scores, bool):
            raise ValueError("occupancy.use_scores must be true or false")
        if not 0 < result.evidence_weight <= 1 or result.regularization <= 0:
            raise ValueError("require 0 < evidence_weight <= 1 and regularization > 0")
        if not 0.5 < result.direction_probability <= 1:
            raise ValueError("direction_probability must exceed 0.5 and be at most 1")
        if not all(0 <= x <= 1 for x in (result.min_change, result.min_naive_change)):
            raise ValueError("change thresholds must be in [0, 1]")
        if not 0 <= result.max_interval_width <= 2:
            raise ValueError("max_interval_width must be in [0, 2]")
        return result
