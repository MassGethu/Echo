"""The Ghost Population (Fog challenge): occupancy under changing survey effort.

Shared pieces only: config, loading the clean tables and the runner. Each stage is a
subpackage with its own owner (CONTRACT.md section 10).
"""
from .config import load_ghost_config
from .data import GhostData, load_data

__all__ = ["GhostData", "load_data", "load_ghost_config"]
