# Integrator tasks

Owns: `canopy/common`, `canopy/ingest`, `canopy/pipeline`, `app`, `tests/test_contract.py`.

Done by the manager (Claude Code), who also plans, reviews and merges (D-018). Aadarsh makes the final calls and pushes.

## INT-01 Common package and contract test (45 min, due 19:00)
- READ: CONTRACT §1, §4–§7, §9.
- OUTPUTS: `canopy/common/` with config loading (defaults, unknown keys raise an error), schemas, id helpers, parquet/embedding io, stage logging and paths; `tests/test_contract.py`; `requirements-core.txt`.
- `canopy.common` may import only numpy, pandas, pyarrow, pyyaml and the standard library, because all three venvs use it.
- ACCEPTANCE: `pytest tests/test_contract.py` passes on a generated valid fixture and fails on a wrong column, enum or id; an unknown config key raises.
- OUT OF SCOPE: ingestion, pipeline, app.

## INT-02 Ingest and profile (90 min, due 20:30)
- READ: DATA §3–§4, CONTRACT §7.1–§7.2.
- OUTPUTS: `observations.parquet`, `profile.json`, `profile.md`.
- ACCEPTANCE: one unreadable file, one duplicate, one row with missing metadata and one label conflict are each recorded without a crash. Nulls stay null. Runs on ESC-50 through config only.
- FALLBACK: CSV tables and exact `file_key` joins first, then XLSX, JSON and `site_time` linkage.

## INT-03 Orchestrator and smoke run (90 min, due 22:15)
- READ: CONTRACT §2–§3, DATA §2.4.
- INPUTS: `configs/smoke.yaml` and the smoke set from Data.
- OUTPUTS: `canopy/pipeline/run.py`.
- Run stages as subprocesses, each in its own venv. The `fit` stage calls `canopy.audio.fit`, then `canopy.brain.fit` (D-013).
- ACCEPTANCE: the smoke command runs every stage that is merged, names any that are missing, and skips finished stages on a second run.

## INT-04 Dashboard and upload (105 min, due 00:15)
- READ: CONTEXT §9–§10, CONTRACT §8.
- OUTPUTS: `app/main.py` with 4 views, `canopy/pipeline/infer.py`.
- Order: Observation Inspector with upload, then Discovery Map, Overview, Evaluation Lab.
- ACCEPTANCE: loads cached smoke artifacts in under 5 s; uploading one file gives a verdict with its gate trace.
- FALLBACK: a plain table and evidence card per view. Polish after the Fog.
