"""Ghost Population pages use read-only, contract-shaped artifacts."""
import json

import pandas as pd
import pytest
from django.test import Client, override_settings

from tests.fixtures.ghost.make_artifacts import make_artifacts


@pytest.fixture
def ghost(tmp_path):
    cfg = make_artifacts(tmp_path)
    sites = pd.read_parquet(cfg.artifacts / "ghost_sites.parquet")
    site_id = sites.iloc[0]["site_id"]
    with override_settings(CANOPY_ARTIFACTS=tmp_path, GHOST_DATASET="ghost_v1"):
        yield Client(), cfg.artifacts, site_id


def urls(site_id):
    return ("/ghost/", "/ghost/species/", f"/ghost/sites/{site_id}/", "/ghost/plan/", "/ghost/quality/")


def test_all_ghost_pages_return_200_without_writing(ghost):
    client, folder, site_id = ghost

    def snapshot():
        return {path.relative_to(folder.parent): (path.stat().st_mtime_ns, path.read_bytes())
                for path in folder.parent.rglob("*") if path.is_file()}

    before = snapshot()
    for url in urls(site_id):
        response = client.get(url)
        assert response.status_code == 200
        assert b"Synthetic survey data. BLIND sites have no ground truth" in response.content
        assert b"Sample artifacts" in response.content
    assert client.get("/ghost/sites/SITE-UNKNOWN/").status_code == 404
    assert snapshot() == before


@pytest.mark.parametrize(("index", "filename", "stage"), [
    (0, "ghost_region_trends.parquet", "Occupancy"),
    (1, "ghost_species.parquet", "Cleaning"),
    (2, "ghost_surveys.parquet", "Cleaning"),
    (2, "ghost_sites.parquet", "Cleaning"),
    (3, "field_plan.json", "Field planning"),
    (4, "ghost_eval.json", "Evaluation"),
])
def test_page_identifies_missing_stage_artifact(ghost, index, filename, stage):
    client, folder, site_id = ghost
    (folder / filename).unlink()
    response = client.get(urls(site_id)[index])
    assert response.status_code == 200
    assert f"{stage} has yet to produce".encode() in response.content
    assert filename.encode() in response.content


def test_overview_and_plan_numbers_come_from_the_files(ghost):
    client, folder, _ = ghost
    trends = pd.read_parquet(folder / "ghost_trends.parquet")
    losses = trends["label"].eq("genuine_loss").sum()
    overview = client.get("/ghost/")
    assert f'data-trend="genuine_loss"><b>{losses}</b>'.encode() in overview.content

    files = json.loads((folder / "field_plan.json").read_text())
    plan = client.get("/ghost/plan/")
    assert f'<b data-plan-cost>{files["total_cost"]}</b>'.encode() in plan.content
    assert f'<b data-plan-budget>{files["budget"]}</b>'.encode() in plan.content
    assert all(row["site_id"].encode() in plan.content for row in files["selected"])


def test_overview_chart_and_effort_use_the_all_site_artifacts(ghost):
    client, folder, _ = ghost
    trends = pd.read_parquet(folder / "ghost_region_trends.parquet")
    north = trends.query("region == 'NORTH' and species_id == 'ALL' and site_set == 'ALL' and wave == 'W2'").iloc[0]
    surveys = pd.read_parquet(folder / "ghost_surveys.parquet")
    sites = pd.read_parquet(folder / "ghost_sites.parquet")
    visits = surveys.merge(sites[["site_id", "region"]], on="site_id").query("region == 'NORTH'")
    w1, w2 = (visits.loc[visits["wave"].eq(wave)] for wave in ("W1", "W2"))
    response = client.get("/ghost/")
    chart = next(chart for chart in response.context["charts"] if chart["region"] == "NORTH")
    values = next(row for row in chart["values"] if row["wave"] == "W2")
    assert values["naive_rate"] == pytest.approx(100 * north["naive_rate"])
    assert values["psi_low"] == pytest.approx(100 * north["psi_low"])
    assert values["psi_mean"] == pytest.approx(100 * north["psi_mean"])
    assert values["psi_high"] == pytest.approx(100 * north["psi_high"])
    strip = next(row for row in response.context["effort"] if row["region"] == "NORTH")
    wave = next(row for row in strip["waves"] if row["wave"] == "W2")
    assert wave["minutes"] == pytest.approx(w2["active_minutes"].mean())
    assert wave["f2"] == pytest.approx(100 * w2["firmware"].dropna().eq("F2").mean())
    assert strip["effort_change"] == pytest.approx(100 * (w2["active_minutes"].mean() / w1["active_minutes"].mean() - 1))


def test_plan_shows_baseline_summaries_with_lists_and_mean_site_counts(ghost):
    client, folder, site_id = ghost
    path = folder / "field_plan.json"
    field = json.loads(path.read_text())
    field["baselines"] = {
        "cheapest_first": {"objective": 9.425, "total_cost": 12, "sites": [site_id]},
        "random": {"objective": 8.105, "total_cost": 10.25, "sites": 2.75},
    }
    path.write_text(json.dumps(field))
    response = client.get("/ghost/plan/")
    assert response.status_code == 200
    assert b"Cheapest first" in response.content and b"9.425" in response.content
    assert b"Random" in response.content and b"2.75" in response.content


def test_species_drilldown_and_priority_sorting(ghost):
    client, folder, site_id = ghost
    sites = pd.read_parquet(folder / "ghost_sites.parquet").set_index("site_id")
    region = sites.at[site_id, "region"]
    trends = pd.read_parquet(folder / "ghost_trends.parquet")
    species = trends.loc[trends["site_id"].eq(site_id), "species_id"].iloc[0]
    response = client.get("/ghost/species/", {"species": species, "region": region})
    matches = response.context["matches"]
    assert site_id in {row["site_id"] for row in matches}
    assert all(row["region"] == region and row["species_id"] == species for row in matches)

    plan = client.get("/ghost/plan/", {"sort": "cost"})
    costs = [row["audit_cost"] for row in plan.context["ranked"]]
    assert costs == sorted(costs) and costs


def test_quality_side_by_side_and_partial_real_data_preferred(ghost):
    client, folder, _ = ghost
    real = folder.parent / "ghost_v1"
    real.mkdir()
    path = real / "ghost_eval.json"
    picked = json.loads((folder / path.name).read_text())
    picked["occupancy"] = {"corrected": {"brier": 0.234}, "raw": {"brier": 0.412}}
    path.write_text(json.dumps(picked))
    response = client.get("/ghost/quality/")
    assert response.status_code == 200
    assert b"ghost_v1" in response.content
    assert b"Sample artifacts" not in response.content
    assert b"cleaning_report.json" in response.content
    assert b"0.234" in response.content and b"0.412" in response.content


def test_all_pages_have_empty_states(tmp_path):
    with override_settings(CANOPY_ARTIFACTS=tmp_path, GHOST_DATASET="ghost_v1"):
        client = Client()
        for url in urls("SITE-001"):
            response = client.get(url)
            assert response.status_code == 200
            assert b"Waiting for survey results" in response.content
