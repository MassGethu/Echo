"""Sending a file: checked at the door, judged in the background, shown like any other unit."""
import io
import time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from canopy.common import image_unit_id, read_table, write_table
from canopy.pipeline import infer
from explorer import uploads


def photo(name="cat.jpg", turned=False):
    body, exif = io.BytesIO(), Image.Exif()
    if turned:
        exif[0x0112] = 6  # stored on its side
    Image.new("RGB", (80, 60), (90, 120, 60)).save(body, "JPEG", exif=exif)
    return SimpleUploadedFile(name, body.getvalue())


class StandIn:
    def ask(self, request, timeout=0):
        if not request.get("upload"):
            return
        cfg = infer.load_config(*request["upload"])
        obs = read_table(cfg, "observations").iloc[0]
        write_table(cfg, "image_dets", [dict(
            unit_id=image_unit_id(obs.obs_id, 0), obs_id=obs.obs_id, det_idx=0, det_category="animal", det_conf=0.91,
            bbox_x=0.1, bbox_y=0.1, bbox_w=0.5, bbox_h=0.25, crop_path=None, bioclip_emb_row=None, dino_emb_row=None,
            blur_var=1.0, brightness=0.5, contrast=0.2, bbox_area_frac=0.125, quality=0.8, pt_top_labels=["Panthera tigris"],
            pt_top_scores=[0.7], taxo_json="{}")])


@pytest.fixture
def models(monkeypatch):
    monkeypatch.setattr(infer, "worker", lambda kind, cfg: StandIn())


def send(client, file, dataset="empty"):
    reply = client.post(f"/{dataset}/upload/", {"file": file} if file else {})
    if reply.status_code == 302:
        for _ in range(100):
            if client.get(reply.url + "?json").json()["state"] in ("done", "failed"):
                break
            time.sleep(0.05)
    return reply


def test_photo_from_upload_to_evidence(client, models):
    reply = send(client, photo())
    shown = client.get(reply.url, follow=True)
    page = shown.content.decode()
    assert shown.status_code == 200 and "No decision yet" in page and "has not been trained on this dataset yet" in page
    assert "animal, score 0.91" in page and "Panthera tigris" in page and "not our decision" in page
    unit = shown.redirect_chain[-1][0].rstrip("/").rsplit("/", 1)[1]
    home = shown.redirect_chain[-1][0].split("/inspector/")[0]
    assert "~" in home
    for media in (f"photo/{unit}.jpg", f"thumb/{unit}"):
        assert client.get(f"{home}/media/{media}").status_code == 200
    assert "cat.jpg" in client.get("/empty/upload/").content.decode()  # listed as checked before


def test_boxes_refer_to_the_upright_photo(client, models):
    shown = client.get(send(client, photo("side.jpg", turned=True)).url, follow=True).redirect_chain[-1][0]
    home, unit = shown.rstrip("/").split("/inspector/")
    size = Image.open(io.BytesIO(client.get(f"{home}/media/thumb/{unit}").content)).size
    assert size == (30, 20)  # half the width and a quarter of the height of 60 x 80


@pytest.mark.parametrize("file, message", [
    (None, "Choose a file first"), (SimpleUploadedFile("a.txt", b"x"), "Use a wav"),
    (SimpleUploadedFile("a.wav", b""), "Choose a file first|empty")])
def test_wrong_files_are_refused_with_a_reason(client, models, file, message):
    reply = send(client, file)
    assert reply.status_code == 400 and any(m in reply.content.decode() for m in message.split("|"))


def test_large_files_are_refused(client, models, monkeypatch):
    monkeypatch.setattr(uploads, "MAX_MB", 0.0001)
    assert "The limit is" in send(client, photo()).content.decode()


def test_damaged_file_is_explained(client, models):
    page = client.get(send(client, SimpleUploadedFile("a.jpg", b"nope")).url).content.decode()
    assert "We couldn&#x27;t check this file" in page or "We couldn't check this file" in page
    assert "could not be opened" in page


def test_an_uploads_overview_leads_to_its_verdict_or_error(client, models):
    for file, wanted in ((photo(), "No decision yet"), (SimpleUploadedFile("a.jpg", b"nope"), "could not be opened")):
        upload_id = send(client, file).url.rstrip("/").rsplit("/", 1)[1]
        page = client.get(f"/empty~{upload_id}/", follow=True).content.decode()
        assert wanted in page and "Still to run" not in page


def test_interrupted_and_unknown_uploads(client, repo, models):
    from explorer import store
    cfg = infer.new_upload(store.open_dataset("empty").cfg, "x.jpg", lambda target: target.write_bytes(b"x"))
    assert "restarted" in client.get(f"/empty/upload/{cfg.dataset_id}/").content.decode()
    for bad in ("000000000000", "..", "x"):
        assert client.get(f"/empty/upload/{bad}/").status_code == 404
    assert client.get("/nope/upload/").status_code == 404


def test_upload_needs_the_form_token(client, models):
    assert Client(enforce_csrf_checks=True).post("/empty/upload/", {"file": photo()}).status_code == 403
