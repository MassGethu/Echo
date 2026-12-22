"""Apply the reference dataset's fitted Brain models to one upload."""

from canopy.common import Config, read_json, stage_run, write_table

from .decide import decision_rows
from .fit import model_paths
from .fewshot import apply_learned_classes
from .fusion_rows import single_rows
from .predict import score_space
from .spaces import discover


def reference_predictions(reference: Config, query_config: Config) -> list[dict]:
    """Score an independent query dataset from frozen probes without writing either dataset."""
    reference_spaces = {(space.name, space.unit_type): space for space in discover(reference)}
    predictions = []
    for query in discover(query_config):
        fitted = reference_spaces.get((query.name, query.unit_type))
        if fitted is not None and all(path.is_file() for path in model_paths(reference, fitted.name).values()):
            predictions.extend(score_space(reference, fitted, query, exclude_train_group=False))
    return predictions


def decide_upload(reference: Config, upload: Config) -> None:
    """Write upload predictions, decisions and single-source fusion using fitted reference models."""
    root = reference.artifacts.resolve()
    outputs = [(upload.artifacts / f"{name}.parquet").resolve()
               for name in ("predictions", "decisions", "fused")]
    if any(path.is_relative_to(root) and not path.is_relative_to(root / "adhoc") for path in outputs):
        raise ValueError("Upload outputs must be outside the reference dataset tables")
    thresholds = read_json(reference.artifacts / "models" / "thresholds.json")
    predictions = reference_predictions(reference, upload)
    with stage_run(upload, "decide") as log:
        rows = decision_rows(upload, predictions, thresholds, warn=log.warn)
        apply_learned_classes(reference, upload, rows, thresholds)
        write_table(upload, "predictions", predictions)
        write_table(upload, "decisions", rows)
        write_table(upload, "fused", single_rows(upload, rows, thresholds.get("primary_spaces", {})))
        log.n_in, log.n_out = len(predictions), len(rows)
