"""Single-source and ecological outputs remain contract-compatible."""

import json

from canopy.brain import decide, fuse
from canopy.common import read_json, read_table, write_table
from tests.brain.test_decide import assert_table_contract, fitted_fixture


def test_missing_ecology_keeps_single_and_no_data(tmp_path):
    cfg = fitted_fixture(tmp_path)
    fuse.run(cfg)
    assert set(read_table(cfg, "decisions").eco_flag) == {"no_data"}
    assert set(read_table(cfg, "fused").branch) == {"single"}
    assert_table_contract(cfg, "decisions", "fused")


def test_primary_unfamiliar_photo_cannot_be_overruled_by_secondary_known(tmp_path):
    cfg = fitted_fixture(tmp_path)
    thresholds = read_json(cfg.artifacts / "models" / "thresholds.json")
    primary = thresholds["primary_spaces"]["image"]
    decisions = read_table(cfg, "decisions")
    photo = decisions.loc[decisions.space.eq("dinov2"), "unit_id"].iloc[0]
    rows = decisions[decisions.unit_id.eq(photo)].copy()
    rows["category"] = rows.space.map(lambda space: "UNFAMILIAR" if space == primary else "KNOWN")
    rows["species"] = rows.space.map(lambda space: [] if space == primary else ["species_a"])
    write_table(cfg, "decisions", rows)
    fuse.run(cfg)
    assert read_table(cfg, "fused").fused_category.tolist() == ["UNFAMILIAR"]
    assert len(read_table(cfg, "decisions")) == 2


def test_ecological_prior_adjusts_without_vetoing_a_known_verdict(tmp_path):
    cfg = fitted_fixture(tmp_path)
    fuse.run(cfg)
    before = read_table(cfg, "fused").query("fused_category == 'KNOWN'").iloc[0]
    species = before.fused_species[0]
    write_table(cfg, "eco_scores", [
        {"obs_id": before.fusion_group_id, "species": label, "log_prior": prior,
         "eco_plausibility": plausibility, "n_support": 3, "context_json": "{}"}
        for label, prior, plausibility in ((species, -3.0, 0.1), ("other", -0.1, 1.0))
    ])
    decide.run(cfg, force=True)
    fuse.run(cfg)
    decisions = read_table(cfg, "decisions")
    known = decisions[(decisions.obs_id == before.fusion_group_id) & decisions.category.eq("KNOWN")]
    assert "unexpected" in known.eco_flag.tolist()
    after = read_table(cfg, "fused").set_index("fusion_group_id").loc[before.fusion_group_id]
    assert after.branch == "ecological"
    assert after.fused_category == "KNOWN" and after.fused_species.tolist() == [species]
    assert after.fused_confidence <= before.fused_confidence
    assert json.loads(after.weights_json)["ecology_log_adjustment"] == -cfg["fusion"]["eco_lambda"]
    assert_table_contract(cfg, "decisions", "fused")
