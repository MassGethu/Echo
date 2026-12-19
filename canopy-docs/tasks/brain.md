# Brain tasks

Owns: `canopy/split`, `canopy/brain`, `canopy/evaluation`, `tests/split/`, `tests/brain/`, `tests/evaluation/`.

## Starting prompt
```
You are the Brain agent for Canopy. Read AGENTS.md, CONTEXT.md, CONTRACT.md, EVALUATION.md, STATUS.md, your module's rows in REFERENCES.md, and tasks/brain.md.
Do BRN-01 only, on branch brain/split, and finish by 19:45 IST. No real data exists yet, so generate a small seeded observations fixture that matches CONTRACT.md section 7.1 and build against it.
Edit only what the Brain role owns. Leakage is the main risk: a group must never cross splits, and held-out species must never reach train.
Run the acceptance commands, commit in small steps under my git identity with no AI co-author trailers, and document the work as AGENTS.md section 7 requires: append the report to canopy-docs/worklogs/brain.md and update the module README. Undocumented work will not be reviewed. Then wait for me to say "BRN-02".
```

## BRN-01 Grouped split with held-out species (75 min, due 19:45)
- READ: EVALUATION §1–§3, CONTRACT §7.3.
- OUTPUTS: `splits.parquet`, `configs/splits/<dataset_id>_splits.csv`, `splits_summary.json`.
- Use `.venv-core` (`uv venv --python 3.11 .venv-core`). Until `requirements-core.txt` lands, install pandas, pyarrow, numpy, scikit-learn, pyyaml and pytest.
- Split runs before embedding, so count observations for `holdout_min_units`.
- ACCEPTANCE: tests prove no group crosses splits, no held-out species is in `train`, duplicates share a group, the same seed gives the same split, and too few species triggers `shared_species_weaker`.

## BRN-02 Probes, calibration and predict (105 min, due 21:30)
- READ: CONTEXT §7 gate 3, CONTRACT §7.6–§7.7.
- INPUTS: embeddings and unit tables; use synthetic clusters as a fixture until AUD-02 and VIS-02 merge.
- OUTPUTS: `canopy/brain/fit.py`, probe, temperature, prototypes, kNN index, `predictions.parquet`.
- Audio owns `noise_clf` and the SSL head (D-013).
- Reference: perch-hoplite agile modeling notebook for probes and nearest-reference retrieval. Keep our parquet and npy storage.
- ACCEPTANCE: fits on `train` known species only; temperature from `val`; works for any space name; contract test passes.

## BRN-03 Thresholds, gates and fuse stub (75 min, due 22:45)
- READ: CONTEXT §7, EVALUATION §4, CONTRACT §7.8–§7.9.
- OUTPUTS: `thresholds.json`, `decisions.parquet`, `fused.parquet`.
- For now `fuse` writes `branch = single`. Then add the ecological branch by reading `eco_scores.parquet` (CONTRACT §7.12); treat a missing file or row as `no_data`.
- ACCEPTANCE: one test per category outcome; every decision has a full gate trace and reason; thresholds come only from `val` and `holdout_val`.

## BRN-04 Clusters, cases and priority (60 min, due 23:45)
- READ: CONTEXT §7 (promotion, artefact check, priority), CONTRACT §7.10.
- OUTPUTS: `clusters.parquet`, `cases.json`.
- ACCEPTANCE: a recurring multi-source cluster becomes `pattern`; a single-source one is flagged; zero unfamiliar units gives valid empty outputs.

## BRN-05 Evaluation, first pass (45 min, due 00:30)
- READ: EVALUATION §3, §5–§7.
- MSP baseline: use the OpenOOD formula with a source and licence comment; do not install the framework (D-017).
- OUTPUTS: `eval.json` with E1, E2, E3 and E7, each with baseline and n. Add E9 if time allows; the rest come after the Fog.
- ACCEPTANCE: only this module reads `test` and `holdout_test`; no value is typed by hand.
