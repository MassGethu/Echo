"""The E13 starter isolates refits while pointing to frozen embeddings."""

from canopy.evaluation.rotations import plan_rotations
from tests.fixtures.make_artifacts import make_config


def test_rotation_plan_preserves_reference_and_reuses_encoder_path(tmp_path):
    reference = make_config(tmp_path, tmp_path / "artifacts")
    reference.data["split"]["holdout_test_species"] = ["reference_species"]
    rotations = plan_rotations(reference)
    assert plan_rotations(reference) == rotations
    assert len({item.config["seed"] for item in rotations}) == 5
    assert len({item.config.artifacts for item in rotations}) == 5
    assert all(item.embedding_source == reference.artifacts / "embeddings" for item in rotations)
    assert all(item.config["split"]["holdout_test_species"] == "auto" and not item.config.path.exists()
               for item in rotations)
    assert reference["split"]["holdout_test_species"] == ["reference_species"]
