"""Publish single-source and ecological fusion rows."""

import json
import math

from canopy.common import Config, load_config, read_json, read_table, stage_parser, stage_run, table_path, write_table

from .ecology import load_ecology
from .fusion_rows import single_rows


def run(config: Config) -> None:
    """Write one fused row per observation, with optional bounded ecological adjustment."""
    with stage_run(config, "fuse") as log:
        decisions = read_table(config, "decisions").to_dict("records") if table_path(config, "decisions").is_file() else []
        path = config.artifacts / "models" / "thresholds.json"
        primary_spaces = read_json(path).get("primary_spaces", {}) if path.is_file() else {}
        rows = single_rows(config, decisions, primary_spaces)
        ecology = load_ecology(config)
        scale = float(config["fusion"]["eco_lambda"])
        if not math.isfinite(scale) or scale < 0:
            raise ValueError("fusion.eco_lambda must be finite and nonnegative")
        for row in rows:
            species = row["fused_species"]
            evidence = ecology.get((row["fusion_group_id"], species[0].casefold())) if species else None
            if evidence is None:
                continue
            before = row["fused_confidence"]
            # Adjust the odds by a bounded log prior. It cannot veto a verdict.
            adjustment = scale * max(-1.0, evidence.relative_log_prior)
            factor = math.exp(adjustment)
            denominator = 1 - before + before * factor
            row["fused_confidence"] = before * factor / denominator if denominator else before
            row["branch"] = "ecological"
            row["weights_json"] = json.dumps({
                **json.loads(row["weights_json"]), "ecology": scale, "ecology_log_adjustment": adjustment,
            })
            if adjustment < 0:
                row["reason"] += " The recorded habitat context gives weaker support for this species."
            else:
                row["reason"] += " The recorded habitat context supports this species."
        write_table(config, "fused", rows)
        log.n_in, log.n_out = len(decisions), len(rows)


def main() -> None:
    """Run the fusion stage with the shared configuration."""
    args = stage_parser(__doc__).parse_args()
    run(load_config(args.config))


if __name__ == "__main__":
    main()
