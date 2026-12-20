"""Keeps one kind of model loaded and measures one uploaded file at a time.

Started by ``canopy.pipeline.infer`` as ``python -m canopy.pipeline.worker audio|vision``
in that modality's environment. It reads one JSON request per line and writes one JSON
reply per line. It runs the ordinary stage, so an upload is measured like any other file.
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Callable

from canopy.common import Config, load_config, read_embeddings, read_table, write_table


def _keep_loaded(load: Callable, key: Callable[..., str]) -> Callable:
    """Call a model loader once for each set of settings."""
    models = {}

    def cached(*args):
        name = key(*args)
        if name not in models:
            models[name] = load(*args)
        return models[name]

    return cached


def _noise_probabilities(reference: Config, upload: Config) -> None:
    """Fill ``noise_prob`` with the gate fitted on the reference dataset, if it has one."""
    gate = reference.artifacts / "models/noise_clf_perch.joblib"
    windows = read_table(upload, "audio_windows")
    if not gate.is_file() or windows.empty:
        return
    import joblib

    vectors = read_embeddings(upload, "perch")[windows["emb_row"].to_numpy()]
    write_table(upload, "audio_windows", windows.assign(noise_prob=joblib.load(gate).predict_proba(vectors)[:, 1]))


def audio() -> tuple[Callable[[Config], None], Callable[[Config, Config], None]]:
    """Functions that load the sound model, and that measure one upload."""
    from canopy.audio import stage

    stage._load_model = _keep_loaded(stage._load_model, lambda: "")

    def measure(reference: Config, upload: Config) -> None:
        for name in ("logs", "embeddings"):
            (upload.artifacts / name).mkdir(parents=True, exist_ok=True)
        stage._run(upload, None, True)
        _noise_probabilities(reference, upload)

    return lambda reference: stage._load_model(), measure


def vision() -> tuple[Callable[[Config], None], Callable[[Config, Config], None]]:
    """Functions that load the photo models, and that measure one upload."""
    from canopy.vision import embeddings, stage

    stage._load_detector = _keep_loaded(
        stage._load_detector,
        lambda cfg, offline: json.dumps([cfg["vision"], cfg["device"], cfg["seed"]], sort_keys=True))
    load_encoders = _keep_loaded(
        embeddings.load_encoders,
        lambda cfg: json.dumps([cfg["vision"]["classifier"], cfg["vision"]["ssl_model"],
                                cfg["device"], cfg["seed"]]))

    def warm(reference: Config) -> None:
        stage._load_detector(reference, True)
        load_encoders(reference)

    def measure(reference: Config, upload: Config) -> None:
        stage.run_stage(upload, force=True, offline=True)
        embeddings.run_stage(upload, reference=reference, encoders=load_encoders(upload), force=True)

    return warm, measure


def serve(kind: str) -> None:
    """Answer requests until the app closes the pipe."""
    # Model libraries print freely. Only replies may reach the app's pipe.
    replies = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    warm = measure = None
    for line in sys.stdin:
        clock = time.perf_counter()
        try:
            request = json.loads(line)
            if measure is None:
                warm, measure = {"audio": audio, "vision": vision}[kind]()
            reference, upload = (load_config(*request[k]) if request.get(k) else None for k in ("reference", "upload"))
            measure(reference, upload) if upload else warm(reference)
            reply = {"ok": True}
        except Exception as error:  # the next file may still work
            reply = {"ok": False, "error": f"{type(error).__name__}: {error}"}
        replies.write(json.dumps({**reply, "seconds": round(time.perf_counter() - clock, 3)}) + "\n")
        replies.flush()


if __name__ == "__main__":
    serve(sys.argv[1])
