# canopy/ghost — The Ghost Population (Fog challenge)

Separate pipeline for the Fog challenge. Contract: `canopy-docs/CONTRACT.md` §10.

```
python -m tests.fixtures.ghost.make_raw                      # synthetic raw data with known truth
python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --available
python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml          # real data in data/raw/ghost/
python -m tests.fixtures.ghost.make_artifacts                # artifacts/ghost_sample/ for building pages
python -m canopy.common ghost_v1                             # contract check
```

| Stage | Folder | Owner | Writes |
|---|---|---|---|
| clean | `clean/` | Data | ghost_sites, ghost_species, ghost_surveys, ghost_detections, ghost_habitat, ghost_truth, cleaning_report.json |
| occupancy | `occupancy/` | Brain | ghost_occupancy, ghost_trends, ghost_region_trends |
| plan | `plan/` | Aryan | ghost_priority, field_plan.json |
| evaluate | `evaluate/` | Aryan | ghost_eval.json |

Shared code here: `config.py` (`load_ghost_config`), `data.py` (`load_data`, `GhostData`), `run.py` (runner). Each stage is a package with `run(cfg) -> None` and its own README listing its config keys.
