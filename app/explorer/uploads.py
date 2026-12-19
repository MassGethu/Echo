"""Uploaded files: received here, judged in the background by ``canopy.pipeline.infer``."""
from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from canopy.common import Config
from canopy.pipeline import infer
from canopy.pipeline.infer import SUFFIXES, InferError

log = logging.getLogger(__name__)
MAX_MB = 50
STEPS = [("read", "Opening the file"), ("measure", "Running the models"), ("decide", "Comparing it with what we know")]
ORDER = ["UNFAMILIAR", "KNOWN", "AMBIGUOUS", "NOISE"]

_runner = ThreadPoolExecutor(max_workers=1, thread_name_prefix="upload")  # the models take one file at a time
_running: set[str] = set()
_warmed: set[str] = set()


def receive(reference: Config, sent) -> str:
    """Store an uploaded file, start judging it and return its id."""
    if sent is None:
        raise InferError("Choose a file first.")
    if sent.size > MAX_MB * 1024 * 1024:
        raise InferError(f"That file is {sent.size / 1024 / 1024:.0f} MB. The limit is {MAX_MB} MB.")
    if not sent.size:
        raise InferError("That file is empty.")

    def save(path) -> None:
        with open(path, "wb") as target:
            for chunk in sent.chunks():
                target.write(chunk)

    upload = infer.new_upload(reference, sent.name, save)
    _running.add(upload.dataset_id)
    _runner.submit(_judge, reference, upload)
    return upload.dataset_id


def _judge(reference: Config, upload: Config) -> None:
    try:
        infer.run_upload(reference, upload)
    except InferError:
        pass  # the status file holds the message
    except Exception:
        log.exception("Upload %s failed", upload.dataset_id)
    finally:
        _running.discard(upload.dataset_id)


def warm_up(reference: Config) -> None:
    """Load the models in the background the first time someone opens the upload page."""
    if reference.dataset_id not in _warmed:
        _warmed.add(reference.dataset_id)
        threading.Thread(target=infer.warm_up, args=(reference,), daemon=True).start()


def progress(upload: Config) -> dict:
    """The upload's status. Work that no longer runs, e.g. after a restart, has failed."""
    active = upload.dataset_id in _running  # read first: the status is final before this is cleared
    status = infer.status(upload)
    if status["state"] in ("waiting", "running") and not active:
        return {**status, "state": "failed", "error": "The app was restarted while this file was being checked."}
    return status


def recent(reference: Config, limit: int = 6) -> list[dict]:
    """The newest finished uploads."""
    folder = infer.uploads_root(reference)
    found = []
    for path in folder.iterdir() if folder.is_dir() else []:
        upload = infer.open_upload(reference, path.name)
        if upload and (status := progress(upload))["state"] == "done":
            found.append({"id": path.name, "name": status["name"], "created": status["created"]})
    return sorted(found, key=lambda u: -u["created"])[:limit]


def headline(data) -> str:
    """The unit to show first: the verdict on the whole file if there is one, else the clearest unit."""
    units, fused = data.units(), data.file("fused.parquet")
    verdict = fused.iloc[0]["fused_category"] if fused is not None and len(fused) else None
    units["rank"] = [(c != verdict, ORDER.index(c)) if c in ORDER else (True, len(ORDER)) for c in units["category"]]
    # Before there are decisions: the surest detection in a photo, the clearest stretch of a recording.
    photos = data.file("image_dets.parquet")
    if "confidence" not in units and photos is not None:
        units = units.merge(photos[["unit_id", "det_conf"]], on="unit_id", how="left")
    order = ["rank", next(c for c in ("confidence", "det_conf", "quality") if c in units)]
    return units.sort_values(order, ascending=[True, False], kind="stable").iloc[0]["unit_id"]
