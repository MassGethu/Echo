"""Run one uploaded file through the fitted models (CONTRACT.md section 8).

An upload becomes a dataset of one file in ``artifacts/<ds>/adhoc/<upload_id>/``, so the
stages, schemas and app pages that work on a dataset also work on an upload, and the
dataset's own tables are never touched.
"""
from __future__ import annotations

import atexit
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml

from canopy.common import Config, ConfigError, load_config, read_json, read_table, stage_run, table_path, write_json, write_table, write_text
from canopy.ingest.files import discover, walk
from canopy.ingest.stage import ingest

from .stages import REPO, STEPS, model_env

SUFFIXES = (".wav", ".mp3", ".flac", ".ogg", ".jpg", ".jpeg", ".png")
UPLOAD_ID = re.compile(r"[0-9a-f]{12}")
KINDS = {"audio": "audio", "image": "vision"}  # modality -> worker
TABLES = {"audio": "audio_windows", "image": "image_dets"}
SHARED = ("device", "seed", "labels", "audio", "vision", "decide", "fusion")  # settings an upload takes over
DECIDER = REPO / "canopy/brain/infer.py"


class InferError(RuntimeError):
    """The file cannot be judged. The message is written for the person who uploaded it."""


class Worker:
    """A model process that stays loaded between files."""

    def __init__(self, command: list[str], log: Path):
        self.command, self.log = command, log
        self.lock = threading.Lock()
        self.process: subprocess.Popen | None = None
        self.replies: queue.Queue[str] = queue.Queue()

    def _start(self) -> None:
        self.log.parent.mkdir(parents=True, exist_ok=True)
        # Offline: an upload must never start a large download in the background.
        env = {**model_env(), "HF_HUB_OFFLINE": "1"}
        with open(self.log, "ab") as log:
            self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                            env=env, cwd=REPO, text=True, encoding="utf-8")
        self.replies = queue.Queue()
        threading.Thread(target=self._listen, args=(self.process, self.replies), daemon=True).start()

    @staticmethod
    def _listen(process: subprocess.Popen, replies: queue.Queue) -> None:
        for line in process.stdout:
            replies.put(line)
        replies.put("")  # the process ended

    def ask(self, request: dict, timeout: float = 600) -> dict:
        """Send one request and wait for its reply. Starts the process if needed."""
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                self._start()
            try:
                self.process.stdin.write(json.dumps(request) + "\n")
                self.process.stdin.flush()
                line = self.replies.get(timeout=timeout)
            except (OSError, queue.Empty) as error:
                self.stop()
                raise InferError(f"The model process did not answer. Details: {self.log}") from error
            if not line:
                self.stop()  # so that the next file starts a fresh process
                raise InferError(f"The model process stopped. Details: {self.log}")
        reply = json.loads(line)
        if not reply["ok"]:
            raise InferError(f"The model could not process this file. {reply['error']}")
        return reply

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()


_workers: dict[str, Worker] = {}
_workers_lock = threading.Lock()


@atexit.register
def stop_workers() -> None:
    for worker in _workers.values():
        worker.stop()


def worker(kind: str, reference: Config) -> Worker:
    """The running process for ``audio`` or ``vision``. Raises ``InferError`` if it cannot exist here."""
    step = next(s for s in STEPS if s.stage == kind)
    if problem := step.problem():
        what = "Recordings" if kind == "audio" else "Photos"
        raise InferError(f"{what} can't be checked on this computer yet: {problem}.")
    with _workers_lock:
        if kind not in _workers:
            command = [str(step.python), "-m", "canopy.pipeline.worker", kind]
            _workers[kind] = Worker(command, reference.artifacts_root.resolve() / f"worker-{kind}.log")
        return _workers[kind]


def _address(cfg: Config) -> list[str]:
    return [str(cfg.path.resolve()), str(cfg.artifacts_root.resolve())]


def warm_up(reference: Config) -> None:
    """Load the models ahead of the first upload. Models that are missing are left out."""
    for kind in KINDS.values():
        try:
            worker(kind, reference).ask({"reference": _address(reference)})
        except InferError:
            pass  # shown to the person when they upload such a file


# --- uploads ---

def uploads_root(reference: Config) -> Path:
    return reference.artifacts / "adhoc"


def open_upload(reference: Config, upload_id: str) -> Config | None:
    """The upload's own config, or None if there is no such upload."""
    path = uploads_root(reference) / upload_id / "config.yaml"
    if not UPLOAD_ID.fullmatch(upload_id) or not path.is_file():
        return None
    return load_config(path, uploads_root(reference))


