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
