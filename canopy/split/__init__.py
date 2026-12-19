"""Leakage-safe grouped dataset splitting."""

from .splitter import SplitConfig, SplitResult, build_splits

__all__ = ["SplitConfig", "SplitResult", "build_splits"]
