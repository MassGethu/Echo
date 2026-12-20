# Brain tasks (Vani)

Owns: `canopy/split`, `canopy/brain`, `canopy/evaluation`, `tests/split/`, `tests/brain/`, `tests/evaluation/`.

Review of BRN-01: **returned with fixes, not merged.** The structure, determinism and leakage tests are good and stay. The fixture passed because it used its own config keys; with the real project config it fails as below.

The pipeline is on `main`. Use the module names in CONTRACT §3 (`canopy/brain/fit.py`, `predict.py`, `decide.py`, `fuse.py`, `cluster.py`, `canopy/evaluation/stage.py`) and each stage is picked up automatically. `split` must accept `--limit` and may ignore it.

## BRN-01b Split fixes (Phase A, do this first, on `brain/split`)
- READ: EVALUATION §2 (updated), CONTRACT §4 `split` and §7.3.
- Merge `origin/main` first. `canopy/__init__.py` will conflict: keep the version from `main`.
1. **Ignored labels are not ignored.** The code reads `split.ignore_labels`; the config has `labels.ignore_labels`. On ESC-50-shaped data, 360 human-sound clips became "known" and `crying_baby` was chosen as a held-out species.
2. **Wrong config keys.** Use `canopy.common.load_config`, with `site_date`, `source_file`, `fractions`, `holdout_val_species`, `holdout_test_species` and the new `holdout_species_per_set`. Today these are silently skipped.
3. **Crash on mixed sessions.** A session containing species from both held-out sets raises `ValueError`. Choose another pair instead. Other rows in a held-out group become `excluded`, because the contract check allows only held-out species in held-out splits. Camera locations and field recorders always hold several species.
4. **No stratification.** Known species must be spread over train, val and test by label. In the same test, one species had no validation clips.
5. **Shared mode leaves `holdout_test` empty.** Divide its groups between both sets.
6. Species with fewer than 3 groups go to `train` and are listed in the warnings.
- ACCEPTANCE: one new test per item, each seen failing before the fix; runs with `configs/proxy_audio.yaml`; contract check passes.

## BRN-01c Last split fixes (Phase A, do this first, on `brain/split`)
Review of BRN-01b at `b43db8a`. It reached `main` through PR 3 before these fixes, so they are now urgent. Fixed and confirmed: ignored labels, shared config loader, choosing a pair that does not share groups, both held-out sets filled in shared mode, rare species. It runs on the real smoke set and passes the contract check there, but that set has no mixed groups. Four items are left:
1. **Other rows in a held-out group are not `excluded`** (D-027, EVALUATION §2 step 6). With one extra species present in every group, 24 known rows landed in `holdout_val` and `holdout_test`. The contract check rejects this. Report the number of rows lost in the summary.
2. **`split.fractions` is ignored for known species.** Each species gets one `val` and one `test` group whatever its size. With 20 groups per species the result was 90/5/5, not 60/20/20.
3. **Noise is split across both modalities together.** On the smoke set, audio noise has no `test` clip. Divide noise within each modality.
4. `--limit` on the split stage exits with an error. Accept it and ignore it.
- ACCEPTANCE: one new test per item, each seen failing first; the mixed-group test also runs the contract check; after merging `origin/main`, `python -m scripts.data.make_smoke` then `python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile,split` finishes.

Review of BRN-01c (20 Dec 01:15): **merged.** All four fixed, with a test each. Start BRN-02.

## BRN-02 Probes, calibration and predict (Phase A)
- READ: CONTEXT §7 gate 3, CONTRACT §7.6–§7.7.
- INPUTS: embeddings and unit tables. Aryan's ESC-50 artifacts are real and ready; ask for the zip.
- OUTPUTS: `canopy/brain/fit.py`, probe, temperature, prototypes, kNN index, `predictions.parquet` for all units in all splits.
- Give each recording equal weight, so one long file does not dominate. Exclude a unit's own group when measuring distances within `train`.
- ACCEPTANCE: fits on `train` known species only; temperature from `val`; reports calibration error before and after on `val`; works for any space name.

Review of BRN-02 (PR 9): **merged.** Train-only fitting, group exclusion and distances checked; not yet run on real embeddings. One follow-up, do it before BRN-03 uses the probabilities:
- When `val` is classified perfectly, the fitted temperature collapses (0.03 on the fixture) and every known probability becomes 1.0. Held-out species then also score a median of 0.96 to 1.00. Set a lower bound on the temperature, warn when it is reached, and test it with perfectly separable `val` data. Choose the bound without looking at `holdout_test`.

