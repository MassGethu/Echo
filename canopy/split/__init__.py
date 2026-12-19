"""Leakage-safe grouped dataset splitting."""

from .splitter import SplitResult, build_splits, settings_from_config

__all__ = ["SplitResult", "build_splits", "settings_from_config"]
