# Canopy grouped split

Creates the Contract §7.3 split table from the Integrator's `observations.parquet`.
It keeps active rows from each group together and makes exact duplicates inherit
the canonical observation's group. In a held-out group, companion rows retain
their role and receive the `excluded` split. The summary records newly excluded
companions as `n_excluded_holdout_companions`.

Run:

```bash
.venv-core/bin/python -m canopy.split.stage --config configs/proxy_audio.yaml --force
```

The stage reads the shared `canopy.common.load_config` schema: `labels.ignore_labels`,
`split.group_priority`, `holdout_val_species`, `holdout_test_species`,
`holdout_min_units`, `holdout_species_per_set`, and `fractions`. Group-key aliases
are `site_date` and `source_file` (the observation's relative source path).

Outputs: `artifacts/<dataset_id>/splits.parquet`, `splits_summary.json`, split
stage log, and `configs/splits/<dataset_id>_splits.csv`. The stage reads the full
`artifacts/<dataset_id>/observations.parquet` produced by ingest. It accepts
`--limit` for CLI compatibility and leaves limiting to upstream ingest.

Configured fractions target group counts per known label and per noise modality.
Rare known labels reserve their available groups for training. Shared groups can
limit how closely individual labels or modalities meet their quotas.

Known limit: when no non-conflicting disjoint holdout sets exist, it records
`shared_species_weaker` and splits the shared species' groups between validation
and test.
