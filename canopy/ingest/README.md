# canopy.ingest

Turns raw files and metadata tables into `observations.parquet` (CONTRACT §7.1) and a data profile (§7.2). Runs in `.venv-core`.

```bash
python -m canopy.ingest.stage   --config configs/<name>.yaml [--force] [--limit N]
python -m canopy.ingest.profile --config configs/<name>.yaml
```
Read `artifacts/<dataset_id>/profile.md` after every new dataset. Its first section lists what needs a decision.

## What to know
- **Files:** found by glob (case does not matter), hidden files skipped. The bytes decide the modality, not the extension. Every file is fully decoded; failures get `readable = false` and `read_error`.
- **Joining:** `file_key` matches a relative path, then a file name, then a name without extension. A name that exists in several folders is not joined. `id_key` is an event id: it spreads event-level tables over files and links audio to images. Rows without a file stay as `table` observations.
- **Several rows for one file:** the first value of each field wins. Different labels set `label_conflict`.
- **Labels:** synonyms, then taxonomy, then the spelling in the config, then the most common spelling. A table label beats a folder or file name. A mapped `label` column is used whatever `label_from` says. "unknown" counts as no label.
- **Times:** ambiguous dates such as `05/06/2026` are read day first with a warning; set `timestamp_format` to be sure. Incomplete dates, clock-change hours and years before 1990 stay empty. `timestamp_raw` always keeps the original.
- **Linkage:** each image joins the nearest recording at the same site (or within 50 m) inside `linkage.time_window_s`. Dates without a time never link. A person must check the sample groups in the profile.

## Config keys
`root`, `files`, `tables`, `taxonomy`, `labels`, `linkage`, and `split.holdout_*_species` (spelling only).

## Limits
- One label per file; labels for parts of a recording need a contract change (DAT-03).
- Date and time in separate columns must be combined before ingest. EXIF dates are not read.
- COCO JSON must be converted to CSV first. A missing column or table stops the stage with an explanation.
- `--limit` output is never treated as up to date.
