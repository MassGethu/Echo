"""Run the pipeline: ``python -m canopy.pipeline.run --config configs/<name>.yaml``."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from canopy.common import (
    Config, ConfigError, check_dataset, check_table, load_config, read_table, table_path, utc_now, write_json,
    write_text,
)
from canopy.common.schemas import TABLES

from .stages import REPO, STEPS, Step


class PipelineError(RuntimeError):
    """A stage cannot run, failed, or broke the contract."""


def select(text: str | None) -> list[Step]:
    """Steps for a comma-separated stage list, always in pipeline order. None means all."""
    known = list(dict.fromkeys(s.stage for s in STEPS))
    names = known if text is None else [n.strip() for n in text.split(",") if n.strip()]
    unknown = sorted(set(names) - set(known))
    if unknown or not names:
        raise PipelineError(f"unknown stage(s) {unknown}; choose from {','.join(known)}")
    return [s for s in STEPS if s.stage in names]


def trial_config(cfg: Config, limit: int) -> Config:
    """Config for a ``--limit`` run under its own dataset id.

    A trial that wrote to the real folder would replace complete embeddings with
    a handful of rows.
    """
    given = yaml.safe_load(cfg.path.read_text(encoding="utf-8"))
    given["dataset_id"] = f"{cfg.dataset_id}_limit{limit}"
    path = cfg.artifacts_root / given["dataset_id"] / "config.yaml"
    write_text(path, yaml.safe_dump(given, sort_keys=False, allow_unicode=True))
    return load_config(path, cfg.artifacts_root)


def _has_files(cfg: Config, modality: str) -> bool:
    if not table_path(cfg, "observations").is_file():
        raise PipelineError("observations.parquet not found; run the ingest stage first")
    obs = read_table(cfg, "observations")
    return bool((obs["modality"].eq(modality) & obs["readable"]).any())


def _stamps(cfg: Config, step: Step) -> list[int | None]:
    paths = [cfg.artifacts / name for name in step.outputs]
    return [p.stat().st_mtime_ns if p.is_file() else None for p in paths]


def execute(cfg: Config, step: Step, extra: list[str]) -> Path:
    """Run one module in its environment, showing its output and keeping a copy."""
    log = cfg.artifacts / "logs" / "output" / f"{step.module}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUNBUFFERED": "1",
           "PYTHONPATH": os.pathsep.join(filter(None, [str(REPO), os.environ.get("PYTHONPATH")]))}
    command = [str(step.python), "-m", step.module, "--config", str(cfg.path), *extra]
    with open(log, "wb") as copy, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env) as child:
        try:
            while chunk := child.stdout.read1(8192):
                copy.write(chunk)
                sys.stdout.write(chunk.decode("utf-8", errors="replace"))
                sys.stdout.flush()
        except BaseException:
            child.terminate()
            raise
    if child.returncode:
        raise PipelineError(f"stage '{step.stage}' failed ({step.module}, exit code {child.returncode}). Full output: {log}")
    return log


def check_outputs(cfg: Config, step: Step) -> None:
    """Stop at the stage that broke the contract, not three stages later."""
    for name in step.outputs:
        path = cfg.artifacts / name
        if not path.is_file():
            raise PipelineError(f"stage '{step.stage}' finished but did not write {path}")
        if path.suffix == ".parquet" and path.stem in TABLES:
            errors = check_table(path.stem, pq.read_table(path))
            if errors:
                raise PipelineError(f"stage '{step.stage}' broke the contract:\n  " + "\n  ".join(errors[:10]))


def run(cfg: Config, steps: list[Step], force: bool = False, limit: int | None = None, available: bool = False) -> list[dict]:
    """Run ``steps`` in order and write ``logs/pipeline.json``. Raises ``PipelineError``.

    With ``available``, steps whose module or environment is missing are skipped;
    otherwise they stop the run, before any work where that can be known.
    """
    if limit is not None:
        cfg = trial_config(cfg, limit)
        print(f"Trial run: results go to {cfg.artifacts}, the full results are untouched")
    blocked = [p for s in steps if s.modality is None and (p := s.problem())]
    if blocked and not available:
        raise PipelineError("cannot run every stage:\n  " + "\n  ".join(blocked) + "\nUse --available to skip these")

    started, clock, results, failure = utc_now(), time.perf_counter(), [], None
    try:
        for step in steps:
            result = {"stage": step.stage, "module": step.module, "status": "failed", "seconds": 0.0, "note": ""}
            results.append(result)
            tick = time.perf_counter()
            print(f"\n=== {step.stage}: {step.module}")
            if step.modality and not _has_files(cfg, step.modality):
                result.update(status="not needed", note=f"no readable {step.modality} files")
            elif problem := step.problem():
                if not available:
                    raise PipelineError(problem)
                result.update(status="missing", note=problem)
            else:
                extra = ["--force"] if force or limit is not None else []
                if limit is not None and step.stage == "ingest":
                    extra += ["--limit", str(limit)]  # later stages only see what ingest kept
                before = _stamps(cfg, step)
                execute(cfg, step, extra)
                check_outputs(cfg, step)
                same = step.outputs and before == _stamps(cfg, step)
                result["status"] = "up to date" if same else "done"
            if result["note"]:
                print(f"{result['status']}: {result['note']}")
            result["seconds"] = round(time.perf_counter() - tick, 2)
        if errors := check_dataset(cfg.artifacts):
            raise PipelineError("artifacts do not fit together; a stage left out of this run may be out of date:\n  "
                                + "\n  ".join(errors[:10]))
    except PipelineError as error:
        failure = str(error)
        raise
    finally:
        write_json(cfg.artifacts / "logs" / "pipeline.json", {
            "started": started, "finished": utc_now(), "seconds": round(time.perf_counter() - clock, 2),
            "n_in": len(steps), "n_out": sum(r["status"] in ("done", "up to date") for r in results),
            "warnings": [r["note"] for r in results if r["status"] == "missing"] + ([failure] if failure else []),
            "config_hash": cfg.hash, "steps": results,
        })
        print("\n" + "\n".join(f"{r['stage']:<9} {r['status']:<11} {r['seconds']:>8.2f}s  {r['note']}".rstrip() for r in results))
    return results


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. Returns 1 when a stage is missing or fails."""
    parser = argparse.ArgumentParser(prog="python -m canopy.pipeline.run", description="Run the Canopy pipeline")
    parser.add_argument("--config", required=True, help="path to configs/<name>.yaml")
    parser.add_argument("--stages", help="comma-separated stages; default: all")
    parser.add_argument("--force", action="store_true", help="run stages even if their outputs are up to date")
    parser.add_argument("--limit", type=int, help="trial run on at most N observations per modality, kept apart from the full results")
    parser.add_argument("--available", action="store_true", help="skip stages that are not built or installed yet")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    try:
        run(load_config(args.config), select(args.stages), args.force, args.limit, args.available)
    except (PipelineError, ConfigError) as error:
        print(f"\nSTOPPED: {error}", file=sys.stderr)
        return 1
    print("\nAll requested stages finished; artifacts match the contract." if not args.available else
          "\nAvailable stages finished; artifacts match the contract.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
