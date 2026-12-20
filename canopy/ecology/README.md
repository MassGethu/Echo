# Ecology context evidence (DAT-04)

`stage.py` reads observations and splits, fits **train/known only**, and writes
`artifacts/<dataset_id>/eco_scores.parquet` plus `logs/ecology.json`. It scores
metadata for all readable observations; query labels are discarded. Missing
coordinates/date, locations outside the reference grid, or unsupported species
produce no rows. The module never reads or changes decision categories.

Run from the repository root in the independent `.venv-core`:

```sh
python -m canopy.ecology.counts
python -m canopy.ecology.counts --own-only --observations artifacts/<dataset_id>/observations.parquet
python -m canopy.ecology.stage --config configs/<dataset>.yaml
python -m canopy.common <dataset_id>
python -m pytest --ignore tests/vision
```

The dataset config uses `canopy.common.load_config`; standard `--force` and
`--limit N` apply. Optional `--settings <yaml>` selects a Data-owned sidecar,
defaulting to `configs/reference/ecology.yaml`; no shared config/schema change.
It controls grid edges, regional/hour shrinkage, clock-group minimum, numeric
probability floor, count/ledger paths, provenance keys and bounded API caching.

Counts cover all GBIF PRESENT-query records of each selected class in the same
month and half-open cell, not just the 60 selected species or photographs.
`counts.py` reads the 60-species Git object from `origin/data/nilgiris` read-only;
manifest pins its resolved commit and each response SHA-1. API responses are
cached with retries under 64 MiB; per-request cap is 4 MiB. Only small aggregate
reference tables are committed. Raw responses and own-ID ledgers stay ignored.

Before fitting, every own GBIF ID in `env_json` is removed once from class and
species counts. The private ledger verifies membership through the same backend
filters: raw status strings can differ from query vocabulary. Missing/unverified
IDs or inconsistent snapshots disable public counts and log a train-only fallback.
Use the own-ledger command above after ingest, before scoring a GBIF dataset.
For a one-worker resume, copy the settings to a local sidecar with `workers: 1`
and pass it with `--settings data/ecology/own_single_worker.yaml`. HTTP 429 stops
network work immediately without retries or queued follow-up requests; other
transient errors retain the three-attempt limit. Successful cached responses
remain usable. Prior checkpoint IDs are verified first against that cache, and
completed verifications survive an interruption regardless of completion order.
The ledger checkpoints every 25 completed IDs and on a handled interruption.
Rerunning verifies from the same bounded response cache; it never trusts a stale
ledger as a substitute for cached API evidence. A partial ledger fails closed.

One group/species/month/cell contributes once to train counts. For species s:
`share = (cell_species + alpha * regional_species/regional_class) / (cell_class + alpha)`.
Counts here combine decontaminated fixed public references and train groups.
Shares are normalized across known candidates for `log_prior`; plausibility is
relative to the largest share. `n_support` is unique usable training groups of
the candidate's class, including regional smoothing support, not public records.
Hour adjustment uses train clocks only, with enough groups in that month/cell;
date-only `timestamp_raw` never creates a midnight clock. Hour bins use UTC.
Smoothing values are conservative configured choices, not test-tuned parameters.

Acceptance fixtures: `python -m tests.ecology.make_fixture`, then run the stage
with `--config data/ecology/acceptance/config.yaml --settings data/ecology/acceptance/settings.yaml`.
These are explicit synthetic functional checks, not biodiversity results.

Limits: counts are opportunistic records, not abundance or calibrated occurrence
probabilities. The default grid covers the configured Western Ghats region;
refresh references for another region. Ecology cannot veto categories: downstream
fusion owns the contract's bounded `eco_lambda`. Model inference and ecological calibration are not validated by these counts. [GBIF API](https://techdocs.gbif.org/en/openapi/).

Previous Nilgiris real-data check (before PR 12 curation): 4,563 input observations produced 132,560 eco rows;
contract check passed. GBIF rate limiting (HTTP 429) blocked the full own-ID
ledger after single-worker and paused retries: 2,040 / 3,228 IDs verified,
1,188 still missing. **This run used train-only counts** with one provenance
warning. No own-record subtraction was applied because public counts were
disabled entirely. Cache and partial ledger remain local for a later resume;
this is not acceptance of the public-count path on the full Nilgiris data.

Latest Nilgiris check after merging finished DAT-02: all **3,208 / 3,208** current
photo provenance IDs verified with one worker; no HTTP 429 recurred. All 3,208
counted own records were removed before fitting. This run used **decontaminated
public counts plus train groups**, not the train-only fallback. Rebuilding from
4,543 observations wrote 131,760 eco rows in 4.342 s. The single logged warning
reports the successful own-record removal/verification; contract check passed.
Cache, full private ledger and scores remain ignored. Reference counts are still
opportunistic context evidence, not calibrated biodiversity probabilities.
