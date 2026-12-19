# Canopy grouped split

Creates the Contract §7.3 split table from the Integrator's `observations.parquet`.
It assigns whole groups, quarantines every group containing a held-out species,
and makes exact duplicates inherit the canonical observation's group.

Run:

```bash
.venv-core/bin/python -m canopy.split.stage --config configs/proxy_audio.yaml --force
```

The stage reads the shared `canopy.common.load_config` schema: `labels.ignore_labels`,
`split.group_priority`, `holdout_val_species`, `holdout_test_species`,
`holdout_min_units`, `holdout_species_per_set`, and `fractions`. Group-key aliases
are `site_date` and `source_file` (the observation's relative source path).

Outputs: `artifacts/<dataset_id>/splits.parquet`, `splits_summary.json`, split
stage log, and committed `configs/splits/<dataset_id>_splits.csv`.  The stage
reads `artifacts/<dataset_id>/observations.parquet` produced by ingest, does not
read embeddings, and deliberately rejects `--limit`, because partial input can
split a group incorrectly.

Known limit: when no non-conflicting disjoint holdout sets exist, it records
`shared_species_weaker` and splits the shared species' groups between validation
and test. This is a disclosed fallback, not equivalent to disjoint holdouts.
