# Brain worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## BRN-01, 19 Dec 2026 22:32 IST

TASK: BRN-01 / grouped split with held-out species
BRANCH: brain/split
STATUS: done
WHAT CHANGED: `canopy/split/splitter.py` implements deterministic group-first splitting, duplicate grouping, held-out selection and leakage assertions; `canopy/split/stage.py` writes Contract §7.3 artifacts and a stage log; `tests/fixtures/brain/observations.parquet` is a seeded full Contract §7.1 fixture; `tests/split/test_splitter.py` covers the required leakage cases; `configs/splits/brain_fixture_v1_splits.csv` is the generated committed fixture assignment.
HOW TO RUN: `.venv-core/bin/python -m canopy.split.stage --config tests/fixtures/brain/split_config.yaml --force`
OUTPUTS: `artifacts/brain_fixture_v1/splits.parquet` (18 rows), `artifacts/brain_fixture_v1/splits_summary.json`, `artifacts/brain_fixture_v1/logs/split.json`, `configs/splits/brain_fixture_v1_splits.csv` (18 rows).
CHOICES: Entire groups containing held-out species are quarantined from train, including any companion row, because preventing group leakage takes precedence over retaining every known item. Held-out labels are selected from eligible mid-frequency species; rejected random file-level assignment because it leaks recorder/camera sessions.
RESULTS: Seeded fixture run: n=18 observations, 17 groups, 0 groups crossing splits; disjoint holdout validation species `Panthera tigris`, `Elephas maximus`; disjoint holdout test species `Buceros bicornis`, `Aquila fasciata`.
TESTS: `.venv-core/bin/python -m pytest tests/split -q` — PASS (5 passed). `.venv-core/bin/python -m pytest tests/test_contract.py -q` — NOT RUN: the Integrator-owned file does not exist on main yet.
NOT TESTED: integration with the future ingest/profile artifacts and the Integrator contract test.
REVIEW FIRST: `canopy/split/splitter.py:build_splits` and its held-out group quarantine.
DOCS UPDATED: `canopy/split/README.md`; public split APIs and stage entry point have docstrings.
CONTRACT: compliant with §7.3 output schema; fixture contains every §7.1 column.
DEPENDENCIES ADDED: none tracked; local gitignored `.venv-core` contains pandas, pyarrow, numpy, scikit-learn, pyyaml and pytest for BRN-01.
KNOWN ISSUES / RISKS: shared holdout fallback is explicitly labelled `shared_species_weaker`; it should not be presented as equivalent to disjoint holdout evaluation. The live config does not yet exist because Integrator ingestion is pending.
TIME SPENT: 34 minutes

## BRN-01b, 19 Dec 2026 23:51 IST

TASK: BRN-01b / split fixes
BRANCH: brain/split
STATUS: done
WHAT CHANGED: `canopy/split/splitter.py` now consumes validated v1.3 shared config, honors `labels.ignore_labels`, avoids conflicting auto holdouts, stratifies known labels by group, fills both shared-holdout sets, and warns/keeps rare species in train; `canopy/split/stage.py` now uses shared config, I/O, validation and stage logging; `tests/split/test_brn01b_regressions.py` adds one regression test per returned issue; fixture IDs and SHA-1 values are Contract-valid; split README documents v1.3 settings.
HOW TO RUN: `.venv-core/bin/python -m canopy.split.stage --config configs/proxy_audio.yaml --force`
OUTPUTS: Fixture stage: `artifacts/brain_fixture_v1/splits.parquet` (18 rows), `splits_summary.json`, `logs/split.json`, and `configs/splits/brain_fixture_v1_splits.csv` (18 rows).
CHOICES: For automatic holdouts, search deterministic candidate sets and reject any pair sharing a group; rejected raising on mixed sessions because recorder/camera groups commonly contain multiple species. In shared mode, divide complete groups between holdout validation and test; rejected putting all groups in validation because it leaves final evaluation empty.
RESULTS: Fixture stage: n=18 observations, n=18 split rows, n=17 groups, 0 stage warnings. Final split suite: 11 passed. Final contract suite: 29 passed.
TESTS: Pre-fix `.venv-core/bin/python -m pytest tests/split/test_brn01b_regressions.py -q` — FAIL (6 failed, `Config` lacked legacy `val_fraction`). After fix `.venv-core/bin/python -m pytest tests/split -q` — PASS (11 passed in 0.65s). `.venv-core/bin/python -m pytest tests/test_contract.py -q` — PASS (29 passed in 2.09s). Shared config load for `configs/proxy_audio.yaml` — PASS (`proxy_audio_v1`, 10 ignored labels, holdout set size 2). `python -m canopy.common proxy_audio_v1` — `no artifacts at artifacts/proxy_audio_v1`; split stage — FAIL as expected: `FileNotFoundError: artifacts/proxy_audio_v1/observations.parquet` because ingestion has not produced its required input.
NOT TESTED: Real proxy-audio split; blocked only on Integrator ingest artifact availability.
REVIEW FIRST: `canopy/split/splitter.py:build_splits` and `_auto_holdouts`.
DOCS UPDATED: `canopy/split/README.md`; split stage and config adapter docstrings.
CONTRACT: compliant with v1.3 §4 and §7.3; contract suite passes.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: An explicit holdout configuration whose species share a group falls back to automatic non-conflicting selection and warns; a future config validator could reject that ambiguity earlier.
TIME SPENT: 47 minutes
