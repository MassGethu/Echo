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


@pytest.fixture
def replay_report():
    return {
        "created_at": "2026-12-21T17:00:00+00:00",
        "reference_design": {"wave": "W0", "firmware": "F1"},
        "regions": {
            region: {wave: {"observed_raw": observed, "replay_raw": replayed, "corrected": 0.48,
                            "corrected_low": 0.39, "corrected_high": 0.54}
                     for wave, observed, replayed in (("W0", 0.41, 0.41), ("W1", 0.40, 0.41),
                                                       ("W2", 0.35, 0.42), ("W3", last, 0.43))}
            for region, last in (("NORTH", 0.29), ("CENTRAL", 0.43), ("SOUTH", 0.55))
        },
        "notes": ["The reference design is held constant."],
    }


@pytest.fixture
def design_report():
    return {
        "scenarios": [
            {"modality": "audio", "firmware": "F1", "minutes": 12, "visits": 4, "p_visit": 0.28,
             "decline": 0.10, "sites_needed_80": 67, "power_at_40": 0.63},
            {"modality": "camera", "firmware": "F2", "minutes": 20, "visits": 6, "p_visit": 0.36,
             "decline": 0.10, "sites_needed_80": None, "power_at_40": 0.52},
            {"modality": "audio", "firmware": "F2", "minutes": 25, "visits": 4, "p_visit": 0.51,
             "decline": 0.20, "sites_needed_80": 901, "power_at_40": 0.20},
            {"modality": "camera", "firmware": "F1", "minutes": 25, "visits": 6, "p_visit": 0.3, "decline": 0.20,
             "sites_needed_80": None, "power_at_40": 0.615, "power_curve": [{"sites": 40}, {"sites": 60}]},
        ],
        "ghost_check": [
            {"decline": 0, "naive_change_mean": -0.04, "true_change": 0},
            {"decline": 0.10, "naive_change_mean": -0.17, "true_change": -0.10},
        ],
        "recommendation": "Use a consistent firmware version across waves.",
        "disclosures": ["Power figures come from simulated surveys."],
    }


@pytest.mark.parametrize("with_new_files", [False, True])
def test_all_ghost_pages_return_200_without_writing(ghost, replay_report, design_report, with_new_files):
    client, folder, site_id = ghost

    def snapshot():
        return {path.relative_to(folder.parent): (path.stat().st_mtime_ns, path.read_bytes())
                for path in folder.parent.rglob("*") if path.is_file()}

    if with_new_files:
        (folder / "ghost_replay.json").write_text(json.dumps(replay_report))
        (folder / "survey_design.json").write_text(json.dumps(design_report))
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


def test_new_files_fall_back_to_waiting(ghost):
    client, _, _ = ghost
    overview = client.get("/ghost/")
    assert overview.status_code == 200
    assert b"Survey replay has yet to produce" in overview.content
    assert b"ghost_replay.json" in overview.content
    assert b'polyline points=' in overview.content and b'class="chart-replay"' not in overview.content
    quality = client.get("/ghost/quality/")
    assert quality.status_code == 200
    assert b"Survey design has yet to produce" in quality.content
    assert b"survey_design.json" in quality.content


def test_replay_draws_third_line_and_reports_signed_w3_gaps(ghost, replay_report):
    client, folder, _ = ghost
    (folder / "ghost_replay.json").write_text(json.dumps(replay_report))
    response = client.get("/ghost/")
    assert response.status_code == 200
    assert b"If the survey had not changed" in response.content
    assert response.content.count(b'class="chart-replay"') == 3
    assert b"<b>14.0 points lower</b> than if the survey had not changed" in response.content
    assert b"<b>12.0 points higher</b> than if the survey had not changed" in response.content
    assert b"<b>the same</b> as if the survey had not changed" in response.content
    chart = response.context["charts"][0]
    assert chart["values"][-1]["replay_raw"] == pytest.approx(43)
    assert chart["values"][-1]["naive_rate"] == pytest.approx(29)
    assert chart["values"][-1]["psi_mean"] == pytest.approx(48)
    assert chart["values"][-1]["psi_low"] == pytest.approx(39)
    assert chart["values"][-1]["psi_high"] == pytest.approx(54)


def test_survey_design_and_new_region_interval_coverage(ghost, design_report):
    client, folder, _ = ghost
    (folder / "survey_design.json").write_text(json.dumps(design_report))
    path = folder / "ghost_eval.json"
    report = json.loads(path.read_text())
    report["occupancy"] = {"corrected": {"region_interval_coverage": 7 / 9, "region_interval_n": 9,
                                        "region_all_interval_coverage": 0.625, "region_all_interval_n": 8,
                                        "interval_coverage": 0.337, "nominal_coverage": 0.9},
                           "raw": {"interval_coverage": 0.133}}
    path.write_text(json.dumps(report))
    response = client.get("/ghost/quality/")
    assert response.status_code == 200
    content = response.content
    assert b"in <b>5 of 8</b> cases (target 90%)." in content
    assert b"By species, it did so in 7 of 9." in content
    assert b"0.337" not in content and b"0.133" not in content and b"0.625" not in content
    assert b"notice a real drop of 20 percentage points" in content
    assert content.index(design_report["recommendation"].encode()) < content.index(b"How likely each survey")
    assert b"<td>901" in content and b"<td>67" not in content
    assert b"61.5%" in content and b"More than 60" in content
    text = b" ".join(content.split())
    assert b"mean raw change was -4 percentage points and the true change was 0 percentage points" in text
    assert b"mean raw change was -17 percentage points and the true change was -10 percentage points" in text


def test_plan_labels_candidate_total_only_when_present(ghost):
    client, folder, _ = ghost
    path = folder / "field_plan.json"
    field = json.loads(path.read_text())
    selected = [row for row in field["selected"] if row["region"] == "NORTH"]
    selected_total = sum(row["priority"] for row in selected)
    field["regions"]["NORTH"].update(priority_total=505)
    path.write_text(json.dumps(field))
    old = client.get("/ghost/plan/")
    assert b"Priority of all candidates" not in old.content
    assert b"Priority total" not in old.content
    assert f"<dt>Priority of selected sites</dt><dd>{selected_total:.3f}".rstrip("0").rstrip(".").encode() in old.content
    assert b"<dd>505</dd>" not in old.content
    field["regions"]["NORTH"].update(priority_total=selected_total, candidate_priority_total=505)
    path.write_text(json.dumps(field))
    new = client.get("/ghost/plan/")
    assert new.status_code == 200
    assert b"<dt>Priority of all candidates</dt><dd>505</dd>" in new.content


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


def test_quality_prioritizes_results_and_collapses_zero_row_checks(ghost):
    client, folder, _ = ghost
    report = folder / "cleaning_report.json"
    cleaning = json.loads(report.read_text())
    cleaning["fixes"] = [
        {"issue": "unused_check", "rows": 0, "action": "Checked", "file": "sites.csv"},
        {"issue": "changed_check", "rows": 2, "action": "Fixed", "file": "sites.csv"},
    ]
    report.write_text(json.dumps(cleaning))
    page = client.get("/ghost/quality/").content.decode()
    results = page.index("Corrected estimates vs raw detection</h2>")
    repairs = page.index("Cleaning the survey records</h2>")
    hidden = '<details class="quality-details"><summary>Checks that found nothing</summary>'
    assert results < repairs < page.index("Changed check") < page.index(hidden)
    collapsed = page.split(hidden, 1)[1].split("</details>", 1)[0]
    assert "Unused check" in collapsed and "0 rows" in collapsed
    assert page.count("Unused check") == 1
