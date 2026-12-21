"""Run the Ghost stages: ``python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml``.

Each stage is ``canopy.ghost.<stage>`` with ``run(cfg) -> None`` (CONTRACT.md section 10.5).
After every stage the dataset is checked against the contract.
"""
from __future__ import annotations

import argparse
import importlib
import sys
import time

from canopy.common.config import ConfigError
from canopy.common.validate import check_dataset

from .config import load_ghost_config

STAGES = ("clean", "occupancy", "plan", "evaluate")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m canopy.ghost.run", description="Run the Ghost Population stages")
    parser.add_argument("--config", required=True)
    parser.add_argument("--stages", help=f"comma-separated, from {', '.join(STAGES)}; default: all")
    parser.add_argument("--artifacts-root", default="artifacts")
    parser.add_argument("--available", action="store_true", help="skip stages that are not built yet")
    args = parser.parse_args(argv)
    stages = args.stages.split(",") if args.stages else list(STAGES)
    bad = [s for s in stages if s not in STAGES]
    if bad:
        parser.error(f"unknown stage(s): {', '.join(bad)}")
    try:
        cfg = load_ghost_config(args.config, args.artifacts_root)
    except ConfigError as error:
        print(f"STOPPED: {error}", file=sys.stderr)
        return 1
    for stage in stages:
        print(f"\n=== {stage}")
        try:
            module = importlib.import_module(f"canopy.ghost.{stage}")
        except ModuleNotFoundError as error:
            if not (error.name and error.name.startswith(f"canopy.ghost.{stage}")):
                raise
            if args.available:
                print(f"  skipped: canopy.ghost.{stage} is not built yet")
                continue
            print(f"STOPPED: canopy.ghost.{stage} is not built yet; use --available to skip it", file=sys.stderr)
            return 1
        clock = time.perf_counter()
        module.run(cfg)
        errors = check_dataset(cfg.artifacts)
        if errors:
            print("STOPPED: artifacts break the contract:\n  " + "\n  ".join(errors), file=sys.stderr)
            return 1
        print(f"  done in {time.perf_counter() - clock:.1f}s, contract OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