Review of PR 10 (`brain/calibration`): **returned, not merged.** The warning, the recorded fields, the cache refresh and the test are right and stay. Only the bound is wrong:
- 0.5 is above the temperature real data needs. On 2,239 Nilgiris photos (whole images, grouped by observer and day, 5 random splits) the best temperature averaged 0.23 to 0.32. With the 0.5 floor, calibration error on unseen groups rose from 0.03 to 0.22 (BioCLIP 2, 40 species) and from 0.05 to 0.16 (DINOv2, 40 species).
- Set `MIN_TEMPERATURE = 0.1`. It never bound on those photos and still stops the 0.03 collapse. Update the README, worklog and the test's literal 0.5.

Second review of PR 10: **merged.** Checked against a grid search on 200 random problems. On the smoke set with real Perch embeddings the temperature went from 0.0067 to the 0.1 floor, with the warning. Read that run as a check of the code only; it has 3 `val` clips.

## BRN-03 Gates, thresholds and fuse stub (Phase B)
- READ: CONTEXT §7, EVALUATION §4, CONTRACT §7.8–§7.9.
- OUTPUTS: `thresholds.json`, `decisions.parquet`, `fused.parquet` with `branch = single`, then the ecological branch from `eco_scores.parquet`.
- ACCEPTANCE: one test per category; every decision has a full gate trace and reason; thresholds come only from `val` and `holdout_val`; a missing ecology file gives `no_data`.
- Cases the docs left open:
  - A photo unit that is `empty`, `person` or `vehicle` needs no embedding: it is **NOISE** at gate 2, in space `bioclip`.
  - An `animal` unit or an audio window without an embedding gets no row. Count these in a warning. Until VIS-03 this is every animal photo.
  - `noise_prob` can be null, when no noise gate was fitted. Mark gate 2 as not measured in the trace and go on; never treat null as 0.
  - There is no degraded `val` data yet. Fit without it, and store in `thresholds.json` which parts were used, their counts, and whether the 20 % limit on held-out false acceptance was met.
  - If `holdout_val` or `val` is too small to fit, stop with a clear message. Do not invent a threshold.
- ALSO: `canopy/brain/infer.py` with `decide_upload(reference, upload)`, exactly as in CONTRACT §8. The upload page calls it, so this is what turns an upload into a verdict (gate: Sun 23:00). Share the scoring code with `predict.py` and `decide.py`; do not write it twice. Test it with an upload whose vectors are copied from one known and one held-out unit, and check that nothing in `reference` changed.

Review of BRN-03 (PR 11): first **returned**, then **merged.**
- Returned because a photo was KNOWN if either image space said so. On 1,549 real Nilgiris photos (no reserved test groups or species, 12 random splits) that accepted 25 % of held-out species as known; the primary space alone accepts 18 %, under the 20 % cap. Single splits still exceed it. This is a check on `val`-type data, not a result.
- A null `noise_prob` no longer blocks a verdict, and UNFAMILIAR has a support score. It is small by design; never compare it with the KNOWN probability.

## BRN-04 Clusters, cases and priority (Phase B)
- READ: CONTEXT §7, CONTRACT §7.10.
- ACCEPTANCE: a recurring multi-source cluster becomes `pattern`; a single-source one is flagged; overlapping windows of one recording count as one recurrence; zero unfamiliar units gives valid empty outputs.

## BRN-05 Evaluation, first pass (Phase B)
- READ: EVALUATION §3, §5–§7.
- OUTPUTS: `eval.json` with E1, E2, E3, E7 and E9, each with baseline, n, group count and a group-bootstrap interval.
- ACCEPTANCE: only this module computes results from `test` and `holdout_test`; a second run gives identical values.

## BRN-06 Linked fusion and few-shot (Phase C)
- READ: CONTEXT §8, EVALUATION E8, E10.
- Fusion: SmartWilds groups with both modalities (DAT-03). Show agreement, conflict and missing modality. Its labels are mostly from models, so report agreement, not accuracy. Two different species at one place and time is co-occurrence, not a conflict.
- Few-shot: add a class from k = 1, 3, 5 groups; measure recall on other groups, what known accuracy it costs, and whether other unknowns are still refused. Provide `learn_class()` and `unlearn_class()` for the app.

## BRN-07 Rotations and ablations (Phase C)
- READ: EVALUATION E13–E16.
- Five seeded held-out choices, redone from split to evaluation with embeddings reused, each in its own artifact folder. Then the ablation table, domain shift, and unseen files (E16).
- ACCEPTANCE: mean and range over rotations in `eval.json`; parts that do not help are reported as such.
