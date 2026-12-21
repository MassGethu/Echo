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


def test_audio_clip_consensus():
    from canopy.brain.fusion_rows import _audio_verdict

    def clip(index, category, species=None, confidence=0.2):
        return {"unit_id": str(index), "category": category, "species": [species] if species else [],
                "confidence": confidence, "reason": f"Evidence from clip {index}."}

    unfamiliar = [clip(i, "UNFAMILIAR") for i in range(22)]
    known = clip(22, "KNOWN", "species_a", 0.99)
    noise = clip(23, "NOISE", confidence=0.8)
    result = _audio_verdict([known, noise, *unfamiliar])
    assert result["category"] == "UNFAMILIAR" and result["confidence"] == 0.2
    assert "22 of 23" in result["reason"]
    assert _audio_verdict([noise])["category"] == "NOISE"
    assert _audio_verdict([known, unfamiliar[0], noise])["species"] == ["species_a"]
    two_species = [known, clip(24, "KNOWN", "species_b")]
    assert _audio_verdict(two_species)["category"] == "AMBIGUOUS"
    assert _audio_verdict([unfamiliar[0], clip(25, "AMBIGUOUS")])["category"] == "AMBIGUOUS"
    assert _audio_verdict([*two_species, clip(26, "KNOWN", "species_c"), unfamiliar[0]])["species"] == []


def test_photo_uses_strongest_animal_box(tmp_path):
    from canopy.common import image_unit_id

    cfg = fitted_fixture(tmp_path)
    primary = read_json(cfg.artifacts / "models" / "thresholds.json")["primary_spaces"]["image"]
    boxes = read_table(cfg, "image_dets")
    source = boxes[boxes.det_category.eq("animal")].iloc[0]
    decisions = read_table(cfg, "decisions")
    decision = decisions[(decisions.space == primary) & (decisions.unit_id == source.unit_id)].iloc[0]
    image_rows, verdict_rows = [], []
    for index, (category, score, verdict, confidence) in enumerate((
        ("animal", 0.2, "KNOWN", 0.99),
        ("animal", 0.7, "UNFAMILIAR", 0.3),
        ("person", 0.9, "NOISE", 0.0),
    )):
        unit_id = image_unit_id(source.obs_id, index)
        image_rows.append(dict(source, unit_id=unit_id, det_idx=index, det_category=category, det_conf=score))
        verdict_rows.append(dict(decision, unit_id=unit_id, category=verdict, confidence=confidence,
                                 species=["species_a"] if verdict == "KNOWN" else []))
    write_table(cfg, "image_dets", image_rows)
    write_table(cfg, "decisions", verdict_rows)
    fuse.run(cfg)
    result = read_table(cfg, "fused").iloc[0]
    assert result.fused_category == "UNFAMILIAR"
    assert abs(result.fused_confidence - 0.3) < 1e-6
    assert "clearest animal box" in result.reason
