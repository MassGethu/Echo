# Ghost Population pages

Run from the repository root with the core dependencies installed.

```sh
python -m tests.fixtures.ghost.make_artifacts
python app/manage.py runserver
```

`CANOPY_GHOST_DATASET` defaults to `ghost_v1`. When the configured dataset has no stage artifacts used by the pages, they try `ghost_sample`. A partial real dataset keeps its own data and shows which stage outputs are missing.

| Page | What it reads |
| --- | --- |
| `/ghost/` | `ghost_region_trends` for regional rates and uncertainty, optional `ghost_replay.json` for unchanged-survey rates and W3 gaps, `ghost_trends` for headline counts, `ghost_sites` and `ghost_surveys` for the W2 change strip |
| `/ghost/species/` | `ghost_species`, `ghost_sites`, and `ghost_trends` for the grid and sites in the selected cell |
| `/ghost/sites/<site_id>/` | `ghost_sites`, `ghost_surveys`, `ghost_detections`, and `ghost_trends` for that site's evidence |
| `/ghost/plan/` | `field_plan.json` and `ghost_priority` for the budget, regions, baseline comparison and sortable priorities |
| `/ghost/quality/` | `cleaning_report.json` for cleaning actions, `ghost_eval.json` for held-out CAL metrics and regional interval coverage, optional `survey_design.json` for recommendations, power estimates and simulation checks |

Table names above are Parquet files. The pages only read artifacts and never load the truth table. SVG charts render on the server. Styles and fonts are bundled with the app. Sample results are made up, and BLIND results from the real pipeline are estimates.
