"""The Ghost page opens with and without results."""
from django.test import Client, override_settings

from tests.fixtures.ghost.make_artifacts import make_artifacts


def test_ghost_page_without_results(tmp_path):
    with override_settings(CANOPY_ARTIFACTS=tmp_path):
        page = Client().get("/ghost/")
    assert page.status_code == 200 and b"No results yet" in page.content


def test_ghost_page_with_sample_results(tmp_path):
    make_artifacts(tmp_path)
    with override_settings(CANOPY_ARTIFACTS=tmp_path):
        page = Client().get("/ghost/")
    assert page.status_code == 200 and b"ghost_sample" in page.content and b"break the contract" not in page.content
