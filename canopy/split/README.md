# Canopy grouped split

Creates the Contract §7.3 split table from the Integrator's `observations.parquet`.
It assigns whole groups, quarantines every group containing a held-out species,
and makes exact duplicates inherit the canonical observation's group.

Run:

```bash
.venv-core/bin/python -m canopy.split.stage --config configs/smoke.yaml --force
```

Config keys: top-level `dataset_id`, `seed`, optional `observations_path` and
`artifact_dir`; `split.group_priority`, `holdout_min_units`,
`holdout_species_per_split`, `val_fraction`, `test_fraction`, `ignore_labels`.

Outputs: `artifacts/<dataset_id>/splits.parquet`, `splits_summary.json`, split
stage log, and committed `configs/splits/<dataset_id>_splits.csv`.  The stage
does not read embeddings and deliberately rejects `--limit`, because partial
input can split a group incorrectly.

Known limit: when there are too few eligible species for disjoint validation and
test holdouts, it records `shared_species_weaker`; this is suitable only as a
clearly disclosed fallback.