def new_upload(reference: Config, name: str, save: Callable[[Path], Any]) -> Config:
    """Store a file as a dataset of its own. ``save`` writes the bytes to the path it is given."""
    given = Path(name.replace("\\", "/"))
    suffix = given.suffix.lower()
    if suffix not in SUFFIXES:
        raise InferError(f"Use a {', '.join(s[1:] for s in SUFFIXES[:-1])} or {SUFFIXES[-1][1:]} file.")
    stem = re.sub(r"[^\w-]+", "_", given.stem).strip("_")[:80] or "upload"
    upload_id = uuid.uuid4().hex[:12]
    folder = uploads_root(reference).resolve() / upload_id
    (folder / "files").mkdir(parents=True)
    try:
        save(folder / "files" / f"{stem}{suffix}")
        settings = {key: reference[key] for key in SHARED}
        write_text(folder / "config.yaml", yaml.safe_dump(
            {"dataset_id": upload_id, "root": str(folder / "files"), "linkage": {"method": "none"}, **settings},
            sort_keys=False, allow_unicode=True))
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    cfg = open_upload(reference, upload_id)
    set_status(cfg, state="waiting", name=f"{stem}{suffix}", created=time.time())
    return cfg


def status(cfg: Config) -> dict:
    try:
        return read_json(cfg.artifacts / "status.json")
    except FileNotFoundError:
        return {"state": "failed", "error": "This upload was interrupted."}


def set_status(cfg: Config, **changes: Any) -> None:
    path = cfg.artifacts / "status.json"
    write_json(path, {**(read_json(path) if path.is_file() else {}), **changes})


def _read(cfg: Config) -> dict:
    """Ingest the one file and return its observation."""
    with stage_run(cfg, "ingest") as run:
        files = discover(cfg.root, walk(cfg.root)[0], cfg["files"]["audio_glob"], cfg["files"]["image_glob"])
        rows = ingest(cfg, run, files)
        write_table(cfg, "observations", rows)
        run.n_out = len(rows)
    if not rows or not rows[0]["readable"]:
        raise InferError("This file could not be opened. It may be damaged or not what its name says.")
    return rows[0]


def _decide(reference: Config, upload: Config) -> str | None:
    """Judge the measured units. Returns why that is not possible yet, or None."""
    if not DECIDER.is_file():
        return "The decision step has not been built yet."
    if not (reference.artifacts / "models/thresholds.json").is_file():
        return "The decision step has not been trained on this dataset yet."
    from canopy.brain.infer import decide_upload

    decide_upload(reference, upload)
    return None


def run_upload(reference: Config, upload: Config) -> dict:
    """Read, measure and judge a stored upload. The outcome is also kept in ``status.json``."""
    seconds, clock = {}, time.perf_counter()

    def done(step: str) -> None:
        nonlocal clock
        seconds[step] = round(time.perf_counter() - clock, 2)
        clock = time.perf_counter()

    try:
        set_status(upload, state="running", step="read", error=None)
        modality = _read(upload)["modality"]
        done("read")
        set_status(upload, step="measure", modality=modality, seconds=seconds)
        worker(KINDS[modality], reference).ask({"reference": _address(reference), "upload": _address(upload)})
        if read_table(upload, TABLES[modality]).empty:
            raise InferError("The file opened, but the model could not measure anything in it.")
        done("measure")
        set_status(upload, step="decide", seconds=seconds)
        undecided = _decide(reference, upload)
        done("decide")
        set_status(upload, state="done", step=None, seconds=seconds, undecided=undecided)
    except InferError as error:
        set_status(upload, state="failed", error=str(error))
        raise
    except Exception as error:
        set_status(upload, state="failed", error=f"Something went wrong: {type(error).__name__}: {error}")
        raise
    return result(upload)


def result(upload: Config) -> dict:
    """``{"obs", "units", "fused", "status"}``, each unit with its decision if there is one."""
    obs = read_table(upload, "observations").iloc[0].to_dict()
    units = read_table(upload, TABLES[obs["modality"]])
    if table_path(upload, "decisions").is_file():
        decisions = read_table(upload, "decisions").drop(columns=["obs_id"])
        units = units.merge(decisions, on="unit_id", how="left")
    fused = read_table(upload, "fused").to_dict("records") if table_path(upload, "fused").is_file() else []
    return {"obs": obs, "units": units.astype(object).where(pd.notna(units), None).to_dict("records"),
            "fused": fused[0] if fused else None, "status": status(upload)}


def infer_file(path: str, dataset_id: str) -> dict:
    """Judge one file with the models of a dataset. Writes only below ``artifacts/<ds>/adhoc/``."""
    for config in sorted((REPO / "configs").glob("*.yaml")):
        try:
            reference = load_config(config, REPO / "artifacts")
        except ConfigError:
            continue
        if reference.dataset_id == dataset_id:
            upload = new_upload(reference, Path(path).name, lambda target: shutil.copyfile(path, target))
            return run_upload(reference, upload)
    raise InferError(f"No config has the dataset id {dataset_id!r}")
