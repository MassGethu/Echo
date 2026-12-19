"""One uploaded file: stored apart, measured by a worker that stays up, and honest about what is missing."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

from canopy.common import load_config
from canopy.pipeline import infer
from canopy.pipeline.infer import InferError, Worker
from tests.ingest.test_ingest import jpg

# Answers like the real worker, with one detection per photo. "bad" makes it fail, "die" makes it exit.
STAND_IN = '''
import json, sys
from canopy.common import image_unit_id, load_config, read_table, write_table
for line in sys.stdin:
    request = json.loads(line)
    if not request.get("upload"):
        print(json.dumps({"ok": True}), flush=True); continue
    cfg = load_config(*request["upload"])
    obs = read_table(cfg, "observations").iloc[0]
    if "die" in obs.rel_path:
        sys.exit(1)
    if "bad" in obs.rel_path:
        print(json.dumps({"ok": False, "error": "ValueError: no"}), flush=True); continue
    row = dict(
        unit_id=image_unit_id(obs.obs_id, 0), obs_id=obs.obs_id, det_idx=0, det_category="animal", det_conf=0.91,
        bbox_x=0.1, bbox_y=0.1, bbox_w=0.5, bbox_h=0.25, crop_path=None, bioclip_emb_row=None, dino_emb_row=None,
        blur_var=1.0, brightness=0.5, contrast=0.2, bbox_area_frac=0.125, quality=0.8, pt_top_labels=["Panthera tigris"],
        pt_top_scores=[0.7], taxo_json="{}")
    write_table(cfg, "image_dets", [row])
    print(json.dumps({"ok": True}), flush=True)
'''


@pytest.fixture
def reference(tmp_path, monkeypatch):
    (tmp_path / "stand_in.py").write_text(STAND_IN)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump({"dataset_id": "t", "root": str(tmp_path / "raw")}))
    running = Worker([sys.executable, str(tmp_path / "stand_in.py")], tmp_path / "artifacts/worker.log")
    monkeypatch.setattr(infer, "worker", lambda kind, cfg: running)
    yield load_config(tmp_path / "c.yaml", tmp_path / "artifacts")
    running.stop()


def send(reference, tmp_path, name):
    source = tmp_path / "source.jpg"
    jpg(source)
    upload = infer.new_upload(reference, name, lambda target: target.write_bytes(source.read_bytes()))
    return upload, lambda: infer.run_upload(reference, upload)


def test_photo_is_measured_and_the_dataset_is_untouched(reference, tmp_path):
    _, run = send(reference, tmp_path, "my photo.JPG")
    found = run()
    assert found["obs"]["rel_path"] == "my_photo.jpg" and found["units"][0]["det_category"] == "animal"
    assert found["status"]["state"] == "done" and "decision step" in found["status"]["undecided"]
    assert found["fused"] is None and "category" not in found["units"][0]  # nothing is made up
    assert [p.name for p in reference.artifacts.iterdir()] == ["adhoc"]


def test_the_worker_stays_loaded_and_recovers(reference, tmp_path):
    running = infer.worker("vision", reference)
    send(reference, tmp_path, "a.jpg")[1]()
    first = running.process.pid
    send(reference, tmp_path, "b.jpg")[1]()
    assert running.process.pid == first
    with pytest.raises(InferError, match="stopped"):
        send(reference, tmp_path, "die.jpg")[1]()
    assert send(reference, tmp_path, "a.jpg")[1]()["units"] and running.process.pid != first


def test_a_failure_is_explained_and_kept(reference, tmp_path):
    upload, run = send(reference, tmp_path, "bad.jpg")
    with pytest.raises(InferError, match="could not process"):
        run()
    assert infer.status(upload)["state"] == "failed"


def test_a_silent_worker_times_out(tmp_path):
    silent = Worker([sys.executable, "-c", "import time; time.sleep(60)"], tmp_path / "w.log")
    with pytest.raises(InferError, match="did not answer"):
        silent.ask({}, timeout=0.5)
    assert silent.process.poll() is not None


def test_damaged_file(reference):
    upload = infer.new_upload(reference, "x.wav", lambda target: target.write_bytes(b"not sound"))
    with pytest.raises(InferError, match="could not be opened"):
        infer.run_upload(reference, upload)


@pytest.mark.parametrize("name", ["a.exe", "a", "a.jpg.sh"])
def test_other_kinds_are_refused(reference, name):
    with pytest.raises(InferError, match="Use a"):
        infer.new_upload(reference, name, lambda target: None)


def test_names_cannot_leave_the_folder(reference):
    upload = infer.new_upload(reference, "..\\..\\../etc/pass wd.png", lambda target: target.write_bytes(b"x"))
    assert [p.name for p in upload.root.iterdir()] == ["pass_wd.png"]
    assert upload.artifacts.parent == infer.uploads_root(reference)
    for bad in ("..", "../t", "x" * 12, ""):
        assert infer.open_upload(reference, bad) is None


def test_the_missing_environment_is_named(tmp_path, monkeypatch):
    (tmp_path / "c.yaml").write_text(yaml.safe_dump({"dataset_id": "t", "root": "raw"}))
    monkeypatch.setattr("canopy.pipeline.stages.Step.python", property(lambda self: Path("/nowhere")))
    with pytest.raises(InferError, match=".venv-audio"):
        infer.worker("audio", load_config(tmp_path / "c.yaml", tmp_path))
