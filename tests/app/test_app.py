"""The app opens every page in any state, serves only dataset files, and keeps decisions."""
import json

import pandas as pd
import pytest


def units(repo, category):
    table = pd.read_parquet(repo / "artifacts/demo/decisions.parquet")
    return list(table.loc[table["category"] == category, "unit_id"])


def confirm(client, case="C-01", **data):
    return client.post(f"/demo/cases/{case}/confirm/", data)


@pytest.mark.parametrize("dataset", ["demo", "empty"])
@pytest.mark.parametrize("page", ["", "inspector/", "map/", "evaluation/"])
def test_pages_open(client, dataset, page):
    reply = client.get(f"/{dataset}/{page}", follow=True)
    assert reply.status_code == 200
    assert (b"every decision here is made up" in reply.content) == (dataset == "demo")


def test_waiting_page_names_the_stage(client):
    assert b"<b>decide</b>" in client.get("/empty/map/").content


def test_home_opens_the_most_complete_dataset(client):
    assert client.get("/").url == "/demo/"


def test_unknown_ids_are_404(client):
    for url in ("/nope/", "/demo/inspector/nope/", "/demo/media/strip/nope.png", "/demo/media/photo/..%2F..%2Fx.jpg"):
        assert client.get(url).status_code == 404


def test_inspector_explains_the_decision(client, repo):
    page = client.get(f"/demo/inspector/{units(repo, 'UNFAMILIAR')[0]}/").content.decode()
    assert "Unfamiliar to our reference set" in page and "stopped" in page and "Closest known examples" in page


def test_media(client, repo):
    table = pd.read_parquet(repo / "artifacts/demo/decisions.parquet")
    sound, photo = (table.loc[table["unit_type"] == t, "unit_id"].iloc[0] for t in ("audio", "image"))
    for url, start in ((f"strip/{sound}.png", b"\x89PNG"), (f"clip/{sound}.wav", b"RIFF"), (f"thumb/{sound}", b"\x89PNG"),
                       (f"photo/{photo}.jpg", b"\xff\xd8"), (f"thumb/{photo}", b"\xff\xd8")):
        reply = client.get(f"/demo/media/{url}")
        assert reply.status_code == 200 and reply.content.startswith(start)
    assert client.get(f"/demo/media/strip/{photo}.png").status_code == 404


def test_files_outside_the_dataset_are_never_served(client, repo):
    from explorer.store import open_dataset

    (repo / "secret.txt").write_text("no")
    assert open_dataset("demo").media_path({"rel_path": "../secret.txt"}) is None


def test_confirm_then_undo(client):
    from explorer.models import CaseAction

    assert confirm(client, name="Valley <b>bark", reason="Same call").status_code == 302
    page = client.get("/demo/map/?space=perch").content.decode()
    assert "Valley &lt;b&gt;bark is on the map" in page and "Valley <b>bark" not in page
    assert CaseAction.objects.get().unit_ids
    client.post("/demo/cases/C-01/undo/")
    assert "C-01 is still blank" in client.get("/demo/map/?space=perch").content.decode()
    assert CaseAction.objects.get().undone_at  # kept as history


@pytest.mark.parametrize("data", [{}, {"name": "x"}, {"reason": "x"}, {"name": "x" * 121, "reason": "x"}])
def test_incomplete_decisions_are_refused(client, data):
    from explorer.models import CaseAction

    assert "error=1" in confirm(client, **data).url
    assert not CaseAction.objects.exists()


def test_decisions_need_a_form_from_the_app(repo, client):
    from django.test import Client

    assert client.get("/demo/cases/C-01/confirm/").status_code == 405
    assert Client(enforce_csrf_checks=True).post("/demo/cases/C-01/confirm/", {"name": "x", "reason": "x"}).status_code == 403


def test_evaluation_shows_only_what_the_file_says(client, repo):
    path = repo / "artifacts/demo/eval.json"
    path.write_text(json.dumps({
        "created_at": "2026-12-20", "git_sha": "abc", "holdout": {"test_species": ["dog"]}, "disclosures": ["Small sample"],
        "experiments": {"E1_open_set": {"space": "perch", "n": 12, "metrics": {"auroc": 0.5, "fpr95": None, "zero": 0.0},
                                        "baseline": {"name": "msp", "metrics": {"auroc": 0.0}}, "notes": ""}}}))
    try:
        page = client.get("/demo/evaluation/").content.decode()
    finally:
        path.unlink()
    assert "0.500" in page and page.count("0.000") == 2 and "not measured" in page and "Small sample" in page


def test_a_unit_shows_the_verdict_of_the_primary_space(tmp_path):
    from canopy.common import read_json, read_table, write_json, write_table
    from explorer.store import Dataset
    from tests.brain.test_decide import fitted_fixture

    cfg = fitted_fixture(tmp_path)
    row = read_table(cfg, "decisions").query("unit_type == 'image'").iloc[0].to_dict()
    write_table(cfg, "decisions", [
        {**row, "space": "bioclip", "category": "UNFAMILIAR", "species": [], "confidence": 0.05},
        {**row, "space": "dinov2", "category": "KNOWN", "species": ["Panthera tigris"], "confidence": 0.99}])
    path = cfg.artifacts / "models" / "thresholds.json"
    fitted = read_json(path)
    for primary, category in (("bioclip", "UNFAMILIAR"), ("dinov2", "KNOWN"), (None, "UNFAMILIAR")):
        write_json(path, {**fitted, "primary_spaces": {"image": primary}})
        assert Dataset(cfg).unit(row["unit_id"])["category"] == category
