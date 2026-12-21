# Ghost cleaning

Conservative ingestion of synthetic organiser tables, independent of the media pipeline.
`run(cfg) -> None` reads only `sites.csv`, `species.csv`, `surveys.csv`,
`detector_outputs.csv`, `habitat_by_wave.csv`, and `reference_occupancy.csv`
from `cfg.root`. It writes six contract tables, `cleaning_report.json` and
`logs/clean.json` under `cfg.artifacts`. Extra files, including fixture truth,
are ignored. Uses shared table/JSON writers and `stage_run`; no new dependencies.

Run in `.venv-core`:

```sh
python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages clean
python -m canopy.ghost.clean.findings
python -m tests.fixtures.ghost.make_raw
python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --stages clean
pytest -q tests/test_contract.py tests/ghost/test_clean_stage.py
```

Config keys used: `root` (loaded from `raw_dir`), `dataset_id`, `waves`;
findings also uses `early_waves` and `late_waves`. `clean` has no custom keys.
Findings defaults to real `ghost_v1`; `--config` selects another dataset.
Do not publish fixture-derived findings as organiser results.

Rules: trim and canonicalize IDs, zero-pad site/species/visit numbers, uppercase
wave/firmware/region and lowercase modality/time. Parse boolean words and
percentage scores. Blank/NA/N/A/NULL/NaN remain null. Nonfinite, malformed,
negative minutes/counts, fractional integers and indexes/scores outside [0,1]
become null; active above scheduled becomes null. Effort is active/scheduled
only when both are known and scheduled is positive. Zero active stays zero.
No interpolation, clipping, imputation or fabrication. Derive CAL membership
only from the contracted reference file; BLIND truth is never read.

Exact duplicates are dropped before parsing; canonical identical key collisions
retain one row, while conflicting keys quarantine all rows. Invalid required
cells and unknown site/species references are dropped because the contract
forbids nulls there. Detector rows for absent surveys are dropped; surveys
without detectors are retained and flagged. Detector site/wave columns come
from the survey join; contradictions with the encoded survey ID are flagged
in both tables without overriding either source. Reports count changes per
issue (counts overlap), on exact-deduplicated rows; raw input row totals and
hashes are included. Flagged duplicate survivors are not extra dropped rows.
The report timestamp is the newest source-file modification time, so unchanged
inputs yield identical tables and reports; timing logs intentionally vary.

Flag codes (semicolon separated, sorted):

- `normalized_<column>`: case/spacing or ID padding changed. Columns:
  site_id, species_id, survey_id, wave, region, firmware, modality, time_of_day;
  other trimmed textual fields can also carry this code in the report.
- `missing_<column>`: missing raw cell; `missing_effort_fraction`: ratio unavailable.
- `invalid_<column>`: malformed ID/category/numeric, nonfinite or out-of-range cell.
- `boolean_reported_detection`, `boolean_occupied`: boolean words parsed.
- `percentage_model_score`: score divided by 100.
- `exact_duplicate`, `canonical_duplicate`: survivor of identical duplicate rows.
- `active_above_scheduled`: active minutes nulled.
- `survey_id_mismatch`: encoded site or wave contradicts survey columns.
- `no_detector_rows`: retained survey without any detector rows.

Report-only drop codes: `invalid_required_row`, `unknown_reference`,
`conflicting_duplicate`, `orphan_survey`; duplicates also have drop counts.
Templates above apply to raw column names, not output renames (`reported_detection`
becomes `detected`). Sites/species/truth have no quality_flags column in §10.3;
their changes are report-only. Dropped rows cannot carry artifact flags.
Limits: unreadable/missing files and missing required columns are structural
failures, not bad-row cases. No claim of causal firmware effects or confirmed
BLIND trends; FINDINGS reports descriptive CAL rates with explicit denominators.
