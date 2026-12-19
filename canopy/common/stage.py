"""Stage command line, freshness check and run log (CONTRACT.md section 3)."""
from __future__ import annotations

import argparse
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

from .config import Config
from .io import utc_now, write_json


def stage_parser(description: str) -> argparse.ArgumentParser:
    """Parser with the arguments every stage accepts."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", required=True, help="path to configs/<name>.yaml")
    parser.add_argument("--force", action="store_true", help="run even if the outputs are up to date")
    parser.add_argument("--limit", type=int, default=None, help="at most N observations per modality")
    return parser


def is_fresh(outputs: Iterable[str | Path], inputs: Iterable[str | Path]) -> bool:
    """True if every output exists and none is older than any input.

    Pass ``cfg.path`` among the inputs so a config change triggers a rerun.
    """
    outs = [Path(p) for p in outputs]
    if not outs or not all(p.exists() for p in outs):
        return False
    newest_input = max((Path(p).stat().st_mtime_ns for p in inputs if Path(p).exists()), default=0)
    return min(p.stat().st_mtime_ns for p in outs) >= newest_input


@dataclass
class StageRun:
    """Counts and warnings collected while a stage runs."""

    n_in: int = 0
    n_out: int = 0
    warnings: list[str] = field(default_factory=list)

    def warn(self, message: str) -> None:
        """Record and print a warning."""
        self.warnings.append(message)
        print(f"  warning: {message}")


@contextmanager
def stage_run(cfg: Config, stage: str) -> Iterator[StageRun]:
    """Time a stage and write ``logs/<stage>.json``, also when it fails."""
    run, started, clock = StageRun(), utc_now(), time.perf_counter()
    print(f"[{stage}] {cfg.dataset_id}")
    try:
        yield run
    except BaseException as error:
        run.warnings.append(f"FAILED: {type(error).__name__}: {error}")
        raise
    finally:
        seconds = round(time.perf_counter() - clock, 3)
        write_json(cfg.artifacts / "logs" / f"{stage}.json", {
            "started": started, "finished": utc_now(), "seconds": seconds,
            "n_in": run.n_in, "n_out": run.n_out, "warnings": run.warnings,
        })
        print(f"[{stage}] in={run.n_in} out={run.n_out} warnings={len(run.warnings)} {seconds}s")
